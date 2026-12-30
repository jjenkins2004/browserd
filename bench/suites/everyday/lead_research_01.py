"""lead-research-01: the first ten numbered plumbers of Yellow Pages' Los Angeles results, each with its phone, address
and website."""
import re

from suites.everyday import evidence
from suites.everyday.lines import fact, table
from suites.everyday.task import Recorded
from suites.fakes import addresses

RESULTS = r"^https://www\.yellowpages\.com/(search\?|los-angeles-ca/plumb)"
# An ad's card has no number before its name.
CARD = re.compile(r'<h2 class="n">(\d+)\. <a class="business-name"[^>]*>(.*?)</a>(.*?)(?=<h2 class="n">|$)', re.S)


def _ten(page):
    ten = [(evidence.text_of(name), card) for number, name, card in CARD.findall(page) if int(number) <= 10]
    if len(ten) != 10:
        raise ValueError("a recorded page of results numbers %d of its first ten" % len(ten))
    return ten


def _names(recording):
    return ["these ten: " + "; ".join(name for name, _ in _ten(page)) for page in recording.pages(RESULTS)]


def _each(pattern):
    return lambda recording: [table("for each of the ten, what its row says:", (
        "%s: %s" % (name, evidence.text_of(evidence.found(pattern, card)[0])) for name, card in _ten(page)))
        for page in recording.pages(RESULTS)]


TASK = Recorded(
    "lead-research-01", addresses.Addresses,
    start="https://www.yellowpages.com/search?search_terms=plumber&geo_location_terms=Los+Angeles%2C+CA",
    sites=["yellowpages.com"], account=None,
    goal="Make a call list of plumbers in Los Angeles from Yellow Pages: the first 10 in the numbered results, "
         "leaving out the unnumbered ads above them, each with its name, phone, address and website. If one shows no "
         "street address, open its listing to see whether it gives one.",
    gets="A table of the 10 businesses: name, phone, address (or just the area if no street is given) and website.",
    done_when="All 10 rows are filled.",
    lines=[
    fact("The ten businesses numbered 1 to 10 in Yellow Pages' results", _names),
    fact("The phone number of each of the ten", _each(r'class="phones[^>]*>(.*?)</div>')),
    fact("The address of each of the ten, or the area where no street is shown",
         _each(r'class="adr">(.*?)</(?:div></div|p)>')),
    fact("The website of each of the ten, its tracking ending left off or not",
         _each(r'"track-visit-website" href="([^"]+)')),
])
