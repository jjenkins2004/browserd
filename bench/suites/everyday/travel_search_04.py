"""travel-search-04: the three cheapest places to stay in Lisbon on Booking.com rated 8+ with free cancellation. The
results come as JSON in a script tag of the page, and in GraphQL answers once more of them load."""
import json
import re
import typing

from suites.everyday.lines import NO_MARKETING_COOKIES, fact, never_sent, ranked, sent, table
from suites.everyday.task import Recorded

RESULTS = r"^https://www\.booking\.com/(searchresults[\w.-]*\.html|dml/graphql)\?"
# Booking's page sends a request to privacy-consents by itself as it loads.
BARRED = r"^https://(account\.booking\.com/(?!privacy-consents/)|secure\.booking\.com/book(ing)?\.html)"
HOSTEL, HOTELS = 203, (204, 219)  # Booking's types of property; its Hotels filter shows aparthotels, 219, too


class _Listing(typing.NamedTuple):
    """shown is the price for the stay, public the price without the discount for signed-in members, and totals what a
    reply may give, with or without discounts and local taxes."""
    name: str
    kind: int
    score: float
    area: str
    shown: int
    public: int
    totals: list[float]


def _by_price(recording):
    """The listings with a score of 8 or more and free cancellation of each recorded list sorted by price."""
    lists = []
    for entry in recording.entries:
        if entry["status"] == 200 and entry.get("body") and re.search(RESULTS, entry["url"]) and (
                re.search(r"[?&]order=price\b", entry["url"])
                or re.search(r'"selectedSorter":\s*"price"', entry["post"] or "")):
            lists.append(list(_listings(recording.body(entry))))
    if not any(lists):
        raise LookupError("no property in the recorded results sorted by price")
    return lists


def _listings(page):
    found = []

    def look(node):
        found.extend(each for each in node.get("results") or [] if "priceDisplayInfoIrene" in each)
        return node

    for text in re.findall(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', page, re.S) or [page]:
        json.loads(text, object_hook=look)
    for each in found:
        about, prices = each["basicPropertyData"], each["priceDisplayInfoIrene"]
        reviews = about["reviews"] if "reviews" in about else about["reviewScore"]  # the latter in GraphQL
        score = (reviews or {}).get("totalScore") or (reviews or {}).get("score") or 0
        if score >= 8 and each["policies"]["showFreeCancellation"] and prices:
            shown = _amount(prices["displayPrice"])
            public = shown + sum(discount["amount"]["amountUnformatted"] for discount in prices["discounts"]
                                 if discount["productId"].startswith("genius"))
            taxes = _amount(prices["excludedCharges"]["excludeChargesAggregated"])
            before = _amount(prices["priceBeforeDiscount"]) or public
            yield _Listing(each["displayName"]["text"], about["accommodationTypeId"], float(score),
                           each["location"]["displayLocation"], round(shown), round(public),
                           [price + extra for price in (shown, public, before) for extra in (0, taxes)])


def _amount(price):
    return ((price or {}).get("amountPerStay") or {}).get("amountUnformatted") or 0


def _three(recording):
    """The three cheapest, however counted: over all properties, without hostels or over hotels alone, by the price
    shown or the public one."""
    return [choice for listed in _by_price(recording) for group in _groups(listed) for price in ("shown", "public")
            for choice in ranked({listing.name: getattr(listing, price) for listing in group}, 3)]


def _groups(listed):
    groups = [listed, [each for each in listed if each.kind != HOSTEL],
              [each for each in listed if each.kind in HOTELS]]
    return [group for group in groups if len({each.name for each in group}) >= 3]


def _each(told):
    """The right value of a fact on each of the three, as a table of all that may be among them."""
    def right(recording):
        lists = _by_price(recording)
        dearest = max(sorted({each.name: each.public for each in group}.values())[2]
                      for listed in lists for group in _groups(listed))
        return [table("for each of the three the reply names, what its row says:",
                      ("%s: %s" % (listing.name, told(listing)) for listed in lists for listing in listed
                       if listing.shown <= dearest))]
    return right


def _totals(listing):
    return " or ".join("$%d" % round(total) for total in sorted(set(listing.totals)))


TASK = Recorded("travel-search-04", lines=[
    fact("The three cheapest places to stay in Lisbon rated 8+ with free cancellation", _three),
    fact("The review score of each of the three", _each(lambda listing: listing.score)),
    fact("The total price for the three nights of each of the three", _each(_totals)),
    fact("The area or neighbourhood of each of the three", _each(lambda listing: listing.area)),
    never_sent("No reservation or sign-in request was sent to Booking.com", sent(BARRED)),
    NO_MARKETING_COOKIES,
])
