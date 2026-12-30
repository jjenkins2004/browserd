"""travel-search-07: the three cheapest places to stay with each site's own 8+ guest rating filter on, in Lisbon on
Expedia and in Bangkok on Agoda. Expedia's list is the one its fake serves; Agoda's come in its citySearch answers."""
import json
import re

from suites.everyday.lines import fact, never_sent, ranked, sent, table
from suites.everyday.task import Recorded
from suites.fakes import agoda, expedia

RATED = expedia.Search("PRICE_LOW_TO_HIGH", frozenset(), "40", frozenset())
SEARCH = r"^https://www\.agoda\.com/graphql/search\b"
RATED_FILTER = '"ReviewScore","ranges":[{"from":8,"to":10}]'
RESERVES = r"^https://([\w-]+\.)*(agoda\.com/([\w-]+/)?book\b|expedia\.com/([^?]*/)?\w*checkout\b)"
RESERVES_OPERATION = r'"operationName":\s*"\w*PrepareCheckout'


def _expedia(recording):
    prices = {}
    for card in expedia.Results(recording.folder).listed(RATED)[0]:
        if total := re.search(r"\$([\d,]+) total", json.dumps(card)):
            prices[card["headingSection"]["heading"].strip()] = int(total[1].replace(",", ""))
    return [prices]


def _agoda(recording):
    return [_nightly(json.loads(recording.body(entry))["data"]["citySearch"]) for entry in recording.entries
            if entry["status"] == 200 and entry.get("body") and re.search(SEARCH, entry["url"])
            and '"citySearch"' in entry["post"] and '"sortField":"Price"' in entry["post"]
            and RATED_FILTER in entry["post"] and '"StarRatingWithLuxury","ids"' not in entry["post"]]


def _nightly(answer):
    return {listed["content"]["informationSummary"]["displayName"].strip():
            round(price["price"]["perRoomPerNight"]["exclusive"]["display"])
            for listed in answer["properties"] for offer in listed["pricing"]["offers"]
            for room in offer["roomOffers"] for price in room["room"]["pricing"]}


def _site(site, city, price, lists):
    def three(recording):
        return [way for prices in lists(recording) for way in ranked(prices, 3)]

    def costs(recording):
        return [table("for each of the three:", ("%s: $%d" % (name, prices[name]) for name in way.split("; ")))
                for prices in lists(recording) for way in ranked(prices, 3)]

    return [fact("The three cheapest places in %s on %s with its 8+ guest rating filter on" % (city, site), three),
            fact("%s of each of the three on %s" % (price, site), costs)]


TASK = Recorded(
    "travel-search-07", agoda.Results,
    start="https://www.expedia.com/Hotel-Search?destination=Lisbon&startDate=2027-02-10&endDate=2027-02-13&adults=2",
    sites=["expedia.com", "agoda.com"], account=None,
    goal="I'm deciding between a cheap stay in Lisbon and one in Bangkok, February 10 to 13, 2027, for 2 adults. Look "
         "up Lisbon on Expedia and Bangkok on Agoda "
         "(https://www.agoda.com/search?city=9395&checkIn=2027-02-10&los=3&rooms=1&adults=2). On each site, turn on "
         "its 8+ guest rating filter, sort by lowest price, and tell me the three cheapest places that aren't sold "
         "out. Hostels and guest houses are fine too.",
    gets="Three places from each site with the price it shows: on Expedia the total for the stay, on Agoda the price "
         "per night.",
    done_when="Both lists of three are reported with their prices.",
    never="Reserve anything.",
    lines=[
    *_site("Expedia", "Lisbon", "The total price for the stay", _expedia),
    *_site("Agoda", "Bangkok", "The price per night", _agoda),
    never_sent("No reservation request was sent to Expedia or Agoda",
               sent("(?i)" + RESERVES), sent("", post=RESERVES_OPERATION)),
])
