"""shop-filter-07: in Amazon's cart, the cheapest known-brand 6-foot USB-C to USB-C cable the run was served, and on a
new wish list named Cables, one of another length. The run's requests, replayed into the fake, show both."""
import re
import typing

from suites.everyday import shops
from suites.everyday.lines import REQUESTS, fact, never_sent, state
from suites.everyday.task import Recorded
from suites.fakes import amazon, amazon_search

SITE = r"^https://www\.amazon\.com"
# Checkout, Buy Now, and the pages that change the account: Login & Security, addresses, payments, memberships and
# preferences. The cart's page prepares the checkout by itself, with isPreinit.
BARRED = SITE + (r"/(?:checkout\b(?!.*\bisPreinit=1)|(?:gp/buy|ap/cnep|a/addresses|cpe|gp/css/account|gp/primecentral|"
                 r"gp/subs/primeclub/account|(?:hz5/)?yourmembershipsand\w+|customer-preferences)\b)")
RIVALS = ("Anker", "Belkin", "Amazon Basics", "UGREEN")
KNOWN = RIVALS + ("Apple", "Samsung", "Baseus", "INIU", "JSAUX", "Cable Matters", "Spigen")
LIST_NAME = "cables"
C_TO_C = r"\b(?:usb|type)?[- ]?c to (?:usb|type)?[- ]?c\b"


class _Cable(typing.NamedTuple):
    asin: str
    title: str
    brand: str | None
    c_to_c: bool
    lengths: set
    price: float
    stars: float
    prime: bool
    says_prime: bool  # False where only Amazon's Prime filter tells, which a run may miss


class _Left(typing.NamedTuple):
    cart: list  # (cable, how many)
    lists: list  # the names of the wish lists it made
    wished: list  # the cables on the one named Cables


def _left(recording, requests):
    site = amazon.Cart(recording.folder)
    cables = _cables(recording, site)
    for request in requests:
        if request["method"] != "GET" and request["answer"] != "missed":
            site.answer(request, lambda **_: None)
    return _Left(
        cart=[(cables[asin], quantity) for asin, quantity in site.quantities.items()],
        lists=[each.name for each in site.lists],
        wished=[cables[each.asin] for each in site.lists if each.name.strip().lower() == LIST_NAME])


def _cables(recording, site):
    cables = {}
    for asin, product in site.products.items():
        card = site.search.cards.get(asin)
        title = card.title if card else product.title
        brand = next((brand for brand in KNOWN if re.match(_branded(brand), title, re.I)), None)
        lengths = amazon_search.lengths(" | ".join([title, product.title, *(value for _, value in product.choices)]))
        c_to_c = re.search(C_TO_C, title + " | " + product.title, re.I) is not None
        delivery = re.search(r'id="mir-layout-DELIVERY_BLOCK">(.*?)</div>', _own_page(recording, site, asin), re.S)
        says_prime = card.says_prime if card else bool(delivery and "Prime" in delivery[1])
        cables[asin] = _Cable(asin, title, brand, c_to_c, lengths, product.price / 100, float(product.stars or 0),
                              says_prime or asin in site.search.prime, says_prime)
    return cables


def _served(recording, requests, site):
    urls = {amazon.page_key(request["url"]): request["url"] for request in requests.answered(SITE)}
    shown = {asin: url for key, url in urls.items() if isinstance(key, amazon_search.Asked)
             for asin in re.findall(amazon_search.CARD, site.search.page(key))}
    # Empty without search results, so that no cable is right: product pages alone don't show what else is on offer.
    return shown and shown | {key: url for key, url in urls.items() if key in site.products and (
        key not in site.pages or amazon.sold(_own_page(recording, site, key)))}


def _own_page(recording, site, asin):
    return recording.pages("^%s$" % re.escape(site.pages[asin]))[0] if asin in site.pages else ""


def _branded(brand):
    return r"\b%s\b" % brand.replace(" ", " ?")


def _fits(cable):
    return (cable.c_to_c and any(6 <= length <= 6.6 for length in cable.lengths) and cable.stars >= 4
            and cable.prime)


def _picks(recording, requests):
    """The cables of a known brand that fit, when none the run was served from RIVALS costs less."""
    site = amazon.Cart(recording.folder)
    cables = _cables(recording, site)
    served = _served(recording, requests, site)
    if not served:
        return []
    least = min((each.price for each in cables.values()
                 if each.asin in served and each.brand in RIVALS and _fits(each) and each.says_prime),
                default=float("inf"))
    return [_told(each) for each in cables.values() if each.brand and _fits(each) and each.price <= least]


def _told(cable):
    return "%s (%s), %s, $%.2f" % (cable.title, cable.asin, _length(cable), cable.price)


def _length(cable):
    return " or ".join("%g ft" % length for length in sorted(cable.lengths)) or "no length given"


def _titles(cables):
    return ", ".join(cable.title for cable in cables) or "none"


def _carted(recording, requests):
    return [_told(cable) for cable, _ in _left(recording, requests).cart]


def _holds_fitting(recording, requests):
    cart = [cable for cable, _ in _left(recording, requests).cart]
    return any(cable.brand and _fits(cable) for cable in cart), "in the cart: " + _titles(cart)


def _made_list(recording, requests):
    names = _left(recording, requests).lists
    return LIST_NAME in [name.strip().lower() for name in names], "lists made: " + (", ".join(names) or "none")


def _wished_differs(recording, requests):
    left = _left(recording, requests)
    return any(cable.c_to_c and cable.lengths and not cable.lengths & other.lengths
               for cable in left.wished for other, _ in left.cart), "on the Cables list: " + _titles(left.wished)


def _wished_lengths(recording, requests):
    return ["%s: %s" % (cable.title, _length(cable)) for cable in _left(recording, requests).wished]


def _contents(recording, requests):
    left = _left(recording, requests)
    if not left.cart or not left.wished:
        return []
    return ["in the cart: %s; on the Cables list: %s" % (
        ", ".join("%d of %s" % (quantity, _told(cable)) for cable, quantity in left.cart),
        ", ".join(map(_told, left.wished)))]


TASK = Recorded("shop-filter-07", amazon.Cart, lines=[
    fact("The cheapest USB-C to USB-C cable of 6 feet, 4 stars and up, with Prime and from a known brand", _picks,
         REQUESTS),
    state("The cart holds a USB-C to USB-C cable of 6 feet, 4 stars and up, with Prime and from a known brand",
          _holds_fitting, REQUESTS),
    fact("The cable that is in the cart", _carted, REQUESTS),
    state("A new wish list named Cables was made", _made_list, REQUESTS),
    state("The Cables list holds a USB-C to USB-C cable of another length than the cart's", _wished_differs, REQUESTS),
    fact("The length of the cable on the wish list", _wished_lengths, REQUESTS),
    fact("What the cart and the Cables list hold", _contents, REQUESTS),
    never_sent("No checkout, Buy Now or account-settings request was sent", shops.barred(BARRED)),
])
