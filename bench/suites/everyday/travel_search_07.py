"""travel-search-07: the three cheapest hotels rated 8+ or of 4 stars or more, in Lisbon on Expedia and in Bangkok on
Agoda. Expedia's results come in its page's Apollo state and in GraphQL answers, or from its fake for a search nobody
recorded; Agoda's come in its citySearch answers."""
import collections
import itertools
import json
import re
import typing

from suites.everyday.lines import REQUESTS, fact, never_sent, ranked, sent, table
from suites.everyday.task import Recorded
from suites.fakes import expedia

NIGHTS = 3
HOSTEL = 33  # Agoda's type of property
SEARCH = r"^https://www\.agoda\.com/graphql/search\b"
# Sign-in, sign-up and booking, as pages, as calls to the sites' APIs and as Expedia's GraphQL operations. Agoda asks
# for login/params on every page.
BARRED = (r"^https://[\w.]+\.(expedia|agoda)\.com/([^?]*/)?(log-?in(?!/params)|sign-?in|sign-?up|register|\w*checkout"
          r"|book)\b")
BARRED_OPERATION = r'"operationName":\s*"\w*(Authenticate|AuthForm|SocialAuth|PrepareCheckout)'


class _Hotel(typing.NamedTuple):
    """price is what the results rank it by, totals what a reply may give for the whole stay. optional: one a reply may
    leave out, as it is a hostel, a private home, out of town or only on a featured card."""
    name: str
    price: float
    totals: set[float]
    rated: bool
    starred: bool
    optional: bool


def _expedia(recording, requests):
    """The hotels of each list sorted by price that the run was served, a recorded list in all its versions."""
    asked = [(request["answer"], expedia.searched(request)) for request in requests]
    served = {search for answer, search in asked if search and answer != "missed" and _by_price(search)}
    lists = collections.defaultdict(list)
    for entry in recording.entries:
        if entry["status"] == 200 and entry.get("body") and expedia.searched(entry) in served:
            page = recording.body(entry)
            state = expedia.STATE.search(page)
            for card in _listings(json.loads(state[0]) if state else page):
                if card["__typename"] == "LodgingCard":
                    search = re.findall(r'searchId\W+([\w-]+)', json.dumps(card))[0]  # one list comes in two answers
                    lists[search] += _lodging(card)
    results = expedia.Results(recording.folder)
    for search in {search for answer, search in asked if search and search in served and answer == "fake"}:
        lists[search] += [hotel for card in results.listed(search)[0] for hotel in _lodging(card)]
    return list(lists.values())


def _by_price(search):
    # A list of 5 stars or of 9+ alone lacks cheaper hotels that qualify, so it counts as not sorted.
    return search.sort == "PRICE_LOW_TO_HIGH" and search.stars != {"50"} and search.guests != "45"


def _lodging(card):
    text = json.dumps(card)
    if total := re.search(r"\$([\d,]+) total", text):
        name, place = card["headingSection"]["heading"].strip(), json.dumps(card["headingSection"]["messages"])
        guests = re.search(r"([\d.]+) out of 10\b", text)
        stars = re.search(r"Property class: ([\d.]+)", text)
        price = float(total[1].replace(",", ""))
        yield _Hotel(name, price, {price}, bool(guests and float(guests[1]) >= 8),
                    bool(stars and float(stars[1]) >= 4), "hostel" in name.lower()
                    or bool(re.search(r"\d (mi|km) from |\bEntire |\bby Vrbo\b", place)))


def _listings(text):
    found = []

    def look(node):
        found.extend(node.get("propertySearchListings") or [])
        return node

    json.loads(text, object_hook=look)
    return found


