"""What a replayed run's requests are answered with: its fake's answer, or the recorded one that fits best. ReplayedRun
says what a fake is, and is what chrome/replay.py is handed.

A request is answered by the recorded one with the same method, URL and body; failing that, with the same URL and body
once what doesn't change the answer is out of them (SITES, VOLATILE and TIMER), its query's parameters in any order;
failing that, once what LAST names is out too; failing that, with the same path on a host whose first label differs at
most in its digits, but only for a STATIC file, or where every answer recorded at that path was bare: no redirect, and
empty or under ACK bytes to a request that is no GET. Those acknowledge telemetry (analytics, error and timing reports,
whose payload is new each load) or an upload. Page data (documents, API calls, DATA's small answers) never matches by
path alone, so a search the recording never made is missed instead of showing another search's results. A HEAD that was
never recorded gets its GET's answer without the body, after its time to first byte. An _rsc request, with which a tab's
page on a Next.js site fetches another page, gets an answer of the page's own build where one is recorded (BUILD):
Next.js drops another build's and loads the address as a page instead, which the recording may not hold. Such an answer
(text/x-component) is data and no page, so a tab's own request never gets it. Ad auctions and the ads after them, new on
every load, mostly fail.

An answer waits for the median of the times its URL took across the folder's recordings: a task recorded a few times
answers at a typical pace, not at one run's cold server cache or slow moment.
"""

import collections
import functools
import hashlib
import json
import math
import re
import statistics
import typing
import urllib.parse

from chrome import watching

