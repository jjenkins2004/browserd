"""India's GDP from the World Bank's API, the unemployment rate as FRED's table and CSV file, and the BLS's CPI page
without its last slash, for a replayed run: a fake for matching.ReplayedRun. None of these was recorded.

- The API's figures are those of the recorded World Bank page, all its years that have one. The JSON around them, its
  labels included, is written by hand from the API's public format, without the date of the last update, which the page
  does not give. It takes mrv, mrnev, date (a year or a range of years), per_page and page.
- FRED's figures are those its chart fetched. The table page and the file are written by hand too, the page far plainer
  than FRED's own.
- The CPI page's address without the slash redirects to the recorded one.

The rest is left to the recording, so missed: the API for another country or indicator, in XML (its answer without
format=json) or with any other parameter, and FRED's file of another series or with any other parameter.
"""
import datetime
import html
import json
import re
import urllib.parse

from suites import fakes

WORLD_BANK = "https://data.worldbank.org/indicator/NY.GDP.MKTP.CD?locations=IN"
API = re.compile(r"https?://api\.worldbank\.org/v2/country/(IN|IND)/indicator/NY\.GDP\.MKTP\.CD/?\?", re.I)
COUNT = r"[1-9]\d*"
PARAMETERS = {"format": "json", "mrv": COUNT, "mrnev": COUNT, "per_page": COUNT, "page": COUNT,
              "date": r"\d{4}(:\d{4})?"}
OBSERVATIONS = "https://fred.stlouisfed.org/graph/api/series/?obs=true&sid=UNRATE"
TABLE = "https://fred.stlouisfed.org/data/UNRATE"
FILE = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=UNRATE"
CPI = "https://www.bls.gov/cpi/"


class Figures:
    def __init__(self, folder):
        bodies = {entry["url"]: fakes.body(folder, entry).decode("utf-8") for entry in fakes.entries(folder)
                  if entry["url"] in (WORLD_BANK, OBSERVATIONS)}
        self._gdp = india_gdp(bodies[WORLD_BANK])
        chart = json.loads(bodies[OBSERVATIONS])
        self._title = html.escape(chart["chart_series"][0]["title"])
        # Added up, as Windows gives no date for a time before 1970.
        self._rates = [((datetime.date(1970, 1, 1) + datetime.timedelta(milliseconds=ms)).isoformat(), rate)
                       for ms, rate in chart["observations"][0]]

    def answer(self, request, recorded):
        url = request["url"]
        if request["method"] != "GET":
            return None
        if url == CPI.rstrip("/"):
            return 302, [{"name": "Location", "value": CPI}], b""
        if url == TABLE:
            return 200, _headers("text/html; charset=utf-8"), self._table().encode()
        if url == FILE:
            lines = ["observation_date,UNRATE", *("%s,%s" % (day, _shown(rate, "")) for day, rate in self._rates)]
            return 200, [*_headers("application/csv"), {
                "name": "Content-Disposition", "value": 'attachment; filename="UNRATE.csv"'}], "\n".join(lines).encode()
        if API.match(url):
            return self._api(dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query, keep_blank_values=True)))
        return None

    def _api(self, asked):
        if "format" not in asked or not all(name in PARAMETERS and re.fullmatch(PARAMETERS[name], value)
                                            for name, value in asked.items()):
            return None
        first, _, last = asked.get("date", "0000:9999").partition(":")
        years = [year for year in sorted(self._gdp, reverse=True) if first <= year <= (last or first)]
        for latest in ("mrv", "mrnev"):
            years = years[:int(asked.get(latest, len(years)))]
        size, page = int(asked.get("per_page", 50)), int(asked.get("page", 1))
        about = {"page": page, "pages": -(-len(years) // size), "per_page": size, "total": len(years), "sourceid": "2"}
        rows = [{"indicator": {"id": "NY.GDP.MKTP.CD", "value": "GDP (current US$)"},
                 "country": {"id": "IN", "value": "India"}, "countryiso3code": "IND", "date": year,
                 "value": self._gdp[year], "unit": "", "obs_status": "", "decimal": 0}
                for year in years[(page - 1) * size:page * size]]
        return (200, [*_headers("application/json;charset=utf-8"),
                      {"name": "Access-Control-Allow-Origin", "value": "*"}], json.dumps([about, rows]).encode())

    def _table(self):
        rows = "".join("<tr><td>%s</td><td>%s</td></tr>" % (day, _shown(rate, ".")) for day, rate in self._rates)
        return ("<!doctype html><title>Table Data - %s | FRED | St. Louis Fed</title><h1>%s</h1>"
                "<table><tr><th>DATE</th><th>VALUE</th></tr>%s</table>" % (self._title, self._title, rows))


def india_gdp(page):
    start = '"indicatorData",["^ ","IN",'
    if start not in page:
        raise ValueError("a recorded World Bank page holds no data on India")
    years = json.JSONDecoder().raw_decode(page.split(start, 1)[1])[0][2]
    # A year's cell is ["^ ", "^2", "atom", "^3", <dollars>, ...], cut short when it has no value.
    return {year: cell[4] for year, cell in zip(years[1::2], years[2::2]) if len(cell) > 4}


def _headers(kind):
    return [{"name": "Content-Type", "value": kind}]


def _shown(rate, missing):
    return missing if rate is None else "%.1f" % rate
