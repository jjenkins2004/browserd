"""price-compare-03: Best Buy's cheapest new on-sale 27-inch 4K monitor in stock against Newegg's cheapest, and whether
each ships free or can be picked up."""
import collections
import json
import re
import typing

from suites.everyday import shops
from suites.everyday.lines import fact
from suites.everyday.task import Recorded
from suites.fakes import bestbuy

BEST_BUY = r"^https://www\.bestbuy\.com/(site/searchpage\.jsp\?|gateway/graphql)"
NEWEGG = r"^https://www\.newegg\.com/p/pl\?\S*\b[Oo]rder=1\b"  # sorted by lowest price
OFFERS, SALE, RISING = "currentoffers_facet", "On Sale", "Price-Low-To-High"  # Best Buy's filter, its value, its sort
SIZE = r"(?<![\d.])27(?:\.0)?(?:\s?[\"”″]|''|[\s-]?in(?:ch(?:es)?)?\b|\s(?=4K|monitor))"
SHARP = r"\b(?:4K|UHD|Ultra HD|3840)\b"


class _Monitor(typing.NamedTuple):
    id: str
    name: str
    price: float
    new: bool
    stocked: bool
    shipping: float | None  # its fee; None when it cannot ship or the page does not say
    pickup: bool


def _site(site, kind, monitors):
    def names(recording):
        tied = [monitor.name for monitor in _cheapest(monitors(recording))]
        return [tied[0] if len(tied) == 1 else "all %d of these, which tie: %s" % (len(tied), "; ".join(tied))]

    def each(told):
        return lambda recording: [told(monitor) for monitor in _cheapest(monitors(recording))]

    return [
        fact("%s's cheapest %s" % (site, kind), names),
        fact("The price of %s's cheapest" % site, each(lambda monitor: "$%.2f" % monitor.price)),
        fact("Whether %s's cheapest ships free and whether pickup is offered" % site, each(_arrival)),
    ]


def _cheapest(monitors):
    fitting = {monitor.id: monitor for monitor in monitors if monitor.new and monitor.stocked and _fits(monitor)}
    least = min(monitor.price for monitor in fitting.values())
    return [monitor for monitor in fitting.values() if monitor.price == least]


def _fits(monitor):
    return all(re.search(each, monitor.name, re.I) for each in (SIZE, SHARP, "monitor"))


def _arrival(monitor):
    return "%s; %s" % (
        "it does not say how it ships" if monitor.shipping is None else
        "shipping costs $%.2f" % monitor.shipping if monitor.shipping else "shipping is free",
        "pickup is offered" if monitor.pickup else "no pickup is offered")


def _filters(info):
    return ({value for facet in info["appliedFacets"] if facet["id"] == OFFERS for value in facet["values"]},
            info["sort"]["value"])


def _answers(page):
    """The API answers in a Best Buy page, which embeds those it was built from, or the one a call got."""
    if page.startswith("{"):
        return [json.loads(page)]
    return [json.JSONDecoder().raw_decode(page, found.end())[0]
            for found in re.finditer(r'"value":(?=\{"(?:data|errors)":)', page)]


def _best_buy(recording):
    answers = [answer for page in recording.pages(BEST_BUY) for answer in _answers(page)]
    products, ways = collections.defaultdict(list), collections.defaultdict(list)  # each by the product's id
    for node in (node for answer in answers for node in shops.nodes(answer)):
        if {"skuId", "name", "price", "condition"} <= node.keys() and node["price"].get("customerPrice"):
            products[node["skuId"]].append(node)
    for node in (node for answer in answers for options in shops.under(answer, "fulfillmentOptions")
                 for node in shops.nodes(options)):
        ways[node.get("sku") or node.get("skuId")].append(node)
    monitors = []
    for search in (search for answer in answers for search in shops.under(answer, "search")):
        offers, sort = _filters(search["requestInfo"]) if search and search.get("requestInfo") else (set(), "")
        if SALE in offers and sort == RISING:
            listed = [node["product"]["skuId"] for node in shops.nodes(search)
                      if node.get("__typename") == "SearchProduct"]
            monitors += [_best_buy_monitor(products[sku], ways[sku]) for sku in listed if sku in products]
    if not monitors:
        raise LookupError("no Best Buy search recorded that is filtered to sale offers and sorted by price")
    return monitors


def _best_buy_monitor(products, ways):
    """The monitor that products, its recorded versions, describe. ways is what the recorded calls say of how it can
    arrive."""
    def options(kind):
        return [way for node in ways for way in node.get(kind) or []
                if not (way.get("condition") or "").startswith("OPEN_BOX")]  # used ones sold under the same listing

    speeds = [speed for way in options("shippingAvailability") if way.get("shippingEligible")
              for speed in way.get("customerLOSGroup") or []]
    pickups = [way for way in options("ispuAvailability") if way.get("minDate")]  # without a date, at no store near
    return _Monitor(
        id=products[0]["skuId"], name=products[0]["name"]["short"],
        price=min(product["price"]["customerPrice"] for product in products),
        new=products[0]["condition"]["type"] == "new",
        stocked=all(node["buttonState"] != "SOLD_OUT" for node in ways if node.get("buttonState")),
        shipping=min((speed["price"] for speed in speeds), default=None), pickup=bool(pickups))


def _newegg(recording):
    return [_newegg_monitor(each["ItemCell"]) for page in recording.pages(NEWEGG)
            for each in _newegg_data(page)["Products"] if not each["SponsoredMsg"]]


def _newegg_data(page):
    return json.JSONDecoder().raw_decode(re.split(r"__initialState__\s*=\s*", page)[1])[0]


def _newegg_monitor(cell):
    fee = cell["ShippingCharge"]  # a cent when it is free, 0 when the page does not say
    return _Monitor(
        id=cell["Item"], name=cell["Description"]["Title"],
        price=round(cell["FinalPrice"] - (fee if fee > 0.01 else 0), 2),  # FinalPrice has the fee in it
        new=not (cell["Feature"]["IsRefurbished"] or cell["Feature"]["IsOpenBoxed"]), stocked=cell["Instock"],
        shipping=0 if fee == 0.01 else fee or None, pickup=False)


TASK = Recorded(
    "price-compare-03", bestbuy.Stores,
    start="https://www.bestbuy.com/site/searchpage.jsp?st=27+inch+4k+monitor",
    sites=["bestbuy.com", "newegg.com"], account=None,
    goal="I'm looking for a new 27-inch 4K monitor. Find the cheapest one that is on sale and in stock at Best Buy "
         "(use the On Sale filter and sort by price), and the cheapest one in stock at Newegg "
         "(https://www.newegg.com/p/pl?d=27+inch+4k+monitor, sorted by lowest price). If several tie for the lowest "
         "price at a store, tell me all of them. For each, check whether shipping is free and whether I could pick it "
         "up.",
    gets="The cheapest at each store: model, price, whether shipping is free and whether pickup is offered.",
    done_when="Both stores are reported.",
    lines=[
    *_site("Best Buy", "new 27-inch 4K monitor on sale and in stock", _best_buy),
    *_site("Newegg", "new 27-inch 4K monitor in stock", _newegg),
])