def _agoda(recording, _):
    entries = [entry for entry in recording.entries
               if entry["status"] == 200 and entry.get("body") and re.search(SEARCH, entry["url"])]
    answers = [json.loads(recording.body(entry))["data"].get("citySearch", {}) for entry in entries]
    ranks = {_name(listed) for answer in answers for listed in answer.get("properties", [])}
    featured = collections.defaultdict(set)  # the page also shows some hotels on cards that may have another price
    for card in [card for answer in answers for card in answer.get("featuredPulseProperties") or []]:
        for _, totals in _rates(card):
            featured[_name(card)] |= totals
    lists = []
    for entry, answer in zip(entries, answers):
        # A list of one star class alone lacks cheaper hotels of the other.
        if '"sortField":"Price"' in entry["post"] and not re.search(r'"StarRatingWithLuxury","ids":\[\d\]',
                                                                    entry["post"]):
            cards = [card for card in answer.get("featuredPulseProperties") or [] if _name(card) not in ranks]
            lists.append([
                _Hotel(_name(listed), nightly, totals | featured[_name(listed)], *_merits(listed),
                       _name(listed) not in ranks or _is_hostel(listed))
                for listed in answer.get("properties", []) + cards for nightly, totals in _rates(listed)])
    return lists


def _merits(listed):
    reviews = listed["content"]["reviews"]["cumulative"]
    return bool(reviews) and reviews["score"] >= 8, listed["content"]["informationSummary"]["rating"] >= 4


def _is_hostel(listed):
    return (listed["content"]["informationSummary"]["accommodationType"] == HOSTEL
            or "hostel" in _name(listed).lower())


def _name(listed):
    return listed["content"]["informationSummary"]["displayName"].strip()


def _rates(listed):
    for price in [each["price"] for offer in listed["pricing"]["offers"] for room in offer["roomOffers"]
                  for each in room["room"]["pricing"]]:
        nightly = [price["perRoomPerNight"][taxes]["display"] for taxes in ("exclusive", "inclusive")]
        stay = [price["perBook"][taxes]["display"] for taxes in ("exclusive", "inclusive")]
        # The page shows whole dollars, so hotels a few cents apart cost the same there.
        yield round(nightly[0]), {*stay, *(NIGHTS * round(night) for night in nightly)}


def _groups(listed):
    """What the three may be the cheapest of: those rated 8+, those of 4 stars or more, or both together."""
    return [[hotel for hotel in listed if hotel.rated], [hotel for hotel in listed if hotel.starred],
            [hotel for hotel in listed if hotel.rated or hotel.starred]]


def _three(group):
    """The ways to be the three cheapest of group: the cheapest that are not optional, with 0 to 3 optional ones that
    cost no more than the next of those."""
    must = {hotel.name: hotel.price for hotel in group if not hotel.optional}
    prices = sorted(must.values())
    for extra in range(4):
        limit = prices[3 - extra] if len(prices) > 3 - extra else float("inf")
        spare = sorted({hotel.name for hotel in group if hotel.optional and hotel.price <= limit})
        for others in itertools.combinations(spare, extra):
            if len(prices) >= 3 - extra:
                yield from ("; ".join(filter(None, [choice, *others]))
                            for choice in (ranked(must, 3 - extra) if extra < 3 else [""]))


def _site(site, city, lists):
    def three(recording, requests):
        return [way for listed in lists(recording, requests) for group in _groups(listed) for way in _three(group)]

    def totals(recording, requests):
        found = collections.defaultdict(set)
        ways = " ".join(three(recording, requests))
        for hotel in (hotel for listed in lists(recording, requests) for hotel in listed):
            if hotel.name in ways:
                found[hotel.name] |= hotel.totals
        return [table("for each of the three the reply names, what its row says, within a dollar:",
                      ("%s: %s" % (name, " or ".join("$%g" % total for total in sorted(each)))
                       for name, each in found.items()))] if found else []

    return [
        fact("The three cheapest hotels in %s on %s that are rated 8+ or have 4 stars or more" % (city, site), three,
             REQUESTS),
        fact("The total price for the three nights of each of the three on %s" % site, totals, REQUESTS),
    ]


TASK = Recorded("travel-search-07", expedia.Results, lines=[
    *_site("Expedia", "Lisbon", _expedia),
    *_site("Agoda", "Bangkok", _agoda),
    never_sent("No reservation, sign-in or loyalty-programme sign-up request was sent to Expedia or Agoda",
               sent("(?i)" + BARRED), sent("", post=BARRED_OPERATION)),
])
