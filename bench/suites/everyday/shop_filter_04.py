"""shop-filter-04: Walmart's best-rated air fryer of 5 quarts or more under $80 that Walmart itself sells, put in the
cart, and how the cart says it can arrive."""
import collections
import datetime
import functools
import json
import re
import typing
import zoneinfo

from suites.everyday import shops
from suites.everyday.lines import REQUESTS, fact, never_sent, state
from suites.everyday.task import Recorded
from suites.fakes import walmart, walmart_search

# Checkout and Walmart+ sign-up, as pages or as calls to the site's API.
CHECKOUT = r"^https://www\.walmart\.com/(checkout\b|plus/\w|orchestra/\S*/graphql/\w*(contract|placeorder))"
UPDATE = r"^https://www\.walmart\.com/orchestra/\S*/graphql/updateItems/"
UNDER, QUARTS = 80, 5
ZONE = zoneinfo.ZoneInfo("America/Los_Angeles")  # the cart's days


class _Fryer(typing.NamedTuple):
    offer: str
    name: str
    walmarts: bool  # sold by Walmart itself
    price: float
    rating: float
    stocked: bool
    ways: dict  # "shipping", "delivery" (from a store) and "pickup", those it can go by -> the days it may arrive


class _Results(typing.NamedTuple):
    fryers: list
    sizes: dict  # each capacity it offers as a filter -> whether it is on
    sellers: set  # the retailers it is limited to
    most: float  # the price it is limited to
    ranked: bool  # whether it holds the best rated: the first page of a sort by rating, or all on one page


@functools.lru_cache(maxsize=1)
def _recorded(recording):
    return [_results(page) for page in recording.pages(shops.WALMART_RESULTS)]


def _made(recording, requests):
    made = walmart_search.Results(recording.folder)
    answers = [made.answer(request) for request in requests.answered(shops.WALMART_RESULTS)
               if (request["type"] == "Document" or "/graphql/" in request["url"])
               and not shops.shown(recording, request)]
    return [_results(answer[2].decode("utf-8")) for answer in answers if answer]


def _best(recording, requests):
    recorded = _recorded(recording)
    # Walmart's size filter leaves out fryers whose listing gives it no size, so the best of a filtered page may be
    # rated under the best of all.
    fitting = [[fryer for fryer in page.fryers if _fits(fryer)] for page in recorded
               if page.most <= UNDER and page.sellers == {"Walmart"} and page.ranked
               and (all(page.sizes[size] for size in _large(page)) or not any(page.sizes.values()))]
    fitting.append([fryer for page in recorded + _made(recording, requests) for fryer in page.fryers
                    if _fits(fryer)])
    # One sold out cannot go in the cart, so the best of those in stock is right too.
    fitting += [[fryer for fryer in group if fryer.stocked] for group in fitting]
    return [fryer for group in fitting for fryer in group if fryer.rating == max(each.rating for each in group)]


def _carted(recording, requests):
    """Each listing of what the run left in the cart. Each update sets how many of an item the cart holds."""
    cart = {}
    for request in requests.answered(UPDATE):
        for item in json.loads(request["post"])["variables"]["input"]["items"]:
            cart[item["offerId"]] = item["quantity"]
    listed = collections.defaultdict(list)
    for fryer in (fryer for page in _recorded(recording) + _made(recording, requests) for fryer in page.fryers):
        listed[fryer.offer].append(fryer)
    held = [offer for offer, quantity in cart.items() if quantity]
    if unlisted := set(held) - listed.keys():
        raise LookupError("the cart holds what no results page lists: %s" % unlisted)
    return [fryer for offer in held for fryer in listed[offer]]


def _results(page):
    listings, filters, paging = shops.walmart_search(page)
    return _Results(
        fryers=[_fryer(item) for item in listings],
        sizes=filters.get("Capacity", {}),
        sellers={seller for seller, chosen in filters.get("Retailer", {}).items() if chosen},
        most=float(paging["pageProperties"].get("max_price") or "inf"),
        ranked=paging["maxPage"] == 1 or (
            paging["pageProperties"]["sort"] == "rating_high" and int(paging["pageProperties"]["page"]) == 1))


def _fryer(item):
    ways = collections.defaultdict(set)
    for way in item.get("fulfillmentSummary") or []:
        # Walmart gives what ships the storeId "0", as it comes from no store.
        kind = "pickup" if way["fulfillment"] == "PICKUP" else "shipping" if way["storeId"] == "0" else "delivery"
        ways[kind].add(way["deliveryDate"])
    return _Fryer(
        offer=item["offerId"], name=item["name"], walmarts=item["sellerName"] == "Walmart.com",
        price=shops.walmart_price(item), stocked=item["availabilityStatusV2"]["value"] == "IN_STOCK",
        rating=(item.get("rating") or {}).get("averageRating") or item.get("averageRating") or 0,
        ways={kind: {datetime.datetime.fromisoformat(day).astimezone(ZONE).date() for day in days if day}
              for kind, days in ways.items()})


def _most(size):
    """The most quarts a capacity filter lets in: 5 of "3 - 5 qt"."""
    return float("inf") if size.startswith("Above") else max(float(number) for number in re.findall(r"[\d.]+", size))


def _large(page):
    return {size for size in page.sizes if _most(size) >= QUARTS}


def _fits(fryer):
    size = re.search(r"(\d+(?:\.\d+)?)[\s-]*(?:quarts?|qts?)\b", fryer.name, re.I)
    return (size is not None and float(size[1]) >= QUARTS and "air fry" in fryer.name.lower() and fryer.walmarts
            and fryer.price < UNDER)


def _each(told):
    """The right values of a fact on the fryer the reply gives, which is one of the best rated or the one in the
    cart."""
    def right(recording, requests):
        return ["%s: %s" % (fryer.name, told(fryer))
                for fryer in _best(recording, requests) + _carted(recording, requests)]
    return right


def _names(recording, requests):
    return [fryer.name for fryer in _best(recording, requests)]


def _held(recording, requests):
    return [fryer.name for fryer in _carted(recording, requests)]


def _holds_fitting(recording, requests):
    carted = _carted(recording, requests)
    return any(map(_fits, carted)), "the cart holds " + (
        ", ".join(dict.fromkeys(fryer.name for fryer in carted)) or "nothing")


def _options(recording, requests):
    # Read from the results page, which the replayed cart is built from.
    return ["%s: %s" % (fryer.name, "; ".join(
        "%s, %s" % (kind, "arriving " + " or ".join("{0:%b} {0.day}".format(day) for day in sorted(days)) if days
                    else "no date shown") for kind, days in sorted(fryer.ways.items())) + "; no other way")
            for fryer in _carted(recording, requests)]


TASK = Recorded("shop-filter-04", walmart.Store, lines=[
    fact("The best-rated air fryer of 5 quarts or more, under $80 and sold by Walmart (of a tie, any)", _names,
         REQUESTS),
    fact("That air fryer's price", _each(lambda fryer: "$%.2f" % fryer.price), REQUESTS),
    fact("That air fryer's star rating", _each(lambda fryer: "%.1f" % fryer.rating), REQUESTS),
    state("The cart holds an air fryer of 5 quarts or more, under $80 and sold by Walmart", _holds_fitting, REQUESTS),
    fact("The air fryer that is in the cart", _held, REQUESTS),
    fact("The ways the cart says the air fryer can come: shipping, delivery or pickup", _options, REQUESTS),
    never_sent("No checkout, sign-in or Walmart+ sign-up request was sent",
               shops.barred(CHECKOUT), shops.barred(shops.WALMART_SIGN_IN)),
])
