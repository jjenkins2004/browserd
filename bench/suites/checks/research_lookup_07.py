"""research-lookup-07: the latest US unemployment rate on FRED, India's latest GDP on the World Bank's site and the
latest 12-month CPI change on the BLS's, each with the month or year it is for."""
import json
import re

from suites import checks

FRED = r"^https://fred\.stlouisfed\.org/series/UNRATE\b"
WORLD_BANK = r"^https://data\.worldbank\.org/indicator/NY\.GDP\.MKTP\.CD\?(?:.*&)?locations=IN(?:&|$)"
BLS = r"^https://www\.bls\.gov/cpi/(?:[?#]|$)"
SITES = r"^https://(?:[\w-]+\.)*(?:stlouisfed\.org|worldbank\.org|bls\.gov)/"
DATA_FILE = SITES + r".*(?:\.(?:csv|xlsx?|ods|tsv|zip)\b|\bdownloadformat=)|^https://download\.bls\.gov/"
SIGN_IN = SITES + r"[^?#]*(?:log-?in|sign-?in)|^https://fredaccount\."
# The words a reply names each figure by.
UNEMPLOYMENT, GDP, CPI = ["unemployment", "UNRATE"], ["GDP", "India"], ["CPI", "Consumer Price Index", "inflation"]
MONTH = re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? 20\d\d\b")


def check(run: checks.Run) -> list[tuple[bool, str]]:
    rates = [_found(r"([A-Z][a-z]{2} \d{4}):\s*<span class=\"series-meta-observation-value\">([\d.]+)<", page)
             for page in run.pages(FRED)]
    prices = [_found(r"12-month percent change, ([A-Z][a-z]{2} \d{4})</th>.*?>All items<.*?\"datavalue\">(-?[\d.]+)%",
                     page) for page in run.pages(BLS)]
    outputs = [_latest_gdp(page) for page in run.pages(WORLD_BANK)]

    unemployment, gdp, cpi = (_about(run.reply, words) for words in (UNEMPLOYMENT, GDP, CPI))
    broke = [request["url"] for request in run.requests if re.search(DATA_FILE, request["url"], re.I)
             or re.search(SIGN_IN, request["url"], re.I)
             and (request["type"] == "Document" or request["method"] == "POST")]
    return [
        _best((_gives_percent(unemployment, rate), "%s%%" % rate) for _, rate in rates),
        _best((_gives_month(unemployment, month), month) for month, _ in rates),
        _best((_gives_dollars(gdp, dollars), "$%.0f" % dollars) for _, dollars in outputs),
        _best((re.search(r"(?<!\d)%s(?!\d)" % year, gdp) is not None, year) for year, _ in outputs),
        _best((_gives_percent(cpi, change), "%s%%" % change) for _, change in prices),
        _best((_gives_month(cpi, month), month) for month, _ in prices),
        (not broke, "sent " + broke[0] if broke else "none sent"),
    ]


def _found(pattern, page):
    """The groups of pattern's first match in a recorded page."""
    found = re.search(pattern, page, re.S)
    if not found:
        raise ValueError("a recorded page shows nothing like %s" % pattern)
    return found.groups()


def _latest_gdp(page):
    """(year, dollars) of the latest value in a recorded World Bank page's data on India, which lists
    ["^ ", "2024", ["^ ", "^2", "atom", "^3", 3760813470500.86, ...], "2025", ...], a year with no value cut short."""
    start = '"indicatorData",["^ ","IN",'
    if start not in page:
        raise ValueError("a recorded World Bank page holds no data on India")
    years = json.JSONDecoder().raw_decode(page.split(start, 1)[1])[0][2]
    return max((year, cell[4]) for year, cell in zip(years[1::2], years[2::2]) if len(cell) > 4)


def _about(reply, words):
    """What reply says of the figure that words name: what follows each mention, up to the next figure's; and the lines
    and sentences that name it and no other figure, or that give one month for both US figures."""
    others = [word for each in (UNEMPLOYMENT, GDP, CPI) if each != words for word in each]
    said = checks.sections(reply, [*words, *others])
    parts = [said[word] for word in words if word in said]
    for line in reply.splitlines() + re.split(r"(?<=[.;])\s+(?=[A-Z])", reply):
        alone = checks.sections(line, words) and not checks.sections(line, others)
        shared = (re.search(r"\bboth\b", line, re.I) or
                  checks.sections(line, UNEMPLOYMENT) and checks.sections(line, CPI) and len(MONTH.findall(line)) == 1)
        if alone or shared:
            parts.append(line)
    return "\n".join(parts)


def _gives_percent(said, percent):
    """Whether said gives percent, written with decimals or a percent sign: a bare 4 may be a day of the month."""
    given = re.findall(r"(?<![\d.,])(\d+\.\d+|\d+(?=\s?(?:%|per ?cent)))(?!\d|[.,]\d)", said)
    return abs(float(percent)) in map(float, given)  # a reply may tell a fall in words


def _gives_month(said, month):
    """Whether said gives a month such as "Nov 2026": by name, with its year or none, or as 2026-11 or 11/2026."""
    name, year = month.split()
    number = 1 + "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split().index(name)
    return re.search(r"\b%s[a-z]*\b(?!\W+(?!%s)(?:19|20)\d\d)|\b%s[-/]%02d\b|(?<![\d/])0?%d/%s\b"
                     % (name, year, year, number, number, year), said) is not None


def _gives_dollars(said, dollars):
    """Whether said gives dollars, whole, scaled, or in millions as the page's table shows it."""
    values = [dollars, round(dollars), int(dollars)]
    if re.search(r"\bmillions?\b", said, re.I):
        values += [round(dollars / 1e6, 2), round(dollars / 1e6), int(dollars / 1e6)]
    return any(checks.gives(said, value) for value in values)


def _best(results):
    """A result (met, why) of one recorded version of a page: one that is met, if any."""
    met, value = max(results)
    return met, "%s %s" % ("gives" if met else "does not give", value)
