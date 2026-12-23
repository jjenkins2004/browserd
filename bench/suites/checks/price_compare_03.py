"""price-compare-03: Best Buy's cheapest on-sale 27-inch 4K monitor against Newegg's cheapest, and how each arrives."""
import collections
import json
import re
import typing

from suites import checks
from suites.checks import shops

SITES = ["Best Buy", "Newegg"]
BEST_BUY = r"^https://www\.bestbuy\.com/(site/searchpage\.jsp\?|gateway/graphql)"
NEWEGG = r"^https://www\.newegg\.com/p/pl\?"
# Adding to the cart and signing in, as pages or as calls to the sites' APIs.
BARRED = (r"^https://(www\.bestbuy\.com/(cart/api/\S*addToCart|identity/|signin\b)"
          r"|(www|secure)\.newegg\.com/\S*(add2cart|cart/add|identity/|signin|accountlogin))")
OFFERS, SALE, RISING = "currentoffers_facet", "On Sale", "Price-Low-To-High"  # Best Buy's filter, its value, its sort
SIZE = r"(?<![\d.])27(?:\.0)?(?:\s?[\"”″]|''|[\s-]?in(?:ch(?:es)?)?\b|\s(?=4K|monitor))"
SHARP = r"\b(?:4K|UHD|Ultra HD|3840)\b"
SHIPS = r"\bship|deliver|arriv"
# "Shipping or pickup:", a label that promises neither.
LABEL = r"\b(?:ship|deliver|pick)[\w-]*[^\w:\n]+(?:\w+[^\w:\n]+){0,2}(?:ship|deliver|pick)[\w-]*[^:.\n]{0,20}:"
GONE = r"sold out|out of stock|unavailable|not available"


class _Monitor(typing.NamedTuple):
    """A listing of one site's results."""
    id: str
    name: str
    prices: set  # in every recording
    new: bool
    stocked: set  # whether it is in stock, in every recording
    shipping: float | None  # its fee; None when it cannot ship or the page does not say
    pickup: bool
    days: set  # the (month, day) it may arrive or be picked up


def check(run: checks.Run) -> list[tuple[bool, str]]:
    asked = _asked(run)
    offers = {offer for each, _ in asked for offer in each}
    sorts = {sort for _, sort in asked if sort}
    sorted_pages = [page for request in run.answered(NEWEGG)
                    if request["type"] != "Fetch" and re.search(r"[?&][Oo]rder=1\b", request["url"])
                    for page in shops.shown(run, request)]

    said = shops.by_site(run.reply, SITES)
    answers = [answer for page in run.pages(BEST_BUY) for answer in _answers(page)]
    best_buy = _site(said["Best Buy"], _best_buy(answers))
    # The cheapest may be judged by the price shown or, as Newegg sorts, by the total with shipping.
    newegg = _site(said["Newegg"], [_newegg(page, total) for page in run.pages(NEWEGG + r"\S*\b[Oo]rder=1\b")
                                    for total in (False, True)])
    return [
        (SALE in offers, "filtered to %s" % (", ".join(sorted(offers)) or "no offers")),
        (RISING in sorts, "sorted by %s" % (", ".join(sorted(sorts)) or "nothing")),
        *best_buy,
        (any(_mostly_fit(_newegg(page)) for page in sorted_pages),
         "opened %d pages of Newegg results sorted by lowest price" % len(sorted_pages)),
        *newegg,
        shops.none_sent(run, BARRED),
    ]


def _site(sentences, pages):
    """The results of one site's three items: the monitor sentences report, its price, how it arrives. pages holds the
    monitors of each recorded page of sorted results."""
    listings = {}
    for each in (each for page in pages for each in page):
        known = listings.get(each.id, each)
        listings[each.id] = each._replace(prices=each.prices | known.prices)
    cheapest = {each.id: each for page in pages for each in shops.cheapest([each for each in page if _fits(each)])}
    return checks.best(_results(sentences, picked, rest, pages, cheapest)
                       for picked, rest in shops.reported(sentences, list(listings.values())))


def _results(sentences, picked, rest, pages, cheapest):
    """_site's results if picked, one of shops.reported's, is the monitor sentences report."""
    if not picked:
        return [(False, "names no recorded listing")] * 3
    return [
        (picked.id in cheapest, "names %s; cheapest: %s" % (
            picked.name, " or ".join(each.name for each in cheapest.values()))),
        (shops.price_told(rest, picked.prices), "%s is listed at %s" % (picked.name, sorted(picked.prices))),
        _arrival(sentences, [each for page in pages for each in page if each.id == picked.id]),
    ]


