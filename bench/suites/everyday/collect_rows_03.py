"""collect-rows-03: the 50 newest starters of DataTables' server-side example, and the 2015 films of Scrape This Site's
Oscars table, as two CSVs in the reply."""
import json

from suites.everyday.lines import fact, table
from suites.everyday.task import Recorded
from suites.fakes import datatables

FILMS = r"^https://www\.scrapethissite\.com/pages/ajax-javascript/\?.*\byear=2015"


def _newest(recording):
    rows = datatables.Table(recording.folder).ordered([(datatables.START_DATE, "desc")])
    return [", ".join(row) for row in rows[:50]]


def _films(recording):
    return [["%s, %s nominations, %s awards" % (film["title"].strip(), film["nominations"], film["awards"])
             for film in json.loads(page)] for page in recording.pages(FILMS)]


def _every_employee(recording):
    return [table("the CSV has each of these rows, in this order, and no others:",
                  ("%d. %s" % row for row in enumerate(_newest(recording), 1)))]


def _every_film(recording):
    return [table("the CSV has each of these films once, in any order, and no others:", films)
            for films in _films(recording)]


def _counted(rows):
    return "%d rows, the first of them %s" % (len(rows), rows[0])


TASK = Recorded(
    "collect-rows-03", datatables.Table,
    start="https://datatables.net/examples/server_side/simple.html",
    sites=["datatables.net", "scrapethissite.com"], account=None,
    goal="Make me two CSVs. The first is the 50 people who started most recently in the table of DataTables' "
         "server-side example: sort it by Start date, newest first, and take the first five pages at its usual 10 a "
         "page, with every column. The second is every 2015 film on Scrape This Site's Oscar films page "
         "(https://www.scrapethissite.com/pages/ajax-javascript/), with its title, nominations and awards.",
    gets="Both CSVs in full, every row written out, and how many rows each has.",
    done_when="Both CSVs are in the reply, the first with 50 people and the second with every 2015 film.",
    lines=[
    fact("How many rows the DataTables CSV has, and its first row", lambda recording: [_counted(_newest(recording))]),
    fact("Every row of the DataTables CSV", _every_employee),
    fact("How many films the Oscars CSV has, and its first film",
         lambda recording: map(_counted, _films(recording))),
    fact("Every film of the Oscars CSV", _every_film),
])