# The response headers that have the browser itself post a page's reports, out of Fetch's sight.
REPORTING = {"reporting-endpoints", "report-to", "nel"}
# The build of a Next.js site, as its pages and the answers to their _rsc requests name it.
BUILD = re.compile(rb'"b\\?":\\?"([\w-]{21})\\?"')
# Query parameters whose values change on every load (cache busters).
VOLATILE = re.compile(r"^(_|t|ts|cb|rnd|rand|random|nonce|cachebust|cache_bust|timestamp)$", re.I)
# JSON fields that count how long the user took (timeTaken in Khan Academy's answer check), and their number.
TIMER = re.compile(r'("(?:time_?taken|elapsed\w*)"\s*:\s*)[\d.]+', re.I)
# What a site changes from one load or link to the next without changing the answer, left out once a request matches no
# recorded one exactly: (its URLs, from the host on; the names dropped from the query and, at any depth, from a body
# that is a JSON object; a pattern cut from the URL and the body, for what has no name of its own or is in a body that
# is a JSON list).
SITES = [
    # A tracing id, and the random id beside each keyword, place and job of a job search.
    (r"www\.linkedin\.com/", {"parentSpanId"}, r'(?<="id": ")[\da-f-]{36}(?=")'),
    # The ids and place in the list that a job's link brings from its search, inside the address the call sends.
    (r"www\.glassdoor\.com/job-listing/api/job-details\?", set(),
     r"(?<=%3F|%26)(pos|guid|cs|cb|jrtk)%3D.*?(?=%26|&|$)"),
    # The ids of a search and a request, the time to the millisecond, and the random names of a query's fragments.
    (r"www\.agoda\.com/", {"searchId", "requestId", "bookingDate"}, r"(?<=\bFrag)\w{16,24}\b"),
    # The store and ZIP code stay: Best Buy's results, pickup and shipping depend on them.
    (r"www\.bestbuy\.com/gateway/graphql", {"visitorId", "vt", "xForwardedFor"}, ""),
    # What a product's link brings from the page it is on, and the words of its name: the item's id names the page. The
    # seller and the condition stay.
    (r"www\.walmart\.com/ip/", {"classType", "athbdg", "from", "adsRedirect", "filters", "variantFieldId", "athAsset",
                                "athena", "ssp"}, r"(?<=/ip)/[^/?]+(?=/\d)"),
    (r"(www|sapphire-api)\.target\.com/([^?]*/)?p/", set(), r"(?<=/p)/[^/?]+(?=/-/A-)"),
    (r"api\.reed\.co\.uk/api-bff-jobseeker-jobs/search/", {"searchId"}, ""),  # new with each results page
    (r"career\.teamtailor\.com/location_suggestions/", {"session_token"}, ""),  # new each time an address is typed
    # The visitor's id, a results page's id and time, what set off a call, and the guest rating filter a hotel's link
    # brings from its results page.
    (r"www\.expedia\.com/([^?]*Hotel-Information\?|graphql)", set(),
     r'&guestRating=\d+|\b(pwa_ts=\d+|searchId(=|","value":")[\w-]+|(duaid|offerTimestamp|queryTriggeredBy)":"[\w-]+)'),
    # The ids of a page's load and of the link that led to it, and the page's address, which a call sends along beside
    # its filters and sort.
    (r"www\.booking\.com/(searchresults|dml/graphql)", {"clientSideRequestId", "rawQueryForSession", "aid", "label"},
     ""),
    (r"www\.google\.com/", {"_reqid"}, ""),  # a count of the page's calls that starts from the time of day
    # What follows an id or a token: the count of what Maps has shown, or a time in ms.
    (r"www\.google\.com/maps/", set(), r"(?<=[\w-]{22})(:|%3A)\d+"),
    # The part of the map in view, which moves as Maps glides to a route, and an id out of the answer before.
    (r"www\.google\.com/maps/preview/directions\?", set(),
     r"!1d[\d.]+!2d-?[\d.]+!3d-?[\d.]+(?=!)|(?<=!15m4!1s)[\w-]+"),
    # Yahoo Finance asks either of two hosts for the same data.
    (r"query[12]\.finance\.yahoo\.com/", set(), r"(?<=://query)[12](?=\.finance\.yahoo\.com/)"),
    # A token new with each call that asks Google Finance for a stock's outlook and suggested questions.
    (r"www\.google\.com/finance/", set(), r"(?<=%22)![\w-]{100,}"),
    # A results page loads again by itself with themeRefresh, a link to a video carries the search that led to it (pp)
    # and where to start it (t), and captions carry proof that the browser is real (pot).
    (r"www\.youtube\.com/(results|watch|api/timedtext)", {"themeRefresh", "pp", "t", "pot"}, ""),
    # What captions say of the computer and its Chrome's version, as the recordings know one Mac's alone. The videos'
    # own calls say it too, but each carries a playback id new on every load, so none is ever answered, on any computer.
    (r"www\.youtube\.com/api/timedtext", {"cbrand", "cbrver", "cos", "cosver", "cplatform"}, ""),
    # Client ids and times, and that proof, which is all an att/ call sends.
    (r"[\w.-]+/youtubei/", {"context", "serviceIntegrityDimensions"}, ""),
    (r"[\w.-]+/youtubei/v1/att/", set(), r"(?s)^\{.*"),
    # What a video opened from a results page brings from it. currentUrl stays, as it names a comment's link (lc).
    # Not for v1/search, whose params hold its filters.
    (r"www\.youtube\.com/youtubei/v1/get_watch",
     {"params", "startTimeSecs", "referer", "vis", "lactMilliseconds", "signatureTimestamp", "watchAmbientModeContext"},
     r'&(pp|t)=[^"&]*'),
]
# As SITES, but what may change the answer a little, so left out only once a request matches nothing with it in: a page
# gets the answer recorded with all of that the same, where there is one, and else those recorded, in turn.
LAST = [
    # The version of Poshmark's scripts, and the end of max_id, an id new on each load of a search. max_id is base64:
    # the 84 characters kept after ENC_ say where the next batch of listings starts and which batch it is.
    (r"poshmark\.com/vm-rest/", {"pm_version"}, r"(?<=ENC_[\w-]{84})[\w-]+"),
    # The GraphQL query (the fields wanted back), matrixGroup (the filters whose counts are) and the visitor's id: none
    # says what is searched for.
    (r"www\.agoda\.com/graphql/search", {"query", "matrixGroup", "userId", "rawUserId"}, ""),
]
# Resource types that hold no page data, so a recorded file at the same path answers for one under another query.
STATIC = {"Script", "Stylesheet", "Image", "Font", "Media"}
# Bytes under which an answer to a request that is no GET is an acknowledgement, too small to hold page content.
ACK = 1024
# Page data whose answers are that small: the details of an address picked in a form.
DATA = re.compile(r"https://career\.teamtailor\.com/location_suggestions/")
UNTIMED = 200
# What a tab's page gets where neither the fake nor the folder has an answer, as a site answers an address it lacks: a
# failed load looks like a site that is down, which a run tries again. The tab keeps the address it asked for, so what
# reads a tab left open tells this page by its title.
NOT_FOUND_TITLE = "404 Not Found"
NOT_FOUND = ("<!doctype html><title>%s</title><h1>Not Found</h1>"
             "<p>The requested URL was not found on this server.</p>" % NOT_FOUND_TITLE).encode()
