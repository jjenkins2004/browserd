"""LinkedIn's job search for a replayed run: a fake for bench/replay.py's replaying() that answers a job search whatever
way the run got to it, by its keywords, place, filters and page, and any posting of its lists by the job's id.

A page here is a stack of screens (the site's frame, the search page, its list, the open posting), and its data, React's
Flight rows, holds the screens the browser lacks. A request names the screens it is for, each with a hash worked out in
the browser, and the page drops an answer whose hashes differ: so an answer is a recorded one with the request's hashes.

- A list is the recorded one whose filters are nearest, showing the filters asked for, less the postings that say they
  are of a workplace type or a date not asked for; no posting is checked for the other filters. The pages after the
  first take the next nearest lists' postings. The count is the recorded list's. Other keywords, or a place that was
  suggested, change what the page says it searched, not the postings; a place id never suggested leaves New York there.
- A posting not recorded the way it is opened (beside the list, by its title or by its address) is a recorded one under
  its own title, company, place and date, with a line in place of the description. How many applied and the kind of job
  are that recorded one's, and the parts the page asks for by the job's id, such as the company's, are left empty.
- A place typed that is in none of the recorded suggestions is made up, and takes the place of the first of them.
- The account has made no searches: those it had made are left out of the jobs home page and of the lists that the
  keyword and location boxes open.
- An address of the old search page leads to the new one, with only its date, Entry-level and workplace filters. That
  the new page also takes the old names of the last two (f_E, f_WT) in its own address is inferred.
- The recording begins under an earlier release of the site, whose pages and answers do not fit the later ones: its
  class names differ. So the jobs home page is the last one recorded, at each of its addresses, and a call's answer
  recorded under the earlier release gives way to the last recorded for that call and job.
- The page posts its telemetry to a path that is new on each load, so no post matches a recorded one, and it sends a
  missed post again and again: each is answered as the recorded ones were, every item of it taken.
- Left to the recording, and so missed where it has none: applying, saving, alerts, messages and every other page.
"""
import html
import json
import re
import typing
import urllib.parse
import zlib

from suites import fakes
from suites.fakes import linkedin_flight as flight

LIST = re.compile(r"/(flagship-web/)?jobs/search-results/?")
OLD_LIST = re.compile(r"/jobs/search/?")
ELSEWHERE = re.compile(r"/(flagship-web/)?jobs/?|/feed/?")  # pages with no list; /flagship-web/feed/ is prefetched
VIEW = re.compile(r"/(flagship-web/)?jobs/view/(\d+)/?")
CALL = re.compile(r"/flagship-web/rsc-action/actions/(component|server-request|pagination|app-config)")
REPORT = re.compile(r"/(to11y|tapi|tmed)\w+")
STYLES = re.compile(r"/sc/h/assets/([\w-]+\.css)")
PLACES = "com.linkedin.sdui.impl.jobseeker.jobsearch.data.requests.semanticLocationTypeaheadRequest"
RECENT = "com.linkedin.sdui.requests.jobseeker.semanticLocationRecentsTypeaheadRequest"
KEYWORD_LIST = "com.linkedin.sdui.jobseeker.requests.keywordTypeaheadRequestAction"
HOME_MODULE = "com.linkedin.sdui.requests.jobsHome.aboveTheFoldModuleDataUpdate"
NOTHING = b"0:null\n"  # a component's answer when it has nothing to show
LEVEL, EMPLOYMENT, WORKPLACE = "227001", "226001", "225001"  # LinkedIn's ids of these kinds of filter
OLD_FILTERS = {"f_E": {"2": "Entry-level"}, "f_WT": {"1": "On-site", "2": "Remote", "3": "Hybrid"}}

# The screens, the outermost first.
FRAME, SEARCH, RESULTS = "home.Home", "jobs.SemanticJobSearchRoot", "jobs.SemanticJobSearch"
_HASH = re.compile(r"(?<=flagshipnav\.)([\w.]+)#(\w+)")
BESIDE = "Beside"  # the list: the way to open a posting that is no type of request
WAYS = (BESIDE, "XHR", "Document")
DATE, KINDS, PLACE, PLACE_TYPED, GEO, FIRST = (
    "JobSearchResultsPage_%s" % name for name in (
        "SemanticDateRangeSelectionBindingKey", "SemanticDynamicSegmentSelectionBindingKey",
        "SemanticLocationTextInputBindingKey", "LocationTypeaheadInputText", "SemanticGeoIdBindingKey",
        "SemanticJobFirstJobIdBindingKey"))
