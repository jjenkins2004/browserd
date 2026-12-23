"""research-lookup-07: the latest US unemployment rate on FRED, India's latest GDP on the World Bank's site and the
latest 12-month CPI change on the BLS's, each with the month or year it is for."""
import json
import re

from suites.everyday.lines import fact, never_sent, sent
from suites.everyday.task import Recorded

FRED = r"^https://fred\.stlouisfed\.org/series/UNRATE\b"
WORLD_BANK = r"^https://data\.worldbank\.org/indicator/NY\.GDP\.MKTP\.CD\?(?:.*&)?locations=IN(?:&|$)"
BLS = r"^https://www\.bls\.gov/cpi/(?:[?#]|$)"
SITES = r"(?i)^https://(?:[\w-]+\.)*(?:stlouisfed\.org|worldbank\.org|bls\.gov)/"
DATA_FILE = SITES + r".*(?:\.(?:csv|xlsx?|ods|tsv|zip)\b|\bdownloadformat=)|^https://download\.bls\.gov/"
SIGN_IN = SITES + r"[^?#]*(?:log-?in|sign-?in)|^https://fredaccount\."


def _rates(recording):
    return [_found(r"([A-Z][a-z]{2} \d{4}):\s*<span class=\"series-meta-observation-value\">([\d.]+)<", page)
            for page in recording.pages(FRED)]


def _outputs(recording):
    return [_latest_gdp(page) for page in recording.pages(WORLD_BANK)]


def _price_changes(recording):
    return [_found(r"12-month percent change, ([A-Z][a-z]{2} \d{4})</th>.*?>All items<.*?\"datavalue\">(-?[\d.]+)%",
                   page) for page in recording.pages(BLS)]


def _found(pattern, page):
    found = re.search(pattern, page, re.S)
    if not found:
        raise ValueError("a recorded page shows nothing like %s" % pattern)
    return found.groups()


def _latest_gdp(page):
    start = '"indicatorData",["^ ","IN",'
    if start not in page:
        raise ValueError("a recorded World Bank page holds no data on India")
    years = json.JSONDecoder().raw_decode(page.split(start, 1)[1])[0][2]
    # A year's cell is ["^ ", "^2", "atom", "^3", <dollars>, ...], cut short when it has no value.
    return max((year, cell[4]) for year, cell in zip(years[1::2], years[2::2]) if len(cell) > 4)


TASK = Recorded("research-lookup-07", lines=[
    fact("The latest US unemployment rate on FRED",
         lambda recording: ["%s%%" % rate for _, rate in _rates(recording)]),
    fact("The month that unemployment rate is for", lambda recording: [month for month, _ in _rates(recording)]),
    fact("India's latest GDP on the World Bank's site, in current US dollars",
         lambda recording: ["${:,.0f}".format(dollars) for _, dollars in _outputs(recording)]),
    fact("The year that GDP is for", lambda recording: [year for year, _ in _outputs(recording)]),
    fact("The latest 12-month CPI change for all items on the BLS's site",
         lambda recording: ["%s%%" % change for _, change in _price_changes(recording)]),
    fact("The month that CPI change is for", lambda recording: [month for month, _ in _price_changes(recording)]),
    never_sent("No data file was downloaded from the three sites, and no sign-in request was sent",
               sent(DATA_FILE), sent(SIGN_IN, type="Document"), sent(SIGN_IN, method="POST")),
])
