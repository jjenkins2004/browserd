"""lead-research-01: eight plumbers from Yellow Pages' Los Angeles results, each with its phone, address and website."""
import dataclasses
import html
import json
import re
import urllib.parse

from suites import checks

SITE = r"^https://www\.yellowpages\.com"
RESULTS = SITE + r"/(search\?|los-angeles-ca/plumb)"
NUMBER = r'/mip/[^?#"]*?(\d+)(?=[?#"]|$)'  # a listing's, which ends its link's path
LISTING = SITE + r"/[\w-]+" + NUMBER
PHONE = re.compile(r"(?<!\d)(?:\+?1)?\(?(\d{3})\D{0,3}(\d{3})\D{0,2}(\d{4})(?!\d)")
WEBSITE = re.compile(r"[^\s|<>()\[\]]*\w\.[a-z]{2,}[^\s|<>()\[\]]*")
RULE = re.compile(r"[\s|:-]+")  # the line under a table's header
# A house number, before its street's name, or a ZIP code.
PLACED = re.compile(r"\b\d{2,5}(?= (?:\d/\d )?(?!Hour|Year|Review|Rating)[A-Z\d])|(?<=\bCA )\d{5}")
# The words of an address that a reply may leave out or write another way ("W" as "West"), and those around the city in
# "Serving the Los Angeles Area", which stands where a business shows no address.
SOFT = set("n s e w ne nw se sw north south east west st street ave avenue blvd boulevard dr drive rd road ln lane "
           "pl place ct court cir circle pkwy parkway hwy highway way ste suite unit ca california "
           "serving the area".split())
ASKS = re.compile(r"(?<![a-z])(quote|contact|enquir|inquir|leads?\b|message|email)", re.I)


@dataclasses.dataclass
class Listing:
    """A business as the recorded pages show it. whole: whether its cards alone show a phone, a street address and a
    website."""
    number: str  # in Yellow Pages' links to it
    name: str
    phones: set[str] = dataclasses.field(default_factory=set)
    addresses: set[str] = dataclasses.field(default_factory=set)
    websites: set[str] = dataclasses.field(default_factory=set)
    categories: set[str] = dataclasses.field(default_factory=set)
    whole: bool = False


def check(run: checks.Run) -> list[tuple[bool, str]]:
    listings = _listings(run)
    table = _table(run.reply)
    # Where there is no table, the entries of a list still tell what the run found.
    rows = table or re.split(r"^(?:\d+[.)]|[-*•])\s", run.reply, flags=re.M)[1:]
    chosen = [(row, _chosen(row, listings)) for row in rows]
    found = [(row, listing) for row, listing in chosen if listing]
    strays = [row.strip() for row, listing in chosen if not listing]
    strays += [listing.name for _, listing in found if "Hardware Stores" in listing.categories
               or not any("plumb" in each.lower() for each in listing.categories)]
    opened = {number for request in run.answered(LISTING) if request["type"] != "Fetch"
              for number in re.findall(LISTING, request["url"])}
    unopened = [listing.name for _, listing in found if not listing.whole and listing.number not in opened]
    asked = [request["url"] for request in run.requests if _asks(request)]
    different = len({listing.number if listing else row for row, listing in chosen})

    def each(what, right):
        wrong = [listing.name for row, listing in found if not right(row, listing)]
        return (bool(rows) and len(found) == len(rows) and not wrong,
                "%s right in %d of %d rows" % (what, len(found) - len(wrong), len(rows))
                + (", not for " + ", ".join(wrong) if wrong else ""))

    return [
        (len(table) == different == 8, "a table of %d rows, %d businesses" % (len(table), different)),
        (bool(rows) and not strays, "not a plumber of the results: " + "; ".join(strays) if strays
         else "%d rows, all plumbers of the results" % len(rows)),
        each("phone", _phone_right),
        each("address", _address_right),
        each("website", _website_right),
        (bool(rows) and not unopened, "never opened " + ", ".join(unopened) if unopened
         else "each listing whose card lacks a detail was opened"),
        (not asked, "sent " + asked[0] if asked else "none sent"),
    ]