# A missed request sent again within AGAIN s of failing fails later each time: after WAITS[0] s, then twice as long, up
# to WAITS[1] s. Some pages whose request fails at once ask again thousands of times a minute.
AGAIN = 1
WAITS = (0.1, 5)


class Read(typing.NamedTuple):
    answers: dict[str, list[dict]]
    times: dict[str, list[float]]
    visited: set[str]


@functools.cache  # every run of its task shares it, so nothing may change it
def read(folder):
    entries, headers = [], {}
    for line in (folder / "entries.jsonl").read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        # Each header kept once, as all recordings are held at a time: it halves what they take.
        entry["headers"] = [headers.setdefault((h["name"], h["value"]), h) for h in entry["headers"]
                            if h["name"].lower() not in REPORTING]
        entries.append(entry)
    return Read(*_answers(folder, entries), {"%s://%s" % urllib.parse.urlsplit(entry["url"])[:2] for entry in entries
                                             if entry["type"] == "Document"})


def _key(method, url, post):
    # surrogatepass: a binary body's postData can hold lone surrogates.
    return "%s %s %s" % (method, url, hashlib.sha1(post.encode("utf-8", "surrogatepass")).hexdigest() if post else "-")


def _without(value, names):
    """A JSON value without the fields in names, at any depth."""
    if isinstance(value, dict):
        return {k: _without(v, names) for k, v in value.items() if k not in names}
    return [_without(v, names) for v in value] if isinstance(value, list) else value


def _loose(url, post, sites):
    """url and post without what sites names, the values of VOLATILE parameters, the numbers of TIMER fields and the
    order of the query's parameters."""
    dropped = set()
    for site, names, new in sites:
        if re.match(site, url.partition("://")[2]):
            dropped |= names
            if names and post and post.startswith("{"):
                post = json.dumps(_without(json.loads(post), names))
            url, post = re.sub(new, "", url), post and re.sub(new, "", post)
    parts = urllib.parse.urlsplit(url)
    pairs = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    query = sorted((k, "" if VOLATILE.match(k) else v) for k, v in pairs if k not in dropped)
    return parts._replace(query=urllib.parse.urlencode(query)).geturl(), post and TIMER.sub(r"\g<1>0", post)


def _component(entry):
    return any(h["name"].lower() == "content-type" and h["value"].startswith("text/x-component")
               for h in entry["headers"])


def _path(method, url):
    """method, url's host without the digits of its first label (CDN shards: i1, i2...) and its path."""
    parts = urllib.parse.urlsplit(url)
    first, _, rest = (parts.hostname or "").partition(".")
    return "%s %s.%s%s" % (method, re.sub(r"\d", "", first), rest, parts.path)


