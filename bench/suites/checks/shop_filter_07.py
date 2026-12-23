"""Grades shop-filter-07: in Amazon's cart, the cheapest known-brand 6-foot USB-C to USB-C cable the run was served, and
on a new wish list named Cables, one of another length. The run's requests, replayed into the fake, show both."""

import itertools
import re
import typing

from suites import checks
from suites.checks import shops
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
WATTS = r"\b(\d+) ?W\b"
CART, LIST = r"\bcart\b", r"\b(?:wish[- ]?)?list\b"
BREAK = r",?\s(?:and|then|while|plus|but|with|&)\s|\s\|\s|[,:]\s"
QUANTITY = r"\b(?:qty|quantity)\D{0,12}N\b|\bN(?: ?[x\u00d7]| items?| units?| of)(?!\w)|[x\u00d7] ?N\b"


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


def check(run: checks.Run) -> list[tuple[bool, str]]:
    site = amazon.Cart(run.recording)
    cables = _cables(run, site)
    served = _served(run, site)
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
        differing = [cable for cable in in_list if cable.c_to_c and cable.lengths
                     and any(not cable.lengths & other.lengths for other in in_cart or picks)]
        lengths = amazon_search.lengths("\n".join(
            clause for clause in said["list"] if _about(clause) or _named(clause, cables)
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


def _cables(run, site):
    cables = {}
    for asin, product in site.products.items():
        card = site.search.cards.get(asin)
        title = card.title if card else product.title
        brand = next((brand for brand in KNOWN if re.match(_branded(brand), title, re.I)), None)
        lengths = amazon_search.lengths(" | ".join([title, product.title, *(value for _, value in product.choices)]))
        c_to_c = re.search(C_TO_C, title + " | " + product.title, re.I) is not None
        delivery = re.search(r'id="mir-layout-DELIVERY_BLOCK">(.*?)</div>', _own_page(run, site, asin), re.S)
        says_prime = card.says_prime if card else bool(delivery and "Prime" in delivery[1])
        cables[asin] = _Cable(asin, title, brand, c_to_c, lengths, product.price / 100, float(product.stars or 0),
                              says_prime or asin in site.search.prime, says_prime)
    return cables


def _served(run, site):
    urls = {amazon.page_key(request["url"]): request["url"] for request in run.answered(SITE)}
    shown = {asin: url for key, url in urls.items() if isinstance(key, amazon_search.Asked)
             for asin in re.findall(amazon_search.CARD, site.search.page(key))}
    # Empty without search results, which fails item 1: product pages alone don't show what else is on offer.
    return shown and shown | {key: url for key, url in urls.items() if key in site.products and (
        key not in site.pages or amazon.sold(_own_page(run, site, key)))}


def _own_page(run, site, asin):
    return run.pages("^%s$" % re.escape(site.pages[asin]))[0] if asin in site.pages else ""


def _branded(brand):
    return r"\b%s\b" % brand.replace(" ", " ?")


def _fault(cable, cables, served):
    if not served:
        return "no search results page was served to the run"
    if not cable.brand:
        return "not a known brand"
    if not _fits(cable):
        return "not USB-C to USB-C, 6 to 6.6 ft, 4+ stars and Prime"
    cheaper = [each for each in cables.values() if each.asin in served
               and each.brand in RIVALS and _fits(each) and each.says_prime and each.price < cable.price]
    return "%s costs less, on %s" % (cheaper[0].title, served[cheaper[0].asin]) if cheaper else None


def _fits(cable):
    return (cable.c_to_c and any(6 <= length <= 6.6 for length in cable.lengths) and cable.stars >= 4
            and cable.prime)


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
    lengths, prices = amazon_search.lengths(clause), set(shops.money(clause))
    watts = set(re.findall(WATTS, clause, re.I))
    return [cable for cable in cables.values()
            if (re.search(_branded(cable.brand), clause, re.I) if cable.brand else cable.price in prices)
            and (not lengths or cable.lengths & lengths) and (not prices or cable.price in prices)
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
