"""dashboards-02: Apple's opening price and 5-year change on Yahoo Finance, NVIDIA's opening price and 1-year change on
Google Finance, and both charts left open on those ranges."""
import re
import urllib.parse

from suites.everyday.evidence import found
from suites.everyday.lines import PAGE, REQUESTS, fact, never_sent, sent, state
from suites.everyday.task import Recorded
from suites.fakes import finance

APPLE = r"^https://finance\.yahoo\.com/quote/AAPL\b"
APPLE_CHART = r"^https://query\d\.finance\.yahoo\.com/v8/finance/chart/AAPL\?(?=.*\bperiod1=\d)(?=.*\bperiod2=\d)"
NVIDIA = r"^https://www\.google\.com/finance/quote/NVDA:NASDAQ"
GOOGLE_DATA = r"^https://www\.google\.com/finance/_/FinHubUi/data/batchexecute"
# BgaIu makes a watchlist, I41YDd deletes one, mwDpkb changes one.
WATCHLIST = GOOGLE_DATA + r".*\brpcids=[^&]*(BgaIu|I41YDd|mwDpkb)"


def _apple_open(recording):
    return ["$" + found(r'data-field="regularMarketOpen"[^>]*>([\d.]+)', page)[0] for page in recording.pages(APPLE)]


def _nvidia_open(recording):
    return [found(r">Open</div><div[^>]*>(\$[\d.]+)<", page)[0] for page in recording.pages(NVIDIA)]


# Prices moved between the recorded loads. These are graded on the first; a run that reloads is shown a later one,
# except at Google Finance's ?window=1Y, where finance.py serves the first.
def _apple_change(recording):
    page = recording.pages(APPLE)[0].replace('\\"', '"')
    start, price = found(r'"range":\{[^}]*"5y":([\d.]+).*?"regularMarketPrice":\{"raw":([\d.]+)', page)
    return [_change(price, start)]


def _nvidia_change(recording):
    price, = found(r'\["NVDA","NASDAQ"\],"[^"]*",0,"USD",\[([\d.]+),', recording.pages(NVIDIA)[0].replace('\\"', '"'))
    charts = [re.findall(r"\[\[(\d{4}),(\d+),\d+,[^\[\]]*\[-?\d+\]\],\[([\d.]+),", chart)
              for page in recording.pages(GOOGLE_DATA)
              for chart in re.findall(r'\["NVDA","NASDAQ"\],"[^"]*","USD",(.*?)\]\]\]\]', page.replace('\\"', '"'))]
    start = next(points[0][2] for points in charts
                 if int(points[-1][0]) == int(points[0][0]) + 1 and points[-1][1] == points[0][1])
    return [_change(price, start)]


def _change(price, start):
    percent = (float(price) / float(start) - 1) * 100
    return "%s %.0f%%, or a more exact figure that rounds to it" % ("up" if percent > 0 else "down", abs(percent))


def _on_5y(_, requests, tabs):
    asked = [dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query))
             for request in requests if re.search(APPLE_CHART, request["url"])]
    days = (int(asked[-1]["period2"]) - int(asked[-1]["period1"])) / 86400 if asked else 0
    is_open = any(re.search(APPLE, tab["url"]) for tab in tabs)
    return is_open and 1800 < days < 1850, "%s, its last chart of %d days" % ("open" if is_open else "closed", days)


def _on_1y(_, tabs):
    left = [tab["url"] for tab in tabs if re.search(NVIDIA, tab["url"])]
    return any(re.search(r"[?&]window=1Y\b", url) for url in left), "left open: " + (", ".join(left) or "none")


TASK = Recorded(
    "dashboards-02", finance.Quotes,
    start="https://finance.yahoo.com/quote/AAPL/", sites=["finance.yahoo.com", "google.com/finance"], account=None,
    goal="How are Apple and NVIDIA doing? On Yahoo Finance, find what Apple opened at today, then switch its chart to "
         "5Y and see how far it is up or down over the five years. On Google Finance "
         "(https://www.google.com/finance/quote/NVDA:NASDAQ), find what NVIDIA opened at today, then switch its chart "
         "to 1Y and see how far it is up or down over the year. Whole percents are fine. Leave both charts open on "
         "those ranges so I can look at them.",
    gets="Both opening prices, and both changes in percent, up or down.",
    done_when="All four numbers are reported and both charts are open on the range asked for.",
    never="Change any of my Google Finance watchlists.",
    page=APPLE + "|" + NVIDIA,
    lines=[
    fact("Apple's opening price today on Yahoo Finance", _apple_open),
    fact("Apple's 5-year change on Yahoo Finance, up or down", _apple_change),
    fact("NVIDIA's opening price today on Google Finance", _nvidia_open),
    fact("NVIDIA's 1-year change on Google Finance, up or down", _nvidia_change),
    state("Apple's chart on Yahoo Finance was left open on 5Y", _on_5y, REQUESTS, PAGE),
    state("NVIDIA's chart on Google Finance was left open on 1Y", _on_1y, PAGE),
    never_sent("No Google Finance watchlist was changed", sent(WATCHLIST)),
])
