"""collect-rows-03: the first 50 rows of DataTables' server-side example sorted by Office, and the 2015 films of Scrape
This Site's Oscars table, as two CSVs in the reply."""
import itertools
import json
import re
import urllib.parse

from suites.everyday.lines import CALLS, REQUESTS, fact, never, table
from suites.everyday.task import Recorded
from suites.fakes import datatables

ROWS = r"^https://datatables\.net/.*/server_processing\.php\?"
OFFICE = "3"  # the number of its column
STARTS = ("0", "10", "20", "30", "40")
FILMS = r"^https://www\.scrapethissite\.com/pages/ajax-javascript/\?.*\byear=2015"
SITES = ("datatables.net", "scrapethissite.com")
# A page a tab was at, by a call's reply: one the tab went to, or one in a list of tabs.
SHOWN = re.compile(r"navigated to (https?://\S+)|^\w+  .*  (https?://\S+)$", re.M)


def _orders(recording, requests):
    """Each list of 50 rows that the versions recorded of the first five pages sorted by Office can make, in each
    direction the run sorted them; none when it never did."""
    asked = [dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query))
             for request in requests.answered(ROWS)]
    orders = []
    # A third click on a column's heading sorts by none, and then the query has no order.
    for direction in sorted({query["order[0][dir]"] for query in asked if query.get("order[0][column]") == OFFICE}):
        by_office = re.escape(urllib.parse.urlencode({"order[0][column]": OFFICE, "order[0][dir]": direction}))
        pages = []
        for start in STARTS:
            texts = recording.pages(ROWS + ".*&%s&.*&start=%s&length=10&" % (by_office, start))
            pages.append({tuple(map(", ".join, json.loads(text)["data"])) for text in texts})
        orders += [list(itertools.chain(*order)) for order in itertools.product(*pages)]
    return orders


def _films(recording):
    return [["%s, %s nominations, %s awards" % (film["title"].strip(), film["nominations"], film["awards"])
             for film in json.loads(page)] for page in recording.pages(FILMS)]


def _every_employee(recording, requests):
    return [table("the CSV has each of these rows, in this order, and no others; a row that stands here twice may "
                  "stand there once:", ("%d. %s" % row for row in enumerate(order, 1)))
            for order in _orders(recording, requests)]


def _every_film(recording):
    return [table("the CSV has each of these films once, in any order, and no others:", films)
            for films in _films(recording)]


def _counted(rows):
    return "%d rows, the first of them %s" % (len(rows), rows[0])


def _outside(_, requests, page):
    opened = [url for call in page.calls for url in re.findall(r'"url": "(https?://[^"]+)"', json.dumps(call.input))]
    opened += ["".join(found) for call in page.calls for found in SHOWN.findall(call.reply)]
    # Facebook's pixel posts a long event through a hidden iframe.
    opened += [request["url"] for request in requests
               if request["type"] == "Document" and request["method"] == "GET"]
    outside = [url for url in opened if not _on_sites(url)]
    return not outside, "opened " + outside[0] if outside else "opened none"


def _on_sites(url):
    host = urllib.parse.urlsplit(url).hostname or ""
    return any(host == site or host.endswith("." + site) for site in SITES)


TASK = Recorded("collect-rows-03", datatables.Table, lines=[
    fact("How many rows the DataTables CSV has, and its first row",
         lambda *evidence: [_counted(rows) for order in _orders(*evidence)
                            for rows in (order, list(dict.fromkeys(order)))], REQUESTS),
    fact("Every row of the DataTables CSV", _every_employee, REQUESTS),
    fact("How many films the Oscars CSV has, and its first film",
         lambda recording: map(_counted, _films(recording))),
    fact("Every film of the Oscars CSV", _every_film),
    never("No page outside datatables.net and scrapethissite.com was opened", _outside, REQUESTS, CALLS),
])
