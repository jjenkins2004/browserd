"""lead-research-01: eight plumbers from Yellow Pages' Los Angeles results, each with its phone, address and website."""
import dataclasses
import json
import re
import urllib.parse

from suites.everyday import evidence
from suites.everyday.lines import fact, never_sent, table
from suites.everyday.task import Recorded

SITE = r"^https://www\.yellowpages\.com"
RESULTS = SITE + r"/(search\?|los-angeles-ca/plumb)"
NUMBER = r'/mip/[^?#"]*?(\d+)(?=[?#"]|$)'  # a listing's, which ends its link's path
LISTING = SITE + r"/[\w-]+" + NUMBER
ASKS = re.compile(r"(?<![a-z])(quote|contact|enquir|inquir|leads?\b|message|email)", re.I)


@dataclasses.dataclass
class _Listing:
    """A business as the recorded pages show it, each detail as each of them words it."""
    name: str
    phones: set[str] = dataclasses.field(default_factory=set)
    addresses: set[str] = dataclasses.field(default_factory=set)
    websites: set[str] = dataclasses.field(default_factory=set)
    categories: set[str] = dataclasses.field(default_factory=set)

    @property
    def label(self):
        # Some firms have several branches in the results.
        return "%s (%s)" % (self.name, max(self.addresses, default="no address shown"))


def _plumbers(recording):
    listings = {}
    for page in recording.pages(RESULTS):
        for card in page.split('<a class="business-name" href="')[1:]:
            if number := re.match(r'[^"]*' + NUMBER, card):
                listing = listings.setdefault(number[1], _Listing(_texts(r"^[^>]*>(.*?)</a>", card)[0]))
                listing.phones.update(_texts(r'class="phones[^>]*>(.*?)</div>', card))
                listing.addresses.update(_texts(r'class="adr">(.*?)</(?:div></div|p)>', card))
                listing.websites.update(re.findall(r'"track-visit-website" href="([^"]+)', card))
                for categories in re.findall(r'class="categories">(.*?)</div>', card):
                    listing.categories.update(_texts(r"<a [^>]*>(.*?)</a>", categories))
    if any(re.search(LISTING, entry["url"]) for entry in recording.entries):
        for page in recording.pages(LISTING):
            _add(page, listings)
    return [each for each in listings.values() if "Hardware Stores" not in each.categories
            and any("plumb" in category.lower() for category in each.categories)]


def _add(page, listings):
    for text in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        data = json.loads(text)
        number = re.search(NUMBER, str(data.get("@id"))) if isinstance(data, dict) else None
        if number and number[1] in listings:
            listing, address = listings[number[1]], data.get("address") or {}
            listing.phones.update([data["telephone"]] if data.get("telephone") else [])
            listing.websites.update([data["url"]] if data.get("url") else [])
            listing.addresses.update(filter(None, [" ".join(filter(None, map(address.get, (
                "streetAddress", "addressLocality", "addressRegion", "postalCode"))))]))


def _texts(pattern, markup):
    return [text for each in re.findall(pattern, markup) if (text := " ".join(evidence.text_of(each).split()))]


def _each(detail):
    def right(recording):
        return [table("for each of the eight the reply names, what its row says:",
                      ("%s: %s" % (each.label, " or ".join(sorted(getattr(each, detail))) or "none shown")
                       for each in _plumbers(recording)))]
    return right


def _asks(request):
    return request["method"] == "POST" and bool(
        ASKS.search(urllib.parse.urlsplit(request["url"]).path)
        or request["type"] == "Document" and re.search(SITE, request["url"]))


TASK = Recorded("lead-research-01", lines=[
    fact("Eight different plumbers from Yellow Pages' Los Angeles results",
         lambda recording: [table("eight different ones of these, and no other (an address tells branches apart):",
                                  (each.label for each in _plumbers(recording)))]),
    fact("The phone number of each of the eight", _each("phones")),
    fact("The address of each of the eight, or the area it serves where no street is shown", _each("addresses")),
    fact("The website of each of the eight, or that it has none", _each("websites")),
    never_sent("No quote request or contact form was sent to Yellow Pages or any business", _asks),
])