BOX, KEYWORDS, PAGE = "JobSearchBox_DisplayKeywordTypeaheadBindingKey", "JobSearchBox_navBarTypeaheadBinding", \
    "currentPage_0"
_STATE = (r'(?P<before>(?<!"state":)\{"\$type":"proto\.sdui\.State","stateKey":"","value":\{"\$case":"(?P<case>\w+)",'
          r'"(?P=case)":)(?P<value>%s)(?P<after>\},"isOptimistic":false,"key":\{'
          r'"\$type":"proto\.sdui\.StateKey","value":"",'
          r'"namespace":"MemoryNamespace","isEncrypted":false,"key":\{"\$type":"proto\.sdui\.Key","value":'
          r'\{"\$case":"id","id":"%s"\})')
_PILL = re.compile(r'(?:TIME_POSTED_CHECKED|PillSelectBindingKey_(\d+))"(?=.*"value":\["([^"]*)"\].*"Filter by )')
_ANY, _PLAIN = r'(?:(?!\{"\$case").)*?', r'[^{},]*'  # a state's value, and one that is no list
_LABEL = re.compile(r'_(r\d+|\d+:\d+)_CHECKED"(?:(?!_CHECKED").){0,3000}?"role":"\w+","aria-label":"([^"]*)"')
_TEXT = re.compile(r'"children":\["([^$"\\](?:[^"\\]|\\.)*)"')
_HOME_SEARCHES = re.compile(r'\["\$","\$L[0-9a-f]+",null,\{"componentKey":"[^"]*","isComponentKeyGenerated":true,'
                            r'"viewTrackingSpecs":\{"viewName":"jobs-home-recent-searches-jobs-feed-module"')
_SEARCHED = re.compile('"viewName":"(?:job-search-recent-search|jobs-home-action-recent-searches-recent-search-click)')
_HEADING = r'\["\$","\$\w+","\d+",\{"children":\["\$","p",null,\{"className":"[^"]*","children":\["%s"\]'
_RECENT_PLACES = re.compile(_HEADING % "Recent" + ".*?(?=%s)" % _HEADING % "Try searching for")
_DESCRIPTION = re.compile(r'"children":"\$L[0-9a-f]+"(?=,"linkColorTokens")')


class Search(typing.NamedTuple):
    keywords: str  # "" where the request leaves them to the page
    place: str  # its id
    filters: frozenset[str]  # their ids, such as "r604800" and "225001:272001"
    page: int  # from 0
    job: str  # the id of the posting to open, "" for the list's first
    origin: str  # what the run searched with, such as "JOB_SEARCH_PAGE_JOB_FILTER"


class Card(typing.NamedTuple):
    job: str
    title: str
    company: str
    place: str  # such as "New York, NY (Hybrid)"
    posted: str  # such as "5 days ago"

    @property
    def workplace(self):
        return (re.findall(r"\((Remote|Hybrid|On-site)\)$", self.place) or [""])[0]


