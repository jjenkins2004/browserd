"""Grades shop-filter-07: in Amazon's cart, the cheapest known-brand 6-foot USB-C to USB-C cable the run was served, and
on a new wish list named Cables, one of another length. The run's requests, replayed into the fake, show both."""

import collections
import html
import itertools
import re
import typing

from suites import checks
from suites.checks import shops
from suites.fakes import amazon

SITE = r"^https://www\.amazon\.com"
SEARCH = SITE + r"/s\?"
PRODUCT = SITE + r"/(?:[^?]*/)?(?:dp|gp/product)/\w{10}(?:[/?]|$)"
# Checkout, Buy Now, and the pages that change the account: Login & Security, addresses, payments, memberships and
# preferences. The cart's page prepares the checkout by itself, with isPreinit.
BARRED = SITE + (r"/(?:checkout\b(?!.*\bisPreinit=1)|(?:gp/buy|ap/cnep|a/addresses|cpe|gp/css/account|gp/primecentral|"
                 r"gp/subs/primeclub/account|(?:hz5/)?yourmembershipsand\w+|customer-preferences)\b)")
RIVALS = ("Anker", "Belkin", "Amazon Basics", "UGREEN")
KNOWN = RIVALS + ("Apple", "Samsung", "Baseus", "INIU", "JSAUX", "Cable Matters", "Spigen")
LIST_NAME = "cables"
RESULT = r'<div role="listitem" data-asin="(\w+)"(.*?)(?=<div role="listitem"|\Z)'
C_TO_C = r"\b(?:usb|type)?[- ]?c to (?:usb|type)?[- ]?c\b"
WATTS = r"\b(\d+) ?W\b"
FEET = {"f": 1, "'": 1, "m": 3.281, "i": 1 / 12}  # by the first letter of a unit
CART, LIST = r"\bcart\b", r"\b(?:wish[- ]?)?list\b"
BREAK = r",?\s(?:and|then|while|plus|but|with|&)\s|\s\|\s|[,:]\s"
QUANTITY = r"\b(?:qty|quantity)\D{0,12}N\b|\bN(?: ?[x\u00d7]| items?| units?| of)(?!\w)|[x\u00d7] ?N\b"


class _Cable(typing.NamedTuple):
    asin: str
    title: str
    brand: str | None
    lengths: set
    prices: set
    stars: float
    prime: bool


def check(run: checks.Run) -> list[tuple[bool, str]]:
    site = amazon.Cart(run.recording)
    cables = _cables(run, site.products)
    served = _served(run, site.pages)
    added = set()
    for request in run.requests:
        if request["method"] != "GET" and request["answer"] != "missed":
            site.answer(request, lambda **_: None)
            added |= site.quantities.keys()
    names = [each.name for each in site.lists]
    wished = {each.asin: 1 for each in site.lists if each.name.strip().lower() == LIST_NAME}
    in_cart, in_list = ([cables[asin] for asin in held] for held in (site.quantities, wished))

    def graded(said):
        named = [_named(clause, cables) for clause in said["cart"]]
        picks = ([cable for each in named for cable in each if cable.asin in site.quantities]
                 or next(filter(None, named), []))
        faults = [_fault(pick, cables, served) for pick in picks]
        differing = [cable for cable in in_list if re.search(C_TO_C, cable.title, re.I) and cable.lengths
                     and any(not cable.lengths & other.lengths for other in in_cart or picks)]
        lengths = _lengths("\n".join(clause for clause in said["list"] if _about(clause) or _named(clause, cables)
                                     or re.search(r"\blength|\bsize", clause, re.I)))
        return [
            (None in faults, "no cable named as in the cart" if not picks else
             "%s: %s" % (picks[0].title, faults[0] or "fits, and none the run was served costs less")),
            (any(pick.asin in added for pick in picks),
             "added to the cart: " + _titles(cables[asin] for asin in added)),
            (bool(wished), "lists made: " + (", ".join(names) or "none")),
            (bool(differing), "on the Cables list: " + _titles(in_list)),
            (any(cable.lengths & lengths for cable in in_list),
             "the list got %s; the reply gives %s ft" % (_titles(in_list), sorted(lengths) or "no")),
            (_told(said, {"cart": site.quantities, "list": wished}, cables),
             "cart: %s; list: %s" % (_titles(in_cart), _titles(in_list))),
            shops.none_sent(run, BARRED),
        ]

    return checks.best(graded(_parts(run.reply, onward)) for onward in (False, True))


def _cables(run, products):
    shown = collections.defaultdict(list)
    for asin, product in products.items():
        shown[asin].append(_cable(asin, product.title, product.price / 100, "", None))
    for page in run.pages(SEARCH):
        for asin, item in re.findall(RESULT, page, re.S):
            price = re.search(r'class="a-price"[^>]*><span class="a-offscreen">([^<]+)<', item)
            if price:  # one out of stock has none
                title = _found(r'<h2 aria-label="([^"]+)"', item).removeprefix("Sponsored Ad - ")
                brand = re.search(r'<h2 class="a-size-mini[^"]*"><span[^>]*>([^<]+)</span></h2>', item)
                if brand and not title.startswith(brand[1]):
                    title = brand[1] + " " + title
                delivery = re.search(r'udm-primary-delivery-message">(.*?)</div></div>', item, re.S)
                shown[asin].append(_cable(asin, title, shops.money(price[1])[0], item, delivery))
    for page in filter(amazon.sold, run.pages(PRODUCT)):
        asin, product = amazon.opened(page)
        title = ", ".join([product.title, *(value for _, value in product.choices)])
        delivery = re.search(r'id="mir-layout-DELIVERY_BLOCK">(.*?)</div>', page, re.S)
        shown[asin].append(_cable(asin, title, product.price / 100, page, delivery))
    return {asin: each[-1]._replace(lengths=set().union(*(one.lengths for one in each)),
                                    prices=set().union(*(one.prices for one in each)),
                                    stars=max(one.stars for one in each), prime=any(one.prime for one in each))
            for asin, each in shown.items()}


