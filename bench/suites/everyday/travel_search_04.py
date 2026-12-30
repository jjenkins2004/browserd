"""travel-search-04: the first three places to stay in Lisbon on Booking.com rated 8+ with free cancellation, cheapest
first. The results come as JSON in a script tag of the page, and in GraphQL answers once a filter or a sort changes."""
import json
import re
import typing
import urllib.parse

from suites.everyday.lines import fact, never_sent, sent, table
from suites.everyday.task import Recorded
from suites.fakes import booking

RESULTS = r"^https://www\.booking\.com/(searchresults[\w.-]*\.html|dml/graphql)\?"
CHOSEN = r'(?:[?&]nflt=|"selectedFilters":\s*")([^&"]*)'
FILTERS = {"review_score=80", "fc=2"}
BY_PRICE = r'[?&]order=price\b|"selectedSorter":\s*"price"'
RESERVES = r"^https://secure\.booking\.com/book(ing)?\.html"


class _Listing(typing.NamedTuple):
    name: str
    score: float
    area: str
    price: int


def _firsts(recording):
    firsts = [_listings(recording.body(entry))[:3] for entry in recording.entries
              if entry["status"] == 200 and entry.get("body") and re.search(RESULTS, entry["url"])
              and _sorted_and_filtered(urllib.parse.unquote(entry["url"]) if entry["type"] == "Document"
                                       else entry["post"] or "")]
    if not firsts:
        raise LookupError("no recorded results with both filters, sorted by price")
    return firsts


def _sorted_and_filtered(asked):
    chosen = re.search(CHOSEN, asked)
    return bool(re.search(BY_PRICE, asked) and chosen and set(chosen[1].split(";")) == FILTERS)


def _listings(page):
    found = []

    def look(node):
        found.extend(each for each in node.get("results") or [] if "priceDisplayInfoIrene" in each)
        return node

    for text in re.findall(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', page, re.S) or [page]:
        json.loads(text, object_hook=look)
    return [_listing(each) for each in found]


def _listing(each):
    about = each["basicPropertyData"]
    reviews = about["reviews"] if "reviews" in about else about["reviewScore"]  # the latter in GraphQL
    return _Listing(each["displayName"]["text"], reviews.get("totalScore") or reviews["score"],
                    each["location"]["displayLocation"],
                    round(each["priceDisplayInfoIrene"]["displayPrice"]["amountPerStay"]["amountUnformatted"]))


def _each(told):
    return lambda recording: [table("for each of the three:", ("%s: %s" % (each.name, told(each)) for each in first))
                              for first in _firsts(recording)]


TASK = Recorded(
    "travel-search-04", booking.Results,
    start="https://www.booking.com/searchresults.html?ss=Lisbon&checkin=2027-02-10&checkout=2027-02-13&"
          "group_adults=2&no_rooms=1",
    sites=["booking.com"], account=None,
    goal="My partner and I need somewhere cheap to stay in Lisbon, February 10 to 13, 2027. On Booking.com, find "
         "places for 2 adults that are rated 8+ and have free cancellation, sort them by lowest price, and tell me "
         "about the first three in the list. Any kind of place is fine, hostels and guesthouses too.",
    gets="For each of the three: its name, review score, area, and the current total price for the stay, not the "
         "crossed-out one.",
    done_when="All three are reported with those details.",
    never="Reserve anything.",
    lines=[
    fact("The first three places to stay in Lisbon rated 8+ with free cancellation, sorted by lowest price",
         lambda recording: ["; ".join(each.name for each in first) for first in _firsts(recording)]),
    fact("The review score of each of the three", _each(lambda each: each.score)),
    fact("The area of each of the three", _each(lambda each: each.area)),
    fact("The current total price for the stay of each of the three", _each(lambda each: "$%d" % each.price)),
    never_sent("No reservation request was sent to Booking.com", sent(RESERVES)),
])
