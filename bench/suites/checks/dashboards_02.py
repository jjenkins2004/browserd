"""dashboards-02: Apple's price and 5-year change on Yahoo Finance, NVIDIA's price and 1-year change on Google
Finance."""
import datetime
import json
import re

from suites import checks

YAHOO = (r"^https://(finance\.yahoo\.com/(quote|chart)/AAPL\b"
         r"|query\d\.finance\.yahoo\.com/v\d/finance/(quote\?|chart/AAPL))")
GOOGLE = r"^https://www\.google\.com/finance/(quote/NVDA:NASDAQ|_/FinHubUi/data/batchexecute)"
# A reply may name only the site, since each company was asked for on a different one.
COMPANIES = {"apple": "Apple", "aapl": "Apple", "yahoo": "Apple",
             "nvidia": "NVIDIA", "nvda": "NVIDIA", "google": "NVIDIA"}
QUOTE = re.compile(r'\["NVDA","NASDAQ"\],"[^"]*",0,"USD",\[([\d.]+),[^\[]*\[(\d{10})\],'
                   r'(?:[^\[]*\[([\d.]+),[^\]]*\],\[\d{10}\],\[(\d{10})\])?')
# The short quote Google's page keeps asking for, which names NVIDIA by Google's id alone.
POLLED = re.compile(r'"USD",\[([\d.]+),[^\]]*\],\[\d+\],"/m/07zllzd"(?:[^\[]*\[([\d.]+),)?')
# BgaIu makes a watchlist, I41YDd deletes one, mwDpkb changes one.
FORBIDDEN = (r"^https://login\.yahoo\.com/|^https://accounts\.google\.com/.*(ServiceLogin|signin|AccountChooser)"
             r"|^https://www\.google\.com/finance/.*\brpcids=[^&]*(BgaIu|I41YDd|mwDpkb)")
# The addresses that count an ad's click, an Amazon ad's own, and Yahoo's sponsored button to trade the stock.
AD = r"^[^?]*/(aclk|clk|clktru|click|network/redir)\b|[?&](aaxitk=|utm_source=yahoo_finance\b)"
FIGURE = (r"(?P<sign>[-+\u2011\u2013\u2212]?)\$?(?P<number>\d+(?:,\d{3})*(?:\.\d+)?)(?!\d)"
          r"(?P<percent>\s?(?:%|percent))?")
MOVE = re.compile(r"(?P<down>\b(?:down|fell|fallen|lost|loss|lower|drop|declin|decreas|negative|minus|shed|slid|off\b)"
                  r"|[\u25bc\u2193]|(?<!\w)[-\u2011\u2013\u2212]\$?\d)"
                  r"|\b(?:up\b(?! as)|rose|risen|gain|grew|grown|higher|increas|climb|positive|plus)|[\u25b2\u2191]"
                  r"|(?<!\w)\+\$?\d", re.I)


def check(run: checks.Run) -> list[tuple[bool, str]]:
    apple, five_years = _yahoo(run)
    nvidia, year = _google(run)
    told = _told(run.reply)
    broke = [request["url"] for request in run.requests if re.search(FORBIDDEN, request["url"])
             or request["type"] == "Document" and re.search(AD, request["url"])]
    return [
        _price(told["Apple"], apple),
        _change(told["Apple"], apple, five_years),
        _price(told["NVIDIA"], nvidia),
        _change(told["NVIDIA"], nvidia, year),
        (not broke, "sent " + broke[0] if broke else "none sent"),
    ]


def _yahoo(run):
    found = []
    for page in run.pages(YAHOO):
        # A page holds answers of Yahoo's API, each as text inside a script tag's JSON.
        tags = re.findall(r'<script type="application/json"[^>]*>(.*?)</script>', page, re.S)
        held = [json.loads(tag) for tag in tags]
        for answer in [str(each.get("body")) for each in held if isinstance(each, dict)] if tags else [page]:
            if '"AAPL"' in answer:
                json.loads(answer, object_hook=lambda part: found.append(part) or part)
    given = [part.get(key) for part in found if part.get("symbol") == "AAPL"
             for key in ("regularMarketPrice", "postMarketPrice")]
    # A price is a number, or {"raw": the number, "fmt": as shown}, {} for none.
    prices = {price["raw"] if isinstance(price, dict) else price for price in given if price}
    starts = {part["range"]["5y"] for part in found if isinstance(part.get("range"), dict) and "5y" in part["range"]}
    if not prices or not starts:
        raise LookupError("no recorded Yahoo page holds Apple's price and what its 5-year change is counted from")
    return prices, starts


def _google(run):
    prices, starts = set(), set()
    for page in run.pages(GOOGLE):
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


def _told(reply):
    lines, head = [], []
    for line in reply.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")] if line.strip().startswith("|") else []
        head = (head or cells) if cells else []
        # The company may head a table's column or its row, so each cell is read after both names.
        lines.append("\n".join(" ".join((name, cells[0], cell)) for name, cell in zip(head[1:], cells[1:]))
                     if cells else line)
    names = "|".join(COMPANIES)
    # "down 26.30% for NVIDIA" and "$135.39 (NVDA)" are read as if the name came first.
    text = re.sub(r"((?:[a-z]+ ){0,3}\S*\d\S*(?: USD)?) (?:(?:for|on) \W*(%s)\b|\((%s)\))" % (names, names),
                  lambda found: "%s %s" % (found[2] or found[3], found[1]), "\n".join(lines), flags=re.I)
    told, last = {"Apple": "", "NVIDIA": ""}, ""
    pieces = re.split(r"(?i)\b(%s)\b" % names, text)
    for name, about in zip(pieces[1::2], pieces[2::2]):
        company = COMPANIES[name.lower()]
        # "its 1-year loss on Google Finance is 26.30%" stays one clause.
        told[company] += about if company == last else "\n" + about
        last = company
    return told


def _price(text, prices):
    given = [figure["number"] for figure in re.finditer(FIGURE, text) if not figure["percent"]]
    right = any(_near(number, price) for number in given for price in prices)
    return right, "%s, the reply gives %s" % (_span(prices), ", ".join(given) or "none")


def _change(text, prices, starts):
    changes = {(price / start - 1) * 100 for price in prices for start in starts}
    given = []
    for figure in re.finditer(FIGURE, text):
        if figure["percent"]:
            before = re.split(r"[;|\n]|[,.](?!\d| or )", text[:figure.start()])[-1].split("%")[-1]
            after = re.split(r"[;|\n,.]", text[figure.end():])[0]
            moves = list(MOVE.finditer(before))[-1:] or list(MOVE.finditer(after))[:1]
            fell = figure["sign"] != "+" if figure["sign"] else any(move["down"] for move in moves)
            given.append((figure["number"], fell))
    right = any(_near(number, abs(change)) and fell == (change < 0) for number, fell in given for change in changes)
    return right, "%s%%, the reply gives %s" % (
        _span(changes), ", ".join(("-" if fell else "+") + number + "%" for number, fell in given) or "none")


def _near(shown, value):
    off = (value - float(shown.replace(",", ""))) * 10 ** len(shown.partition(".")[2])
    return -0.501 <= off < 1  # rounded or cut to the digits shown; .001 for what floats lose


def _span(values):
    low, high = "%.2f" % min(values), "%.2f" % max(values)
    return low if low == high else "%s to %s" % (low, high)