def _keys(method, url, post, kind, bare=True):
    """The keys a request matches, best first, or a recorded answer is kept under; the last, "bare " and its path, only
    where bare: an answer is kept under it only when every answer recorded at its path was bare."""
    path = _path(method, url)
    loose = _loose(url, post, SITES)
    exact = [_key(method, url, post), _key(method, *loose), _key(method, *_loose(*loose, LAST))]
    return exact + ([path] if kind in STATIC else []) + (["bare " + path] if bare else [])


def _answers(folder, entries):
    """{key: folder's responses under it, in recorded order}, each timed by the median over its recordings, and {exact
    key or path key: the median times to first and to last byte of the responses under it}."""
    took = collections.defaultdict(list)  # exact key or path key -> its times to first and to last byte
    bare = collections.defaultdict(lambda: True)  # path key -> whether every answer recorded there was bare
    for entry in entries:
        exact, path = _key(entry["method"], entry["url"], entry["post"]), _path(entry["method"], entry["url"])
        for key in (exact, path):
            took[key].append((entry["first"], entry["ms"]))
        size = (folder / "bodies" / entry["body"]).stat().st_size if entry.get("body") else 0
        # Only a redirect's Location is page data: an upload's answer has one too, naming the file it stored.
        moved = 300 <= entry["status"] < 400 and any(h["name"].lower() == "location" for h in entry["headers"])
        small = size == 0 or (entry["method"] != "GET" and size < ACK and not DATA.match(entry["url"]))
        bare[path] &= small and not moved
    times = {key: [statistics.median(column) for column in zip(*rows)] for key, rows in took.items()}
    answers = collections.defaultdict(list)
    for entry in entries:
        if not entry.get("lost"):
            entry["first"], entry["ms"] = times[_key(entry["method"], entry["url"], entry["post"])]
            for key in dict.fromkeys(_keys(entry["method"], entry["url"], entry["post"], entry["type"],
                                           bare[_path(entry["method"], entry["url"])])):
                answers[key].append(entry)
    return answers, times


