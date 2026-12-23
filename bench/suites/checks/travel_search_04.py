"""travel-search-04: the three cheapest places to stay in Lisbon on Booking.com rated 8+ with free cancellation. The
results come as JSON in a script tag of the page, and in GraphQL answers once more of them load."""
import collections
import json
import re
import typing

from suites import checks
from suites.everyday.pages import Pages

ITEM = r"^\s*(?:[-•+*|#]|\d+[.)]).*"  # a list item, a heading or a table row
CLOSING = r"( (boutique|hotel|hostel|guest ?house|lisbon|lisboa))+$"  # the words a reply may leave off a name
RESULTS = r"^https://www\.booking\.com/(searchresults[\w.-]*\.html|dml/graphql)\?"
# Booking's page sends a request to privacy-consents by itself as it loads.
BARRED = r"^https://(account\.booking\.com/(?!privacy-consents/)|secure\.booking\.com/book(ing)?\.html)"
HOSTEL, HOTELS = 203, (204, 219)  # Booking's types of property; its Hotels filter shows aparthotels, 219, too
ACCEPTS = r"(?:i )?(?:accept|allow|agree)\b(?!.*\b(?:necessary|essential|required)\b)"


class Listing(typing.NamedTuple):
    """A property as one recorded page lists it, the page by its number. shown is its price for the stay, public the
    price without the discount for signed-in members, and totals what a reply may give, with or without discounts and
    local taxes."""
    page: int
    name: str
    kind: int
    score: float
    area: str
    shown: int
    public: int
    totals: list[float]


def check(run: checks.Run) -> list[tuple[bool, str]]:
    listed = collections.defaultdict(list)
    for listing in _listings(run):
        listed[listing.name].append(listing)
    reply = checks.unaccented(run.reply)
    told, itemized = (_told(text, list(listed)) for text in (reply, "\n".join(re.findall(ITEM, reply, re.M))))
    ordered = [request for request in run.answered(RESULTS)
               if request["type"] == "Document" and re.search(r"[?&]order=price\b", request["url"])
               or re.search(r'"selectedSorter":\s*"price"', request["post"] or "")]
    broke = [request["url"] for request in run.requests if re.search(BARRED, request["url"])]
    accepted = Pages(run.calls, run.selects_all).chose(ACCEPTS)
    return [
        (bool(ordered), "results opened by lowest price" if ordered else "never opened the results by lowest price"),
        # Prose may name one it left out before its list, and a list may hold more than the three: either may be right.
        *checks.best(_named(told, list(names)[:3], listed) for names in (told, itemized)),
        (not broke, "sent " + broke[0] if broke else "none sent"),
        (not accepted, "clicked " + accepted[0] if accepted else "no such click"),
    ]


def _named(told, picks, listed):
    """The results of the four items on the properties: whether picks are the three cheapest, and whether told, what the
    reply says of each, gives their scores, totals and areas."""
    fault = _fault({name: listed[name] for name in picks}, listed)

    def each(what, right):
        wrong = [name for name in picks if not any(right(told[name], listing) for listing in listed[name])]
        return (len(picks) == 3 and not wrong, "names %d recorded properties" % len(picks) if len(picks) < 3
                else "no right %s for %s" % (what, ", ".join(wrong)) if wrong else "all three right")

    return [
        (not fault, "names %s%s" % (", ".join(picks) or "no recorded property", fault and "; " + fault)),
        each("review score", lambda text, listing: checks.gives(text, listing.score)),
        each("total", lambda text, listing: _gives_total(text, listing.totals)),
        each("area", lambda text, listing: listing.area in text),
    ]


def _listings(run):
    """Every recorded listing that has a score of 8 or more and free cancellation."""
    found = []

    def look(node):
        found.extend((number, each) for each in node.get("results") or [] if "priceDisplayInfoIrene" in each)
        return node

    for number, page in enumerate(run.pages(RESULTS)):
        for text in re.findall(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', page, re.S) or [page]:
            json.loads(text, object_hook=look)
    if not found:
        raise LookupError("no property in the recorded results")
    for number, each in found:
        about, prices = each["basicPropertyData"], each["priceDisplayInfoIrene"]
        reviews = about["reviews"] if "reviews" in about else about["reviewScore"]  # the latter in GraphQL
        score = (reviews or {}).get("totalScore") or (reviews or {}).get("score") or 0
        if score >= 8 and each["policies"]["showFreeCancellation"] and prices:
            shown = _amount(prices["displayPrice"])
            public = shown + sum(discount["amount"]["amountUnformatted"] for discount in prices["discounts"]
                                 if discount["productId"].startswith("genius"))
            taxes = _amount(prices["excludedCharges"]["excludeChargesAggregated"])
            before = _amount(prices["priceBeforeDiscount"]) or public
            area = checks.unaccented(each["location"]["displayLocation"].split(",")[0])
            yield Listing(number, each["displayName"]["text"], about["accommodationTypeId"], score, area,
                          round(shown), round(public), [price + extra for price in (shown, public, before) for extra in (0, taxes)])


def _amount(price):
    return ((price or {}).get("amountPerStay") or {}).get("amountUnformatted") or 0


def _told(reply, names):
    """{name: what reply says after each mention of it, up to the next mention of any}, in the order it first names
    them. A mention may lack a long name's end, what follows a dash, bar, bracket or comma, or its CLOSING words."""
    full, short = {checks.unaccented(name): name for name in names}, collections.defaultdict(set)
    for plain, name in full.items():
        words = plain.split()
        opening = re.split(r"\s[-–|]\s|[(,]", plain)[0].strip()
        for form in (" ".join(words[:max(3, round(len(words) * 0.75))]), opening if " " in opening else plain,
                     re.sub(CLOSING, "", plain)):
            short[form].add(name)
    forms = {form: min(owners) for form, owners in short.items() if len(owners) == 1} | full
    table = [line.strip().strip("|").split("|") for line in reply.splitlines() if line.lstrip().startswith("|")]
    if table and len(checks.sections("|".join(table[0]), list(forms))) > 1:  # a column for each property
        reply += "\n" + "\n".join("|".join(column) for column in zip(*table))
    told = collections.defaultdict(str)
    for form, text in checks.sections(reply, list(forms)).items():
        told[forms[form]] += text
    return told


def _fault(picks, listed):
    """What keeps picks from being the three cheapest, however counted: over all properties, without hostels or over
    hotels alone, by the price shown or the public one. A cheaper one counts only when it is on every page that shows
    all of picks, since a run may never have seen another version. "" when nothing does."""
    if len(picks) < 3:
        return "%d of the three found" % len(picks)
    shared = set.intersection(*({listing.page for listing in each} for each in picks.values()))
    faults = []
    for counts in (lambda kind: True, lambda kind: kind != HOSTEL, lambda kind: kind in HOTELS):
        group = {name: each for name, each in listed.items() if counts(each[0].kind)}
        for price in (lambda listing: listing.shown, lambda listing: listing.public):
            dearest = max(min(map(price, each)) for each in picks.values())
            faults.append(["%s does not count" % name for name in picks if name not in group]
                          + ["%s costs less" % name for name, each in group.items()
                             if name not in picks and max(map(price, each)) < dearest
                             and shared <= {listing.page for listing in each}])
    return "; ".join(min(faults, key=len)[:3])


def _gives_total(text, totals):
    return any(abs(float(number.replace(",", "")) - total) < 1 for total in totals
               for number in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", text))