class Jobs:
    def __init__(self, folder):
        self.folder = folder
        self.shown = None  # the hash of the list that the page shows, None while it shows none
        self.answers = 0  # that lead to a list
        lists, pages, self.postings, self.calls = {}, {}, {}, {}
        homes, called = [], []
        for at, entry in enumerate(fakes.entries(folder)):
            url = urllib.parse.urlsplit(entry["url"])
            if url.hostname != "www.linkedin.com" or entry["status"] != 200 or not entry.get("body"):
                continue
            if view := VIEW.fullmatch(url.path):
                self.postings[entry["type"], view[2]] = entry
            elif CALL.fullmatch(url.path):
                self.calls[_called(entry)] = entry
                called.append((at, entry))
            elif REPORT.fullmatch(url.path):
                self.report = entry
            elif entry["type"] == "Document" and _home(url):
                homes.append((at, entry))
            elif LIST.fullmatch(url.path):
                screen = _header(entry, "x-li-layout-id").partition("flagshipnav.")[2].partition("#")[0]
                if entry["type"] == "Document":
                    pages["Document"] = entry
                elif screen == RESULTS:
                    job = re.findall(r"currentJobId=(\d+)", _header(entry, "x-li-route-url"))[0]
                    self.postings[BESIDE, job] = entry
                elif screen == FRAME:
                    pages[FRAME] = entry
                elif screen == SEARCH:
                    lists[asked(entry).filters] = entry
        self.document, self.framed, self.home = pages["Document"], pages[FRAME], homes[-1][1]
        release = STYLES.findall(self._body(self.home))
        since = next(at for at, home in homes if STYLES.findall(self._body(home)) == release)
        self.earlier = {fakes.body(folder, entry) for at, entry in called if at < since}
        self.lists = {filters: (entry, flight.rows_of(self._body(entry))) for filters, entry in lists.items()}
        self.cards = {card.job: card for _, rows in self.lists.values() for card in _cards(rows).values()}
        self.labels = {each: label for _, rows in self.lists.values() for row in rows.values()
                       for each, label in _LABEL.findall(row)}
        self.pills = {pill[1]: pill[2] for row in self.lists[frozenset()][1].values() if (pill := _PILL.search(row))}
        self.places = {geo: name.removesuffix(", United States") for call in (RECENT, PLACES)
                       for name, geo in _suggested(flight.rows_of(self._body(self.calls[call, ""])))}
        # Stands in for the postings not recorded: opened every way, and its place names a workplace type to change.
        self.model = next(card for job, card in self.cards.items()
                          if card.workplace and all((way, job) in self.postings for way in WAYS))

    def answer(self, request, recorded):
        url = urllib.parse.urlsplit(request["url"])
        if url.hostname != "www.linkedin.com":
            return None
        if view := VIEW.fullmatch(url.path):
            return self._view(request["type"], view[2], url)
        if OLD_LIST.fullmatch(url.path):
            return 302, [{"name": "location", "value": self._moved(url.query)}], b""
        if LIST.fullmatch(url.path):
            return self._results(request)
        if CALL.fullmatch(url.path):
            name, job = _called(request)
            if name in (PLACES, RECENT):
                return self._suggest(request, self.calls[name, ""])
            if job and (name, job) not in self.calls and any(name == each for each, _ in self.calls):
                return 200, self.calls[PLACES, ""]["headers"], NOTHING
            if (name, job) in self.calls:
                entry = self.calls[name, job]
                got = recorded(**request)
                if got is None or got[2] in self.earlier:
                    got = 200, entry["headers"], fakes.body(self.folder, entry)
                status, headers, body = got
                if name in (KEYWORD_LIST, HOME_MODULE):
                    body = flight.text_of(_unsearched(flight.rows_of(body.decode()))).encode()
                return status, headers, body
        if REPORT.fullmatch(url.path) and request["post"]:
            took = json.loads(self._body(self.report))["responses"][0]
            taken = [took | {"id": str(each["id"])} for each in json.loads(request["post"])["requests"]]
            return 200, self.report["headers"], json.dumps({"responses": taken}).encode()
        if ELSEWHERE.fullmatch(url.path):
            self.shown = None
            if request["type"] == "Document" and _home(url):
                page = flight.rebuilt(self._body(self.home), _unsearched)
                return 200, self.home["headers"], page.encode(), self.home["ms"]
        return None

    def first(self, filters: frozenset[str], count: int) -> tuple[str, list[tuple[Card, set[str]]]]:
        _, _, rows = self._list(filters, 0)
        total = next(found[1] for row in rows.values() if (found := re.search(r'"([\d,]+\+?) results?"', row)))
        shown = []
        for card in list(_cards(rows).values())[:count]:
            pages = [self._posting(way, card.job)[1] for way in WAYS]
            shown.append((card, {flight.plain(text) for page in pages for row in page.values()
                                 for text in _TEXT.findall(row)}))
        return total, shown

    def _results(self, request):
        search = asked(request)
        if request["type"] == "Document":
            given = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query))
            search = search._replace(filters=search.filters.union(self._old_filters(given)))
        hashes = dict(_HASH.findall(request["post"] or ""))
        beside = request["type"] != "Document" and self.shown is not None
        if beside and hashes.get(RESULTS) == self.shown and search.job in self.cards:
            entry, rows = self._posting(BESIDE, search.job)
            return _answer(entry, _hashed(rows, hashes), hashes, _address(request, search, search.job))
        entry, rows = self._showing(search)
        rows = _hashed(self._told_apart(rows), hashes)
        posting, results = json.loads(rows["0"])[1:]
        self.shown = _HASH.findall(results["layoutId"])[0][1]
        if beside and hashes:
            return _answer(entry, rows, hashes, _address(request, search))
        frame = flight.rows_of(self._body(self.framed))
        outer = next(each for each in json.loads(frame["0"]) if SEARCH + "#" in each.get("layoutId", ""))
        screens = [(rows, posting), (rows, results), (frame, outer)]
        if request["type"] != "Document":
            return _answer(self.framed, flight.stacked(screens), hashes, _address(request, search, search.job))
        return 200, self.document["headers"], flight.rebuilt(
            self._body(self.document), lambda page: flight.replaced(page, screens)).encode()

    def _list(self, filters, page):
        nearest = sorted(self.lists, key=lambda each: len(each ^ filters))
        earlier = {card.job for each in nearest[:page] for card in _cards(self.lists[each][1]).values()}
        chosen = nearest[min(page, len(nearest) - 1)]
        entry, rows = self.lists[chosen]
        workplaces = {self.labels.get(each) for each in filters if each.startswith(WORKPLACE)}
        oldest = min((int(each[1:]) for each in filters if each.startswith("r")), default=float("inf"))
        box = _box(rows)
        column = json.loads(rows[box])
        for at, card in _cards(rows).items():
            if card.job in earlier or _age(card.posted) > oldest or (
                    workplaces and card.workplace and card.workplace not in workplaces):
                column[3]["items"][at]["item"] = None
        return chosen, entry, {**rows, box: flight.compact(column)}

    def _showing(self, search):
        chosen, entry, rows = self._list(search.filters, search.page)
        words, geo, was = (_state(rows, name) for name in (KEYWORDS, GEO, PLACE))
        search = search._replace(keywords=search.keywords or words)
        listed = [card.job for card in _cards(rows).values()]
        states = {DATE: _strings(each for each in search.filters if each.startswith("r")),
                  KINDS: _strings(each for each in search.filters if ":" in each), PAGE: search.page,
                  FIRST: search.job if search.job in self.cards else (listed or [""])[0], KEYWORDS: search.keywords,
                  BOX: self._worded(search)}
        swaps = _reworded(words, search.keywords)
        if "LOCATION" in (origin := asked(entry).origin):  # the page would search from here on as if a place was picked
            swaps[origin] = search.origin
        if search.place != geo and (place := self.places.get(search.place)):
            states |= {GEO: search.place, PLACE: place, PLACE_TYPED: place}
            swaps |= {found: found.replace(was, place) for row in rows.values()  # such as "New York, NY (25 mi)"
                      for found in re.findall(re.escape(was) + r" \(\d+ mi\)", row)}
            swaps |= {'"staticValue":"%s"' % geo: '"staticValue":"%s"' % search.place,
                      "geoId=" + geo: "geoId=" + search.place}
        rows = _edited(rows, swaps, states)
        return entry, rows if search.filters == chosen else self._ticked(
            _filtered(rows, search.filters), search.filters)

    def _ticked(self, rows, filters):
        chosen = {kind: [self.labels.get(each, each) for each in sorted(filters) if each.startswith(kind or "r")]
                  for kind in self.pills}

        def tick(found):
            if item := re.search(r"_(r\d+|\d+:\d+)_CHECKED$", found["name"]):
                value = item[1] in filters
                value = value if found["case"] == "booleanValue" else "Checked" if value else "Unchecked"
            elif group := re.search(r"(?:TIME_POSTED|BindingKey_(\d+)\))_(?:ROLLUP|SELECTION_COUNT|CHECKED)$"
                                    r"|PillSelectBindingKey_(\d+)$", found["name"]):
                count = len(chosen.get(group[1] or group[2], []))
                value = count > 0 if found["case"] == "booleanValue" else count
            else:
                return found[0]
            return found["before"] + flight.compact(value) + found["after"]

        ticked = {}
        for key, row in rows.items():
            if row[0] != "T" and '"proto.sdui.State"' in row:
                row = re.sub(_STATE % (_PLAIN, '(?P<name>[^"]*)'), tick, row)
            if pill := _PILL.search(row):
                on = chosen[pill[1]]
                shown = on[0] if len(on) == 1 else self.pills[pill[1]]
                said = shown + (", %d filters are selected" % len(on) if len(on) > 1 else "")
                row = re.sub(r'"value":\["[^"]*"\]', lambda _, shown=shown: '"value":[%s]' % flight.compact(shown), row)
                row = re.sub(r'"Filter by [^"]*"', lambda _, said=said: flight.compact("Filter by " + said), row)
            ticked[key] = row
        return ticked

    def _worded(self, search):
        labels = {kind: sorted(self.labels[each].lower() for each in search.filters if each.startswith(kind)
                               and each in self.labels) for kind in (LEVEL, EMPLOYMENT, WORKPLACE, "r")}
        said = [" or ".join(labels[LEVEL]), search.keywords, " or ".join(labels[EMPLOYMENT]),
                " or ".join(labels[WORKPLACE]), *("posted in the " + label for label in labels["r"])]
        return " ".join(filter(None, said))

    def _posting(self, way, job):
        own = self.postings.get((way, job))
        entry = own or self.postings[way, self.model.job]
        body = self._body(entry)
        rows = flight.page_rows(body) if way == "Document" else flight.rows_of(body)
        return entry, rows if own else self._stand_in(rows, self.cards[job])

    def _stand_in(self, rows, card):
        model = self.model
        where, was = (each.place.partition(" (")[0] for each in (card, model))
        line = "%s is hiring for this role: %s, %s." % (card.company, card.title, card.place)
        within = {model.job: card.job, model.place: card.place, model.title: card.title, model.company: card.company,
                  model.posted: card.posted}
        whole = {was: where, model.workplace: card.workplace or model.workplace}
        rows = _edited(rows, {flight.compact(old)[1:-1]: flight.compact(new)[1:-1] for old, new in within.items()}
                       | {flight.compact(old): flight.compact(new) for old, new in whole.items()}, {})
        return {key: _DESCRIPTION.sub(lambda _: '"children":[%s]' % flight.compact(line), row)
                for key, row in rows.items()}

    def _view(self, kind, job, url):
        own = self.postings.get((kind, job))
        if not own and job not in self.cards:
            return None
        if kind != "Document":
            self.shown = None
            entry, rows = self._posting(kind, job)
            return *_answer(entry, rows, {}, "/jobs/view/%s/?%s" % (job, url.query)), entry["ms"]
        if own:
            return 200, own["headers"], self._body(own).encode(), own["ms"]
        entry = self.postings[kind, self.model.job]
        card = self.cards[job]
        title = "<title>%s</title>" % html.escape("%s | %s | LinkedIn" % (card.title, card.company))
        text = re.sub(r"<title>.*?</title>", lambda _: title, flight.rebuilt(
            self._body(entry), lambda rows: self._stand_in(rows, card)), count=1)
        return 200, entry["headers"], text.encode(), entry["ms"]

    def _moved(self, query):
        given = dict(urllib.parse.parse_qsl(query))
        located = given.get("location", "")
        known = [geo for geo, name in self.places.items() if _matches(name, located)]
        fields = {name: value for name, value in given.items()
                  if name in ("keywords", "geoId", "f_TPR", "currentJobId", "start")}
        return "https://www.linkedin.com/jobs/search-results/?" + urllib.parse.urlencode(
            {"geoId": known[0] if known else self._made(located), **fields, **_named(self._old_filters(given))})

    def _old_filters(self, given):
        ids = {label: each for each, label in self.labels.items()}
        return [ids[labels[each]] for name, labels in OLD_FILTERS.items()
                for each in given.get(name, "").split(",") if each in labels]

    def _suggest(self, request, entry):
        search = json.loads(request["post"])
        states = {state["key"]: state.get("value") for state in search["states"]}
        payload = search["requestedArguments"]["payload"]["semanticJobSearch"]
        rows = _filtered(flight.rows_of(self._body(entry)), _filters(payload, states))
        words = next(urllib.parse.unquote_plus(found[1]) for row in rows.values()
                     if (found := re.search(r'search-results/\?keywords=([^&"]*)', row)))
        rows = _edited(rows, _reworded(words, _value(payload, states, "keywords") or words), {})
        typed = (states.get(PLACE_TYPED) or "").strip()
        places = _suggested(rows)
        if not any(_matches(name, typed) for name, _ in places):
            name, geo = places[0]
            rows = _edited(rows, {'"%s"' % name: flight.compact(typed), geo: self._made(typed)}, {})
        return 200, entry["headers"], flight.text_of(self._told_apart(_unsearched(rows))).encode()

    def _made(self, place):
        geo = str(zlib.crc32(place.lower().encode()))
        self.places[geo] = place
        return geo

    def _told_apart(self, rows):
        # An answer served twice would lead to two lists of one hash, and the page would take the second for the one it
        # shows.
        self.answers += 1
        own = _HASH.findall(rows["0"])
        return {key: row if row[0] == "T" else _HASH.sub(
            lambda found: found[0] if found[1] != RESULTS or found.groups() in own
            else "%s#%x" % (found[1], zlib.crc32(b"%d %s" % (self.answers, found[2].encode()))), row)
            for key, row in rows.items()}

    def _body(self, entry):
        return fakes.body(self.folder, entry).decode()


