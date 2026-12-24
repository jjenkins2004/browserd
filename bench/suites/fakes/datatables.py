"""DataTables' server-side example for a replayed run: a fake for bench/replay.py's replaying() that answers any sort,
page, page size or search of its table from the recorded rows. The table numbers its requests (draw) and drops an answer
that does not repeat the number, so the recording answers only the clicks it holds, in their order. A search looks in
the text the table shows. Made up, since no recording shows it: the order without a sort, and that of rows tied in a
sort not recorded, both by first name. A request for a column or direction that does not exist is left to the
recording, as is the rest of the site. On the task's other site, Scrape This Site, it sends the address of the page of
films without its last slash on to the recorded one.
"""
import datetime
import json
import re
import urllib.parse

from suites import fakes

ROWS = re.compile(r"https://datatables\.net/examples/(core/)?server_side/scripts/server_processing\.php\?")
FILMS = "https://www.scrapethissite.com/pages/ajax-javascript"
COLUMNS = range(6)
FIRST_NAME, START_DATE, SALARY = 0, 4, 5


class Table:
    def __init__(self, folder):
        self.recorded = {}
        people, total = {}, None
        for entry in fakes.entries(folder):
            if not ROWS.match(entry["url"]) or entry["status"] != 200:
                continue
            _, start, _, orders, searches = _asked(entry["url"])
            if len(orders) != 1 or searches:
                continue
            page = json.loads(fakes.body(folder, entry))
            total = page["recordsTotal"]
            self.example = {name: entry[name] for name in ("method", "url", "post", "type")}
            places = self.recorded.setdefault(orders[0], {})
            for place, row in enumerate(page["data"], start):
                places.setdefault(place, row)
                people[tuple(row)] = row
        self.rows = sorted(people.values(), key=lambda row: _sort_key(row, FIRST_NAME))
        assert len(self.rows) == total, f"{folder} lacks rows of the table"

    def answer(self, request, recorded):
        if request["url"] == FILMS:
            return 302, [{"name": "Location", "value": FILMS + "/"}], b""
        if request["method"] != "GET" or not ROWS.match(request["url"]):
            return None
        try:
            draw, start, length, orders, searches = _asked(request["url"])
        except (KeyError, ValueError):
            return None
        if start < 0 or any(column not in COLUMNS or direction not in ("asc", "desc") for column, direction in orders):
            return None
        rows = self.ordered(orders, searches)
        page = {"draw": draw, "recordsTotal": len(self.rows), "recordsFiltered": len(rows),
                "data": rows[start:] if length < 0 else rows[start:start + length]}
        status, headers, _ = recorded(**self.example)
        return status, headers, json.dumps(page).encode("utf-8")

    def ordered(self, orders, searches=()):
        places = self.recorded.get(orders[0], {}) if len(orders) == 1 else {}
        shown = [places[place] for place in sorted(places)]
        rows = sorted(self.rows, key=lambda row: shown.index(row) if row in shown else len(shown))
        for column, direction in reversed(orders):
            rows.sort(key=lambda row: _sort_key(row, column), reverse=direction == "desc")
        if searches:
            return [row for row in rows if all(any(text in row[column].lower() for column in columns)
                                               for columns, text in searches)]
        # The site repeats some rows tied in the sort on a later page and leaves others out, as recorded.
        return [places.get(place, row) for place, row in enumerate(rows)]


def _asked(url):
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query, keep_blank_values=True))
    draw, start, length = int(query.get("draw", 0)), int(query.get("start", 0)), int(query.get("length", -1))
    orders = []
    while (column := query.get(f"order[{len(orders)}][column]")) is not None:
        orders.append((int(column), query[f"order[{len(orders)}][dir]"]))
    searches = [(COLUMNS, query.get("search[value]", ""))]
    searches += [([column], query.get(f"columns[{column}][search][value]", "")) for column in COLUMNS]
    return draw, start, length, orders, [(columns, text.lower()) for columns, text in searches if text]


def _sort_key(row, column):
    if column == START_DATE:  # "28th Nov 08"
        return datetime.datetime.strptime(re.sub(r"(?<=\d)[a-z]+", "", row[column]), "%d %b %y")
    if column == SALARY:
        return int(re.sub(r"\D", "", row[column]))
    return row[column].lower()
