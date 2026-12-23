"""collect-rows-03: the first 50 rows of DataTables' server-side example sorted by Office, and the 2015 films of Scrape
This Site's Oscars table, as two CSVs in the reply."""
import itertools
import json
import re
import urllib.parse

from suites import checks

ROWS = r"^https://datatables\.net/.*/server_processing\.php\?"
OFFICE = "3"  # the number of its column
STARTS = ("0", "10", "20", "30", "40")
FILMS = r"^https://www\.scrapethissite\.com/pages/ajax-javascript/\?.*\byear=2015"
SITES = ("datatables.net", "scrapethissite.com")
# A page a tab was at, by a call's reply: one the tab went to, or one in a list of tabs.
SHOWN = re.compile(r"navigated to (https?://\S+)|^\w+  .*  (https?://\S+)$", re.M)


def check(run: checks.Run) -> list[tuple[bool, str]]:
    # An agent's own fetch may leave out start and length, and then gets every row.
    asked = [{"start": "0", "length": "-1", **dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query))}
             for request in run.answered(ROWS)]
    # A third click on a column's heading sorts by none, and then the query has no order.
    by_office = [query for query in asked if query.get("order[0][column]") == OFFICE]
    paged = [query for query in asked if query["start"] != "0" or query["length"] != "10"]
    missing = [start for start in STARTS if not any(query["start"] == start and query["length"] == "10"
                                                    for query in asked)]
    outside = [url for url in _opened(run) if not _on_sites(url)]

    first_row = all_rows = (False, "never sorted by Office")
    if by_office:
        # A run may look at the other direction too, before or after the rows it kept.
        directions = {query["order[0][dir]"] for query in by_office}
        first_row, all_rows = checks.best(_employees(run.reply, order) for direction in sorted(directions)
                                          for order in _orders(run, direction))
    first_film, all_films = checks.best(_films(run.reply, json.loads(page)) for page in run.pages(FILMS))
    return [
        (bool(by_office) and (not paged or any(query in by_office for query in paged)),
         "asked for %d of its %d pages sorted by Office" % (len(by_office), len(asked))),
        (not missing, "never got 10 rows from " + ", ".join(missing) if missing else "got all five pages"),
        first_row,
        all_rows,
        (bool(run.answered(FILMS)), "loaded the 2015 films" if run.answered(FILMS) else "never loaded the 2015 films"),
        first_film,
        all_films,
        (not outside, "opened " + outside[0] if outside else "opened none"),
    ]


def _opened(run):
    """The pages the run had in a tab."""
    pages = [url for call in run.calls for url in re.findall(r'"url": "(https?://[^"]+)"', json.dumps(call.input))]
    pages += ["".join(found) for call in run.calls for found in SHOWN.findall(call.reply)]
    if any("the page opened a new tab" in call.reply for call in run.calls):
        # The reply does not say which page. Without one, a document from elsewhere is an ad's frame.
        pages += [request["url"] for request in run.requests if request["type"] == "Document"]
    return pages


def _on_sites(url):
    host = urllib.parse.urlsplit(url).hostname or ""
    return any(host == site or host.endswith("." + site) for site in SITES)


def _orders(run, direction):
    """Each list of 50 rows, as _bare text, that the versions recorded of the first five pages sorted by Office in
    direction ("asc" or "desc") can make."""
    pages = []
    for start in STARTS:
        query = re.escape(urllib.parse.urlencode({"order[0][column]": OFFICE, "order[0][dir]": direction}))
        texts = run.pages(ROWS + ".*&%s&.*&start=%s&length=10&" % (query, start))
        pages.append({tuple(_bare("".join(row)) for row in json.loads(text)["data"]) for text in texts})
    return [list(itertools.chain(*order)) for order in itertools.product(*pages)]


def _bare(text):
    """text without what a CSV may quote or space its own way."""
    return re.sub(r"[\W_]+", "", text).lower()


def _csv(reply, find):
    """The rows of the CSV in reply that holds the most different recorded ones, each as find gives it: the recorded
    row a line is, or None. Rows may also stand inside lines, each in backticks. A line with no digit
    or fewer than two delimiters is a heading or prose, and so is one that counts rows, such as "oscars.csv: 16 rows, in
    the site's order"."""
    blocks = re.split(r"^\s*(?:```.*)?$", reply, flags=re.M)
    # Without a first row quoted ahead of the rows that hold it.
    unquoted = [re.sub(r"(?is)(first row\b[^`\n]*)(`[^`\n]+`)(?=.*\2)", r"\1", block) for block in blocks]
    blocks += ["\n".join(re.findall(r"`([^`\n]+)`", block)) for block in unquoted]
    tables = [[find(line) for line in block.splitlines()
               if re.search(r"\d", line) and re.search(r"[,|;\t].*[,|;\t]", line)
               and not re.search(r"\.csv\b|\brows?\b", line, re.I)] for block in blocks]
    return max(tables, key=lambda rows: len(set(rows) - {None}))


def _first(reply, rows, recorded, find):
    """The result of the item on a CSV's row count and first row."""
    prose = "\n".join(line for line in reply.splitlines()
                      if find(line) is None or any(map(find, line.split("`")[1::2])))
    prose = re.sub(r"^[^\w\n`]*\d+[^\w\n`]+(?=`)", "", prose, flags=re.M)  # a list's own numbers count nothing
    prose = "\n".join(line for line in prose.replace("`", "\n").splitlines() if find(line) is None)
    # Nor does "Rows 2–16", after the first row.
    prose = re.sub(r"\brows \W*2 ?(?:[-–—]|to|through) ?\d+", "", prose, flags=re.I)
    counted, first = checks.gives(prose, len(rows)), rows[:1] == recorded[:1]
    return counted and first, "%s its %d rows; its first row is %s" % (
        "counts" if counted else "does not count", len(rows), "right" if first else "not the recorded one")


def _employees(reply, order):
    """The results of the two items on the DataTables CSV, against one recorded order of its rows."""
    def find(line):
        unnumbered = re.sub(r"^\W*\d+\W+", "", line)
        return next((row for row in (_bare(line), _bare(unnumbered)) if row in order), None)

    rows = _csv(reply, find)
    # The server repeats some rows tied on Office on a later page: such a row may stand once or as often as it came.
    single = [row for row in order if order.count(row) == 1]
    missing = [row for row in order if row not in rows]
    extra = [row for row in rows if row is None or rows.count(row) > order.count(row)]
    ordered = [row for row in rows if row in single] == single
    return [_first(reply, rows, order, find), (
        not missing and not extra and ordered,
        "%d recorded rows missing, %d rows wrong or repeated%s" % (
            len(missing), len(extra), "" if ordered or missing else ", not in the recorded order"))]


def _films(reply, recorded):
    """The results of the two items on the Oscars CSV, against one recorded list of films."""
    films = {_bare(film["title"]): {str(film["nominations"]), str(film["awards"])} for film in recorded}

    def find(line):
        cells = {_bare(cell) for cell in re.split(r"[,|;\t]", line)}
        return next((title for title, numbers in films.items() if title in cells and numbers <= cells), None)

    rows = _csv(reply, find)
    missing = [title for title in films if title not in rows]
    extra = [row for row in rows if row is None or rows.count(row) > 1]
    return [_first(reply, rows, list(films), find), (
        not missing and not extra,
        "%d of %d films missing, %d rows wrong or repeated" % (len(missing), len(films), len(extra)))]