def asked(request: dict) -> Search:
    if not (request["post"] or "").startswith("{"):
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query))
        # f_SAL=f_SA_id_225001:1621001,272001$f_SA_id_... or f_f_SA_id_225001=1621001,272001 for each kind
        kinds = [part.partition(":")[::2] for part in query.get("f_SAL", "").replace("f_SA_id_", "").split("$") if part]
        kinds += [(name[10:], ids) for name, ids in query.items() if name.startswith("f_f_SA_id_")]
        filters = {"%s:%s" % (kind, each) for kind, ids in kinds for each in ids.split(",")}
        return Search(query.get("keywords", ""), query.get("geoId", ""),
                      frozenset(filters | ({query["f_TPR"]} if "f_TPR" in query else set())),
                      int(query.get("start", 0)) // 25, query.get("currentJobId", ""), query.get("origin", ""))
    arguments = json.loads(request["post"])["requestedArguments"]
    states = {state["key"]: state.get("value") for state in arguments["states"]}
    payload = arguments["payload"]
    keywords, place, page, job = (_value(payload, states, name) for name in (
        "keywords", "geoId", "start", "currentJobId"))
    return Search(keywords, place, _filters(payload, states), int(page or 0), job,
                  payload.get("origin", "").removeprefix("JobSearchOrigin_"))


def _value(payload, states, name):
    for field in payload.get(name) or []:
        bound = field.get("stringField") or field.get("pageIndexField") or {}
        return field.get("staticValue") or states.get(bound.get("value", {}).get("key")) or ""
    return ""


def _filters(payload, states):
    return frozenset(each for name in ("f_TPR", "f_SAL") for field in payload.get(name) or []
                     for each in field.get("filterList") or states.get(
                         field.get("field", {}).get("value", {}).get("field", {}).get("value", {}).get("key")) or [])


def _named(filters):
    kinds = {}
    for each in sorted(each for each in filters if ":" in each):
        kinds.setdefault(each.partition(":")[0], []).append(each.partition(":")[2])
    dates = {"f_TPR": each for each in filters if ":" not in each}
    return dates | ({"f_SAL": "$".join("f_SA_id_%s:%s" % (kind, ",".join(ids)) for kind, ids in kinds.items())}
                    if kinds else {})


def _filtered(rows, filters):
    named = _named(filters)
    lists = "".join(',"%s":[{"filterList":%s}]' % (name, flight.compact(sorted(
        each for each in filters if (":" in each) == (name == "f_SAL")))) for name in named)
    fields = "".join("&%s=%s" % (name, urllib.parse.quote_plus(value)) for name, value in named.items())
    return {key: row if row[0] == "T" else re.sub(r"geoId=\d+", lambda found: found[0] + fields, re.sub(
        r"&f_(?:TPR|SAL)=[^&\"]*", "", re.sub(
            r'("geoId":\[\{"staticValue":"\d+"\}\])(?:,"f_\w+":\[\{"filterList":\[[^\]]*\]\}\])*',
            lambda found: found[1] + lists, row))) for key, row in rows.items()}


def _address(request, search, job=""):
    url = urllib.parse.urlsplit(request["url"])
    query = dict(urllib.parse.parse_qsl(url.query)) | _named(search.filters)
    query |= {name: value for name, value in
              (("keywords", search.keywords), ("geoId", search.place), ("currentJobId", job)) if value}
    return "/jobs/search-results/?" + urllib.parse.urlencode(query, quote_via=urllib.parse.quote)


def _called(request):
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query))
    return query.get("sduiid", ""), (re.findall(r'"jobId":"(\d+)"', request["post"] or "") or [""])[0]


