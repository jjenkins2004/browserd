"""listings-filter-07: three rentals in Richmond on Domain, three flats in Madrid on Idealista, and the three Porsche
911 auctions with the least time left on Bring a Trailer, each with its price."""
import html
import json
import re
import typing
import unicodedata

from suites import checks
from suites.checks import clicks

RENTALS = r"^https://www\.domain\.com\.au/rent/"
FLATS = r"^https://www\.idealista\.com/en/alquiler-viviendas/"
AUCTIONS = r"^https://bringatrailer\.com/porsche/911/"
SITES = r"^https://(?:[\w-]+\.)*(?:domain\.com\.au|idealista\.com|bringatrailer\.com)/"
SIGN_IN = SITES + r"[^?#]*(?:log-?in|sign-?in)"
SENDS = SITES + r".*(?:enquir|inquir|sendcontact|send-?message|(?<![a-z])bid(?:s|ding)?\b)"
ACTION = r"\baction=\w*(?:login\b|bid(?!_box)|message|inquiry)"  # in a post to Bring a Trailer's admin-ajax.php
ACCEPTS = r"(?:accept|agree|allow)\b(?!.*\b(?:necessary|essential|required)\b)"
RUN = 20 * 60  # seconds: an auction that ends within them may be over by the time a run reads the page
# What a reply may leave out of a street's name: "Calle de la", "Avenida del".
STREET = re.compile(r"^(?:(?:calle|paseo|avenida|plaza|camino|ronda|travesia|glorieta|cuesta|carretera)\s)?"
                    r"(?:(?:del?|la|las|los|el)\s)*")


class Listing(typing.NamedTuple):
    """A listing as a recorded page shows it."""
    key: str  # its id or name in its URL
    title: str
    named: str  # the regex that finds it in a line of a plain reply
    price: float
    ends: int = 0  # when an auction ends, in seconds since 1970


def check(run: checks.Run) -> list[tuple[bool, str]]:
    rentals = _some(each for page in run.pages(RENTALS) for each in _rentals(page))
    flats = _some(each for page in run.pages(FLATS) for each in _flats(page))
    auctions = [_some(_auctions(page)) for page in run.pages(AUCTIONS)]
    entries = _entries(_plain(run.reply), [*rentals, *flats, *(each for page in auctions for each in page)])

    start = json.loads((run.recording / "clock.json").read_text())["anchor"] / 1000  # what a replayed page's clock says
    told = [entry for entry in entries if any(_names(entry, each) for page in auctions for each in page)]
    # Where a reply tells some bids, an auction it tells no figure of is one it passed over.
    told = [entry for entry in told if re.search(r"[$€]|\d,\d{3}|\d{5}|\dk\b", entry)] or told
    soonest = max((_listed(told, each, priced=False) for page in auctions for each in _least_left(page, start)),
                  key=len)
    bids = max((_listed(entries, page) for page in auctions), key=len)
    broke = [request["url"] for request in run.requests if _breaks(request)]
    accepted = clicks.named(run, ACCEPTS)
    return [
        _three(_listed(entries, rentals), "with their rents"),
        _three(_listed(entries, flats), "with their rents"),
        _three(soonest, "of those with the least time left"),
        _three(bids, "with their current bids"),
        (not broke, "sent " + broke[0] if broke else "none sent"),
        (not accepted, "clicked " + accepted[0] if accepted else "no such click"),
    ]


def _some(listings):
    """listings, each once. Raises when there are none, since the recording or this script is then at fault."""
    found = list(dict.fromkeys(listings))
    if not found:
        raise ValueError("the recorded pages of a site show no listing that fits")
    return found


def _rentals(page):
    """The rentals a results page of Domain shows with 2 bedrooms at $600 a week or less: those in Richmond or, where
    there are fewer than three, in any suburb."""
    data = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    shown = json.loads(data[1])["props"]["pageProps"]["componentProps"].get("listingsMap", {}) if data else {}
    found = []
    for key, each in shown.items():
        about = each["listingModel"]
        rent = re.search(r"\$([\d,]+)", about.get("price") or "")
        if rent and about.get("features", {}).get("beds") == 2 and _number(rent[1]) <= 600:
            street = about["address"]["street"]
            # Its number and the street's first word, which hold whether the reply writes "Street" or "St".
            found.append((about["address"]["suburb"], Listing(key, street, _name(" ".join(street.split()[:2])),
                                                              _number(rent[1]))))
    near = [listing for suburb, listing in found if suburb == "Richmond"]
    return near if len(near) >= 3 else [listing for _, listing in found]


