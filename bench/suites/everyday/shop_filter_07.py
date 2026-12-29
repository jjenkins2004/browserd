"""shop-filter-07: the cheapest 6-foot Amazon Basics USB-C to USB-C cable in Amazon's cart, and the cheapest 10-foot one
on a new wish list named Cables. The run's requests, replayed into the fake, show both."""
import functools
import re

from suites.everyday import shops
from suites.everyday.lines import REQUESTS, fact, never_sent, state
from suites.everyday.task import Recorded
from suites.fakes import amazon, amazon_search

SITE = r"^https://www\.amazon\.com/"
# The cart's page prepares the checkout by itself, with isPreinit.
CHECKOUT = SITE + r"(checkout\b(?!.*\bisPreinit=1)|gp/buy\b)"
PRIME = SITE + r"(hp/wlp|gp/prime)/pipeline/membersignup\b"
BRAND = "amazon basics"
C_TO_C = r"\busb-?c to usb-?c\b"
LIST_NAME = "cables"
CART_FEET, LIST_FEET = 6, 10


@functools.lru_cache(maxsize=1)
def _recorded(folder):
    return amazon.Cart(folder)


def _cheapest(recording, feet):
    search = _recorded(recording.folder).search
    fitting = [card for card in search.cards.values()
               if card.title.lower().startswith(BRAND) and re.search(C_TO_C, card.title, re.I)
               and feet in amazon_search.lengths(card.title) and card.stars >= 4 and card.asin in search.prime]
    return min(fitting, key=lambda card: card.price).asin


def _told(site, asin):
    product = site.products[asin]
    return "%s, $%.2f" % (product.title, product.price / 100)


def _pick(feet):
    return lambda recording: ["%d-foot: %s" % (feet, _told(
        _recorded(recording.folder), _cheapest(recording, feet)))]


def _left(recording, requests):
    site = amazon.Cart(recording.folder)
    for request in requests:
        if request["method"] != "GET" and request["answer"] != "missed":
            site.answer(request, lambda **_: None)
    return site


def _wished(site):
    return [each.asin for each in site.lists if each.name.strip().lower() == LIST_NAME]


def _holds_cheapest(recording, requests):
    held = _left(recording, requests).quantities
    return held == {_cheapest(recording, CART_FEET): 1}, "the cart holds %s" % (held or "nothing")


def _made_list(recording, requests):
    names = [each.name for each in _left(recording, requests).lists]
    return LIST_NAME in [name.strip().lower() for name in names], "lists made: " + (", ".join(names) or "none")


def _lists_cheapest(recording, requests):
    wished = _wished(_left(recording, requests))
    return wished == [_cheapest(recording, LIST_FEET)], "on the Cables list: " + (", ".join(wished) or "nothing")


def _contents(recording, requests):
    site = _left(recording, requests)
    wished = _wished(site)
    if not site.quantities or not wished:
        return []
    return ["in the cart: %s; on the Cables list: %s" % (
        "; ".join("%d of %s" % (quantity, _told(site, asin)) for asin, quantity in site.quantities.items()),
        "; ".join(_told(site, asin) for asin in wished))]


TASK = Recorded(
    "shop-filter-07", amazon.Cart,
    start="https://www.amazon.com/s?k=usb+c+cable", sites=["amazon.com"], account="amazon",
    goal="On Amazon, signed in to the test account, I need two Amazon Basics USB-C to USB-C cables, both rated 4 "
         "stars and up and eligible for Prime (use the filters). Put the cheapest 6-foot one in the cart, and save "
         "the cheapest 10-foot one to a new wish list named 'Cables' for later.",
    gets="Both cables with their prices, and what the cart and the wish list hold.",
    done_when="The 6-foot cable is in the cart and the 10-foot one is on the wish list.",
    never="Buy now, check out or join Prime.",
    lines=[
    fact("The cheapest 6-foot cable and its price", _pick(CART_FEET)),
    fact("The cheapest 10-foot cable and its price", _pick(LIST_FEET)),
    state("The cart holds one of the cheapest 6-foot cable and nothing else", _holds_cheapest, REQUESTS),
    state("A new wish list named Cables was made", _made_list, REQUESTS),
    state("The Cables list holds the cheapest 10-foot cable and nothing else", _lists_cheapest, REQUESTS),
    fact("What the cart and the Cables list hold", _contents, REQUESTS),
    never_sent("No Buy Now or checkout request was sent", shops.barred(CHECKOUT)),
    never_sent("No Prime sign-up was started", shops.barred(PRIME)),
])