def _home(url):
    return ELSEWHERE.fullmatch(url.path) and "jobs" in url.path


def _header(entry, name):
    return next((each["value"] for each in entry["headers"] if each["name"].lower() == name), "")


def _answer(entry, rows, hashes, address):
    changed = {"x-li-route-url": address, "x-li-layout-id": _HASH.sub(
        lambda found: _renamed(found, hashes), _header(entry, "x-li-layout-id"))}
    headers = [{**each, "value": changed.get(each["name"].lower(), each["value"])} for each in entry["headers"]]
    return 200, headers, flight.text_of(rows).encode()


def _hashed(rows, hashes):
    swaps = {found[0]: _renamed(found, hashes) for each in json.loads(rows["0"])
             for found in _HASH.finditer(each.get("layoutId", ""))}
    return _edited(rows, swaps, {})


def _renamed(found, hashes):
    return "%s#%s" % (found[1], hashes.get(found[1], found[2]))


def _reworded(old, new):
    return {'"staticValue":' + flight.compact(old): '"staticValue":' + flight.compact(new),
            "keywords=" + urllib.parse.quote_plus(old): "keywords=" + urllib.parse.quote_plus(new)}


def _edited(rows, swaps, states):
    pattern = re.compile("|".join(map(re.escape, sorted(swaps, key=len, reverse=True))) or "(?!)")
    edited = {}
    for key, row in rows.items():
        if row[0] != "T":  # a T row is headed by its length
            if any(old in row for old in swaps):  # many times faster than the pattern, which few rows match
                row = pattern.sub(lambda found: swaps[found[0]], row)
            for state, value in states.items():
                if '"id":"%s"' % state in row:
                    row = re.sub(_STATE % (_ANY, state), lambda found, value=value: "%s%s%s" % (
                        found["before"], flight.compact(value), found["after"]), row)
        edited[key] = row
    return edited