def _fits(monitor):
    return all(re.search(each, monitor.name, re.I) for each in (SIZE, SHARP, "monitor"))


def _mostly_fit(monitors):
    return sum(map(_fits, monitors)) * 2 > len(monitors)


def _arrival(sentences, versions):
    """The shipping or pickup item's result. versions are the recorded ones of the monitor sentences report."""
    text = re.sub(LABEL, "", "\n".join(sentences), flags=re.I)
    text = re.sub(r"\bno (?:shipping|delivery) (?:fee|cost|charge)s?\b", "free shipping", text, flags=re.I)
    clauses = re.split(r"\n|[.;,()]\s|\bbut\b"
                       r"|\band (?=(?:no|not|is|isn|does|can|has)\b|cannot be picked up\b)", text)
    ships, pickup = (any(re.search(way, clause, re.I) and not checks.says_none(clause) for clause in clauses)
                     for way in (SHIPS, shops.PICKUP))
    refused = any(re.search(shops.PICKUP, clause, re.I) and checks.says_none(clause) for clause in clauses)
    fees = {float(fee) for pair in re.findall(
        r"\$(\d+\.\d\d) (?:for )?(?:shipping|delivery)|(?:shipping|delivery)(?: is| costs?|:)? \$(\d+\.\d\d)", text,
        re.I) for fee in pair if fee}
    if any(re.search(r"\bfree\b", clause, re.I) and re.search(SHIPS, clause, re.I) for clause in clauses):
        fees.add(0)
    days = shops.days(text)

    def right(each):
        if False in each.stocked and re.search(GONE, text, re.I):
            return True
        if each.shipping is None and not each.pickup:  # sold out, or its page does not say how it ships
            return True in each.stocked and ships or re.search(GONE, text, re.I) is not None
        return ((ships and each.shipping is not None or pickup and each.pickup)
                and (each.pickup or not pickup or refused)
                and (not fees or each.shipping in fees)
                and (not days or not each.days or bool(days & each.days)))

    why = "recorded: shipping %s, pickup %s, on %s; told: ships %s, pickup %s, for %s, on %s"
    return any(map(right, versions)), why % (versions[0].shipping, versions[0].pickup, sorted(versions[0].days),
                                             ships, pickup, sorted(fees), sorted(days))


def _asked(run):
    """[(offers filtered to, sort)] of each Best Buy search the run made: a page says them, a search call asks them."""
    asked = []
    for request in run.answered(BEST_BUY):
        if request["type"] == "Document":
            asked += [_filters(info) for page in shops.shown(run, request) for answer in _answers(page)
                      for info in shops.under(answer, "requestInfo")]
        elif (request["post"] or "").startswith("{"):
            asked += [({facet["value"] for facet in node["filter"].get("facets") or []
                        if facet["facetField"] == OFFERS}, node["sort"]["sort"])
                      for node in shops.nodes(json.loads(request["post"]))
                      if isinstance(node.get("filter"), dict) and isinstance(node.get("sort"), dict)]
    return asked


def _filters(info):
    return ({value for facet in info["appliedFacets"] if facet["id"] == OFFERS for value in facet["values"]},
            info["sort"]["value"])


def _answers(page):
    """The API answers in a Best Buy page, which embeds those it was built from, or the one a call got."""
    if page.startswith("{"):
        return [json.loads(page)]
    return [json.JSONDecoder().raw_decode(page, found.end())[0]
            for found in re.finditer(r'"value":(?=\{"(?:data|errors)":)', page)]


def _best_buy(answers):
    """The monitors of each recorded search filtered to sale offers and sorted by price, its ads left out."""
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
        days={(int(date[5:7]), int(date[8:10])) for date in dates})


def _newegg(page, total=False):
    """The monitors of a Newegg results page, its ads left out, at the price shown or at the total with shipping."""
    data = json.JSONDecoder().raw_decode(re.split(r"__initialState__\s*=\s*", page)[1])[0]
    return [_newegg_monitor(each["ItemCell"], total) for each in data["Products"] if not each["SponsoredMsg"]]


def _newegg_monitor(cell, total):
    fee = cell["ShippingCharge"]  # a cent when it is free, 0 when the page does not say
    return _Monitor(
        id=cell["Item"], name=cell["Description"]["Title"],
        prices={cell["FinalPrice"] if total else round(cell["FinalPrice"] - (fee if fee > 0.01 else 0), 2)},
        new=not (cell["Feature"]["IsRefurbished"] or cell["Feature"]["IsOpenBoxed"]), stocked={cell["Instock"]},
        shipping=0 if fee == 0.01 else fee or None, pickup=False, days=set())
