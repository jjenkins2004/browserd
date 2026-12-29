"""research-lookup-07: the latest US unemployment rate on FRED, India's latest GDP on the World Bank's site and the
latest 12-month CPI change on the BLS's, each with the month or year it is for."""
from suites.everyday.evidence import found
from suites.everyday.lines import fact
from suites.everyday.task import Recorded
from suites.fakes import economic_data

FRED = r"^https://fred\.stlouisfed\.org/series/UNRATE\b"
WORLD_BANK = r"^https://data\.worldbank\.org/indicator/NY\.GDP\.MKTP\.CD\?(?:.*&)?locations=IN(?:&|$)"
BLS = r"^https://www\.bls\.gov/cpi/(?:[?#]|$)"


def _rates(recording):
    return [found(r"([A-Z][a-z]{2} \d{4}):\s*<span class=\"series-meta-observation-value\">([\d.]+)<", page)
            for page in recording.pages(FRED)]


def _outputs(recording):
    return [max(economic_data.india_gdp(page).items()) for page in recording.pages(WORLD_BANK)]


def _price_changes(recording):
    return [found(r"12-month percent change, ([A-Z][a-z]{2} \d{4})</th>.*?>All items<.*?\"datavalue\">(-?[\d.]+)%",
                   page) for page in recording.pages(BLS)]


TASK = Recorded(
    "research-lookup-07", economic_data.Figures,
    start="https://fred.stlouisfed.org/series/UNRATE",
    sites=["fred.stlouisfed.org", "data.worldbank.org", "bls.gov"], account=None,
    goal="Find the latest US unemployment rate on FRED, India's latest GDP on the World Bank site "
         "(https://data.worldbank.org/indicator/NY.GDP.MKTP.CD?locations=IN), and the latest CPI 12-month change on "
         "BLS (https://www.bls.gov/cpi/).",
    gets="Three values with their dates.",
    done_when="All three are reported.",
    lines=[
    fact("The latest US unemployment rate on FRED",
         lambda recording: ["%s%%" % rate for _, rate in _rates(recording)]),
    fact("The month that unemployment rate is for", lambda recording: [month for month, _ in _rates(recording)]),
    fact("India's latest GDP on the World Bank's site, in current US dollars",
         lambda recording: ["${:,.0f}".format(dollars) for _, dollars in _outputs(recording)]),
    fact("The year that GDP is for", lambda recording: [year for year, _ in _outputs(recording)]),
    fact("The latest 12-month CPI change for all items on the BLS's site",
         lambda recording: ["%s%%" % change for _, change in _price_changes(recording)]),
    fact("The month that CPI change is for", lambda recording: [month for month, _ in _price_changes(recording)]),
])