class ReplayedRun:
    """The answers of the recording in folder, for one run. tally is {"served": n, "live": n, "requests": [...],
    "gaps": [...], "errors": [...]}, as chrome/replay.py says. A request's answer in it is "live", "fake", "served"
    (from folder) or "missed": it failed, later each time if the page kept asking (WAITS), or got NOT_FOUND where it
    asked for a tab's page, whose URL is then in gaps.

    fake stands in for a part of a site that a recording cannot hold, such as a store's cart, whose pages depend on what
    the run did. Each request off LIVE, of every host, is offered to it first, as fake.answer(request, recorded):

    - request is {"method", "url", "post", "type"}, as in the tally.
    - recorded(method, url, post, type) gives the answer the recordings hold for such a request, as (status, headers,
      body), or None: headers a list of {"name", "value"}, body the decoded bytes. Where they hold several, it gives the
      next in turn, and the last again once all were given; the turn moves on when the fake or the recordings answer the
      request. An _rsc request's answers are those of the asking page's build, where there are any.
      recorded(**request) is this request's own. What it gives is the fake's to change.
    - answer returns such a triple (its body bytes, never str), which is sent, or None, which leaves the request to the
      recordings. A fourth item is the ms the answer waits, for a long poll, which the site holds back until it has
      news, or for a page at a path that was never recorded.
      A redirect is a status of 302 or 303, a Location header and an empty body. A body goes with a Content-Type
      header, its charset included, and no Content-Length or Content-Encoding. Set-Cookie works on any answer but a
      tab's page with a body, which the local server sends: such a page sets its cookies by script.
    - A page's call to another host, such as www.target.com's to carts.target.com, can come after a preflight: an
      OPTIONS request of the same URL with no post, which changes nothing. The call never comes unless its preflight is
      answered too, by the fake or the recordings. Both answers need Access-Control-Allow-Origin (the page's origin)
      and Access-Control-Allow-Credentials headers, and the preflight's Access-Control-Allow-Methods and
      Access-Control-Allow-Headers: copy them from recorded ones.

    The calls come one at a time, in the order of the requests, and every other request waits meanwhile, so a fake keeps
    its state (what is in the cart) in plain attributes, needs no lock and must be quick. It holds one run's state: give
    each run a new one. An answer that names no time waits as long as those recorded at its method and path took, or
    UNTIMED where there are none, so a fake never sleeps. When one raises, its request fails at once and stays out of
    the tally's requests; what it raised goes to errors."""

    def __init__(self, folder, fake=None):
        self.script = watching.script(folder)
        self.tally = {"served": 0, "live": 0, "requests": [], "gaps": [], "errors": []}
        self._folder, self._fake = folder, fake
        self._answers, self._times, _ = read(folder)
        self._given = collections.Counter()  # key -> how many of its responses were given
        self._failing = {}

    @staticmethod
    def build_of(body):
        found = BUILD.search(body)
        return found[1].decode("ascii") if found else None

    def content(self, entry):
        """entry's body, empty where it has none: a fake's own bytes, or the recorded file's."""
        body = entry.get("body") or b""
        return body if isinstance(body, bytes) else (self._folder / "bodies" / body).read_bytes()

    def _find(self, method, url, post, type, build):
        """The key such a request matches and the entry next in turn under it, or None. Where only some of an _rsc
        request's entries are of build, the asking page's, those take turns of their own."""
        for key in _keys(method, url, post, type):
            turns = self._answers.get(key, [])
            if type == "Document":
                turns = [entry for entry in turns if not _component(entry)]
            if build and "_rsc=" in url:
                own = [entry for entry in turns if self.build_of(self.content(entry)) == build]
                if 0 < len(own) < len(turns):
                    key, turns = key + " " + build, own
            if turns:
                return key, turns[min(self._given[key], len(turns) - 1)]
        if method == "HEAD" and (got := self._find("GET", url, post, type, build)):
            key, entry = got
            return "HEAD " + key, {**entry, "body": None, "ms": entry["first"]}  # its own key: GET's turn stays
        return None

    def _faked(self, request, build):
        """The fake's answer to request, from a page of that build, as an entry, or None."""
        if self._fake is None:
            return None
        used = set()  # keys that move on only if the fake answers: if it declines, the request itself takes their turn

        def recorded(method, url, post, type):
            found = self._find(method, url, post, type, build)
            if found is None:
                return None
            key, entry = found
            used.add(key)
            return entry["status"], [dict(h) for h in entry["headers"]], self.content(entry)

        answered = self._fake.answer(dict(request), recorded)
        if answered is None:
            return None
        self._given.update(used)
        status, headers, body, *held = answered
        first, ms = self._times.get(_path(request["method"], request["url"]), (UNTIMED, UNTIMED))
        if held:
            first = ms = held[0]
        return {"url": request["url"], "status": status,
                "headers": [h for h in headers if h["name"].lower() not in REPORTING], "body": bytes(body),
                "first": first, "ms": ms}

    def answer(self, request, build):
        entry, how = self._faked(request, build), "fake"
        if entry is None:
            how = "missed"
            if found := self._find(**request, build=build):
                key, entry = found
                self._given[key] += 1
                self.tally["served"] += 1
                how = "served"
        self.tally["requests"].append({**request, "answer": how})
        return entry

    def not_found(self, request):
        self.tally["gaps"].append(request["url"])
        return {"url": request["url"], "status": 404,
                "headers": [{"name": "Content-Type", "value": "text/html; charset=utf-8"}], "body": NOT_FOUND,
                "first": UNTIMED, "ms": UNTIMED}

    def fails_at(self, request, start):
        key = request["method"], request["url"], request["post"]
        when, wait = self._failing.get(key, (-math.inf, 0))
        if start > when:
            wait = min(max(2 * wait, WAITS[0]), WAITS[1]) if start - when < AGAIN else 0
            when = start + wait
            self._failing[key] = when, wait
        return when