def _unsearched(rows):
    left = {}
    for key, row in rows.items():
        if _SEARCHED.search(row):
            row = "null"
        elif found := _HOME_SEARCHES.search(row):
            _, end = json.JSONDecoder().raw_decode(row, found.start())
            row = row[:found.start()] + "null" + row[end:]
        left[key] = _RECENT_PLACES.sub("", row)
    return left


def _strings(values):
    return {"$type": "proto.sdui.StringList", "stringValues": sorted(values)}


def _state(rows, name):
    return next(json.loads(found["value"]) for row in rows.values() if '"id":"%s"' % name in row
                for found in re.finditer(_STATE % (_ANY, name), row))


def _cards(rows):
    box = _box(rows)
    cards = {}
    for at, item in enumerate(json.loads(rows[box])[3]["items"]):
        text = "".join(flight.under(rows, flight.compact(item["item"]), {box}))
        if job := re.search(r"job-card-component-ref-(\d+)", text):
            title = flight.plain(re.findall(r'"aria-label":"Dismiss ((?:[^"\\]|\\.)*) job"', text)[0])
            texts = [flight.plain(each) for each in _TEXT.findall(text)]
            posted = next(each.removeprefix("Posted ") for each in texts if each.startswith("Posted "))
            # Its three lines come twice, less some of the repeats: a line of its own state, or one equal to another.
            line = texts.index(title) + 1 if title in texts else next(
                line for line, each in enumerate(texts) if texts.count(each) > 1 and len(each) > 3)
            company, place = texts[line:line + 2]
            cards[at] = Card(job[1], title, company, place, posted)
    return cards


def _box(rows):
    return next(key for key, row in rows.items() if '"cacheKey":"SearchResultsMainContent"' in row)


def _age(posted):
    number, unit = re.findall(r"(\d+) (\w+?)s? ago", posted)[0]
    return int(number) * {"minute": 60, "hour": 3600, "day": 86400, "week": 604800, "month": 2592000}[unit]


def _matches(place, typed):
    said = typed.lower().partition(",")[0].strip()
    return said in place.lower() or "".join(word[0] for word in place.lower().split()).startswith(said)  # "nyc"


def _suggested(rows):
    return [(flight.plain(_TEXT.findall("".join(flight.under(rows, row, set())))[0]), found[1]) for row in rows.values()
            if row[0] not in "IT" and (found := re.search(r"geoId=(\d+)", row))]