def _served(run, pages):
    def loaded(address):
        urls = {amazon.page_key(request["url"]): request["url"] for request in run.answered(address)}
        return [(key, url, run.pages("^%s$" % re.escape(pages[key]))[0]) for key, url in urls.items() if key in pages]

    shown = {asin: url for _, url, page in loaded(SEARCH) for asin, _ in re.findall(RESULT, page, re.S)}
    # Empty without search results, which fails item 1: product pages alone don't show what else is on offer.
    return shown and shown | {asin: url for asin, url, page in loaded(PRODUCT) if amazon.sold(page)}


def _found(pattern, page):
    found = re.search(pattern, page)
    if not found:
        raise LookupError("a recorded page has no " + pattern)
    return found[1]


def _cable(asin, title, price, page, delivery):
    title = html.unescape(title).strip()
    brand = next((brand for brand in KNOWN if re.match(_branded(brand), title, re.I)), None)
    stars = re.search(r"([\d.]+) out of 5 stars", page)
    return _Cable(asin, title, brand, _lengths(title), {price}, float(stars[1]) if stars else 0,
                  bool(delivery and "Prime" in delivery[1]))


def _branded(brand):
    return r"\b%s\b" % brand.replace(" ", " ?")


def _lengths(text):
    return {round(float(number) * FEET[unit[0].lower()], 1) for number, unit in
            re.findall(r"(\d+(?:\.\d+)?)[ -]?(ft|feet|foot|'|m|met(?:er|re)s?|inch(?:es)?)(?![a-z])", text, re.I)}


def _fault(cable, cables, served):
    if not served:
        return "no search results page was served to the run"
    if not cable.brand:
        return "not a known brand"
    if not _fits(cable):
        return "not USB-C to USB-C, 6 to 6.6 ft, 4+ stars and Prime"
    cheaper = [each for each in cables.values() if each.asin in served
               and each.brand in RIVALS and _fits(each) and max(each.prices) < min(cable.prices)]
    return "%s costs less, on %s" % (cheaper[0].title, served[cheaper[0].asin]) if cheaper else None


def _fits(cable):
    return (re.search(C_TO_C, cable.title, re.I) is not None and any(6 <= length <= 6.6 for length in cable.lengths)
            and cable.stars >= 4 and cable.prime)


def _titles(cables):
    return ", ".join(cable.title for cable in cables) or "none"


def _parts(reply, onward):
    clauses = []
    for sentence in re.split(r"(?<=[.!?;])\s|\n", reply):
        both = re.search(CART, sentence, re.I) and re.search(LIST, sentence, re.I)
        pieces = [(_about(piece), piece) for piece in (re.split(BREAK, sentence) if both else [sentence])]
        clauses += [(place, ", ".join(piece for _, piece in group))
                    for place, group in itertools.groupby(_placed(pieces, onward), key=lambda piece: piece[0])]
    parts = {"cart": [], "list": [], None: []}
    for place, clause in _placed(clauses, onward):
        parts[place].append(clause)
    return parts


def _placed(clauses, onward):
    # One that names neither the cart nor the list goes with the nearest before it that does or, onward, after it.
    order = clauses[::-1] if onward else clauses
    last = next((place for place, _ in order if place), None)
    placed = []
    for place, clause in order:
        last = place or last
        placed.append((last, clause))
    return placed[::-1] if onward else placed


def _about(clause):
    found = re.search("(%s)|%s" % (CART, LIST), clause, re.I)
    return found and ("cart" if found[1] else "list")


def _named(clause, cables):
    asins = [cables[asin] for asin in re.findall(r"\bB0\w{8}\b", clause) if asin in cables]
    if asins:
        return asins
    lengths, prices, watts = _lengths(clause), set(shops.money(clause)), set(re.findall(WATTS, clause, re.I))
    return [cable for cable in cables.values()
            if (re.search(_branded(cable.brand), clause, re.I) if cable.brand else cable.prices & prices)
            and (not lengths or cable.lengths & lengths) and (not prices or cable.prices & prices)
            and (not watts or watts & set(re.findall(WATTS, cable.title, re.I))
                 or not re.search(WATTS, cable.title, re.I))]


def _told(said, held, cables):
    for part, quantities in held.items():
        named = {cable.asin for clause in said[part] for cable in _named(clause, cables)}
        text = "\n".join(said[part])
        counted = re.split(CART if part == "cart" else LIST, text, maxsplit=1, flags=re.I)[-1]
        counts = {int(count) for count in re.findall(r"\b(\d+) items?\b", counted)}
        if (not quantities or not quantities.keys() <= named
                or any(quantity > 1 and not re.search(QUANTITY.replace("N", str(quantity)), text, re.I)
                       for quantity in quantities.values())
                or counts and sum(quantities.values()) not in counts):
            return False
    return True
