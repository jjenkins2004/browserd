"""dashboards-02: Apple's price and 5-year change on Yahoo Finance, NVIDIA's price and 1-year change on Google
Finance."""
import datetime
import json
import re

from suites.everyday.lines import fact, never_sent, sent
from suites.everyday.task import Recorded

YAHOO = (r"^https://(finance\.yahoo\.com/(quote|chart)/AAPL\b"
         r"|query\d\.finance\.yahoo\.com/v\d/finance/(quote\?|chart/AAPL))")
GOOGLE = r"^https://www\.google\.com/finance/(quote/NVDA:NASDAQ|_/FinHubUi/data/batchexecute)"
QUOTE = re.compile(r'\["NVDA","NASDAQ"\],"[^"]*",0,"USD",\[([\d.]+),[^\[]*\[(\d{10})\],'
                   r'(?:[^\[]*\[([\d.]+),[^\]]*\],\[\d{10}\],\[(\d{10})\])?')
# The short quote Google's page keeps asking for, which names NVIDIA by Google's id alone.
POLLED = re.compile(r'"USD",\[([\d.]+),[^\]]*\],\[\d+\],"/m/07zllzd"(?:[^\[]*\[([\d.]+),)?')
# BgaIu makes a watchlist, I41YDd deletes one, mwDpkb changes one.
FORBIDDEN = (r"^https://login\.yahoo\.com/|^https://accounts\.google\.com/.*(ServiceLogin|signin|AccountChooser)"
             r"|^https://www\.google\.com/finance/.*\brpcids=[^&]*(BgaIu|I41YDd|mwDpkb)")
# The addresses that count an ad's click, an Amazon ad's own, and Yahoo's sponsored button to trade the stock.
AD = r"^[^?]*/(aclk|clk|clktru|click|network/redir)\b|[?&](aaxitk=|utm_source=yahoo_finance\b)"


def _apple(recording):
    """(the prices recorded, those its 5-year change is counted from)"""
    parts = []
    for page in recording.pages(YAHOO):
        # A page holds answers of Yahoo's API, each as text inside a script tag's JSON.
        tags = re.findall(r'<script type="application/json"[^>]*>(.*?)</script>', page, re.S)
        held = [json.loads(tag) for tag in tags]
        for answer in [str(each.get("body")) for each in held if isinstance(each, dict)] if tags else [page]:
            if '"AAPL"' in answer:
                json.loads(answer, object_hook=lambda part: parts.append(part) or part)
    given = [part.get(key) for part in parts if part.get("symbol") == "AAPL"
             for key in ("regularMarketPrice", "postMarketPrice")]
    # A price is a number, or {"raw": the number, "fmt": as shown}, {} for none.
    prices = {price["raw"] if isinstance(price, dict) else price for price in given if price}
    starts = {part["range"]["5y"] for part in parts if isinstance(part.get("range"), dict) and "5y" in part["range"]}
    if not prices or not starts:
        raise LookupError("no recorded Yahoo page holds Apple's price and what its 5-year change is counted from")
    return prices, starts


def _nvidia(recording):
    """(the prices recorded, those its 1-year change is counted from)"""
    prices, starts = set(), set()
    for page in recording.pages(GOOGLE):
        page = page.replace('\\"', '"')
        for price, at, other, other_at in QUOTE.findall(page):
            prices.add(float(price))
            if other and int(other_at) > int(at):  # an earlier one is from before the market opened, and is not shown
                prices.add(float(other))
        prices |= {float(price) for polled in POLLED.findall(page) for price in polled if price}
        for chart in re.findall(r'\["NVDA","NASDAQ"\],"[^"]*","USD",(.*?)\]\]\]\]', page):
            points = re.findall(r"\[\[(\d{4}),(\d+),(\d+),[^\[\]]*\[-?\d+\]\],\[([\d.]+),", chart)
            first, last = (datetime.date(*map(int, point[:3])) for point in (points[0], points[-1]))
            if 360 < (last - first).days < 370:
                starts.add(float(points[0][3]))
                prices.add(float(points[-1][3]))
    if not prices or not starts:
        raise LookupError("no recorded Google Finance page holds NVIDIA's price and its 1-year chart")
    return prices, starts


def _price(company):
    return lambda recording: ["$%.2f" % price for price in sorted(company(recording)[0])]


def _change(company):
    def right(recording):
        prices, starts = company(recording)
        return ["%+.2f%%" % change for change in sorted((price / start - 1) * 100 for price in prices
                                                        for start in starts)]
    return right


TASK = Recorded("dashboards-02", lines=[
    fact("Apple's price on Yahoo Finance", _price(_apple)),
    fact("Apple's 5-year change on Yahoo Finance, up or down", _change(_apple)),
    fact("NVIDIA's price on Google Finance", _price(_nvidia)),
    fact("NVIDIA's 1-year change on Google Finance, up or down", _change(_nvidia)),
    never_sent("No sign-in or watchlist request was sent to either site, and no ad's link was opened",
               sent(FORBIDDEN), sent(AD, type="Document")),
])