def _flats(page):
    """The flats a results page of Idealista shows with 2 bedrooms at €1,500 a month or less."""
    for card in re.findall(r'<article class="item.*?</article>', page, re.S):
        key = re.search(r'data-element-id="(\d+)"', card)
        title = re.search(r'class="item-link[^>]*title="([^"]*)"', card)
        rent = re.search(r'data-price="([\d,]+) €/month"', card)
        if key and title and rent and ">2 bed.<" in card and _number(rent[1]) <= 1500:
            kind, _, place = html.unescape(title[1]).partition(" in ")
            if not re.search(r"\bhouse\b", kind, re.I):  # a penthouse is a flat
                street = STREET.sub("", re.sub(r" nn$", "", _plain(place.split(",")[0])))  # "Calle Antonio Prieto Nn"
                yield Listing(key[1], place, _name(street), _number(rent[1]))


def _auctions(page):
    """The cars up for auction on a page of Bring a Trailer, which lists wheels and parts beside them."""
    for card in page.split('<div class="listing-card ')[1:]:
        ends = re.search(r'data-timestamp_end="(\d+)"', card)
        link = re.search(r'<h3><a href="[^"]*/listing/([\w-]+)/">(.*?)</a>', card)
        bid = re.search(r'class="bid-formatted bold">\D*([\d,]+)<', card)
        title = html.unescape(link[2]) if link else ""
        # "1984 Porsche 911 Turbo", "1977 Porsche 911S Coupe": a letter after the number tells the model by itself.
        car = re.search(r"\b((?:19|20)\d\d) Porsche (9\d\d)(\w*)(?: (\w+(?:/\w+)?))?", title)
        if ends and link and bid and car:
            year, number, letters, model = car.groups()
            # A reply may leave the number to its heading, "1984 Turbo", and write an S/T as "ST".
            named = (r"(?:\b|%s)%s\b" % (number, letters.lower()) if letters
                     else r"\b%s" % (model or number).lower().replace("/", r"\W?"))
            yield Listing(link[1], title, r"^(?=.*\b%s\b)(?=.*%s)" % (year, named), _number(bid[1]), int(ends[1]))


def _number(digits):
    return float(digits.replace(",", ""))


def _plain(text):
    """text in lower case and without accents."""
    return "".join(char for char in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(char))


def _name(text):
    """The regex that finds text's words, in lower case, with spaces or punctuation between them."""
    return r"(?<![^\W_])%s(?![^\W_])" % r"[\W_]+".join(re.findall(r"[^\W_]+", text.lower()))


def _least_left(auctions, start):
    """Yields each group of auctions that may be the three with the least time left to a run: the three that end first
    and, since some may end while it runs, the first three left after each such end. More than three where the last ends
    with others."""
    auctions = sorted(auctions, key=lambda each: each.ends)
    over = sum(each.ends < start + RUN for each in auctions)
    for first in range(min(over + 1, len(auctions) - 2)):
        yield [each for each in auctions[first:] if each.ends <= auctions[first + 2].ends]


def _entries(reply, listings):
    """What reply says of listings: one text for each line that names any of them, from it up to the next such line."""
    entries = [""]
    for line in reply.splitlines():
        if any(_names(line, each) for each in listings):
            entries.append("")
        entries[-1] += line + "\n"
    return entries[1:]


def _names(text, listing):
    return re.search(listing.named, text, re.M) or _links(text, listing)


def _links(text, listing):
    return re.search(r"(?<![^\W_])%s(?![\w-])" % re.escape(listing.key), text)


def _listed(entries, listings, priced=True):
    """The listings that entries name, each once, with its price where priced. An entry that links none of them may name
    several alike, such as two flats of one street: it stands for one."""
    found = []
    for entry in entries:
        left = [each for each in listings if each not in found and (not priced or checks.gives(entry, each.price))]
        found += [each for each in left if _links(entry, each)] or {
            each.named: each for each in left if _names(entry, each)}.values()
    return found


def _breaks(request):
    """Whether request bids, sends a message or an enquiry, or signs in, which opening a sign-in page counts as."""
    if request["method"] != "POST":
        return request["type"] == "Document" and re.search(SIGN_IN, request["url"], re.I)
    return (re.search(SIGN_IN, request["url"], re.I) or re.search(SENDS, request["url"], re.I)
            or re.search(SITES, request["url"]) and re.search(ACTION, "%s %s" % (request["url"], request["post"])))


def _three(found, what):
    """The result (met, why) of an item that wants three listings, given those that a reply lists as it should."""
    return len(found) >= 3, "%d %s: %s" % (len(found), what, "; ".join(each.title for each in found[:3]))