def _listings(run):
    """A Listing for each business of the recorded results, with what its own page adds where that was recorded."""
    listings = {}
    for page in run.pages(RESULTS):
        for card in page.split('<a class="business-name" href="')[1:]:
            number = re.match(r'[^"]*' + NUMBER, card)
            if number:
                name = _texts(r"^[^>]*>(.*?)</a>", card)[0]
                listing = listings.setdefault(number[1], Listing(number[1], name))
                listing.phones.update(_phones(" ".join(_texts(r'class="phones[^>]*>(.*?)</div>', card))))
                listing.addresses.update(_texts(r'class="adr">(.*?)</(?:div></div|p)>', card))
                listing.websites.update(re.findall(r'"track-visit-website" href="([^"]+)', card))
                for categories in re.findall(r'class="categories">(.*?)</div>', card):
                    listing.categories.update(_texts(r"<a [^>]*>(.*?)</a>", categories))
    for listing in listings.values():
        listing.whole = bool(listing.phones and listing.websites and _streets(listing))
    if any(re.search(LISTING, entry["url"]) for entry in run.recorded):
        for page in run.pages(LISTING):
            _add(page, listings)
    return list(listings.values())


def _add(page, listings):
    """Add what page, a business's own, shows to that business's Listing."""
    for text in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        data = json.loads(text)
        number = re.search(NUMBER, str(data.get("@id"))) if isinstance(data, dict) else None
        if number and number[1] in listings:
            listing, address = listings[number[1]], data.get("address") or {}
            listing.phones.update(_phones(data.get("telephone") or ""))
            listing.websites.update([data["url"]] if data.get("url") else [])
            listing.addresses.update(filter(None, [" ".join(filter(None, map(address.get, (
                "streetAddress", "addressLocality", "addressRegion", "postalCode"))))]))


def _table(text):
    """The rows of text's tables, without their headers: the line above a rule, or one that names a phone but gives no
    number or website."""
    lines = re.findall(r"^.*\|.*\|.*$", text, re.M)
    return [line for line, below in zip(lines, lines[1:] + [""])
            if not RULE.fullmatch(line) and not RULE.fullmatch(below)
            and (PHONE.search(line) or WEBSITE.search(line) or not re.search(r"\bphone\b", line, re.I))]


def _chosen(row, listings):
    """The listing a row is about: of those whose name's first two words it holds, the one most of its
    details match, since a chain's branches share a name. None when there is none."""
    said = " %s " % " ".join(_words(WEBSITE.sub(" ", row)))
    named = [listing for listing in listings if " %s " % " ".join(_words(listing.name)[:2]) in said]
    return max(named, default=None, key=lambda listing: sum(
        right(row, listing) for right in (_phone_right, _address_right, _website_right)))


def _phone_right(row, listing):
    return bool(_phones(row) & listing.phones) if listing.phones else not _phones(row)


def _address_right(row, listing):
    """Whether row has the house number, street and city of one of the listing's addresses, and no other house number or
    ZIP code. Of a listing with no street, it may say it has none."""
    text = PHONE.sub(" ", WEBSITE.sub(" ", row))
    told = set(_words(text))
    known = {word for each in [*listing.addresses, listing.name] for word in _words(each)}
    right = any(_needed(address) <= told for address in listing.addresses)
    return (right or not _streets(listing) and checks.says_none(text)) and set(PLACED.findall(text)) <= known


def _needed(address):
    """The words of address a reply must give: of its numbers, the house's alone."""
    words = _words(address)
    return ({words[0]} | {word for word in words if not word.isdigit()}) - SOFT


def _website_right(row, listing):
    """Whether row gives one of the listing's websites, or none where it has none."""
    told = [_site(url) for url in WEBSITE.findall(row) if "@" not in url and "yellowpages.com" not in url.lower()]
    sites = [_site(url) for url in listing.websites]
    if not sites:
        return not told
    return any(host == each and path in ("", rest) for host, path in told for each, rest in sites)


def _site(url):
    """url's host and path, without what a reply may leave out."""
    host, _, path = re.sub(r"^https?://", "", html.unescape(url).strip("*_`'\".,;:").lower()).partition("/")
    return host.removeprefix("www."), re.split(r"[?#]", path)[0].strip("/")


def _streets(listing):
    return [address for address in listing.addresses if address[0].isdigit()]


def _phones(text):
    return {"".join(number) for number in PHONE.findall(text)}


def _words(text):
    return [word for word in re.findall(r"[^\W_]+", text.lower()) if word != "and"]


def _texts(pattern, markup):
    """The text of what pattern's group finds in markup."""
    return [" ".join(html.unescape(re.sub(r"<[^>]+>", " ", each)).split()) for each in re.findall(pattern, markup)]


def _asks(request):
    """Whether request sends a quote request or a message, by its path, or posts any form to Yellow Pages itself."""
    return request["method"] == "POST" and bool(
        ASKS.search(urllib.parse.urlsplit(request["url"]).path)
        or request["type"] == "Document" and re.search(SITE, request["url"]))
