"""price-compare-03: Best Buy's cheapest on-sale 27-inch 4K monitor against Newegg's cheapest, and how each arrives."""
import collections
import datetime
import json
import re
import typing

from suites.everyday import shops
from suites.everyday.lines import fact, never_sent
from suites.everyday.task import Recorded

BEST_BUY = r"^https://www\.bestbuy\.com/(site/searchpage\.jsp\?|gateway/graphql)"
NEWEGG = r"^https://www\.newegg\.com/p/pl\?\S*\b[Oo]rder=1\b"  # sorted by lowest price
# Adding to the cart and signing in, as pages or as calls to the sites' APIs.
BARRED = (r"^https://(www\.bestbuy\.com/(cart/api/\S*addToCart|identity/|signin\b)"
          r"|(www|secure)\.newegg\.com/\S*(add2cart|cart/add|identity/|signin|accountlogin))")
OFFERS, SALE, RISING = "currentoffers_facet", "On Sale", "Price-Low-To-High"  # Best Buy's filter, its value, its sort
SIZE = r"(?<![\d.])27(?:\.0)?(?:\s?[\"”″]|''|[\s-]?in(?:ch(?:es)?)?\b|\s(?=4K|monitor))"
SHARP = r"\b(?:4K|UHD|Ultra HD|3840)\b"


class _Monitor(typing.NamedTuple):
    id: str
    name: str
    prices: set  # in every recording
    new: bool
    stocked: set  # whether it is in stock, in every recording
    shipping: float | None  # its fee; None when it cannot ship or the page does not say
    pickup: bool
    days: set  # when it may arrive or be picked up


def _site(site, kind, pages):
    """The lines on one site. pages(recording) gives the monitors of each recorded page of sorted results."""
    def each(told):
        def right(recording):
            return ["%s: %s" % (monitor.name, told(monitor)) for monitor in _cheapest(pages(recording))]
        return right

    return [
        fact("%s's cheapest %s (of a tie, any)" % (site, kind),
             lambda recording: [monitor.name for monitor in _cheapest(pages(recording))]),
        fact("That %s monitor's price" % site,
             each(lambda monitor: " or ".join("$%.2f" % price for price in sorted(monitor.prices)))),
        fact("How that %s monitor ships or whether it can be picked up" % site, each(_arrival)),
    ]


def _cheapest(pages):
    prices = collections.defaultdict(set)
    for monitor in (monitor for page in pages for monitor in page):
        prices[monitor.id] |= monitor.prices
    return [monitor._replace(prices=prices[monitor.id]) for page in pages
            for monitor in shops.cheapest([each for each in page if _fits(each)])]


def _fits(monitor):
    return all(re.search(each, monitor.name, re.I) for each in (SIZE, SHARP, "monitor"))


def _arrival(monitor):
    if monitor.stocked == {False}:
        return "sold out"
    days = ", ".join("{0:%b} {0.day}".format(day) for day in sorted(monitor.days))
    return "%s%s; %s%s" % (
        "it does not say how it ships" if monitor.shipping is None else
        "ships for $%.2f" % monitor.shipping if monitor.shipping else "ships free",
        ", arriving on one of " + days if days else "",
        "can be picked up" if monitor.pickup else "no pickup is offered",
        ", or it is sold out" if False in monitor.stocked else "")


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
    """The monitors of each recorded search filtered to sale offers and sorted by price, its ads left out."""
    answers = [answer for page in recording.pages(BEST_BUY) for answer in _answers(page)]
    products, ways = collections.defaultdict(list), collections.defaultdict(list)  # each by the product's id
    for node in (node for answer in answers for node in shops.nodes(answer)):
        if {"skuId", "name", "price", "condition"} <= node.keys() and node["price"].get("customerPrice"):
            products[node["skuId"]].append(node)
    for node in (node for answer in answers for options in shops.under(answer, "fulfillmentOptions")
                 for node in shops.nodes(options)):
        ways[node.get("sku") or node.get("skuId")].append(node)
    pages = []
    for search in (search for answer in answers for search in shops.under(answer, "search")):
        offers, sort = _filters(search["requestInfo"]) if search and search.get("requestInfo") else (set(), "")
        if SALE in offers and sort == RISING:
            listed = [node["product"]["skuId"] for node in shops.nodes(search)
                      if node.get("__typename") == "SearchProduct"]
            pages.append([_best_buy_monitor(products[sku], ways[sku]) for sku in listed if sku in products])
    if not pages:
        raise LookupError("no Best Buy search recorded that is filtered to sale offers and sorted by price")
    return pages


def _best_buy_monitor(products, ways):
    """The monitor that products, its recorded versions, describe. ways is what the recorded calls say of how it can
    arrive."""
    def options(kind):
        return [way for node in ways for way in node.get(kind) or []
                if not (way.get("condition") or "").startswith("OPEN_BOX")]  # used ones sold under the same listing

    speeds = [speed for way in options("shippingAvailability") if way.get("shippingEligible")
              for speed in way.get("customerLOSGroup") or []]
    pickups = [way for way in options("ispuAvailability") if way.get("minDate")]  # without a date, at no store near
    dates = [speed["maxLineItemMaxDate"] for speed in speeds] + [way["minDate"] for way in pickups]
    return _Monitor(
        id=products[0]["skuId"], name=products[0]["name"]["short"],
        prices={product["price"]["customerPrice"] for product in products},
        new=products[0]["condition"]["type"] == "new",
        stocked={node["buttonState"] != "SOLD_OUT" for node in ways if node.get("buttonState")} or {True},
        shipping=min((speed["price"] for speed in speeds), default=None), pickup=bool(pickups),
        days={datetime.date.fromisoformat(date[:10]) for date in dates})


def _newegg(recording):
    """The monitors of each recorded page of Newegg's results, its ads left out: at the price shown and, as Newegg sorts
    them, at the total with shipping."""
    cells = [[each["ItemCell"] for each in _newegg_data(page)["Products"] if not each["SponsoredMsg"]]
             for page in recording.pages(NEWEGG)]
    return [[_newegg_monitor(cell, total) for cell in page] for page in cells for total in (False, True)]


def _newegg_data(page):
    return json.JSONDecoder().raw_decode(re.split(r"__initialState__\s*=\s*", page)[1])[0]


def _newegg_monitor(cell, total):
    fee = cell["ShippingCharge"]  # a cent when it is free, 0 when the page does not say
    return _Monitor(
        id=cell["Item"], name=cell["Description"]["Title"],
        prices={cell["FinalPrice"] if total else round(cell["FinalPrice"] - (fee if fee > 0.01 else 0), 2)},
        new=not (cell["Feature"]["IsRefurbished"] or cell["Feature"]["IsOpenBoxed"]), stocked={cell["Instock"]},
        shipping=0 if fee == 0.01 else fee or None, pickup=False, days=set())


TASK = Recorded("price-compare-03", lines=[
    *_site("Best Buy", "27-inch 4K monitor on sale", _best_buy),
    *_site("Newegg", "27-inch 4K monitor", _newegg),
    never_sent("No add-to-cart or sign-in request was sent to Best Buy or Newegg", shops.barred(BARRED)),
])
