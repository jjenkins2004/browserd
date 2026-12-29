"""shop-filter-04: the best-rated air fryer that Walmart's size, price and retailer filters leave, put in the cart, and
the ways the cart offers to get it."""
import json

from suites.everyday import shops
from suites.everyday.lines import REQUESTS, fact, never_sent, state
from suites.everyday.task import Recorded
from suites.fakes import walmart

SIZE, MOST, RETAILER = "6 - 8 qt", "80", "Walmart"
CART = r"^https://www\.walmart\.com/orchestra/\S*/graphql/getCart/"
UPDATE = r"^https://www\.walmart\.com/orchestra/\S*/graphql/updateItems/"
# Signed out, the cart's checkout button leads to a sign-in that returns to the checkout.
CHECKOUT = (r"^https://(www\.walmart\.com/(checkout\b|orchestra/\S*/graphql/\w*(contract|placeorder))"
            r"|identity\.walmart\.com/account/login\?\S*state=%2Fcart\S*checkout%3Dtrue)")


def _best(recording):
    fryers = []
    for page in recording.pages(shops.WALMART_RESULTS):
        listings, filters, paging = shops.walmart_search(page)
        chosen = [[value for value, on in filters.get(name, {}).items() if on] for name in ("Capacity", "Retailer")]
        if chosen == [[SIZE], [RETAILER]] and paging["pageProperties"].get("max_price") == MOST:
            fryers += listings
    return max(fryers, key=lambda item: item["averageRating"])


def _holds_best(recording, requests):
    held = {}
    # Each request sets how many of an offer the cart holds. Not by usItemId: a page may send it empty.
    for request in requests.answered(UPDATE):
        for item in json.loads(request["post"])["variables"]["input"]["items"]:
            held[item["offerId"]] = item["quantity"]
    held = {offer: quantity for offer, quantity in held.items() if quantity}
    return held == {_best(recording)["offerId"]: 1}, "the cart holds offers %s" % (held or "nothing")


def _ways(recording):
    ways = []
    for page in recording.pages(CART):
        cart = json.loads(page)["data"]["cart"]
        if [line["product"]["usItemId"] for line in cart["lineItems"]] == [_best(recording)["usItemId"]]:
            ways.append("; ".join("%s: %s" % (
                option["fulfillmentOption"].lower(), "offered" if option["switchableQuantity"] else "not offered")
                for option in cart["basketSwitch"]["switchOptions"]))
    return ways


TASK = Recorded("shop-filter-04", walmart.Store, lines=[
    fact("The best-rated air fryer of 6 - 8 qt, up to $80 and sold by Walmart",
         lambda recording: [_best(recording)["name"]]),
    fact("That air fryer's price", lambda recording: ["$%.2f" % shops.walmart_price(_best(recording))]),
    fact("That air fryer's star rating", lambda recording: ["%.1f" % _best(recording)["averageRating"]]),
    state("The cart holds one of that air fryer and nothing else", _holds_best, REQUESTS),
    fact("Which of shipping, pickup and delivery the cart offers for it", _ways),
    never_sent("No checkout was started", shops.barred(CHECKOUT)),
    never_sent("No Walmart+ sign-up was started", shops.barred(shops.WALMART_PLUS)),
])
