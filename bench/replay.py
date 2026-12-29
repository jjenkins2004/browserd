"""Record the sites a task visits, live, and replay them on every later run of it, inside the profile's Chrome over
its DevTools port, so each arm's run of a task sees the same frozen web, loading at the pace it loaded live.

    with recording(port, folder) as tally:    a live run; each response a tab off LIVE gets is kept in folder, with
                                              how long it took to arrive
    with replaying(port, folder) as tally:    a counted run; each request of a tab off LIVE is answered from folder
                                              after its recorded time, and one not there fails, or gets NOT_FOUND
                                              where it asks for a tab's page; given a fake, such as a store's cart,
                                              each is offered to it first. Several may share a Chrome, each answering
                                              its own tabs

Either's tally holds "requests", every http(s) request a tab made while the block ran, in order: {"method", "url",
"post", "type", "answer"}. post is the body as text, None when there is none and incomplete where it is binary, such as
an uploaded file; type is DevTools' resource type (Document, Script, XHR, which fetch() calls are too, Fetch, which is
a prefetch, ...); answer is "live" (a request let through to the real site, its post left out), or else "recorded" in
recording and "served" (from folder), "missed" (failed, or given NOT_FOUND) or "fake" in replaying. A replay's tally
also holds "gaps", the URL of each tab's page that got NOT_FOUND.

A tab's page on LIVE (Google Docs, Gmail, Calendar, Drive, Outlook) is left alone: every request of it, its
frames' and its workers' goes to the real site. A request that is not http(s) (file://, chrome-extension://) is never
caught. A replay lets every request of an extension's own pages and workers through, in no tally. The rest of a tab's
requests are recorded or replayed, its ads and CDN files with them.

Both catch requests with the Fetch domain of the browser itself, so each request of every tab, frame and worker reaches
them before it starts, a tab's first included when it opens straight onto its URL. Recording asks for each response's
body and keeps the times from request to first and to last byte. Replay holds each answer for the median of the times
to last byte its URL took across the folder's recordings: a task recorded a few times answers at a typical pace, not
at one run's cold server cache or slow moment. A tab's page is the exception, as a page fetches the files its HTML
names while the HTML streams in, and Fetch.fulfillRequest gives a body only whole: its request is sent on, unseen by
the page (Fetch.continueRequest's url), to a local server that sends the recorded headers at the median time to first
byte and the body in even pieces up to the median time to last byte. Chrome reads 'self' in the page's
Content-Security-Policy as that server's origin, so the server adds the page's own beside it; an iframe's page comes
whole, since one served from the local server would fail its parent's same-origin checks. Chrome keeps Set-Cookie out
of the headers Fetch shows, so no recorded response sets a cookie; a page's own script still sets its cookies. Both
also attach to every page and worker as Chrome makes it, before it runs (Target.setAutoAttach), to learn which tab each
frame is in and to give every one off LIVE the same SCRIPT: a clock that starts at the recording's time, a seeded
Math.random and a refusal of the visitor's location, so a page asks for what it asked for when recorded and shows what
it showed. Where runs share the Chrome, each with its recording's clock, a new tab is held until its run is known, up to
CLAIM s; one still unknown then gets no SCRIPT, and the tally's errors say so if a run takes it later.

A replay may run in a Chrome signed in to the sites it replays, so nothing of a replayed page may reach the real site.
Requests that never pass through Fetch are closed off, in recording too, so a page is recorded as it will be replayed:
SCRIPT makes WebSockets that never connect, takes WebTransport, service workers and FedCM sign-in away and leaves
WebRTC no way to a peer, and Chrome's "Preload pages" setting is off while the block runs, since a page's speculation
rules load pages out of Fetch's sight. A service worker installed earlier is bypassed. Before a replay lets go of Fetch
it closes its tabs that still show a replayed page and fails every request it took that is still paused, which Chrome
would send on. Three gaps are left. A tab still open 30 s after the last run there began closing its tabs sends its
requests to the real site, and the tally's errors say so. An interrupt (Ctrl-C) while the tabs close lets what they send
last through. And when a tab goes from a replayed page to one on LIVE, a GET the old page sends while it is left goes
out, as nothing in it tells the two pages apart; its POSTs are caught.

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

The folder holds entries.jsonl (one line per response, in the order they came), bodies/<sha1> and clock.json.
Recordings of real sites hold their content and stay in the data folder, never the repo.
"""

import base64
import collections
import concurrent.futures
import contextlib
import hashlib
import heapq
import http.client
import http.server
import itertools
import json
import math
import re
import statistics
import threading
import time
import urllib.parse
import urllib.request
import zlib

from browser.protocol.ws import WebSocket, WebSocketError

# Hosts whose tabs run live: the apps the tasks change in the test accounts, their sign-in pages, and sheets.new,
# Google's address that opens a new sheet in Docs.
LIVE = re.compile(r"^(docs|mail|calendar|drive|accounts)\.google\.com$|^sheets\.new$"
                  r"|^outlook\.(live|office)\.com$|^login\.(live|microsoftonline)\.com$")
# The response headers that describe a body as the network sent it, not the decoded body kept here.
DROPPED = {"content-encoding", "content-length", "transfer-encoding"}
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
PIECE = 16384  # bytes of a streamed document sent at a time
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
CLAIM = 2
ATTACH = {"autoAttach": True, "waitForDebuggerOnStart": True, "flatten": True}
PAGES = ("page", "iframe")
WORKERS = ("worker", "shared_worker", "service_worker")

SCRIPT = """(() => {
  // A page is live by its tab's top page, as _Tabs.live judges its requests. A worker never runs this on LIVE, and
  // stalls when it reads location before it starts.
  const tops = globalThis.document && location.ancestorOrigins;
  if (tops && %(live)s.test(URL.parse(tops.length ? tops[tops.length - 1] : location.href)?.hostname)) return;
  const RealDate = Date, shift = %(anchor)d - RealDate.now();
  const now = () => RealDate.now() + shift;
  class FrozenDate extends RealDate {
    constructor(...args) { if (args.length) super(...args); else super(now()); }
    static now() { return now(); }
  }
  // Date() without new returns the time as a string, where a class would throw.
  globalThis.Date = FrozenDate.prototype.constructor = new Proxy(FrozenDate, {
    apply: () => new RealDate(now()).toString()});
  // The times performance gives by the wall clock move with Date: a page subtracts one from the other.
  const move = (proto, name) => {
    const real = Object.getOwnPropertyDescriptor(proto, name);
    // 0 is an event that has not happened.
    Object.defineProperty(proto, name, {...real, get() { const at = real.get.call(this); return at && at + shift; }});
  };
  move(Performance.prototype, 'timeOrigin');
  // Only a new File without a time gets one: a file the user picks keeps the time it has on disk.
  globalThis.File = File.prototype.constructor = new Proxy(File, {construct(real, args, target) {
    const given = args[2];
    if (args.length > 1 && given?.lastModified === undefined)
      args[2] = {type: given?.type, endings: given?.endings, lastModified: now()};
    return Reflect.construct(real, args, target);
  }});
  let seed = 0x9e3779b9;
  Math.random = () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  class Unopened extends EventTarget {
    constructor(url) {
      super(); this.url = String(url); this.readyState = 0; this.protocol = ''; this.bufferedAmount = 0;
    }
    send() {}
    close() { this.readyState = 3; }
  }
  Object.assign(Unopened, {CONNECTING: 0, OPEN: 1, CLOSING: 2, CLOSED: 3});
  globalThis.WebSocket = Unopened;
  // The other ways out that Fetch cannot see. They are set to undefined, not deleted: a worker would get a deleted
  // WebTransport back when it starts.
  for (const name of ['WebSocketStream', 'WebTransport']) Object.defineProperty(globalThis, name, {value: undefined});
  if (!globalThis.document) return;  // what follows is in pages only
  for (const name in PerformanceTiming.prototype) if (name !== 'toJSON') move(PerformanceTiming.prototype, name);
  // A service worker would outlive the page, and send later what the page left with it.
  delete Navigator.prototype.serviceWorker;
  const RealRTC = RTCPeerConnection;
  // Relayed only, and with no relay: it finds no way to a peer.
  globalThis.RTCPeerConnection = globalThis.webkitRTCPeerConnection = class RTCPeerConnection extends RealRTC {
    constructor(config) { super({...config, iceServers: [], iceTransportPolicy: 'relay'}); }
    setConfiguration() {}
  };
  // Sign-in with another site's account (FedCM), which the browser itself asks that site for. A page not on https has
  // none of it.
  const refuse = async () => { throw new DOMException('Error retrieving a token.', 'NetworkError'); };
  const credentials = globalThis.CredentialsContainer?.prototype, get = credentials?.get;
  if (get) credentials.get = function (options) { return options?.identity ? refuse() : get.call(this, options); };
  if (globalThis.IdentityCredential) IdentityCredential.disconnect = refuse;
  if (globalThis.IdentityProvider) IdentityProvider.getUserInfo = refuse;
  // A new Chrome would ask the visitor for the location, which no run answers, and the page would wait; one kept from
  // run to run refuses by itself once a site's question was ignored 4 times. Refused here, all tools see the same page.
  const refused = Object.create(GeolocationPositionError.prototype, {
    code: {value: 1}, message: {value: 'User denied Geolocation'}});
  Geolocation.prototype.getCurrentPosition = Geolocation.prototype.watchPosition =
    (found, failed) => setTimeout(() => failed?.(refused));
  const {query} = Permissions.prototype;
  Permissions.prototype.query = async function (asked) {
    const status = await query.call(this, asked);
    return asked.name === 'geolocation' ? Object.defineProperty(status, 'state', {value: 'denied'}) : status;
  };
})();"""

PRELOAD = """(async () => {
  const name = 'net.network_prediction_options', {value} = await chrome.settingsPrivate.getPref(name);
  await chrome.settingsPrivate.setPref(name, %d);
  return value;
})()"""


class _Chrome:
    """One browser-wide DevTools connection that many threads use: call() waits for its answer, post() does not.
    Handlers run on the reading thread, in the order events came, so a handler that uses call() hands its work to
    submit(): on the reading thread it would block until call() gives up, as no answer could be read meanwhile.
    failed(text) is told of each handler that raised, and of a connection lost before close()."""

    def __init__(self, port, handlers, failed=lambda text: None):
        version = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json/version" % port, timeout=10).read())
        self._ws = WebSocket(version["webSocketDebuggerUrl"], timeout=10)
        # Blocking from here: a timeout bounds each send too, and would cut a large answer off mid-frame.
        self._ws.settimeout(None)
        self._handlers = handlers
        self._send = threading.Lock()
        self._ids = itertools.count(1)
        self._waiting = {}  # id -> [Event, answer]
        self._closing = False
        self.lost = False
        self._failed = failed
        self._pool = concurrent.futures.ThreadPoolExecutor(32)
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

    def _read(self):
        while True:
            try:
                message = json.loads(self._ws.recv())
            except (OSError, WebSocketError):
                break  # closed
            if "id" in message:
                slot = self._waiting.pop(message["id"], None)
                if slot:
                    slot[1] = message
                    slot[0].set()
            elif message.get("method") in self._handlers:
                self._run(self._handlers[message["method"]], message.get("params", {}), message.get("sessionId"))
        self._ws.close()  # else the first send to a Chrome that died succeeds, and its call waits in vain
        if not self._closing:
            self.lost = True
            self._failed("the connection to the Chrome was lost: what its tabs ask for since reaches the real sites")
        for slot in list(self._waiting.values()):
            slot[0].set()  # its answer won't come, and a pool thread that waits for one keeps the process alive

    def _run(self, work, *args):
        # A page's request may hold what no handler foresaw; failed puts work that fails in a tally, so the run reads
        # as broken, and the rest goes on.
        try:
            work(*args)
        except Exception as exc:
            if not self._closing:  # what close() cut off did not fail
                self._failed("%s: %s: %s" % (getattr(work, "__name__", work), type(exc).__name__, exc))

    def submit(self, work, *args):
        self._pool.submit(self._run, work, *args)

    def _message(self, method, session, params):
        message = {"id": next(self._ids), "method": method, "params": params}
        if session:
            message["sessionId"] = session
        return message

    def post(self, method, session=None, **params):
        with self._send:
            self._ws.send(json.dumps(self._message(method, session, params)))

    def call(self, method, session=None, wait=20, **params):
        message, slot = self._message(method, session, params), [threading.Event(), None]
        self._waiting[message["id"]] = slot
        with self._send:
            self._ws.send(json.dumps(message))
        slot[0].wait(wait)
        self._waiting.pop(message["id"], None)
        if slot[1] is None:
            raise RuntimeError("%s got no answer" % method)
        if "error" in slot[1]:
            raise RuntimeError("%s: %s" % (method, slot[1]["error"].get("message")))
        return slot[1].get("result", {})

    def close(self):
        self._closing = True
        self._ws.close()  # the reader's blocked recv then fails, which ends it
        self._reader.join(timeout=5)
        self._pool.shutdown(wait=False, cancel_futures=True)
        self._ws.close()


def _preload(port, value):
    """Set the "Preload pages" setting of the Chrome on port (2 is off), from a tab of its own that it closes, and
    return what it was."""
    with contextlib.closing(_Chrome(port, {})) as chrome:  # _watching's would give this tab the SCRIPT
        tab = chrome.call("Target.createTarget", url="about:blank", background=True)["targetId"]
        session = chrome.call("Target.attachToTarget", targetId=tab, flatten=True)["sessionId"]
        # Not a settings page itself: its script writes this setting as it loads.
        chrome.call("Page.navigate", session, url="chrome://settings/strings.m.js")
        was = chrome.call("Runtime.evaluate", session, awaitPromise=True, returnByValue=True,
                          expression=PRELOAD % value)["result"]["value"]
        chrome.call("Target.closeTarget", targetId=tab)
        return was


def _host(url):
    return urllib.parse.urlsplit(url.removeprefix("blob:")).hostname or ""


def _live(url):
    return bool(LIVE.match(_host(url)))


def site(url):
    # All of co.uk counts as one site: that only makes more sites look shared.
    return ".".join(_host(url).split(".")[-2:])


def _entries(folder):
    return [json.loads(line) for line in (folder / "entries.jsonl").read_text(encoding="utf-8").splitlines()]


def _origins(entries):
    return {"%s://%s" % urllib.parse.urlsplit(entry["url"])[:2] for entry in entries if entry["type"] == "Document"}


def visited(folder):
    return _origins(_entries(folder))


class _Tabs:
    """Which tab each frame is in and which page each tab shows, so a request is live or not by the page that sent it.
    A tab's id is its target's, which is also its top frame's. A shared or service worker, which is in no tab, counts
    as one that shows its script."""

    def __init__(self):
        self._target = {}  # session -> its target's id
        self._tab = {}  # frame id -> its tab's id
        self._page = {}  # tab id -> the URL of the page it shows
        self._loading = set()  # ids of the tabs a page off LIVE is on its way to, not shown yet
        self._opener = {}  # id of a tab a page opened -> that page's URL
        self._made = {}  # id of an iframe or a tab's worker -> the URL of the tab's page that made it
        self._root = {}  # id of a tab a page opened -> that of the first tab of the chain that opened it
        self._page_tabs = set()
        self._extension = set()  # ids of the workers and pages that are an extension's own

    def attached(self, session, info, parent):
        target, url = info["targetId"], info["url"]
        self._target[session] = target
        if parent:
            self.framed(target, self._target[parent])
            return
        self._tab[target] = target
        if url.startswith("chrome-extension://"):
            self._extension.add(target)
        if opener := info.get("openerId"):
            self._root[target] = self._root.get(opener, opener)
        if info["type"] in PAGES:
            self._page_tabs.add(target)
        if info["type"] in WORKERS and not url.startswith("chrome"):
            self._page[target] = url
        elif info.get("openerId") in self._page:
            self._page[target] = self._opener[target] = self._page[info["openerId"]]

    def framed(self, frame, parent):
        tab = self._tab[frame] = self._tab.get(parent, parent)
        if tab in self._page:
            self._made.setdefault(frame, self._made.get(parent, self._page[tab]))

    def shown(self, frame):
        if not frame.get("parentId") and self._tab.get(frame["id"], frame["id"]) == frame["id"]:
            # A page that failed to load is Chrome's error page, which loads it again by itself.
            url = frame.get("unreachableUrl") or frame["url"]
            # A blank popup runs what the page that opened it writes into it.
            self._page[frame["id"]] = self._opener.get(frame["id"], url) if url == "about:blank" else url
            self._loading.discard(frame["id"])

    def loading(self, tab):
        self._loading.add(tab)

    def top(self, frame):
        """Whether frame is a tab's own, not an iframe's: a frame not seen yet is a new tab's."""
        return self._tab.get(frame) in (None, frame)

    def in_tab(self, frame):
        return self._tab.get(frame) in self._page_tabs

    def root(self, frame):
        tab = self._tab.get(frame, frame)
        return self._root.get(tab, tab)

    def source(self, p):
        # A page sends beacons while it is left, when its tab may show the next one: a tab's own frame keeps its id, so
        # there the Origin header tells, which every POST has.
        frame, url, origin = p.get("frameId"), p["request"]["url"], p["request"]["headers"].get("Origin", "")
        if self.top(frame) and p["resourceType"] == "Document":
            return url
        if self.top(frame) and origin.startswith("http"):
            return origin
        return self._sender(frame) or url

    def live(self, p):
        return _live(self.source(p))

    def extension(self, frame):
        """Whether frame is in one of an extension's own pages or workers."""
        return self._tab.get(frame, frame) in self._extension

    def _sender(self, frame):
        return self._made.get(frame) or self._page.get(self._tab.get(frame))

    def replayed(self):
        """The tabs that show a page off LIVE, or are about to."""
        return [tab for tab, url in list(self._page.items())
                if url.removeprefix("blob:").startswith("http") and not _live(url)] + list(self._loading)

    def replayed_worker(self, target, url):
        """Whether a starting worker belongs to a page off LIVE, and not to an extension."""
        page = self._sender(target) or url
        return not _live(page) and not page.startswith("chrome")


def _script(folder):
    return SCRIPT % {"live": "/" + LIVE.pattern.replace("/", "\\/") + "/",
                     "anchor": json.loads((folder / "clock.json").read_text())["anchor"]}


@contextlib.contextmanager
def _watching(port, tabs, script_of, paused, failed):
    """A connection to the Chrome on port that keeps tabs, a _Tabs, gives every page and worker off LIVE the SCRIPT that
    script_of(info) returns for its target's info (None: it gets none), and hands paused(chrome, params) each
    Fetch.requestPaused (a request before it starts, or its response when asked for), until the block ends. failed is
    _Chrome's."""
    def ready(session, info):
        with contextlib.suppress(WebSocketError):  # the block ended meanwhile
            try:
                # Posted, not called: a tab opened with noopener, as a plain target=_blank link's is, answers Page
                # commands only once let go, and while a call waited its first page would load without the SCRIPT.
                chrome.post("Page.enable", session)
                if script := script_of(info):
                    chrome.post("Page.addScriptToEvaluateOnNewDocument", session, source=script)
                # The bypass holds only while the Network domain is on; its buffers are tiny, as nothing reads them.
                chrome.post("Network.enable", session, maxTotalBufferSize=1, maxResourceBufferSize=1)
                chrome.post("Network.setBypassServiceWorker", session, bypass=True)
                chrome.post("Target.setAutoAttach", session, **ATTACH)
            finally:
                chrome.post("Runtime.runIfWaitingForDebugger", session)

    def attached(p, parent):
        tabs.attached(p["sessionId"], p["targetInfo"], parent)
        session, info = p["sessionId"], p["targetInfo"]
        if info["type"] in PAGES:
            chrome.submit(ready, session, info)
            return
        if info["type"] in WORKERS and tabs.replayed_worker(info["targetId"], info["url"]):
            chrome.post("Runtime.evaluate", session, expression=script_of(info))
            chrome.post("Target.setAutoAttach", session, **ATTACH)  # the workers it starts
        chrome.post("Runtime.runIfWaitingForDebugger", session)

    preload = _preload(port, 2)
    chrome = _Chrome(port, {
        "Target.attachedToTarget": attached,
        "Page.frameAttached": lambda p, s: tabs.framed(p["frameId"], p["parentFrameId"]),
        "Page.frameNavigated": lambda p, s: tabs.shown(p["frame"]),
        "Fetch.requestPaused": lambda p, s: paused(chrome, p)}, failed)
    try:
        chrome.call("Fetch.enable", patterns=[{"urlPattern": "http*"}])
        chrome.call("Target.setAutoAttach", **ATTACH)
        yield chrome
    finally:
        with contextlib.suppress(RuntimeError, OSError, WebSocketError):
            # First, and a call: by its answer a replay has handled each request paused so far, which Fetch.disable
            # would send to the real site.
            chrome.call("Target.setAutoAttach", **{**ATTACH, "autoAttach": False})
            chrome.call("Fetch.disable")
            _preload(port, preload)
        chrome.close()


def _request(p):
    """The request of a Fetch.requestPaused, as the tally, a recording and a fake hold it."""
    request = p["request"]
    post = request.get("postData")
    # postData leaves out the bytes that are no UTF-8, so a gzipped body (YouTube's API) is read from its raw bytes.
    raw = b"".join(base64.b64decode(part.get("bytes", "")) for part in request.get("postDataEntries", []))
    if raw.startswith(b"\x1f\x8b\x08"):
        # A decompressobj also reads a gzip cut short, such as the first piece of an upload.
        post = zlib.decompressobj(zlib.MAX_WBITS | 16).decompress(raw).decode("utf-8", "replace")
    return {"method": request["method"], "url": request["url"], "post": post, "type": p["resourceType"]}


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


def _build(body):
    found = BUILD.search(body)
    return found[1].decode("ascii") if found else None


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


@contextlib.contextmanager
def recording(port, folder):
    """Keep in folder every response a tab off LIVE gets while the block runs, after what it holds already. Yields the
    tally: {"recorded": n, "requests": [...], "errors": [...]}, a run with errors having left requests hanging."""
    (folder / "bodies").mkdir(parents=True, exist_ok=True)
    clock = folder / "clock.json"
    if not clock.exists():
        clock.write_text(json.dumps({"anchor": int(time.time() * 1000)}) + "\n")
    tabs = _Tabs()
    started = {}  # requestId -> when it was let go to the network, by time.monotonic
    tally = {"recorded": 0, "requests": [], "errors": []}
    lock = threading.Lock()
    entries = (folder / "entries.jsonl").open("a", encoding="utf-8")

    def save(chrome, p, answered):
        status = p["responseStatusCode"]
        headers = [h for h in p.get("responseHeaders", []) if h["name"].lower() not in DROPPED]
        entry = {**_request(p), "status": status, "headers": headers}
        redirect = 300 <= status < 400 and any(h["name"].lower() == "location" for h in headers)
        body = b""
        if not redirect:
            try:
                got = chrome.call("Fetch.getResponseBody", requestId=p["requestId"], wait=60)
                body = base64.b64decode(got["body"]) if got["base64Encoded"] else got["body"].encode("utf-8")
            except RuntimeError:
                entry["lost"] = True  # Chrome gave no body: replay misses this request as one it never saw
        start = started.pop(p["requestId"])
        entry["first"], entry["ms"] = round((answered - start) * 1000), round((time.monotonic() - start) * 1000)
        chrome.post("Fetch.continueRequest", requestId=p["requestId"])
        if body:
            digest = hashlib.sha1(body).hexdigest()
            path = folder / "bodies" / digest
            if not path.exists():
                path.write_bytes(body)
            entry["body"] = digest
        with lock:
            entries.write(json.dumps(entry) + "\n")
            entries.flush()
            tally["recorded"] += 1

    def paused(chrome, p):
        if "responseStatusCode" in p:
            chrome.submit(save, chrome, p, time.monotonic())
        elif "responseErrorReason" in p:
            started.pop(p["requestId"], None)
            chrome.post("Fetch.continueRequest", requestId=p["requestId"])
        elif tabs.live(p):
            tally["requests"].append({**_request(p), "post": None, "answer": "live"})
            chrome.post("Fetch.continueRequest", requestId=p["requestId"])
        else:
            started[p["requestId"]] = time.monotonic()
            tally["requests"].append({**_request(p), "answer": "recorded"})
            # An event stream never ends, so its body would never come: it runs unrecorded.
            stream = p["request"]["headers"].get("Accept") == "text/event-stream"
            chrome.post("Fetch.continueRequest", requestId=p["requestId"], interceptResponse=not stream)

    try:
        script = _script(folder)
        with _watching(port, tabs, lambda info: script, paused, tally["errors"].append):
            yield tally
    finally:
        entries.close()


def _answers(folder, entries):
    """{key: folder's responses under it, in recorded order}, each timed by the median over its recordings, and {exact
    key or path key: the median times to first and to last byte of the responses under it}."""
    took = collections.defaultdict(list)  # exact key or path key -> its times to first and to last byte
    bare = collections.defaultdict(lambda: True)  # path key -> whether every answer recorded there was bare
    for entry in entries:
        entry["headers"] = [h for h in entry["headers"] if h["name"].lower() not in REPORTING]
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


class _Run:
    def __init__(self, folder, fake, owns):
        entries = _entries(folder)
        self.sites = {site(origin) for origin in _origins(entries)}
        self.script = _script(folder)
        self.owns = owns or (lambda target: True)
        self.tally = {"served": 0, "live": 0, "requests": [], "gaps": [], "errors": [], "strays": []}
        self.taken = []  # the requestId of every request off LIVE
        self._folder, self._fake = folder, fake
        self._answers, self._times = _answers(folder, entries)
        self._given = collections.Counter()  # key -> how many of its responses were given
        self._failing = {}

    def content(self, entry):
        """entry's body, empty where it has none: a fake's own bytes, or the recorded file's."""
        body = entry.get("body") or b""
        return body if isinstance(body, bytes) else (self._folder / "bodies" / body).read_bytes()

    def _find(self, method, url, post, type, build):
        """The key such a request matches and the entry next in turn under it, or None. Where only some of an _rsc
        request's entries are of build, the asking page's, those take turns of their own."""
        for key in _keys(method, url, post, type):
            turns = self._answers[key]
            if type == "Document":
                turns = [entry for entry in turns if not _component(entry)]
            if build and "_rsc=" in url:
                own = [entry for entry in turns if _build(self.content(entry)) == build]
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


class _PageServer:
    """The local server that streams a tab's page at its recorded pace, once its request is sent on to add's URL."""

    def __init__(self):
        self._streams = streams = {}

        class Stream(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                entry, body, start = streams.pop(self.path[1:])
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
                head = ["HTTP/1.1 %d %s" % (entry["status"], http.client.responses.get(entry["status"], "-"))]
                origin = "%s://%s" % urllib.parse.urlsplit(entry["url"])[:2]
                head += ["%s: %s" % (h["name"], h["value"].replace("'self'", "'self' " + origin)
                                     if h["name"].lower().startswith("content-security-policy") else h["value"])
                         for h in entry["headers"]]
                head += ["Content-Length: %d" % len(body), "Connection: close", "", ""]
                pieces = max(1, math.ceil(len(body) / PIECE))
                try:
                    time.sleep(max(0.0, start + entry["first"] / 1000 - time.monotonic()))
                    self.wfile.write("\r\n".join(head).encode("utf-8"))
                    for k in range(pieces):
                        due = start + (entry["first"] + (entry["ms"] - entry["first"]) * (k + 1) / pieces) / 1000
                        time.sleep(max(0.0, due - time.monotonic()))
                        self.wfile.write(body[k * PIECE:(k + 1) * PIECE])
                except OSError:
                    pass  # the page closed or moved on

            do_POST = do_GET

            def log_message(self, format, *args):
                pass

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Stream)
        self._server.daemon_threads = True
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def add(self, request_id, entry, body, start):
        self._streams[request_id] = entry, body, start
        return "http://127.0.0.1:%d/%s" % (self._server.server_address[1], request_id)

    def close(self):
        self._server.shutdown()
        self._server.server_close()


class _Replayer:
    def __init__(self, port, run):
        self.runs = [run]  # replaced, never changed, as the reading thread goes through it
        self._owner = {}  # root tab's id -> its run
        self._due = []  # (when, n, requestId, entry, run): answers waiting out their time, entry None for a miss
        self._order = itertools.count()
        self._wake = threading.Condition()
        self._running = True
        self._builds = {}
        self._unclaimed = set()
        self._tabs = _Tabs()
        with contextlib.ExitStack() as opened:
            self._pages = _PageServer()
            opened.callback(self._pages.close)
            self._chrome = opened.enter_context(
                _watching(port, self._tabs, self._script_of, self._paused, self._failed))
            self._deliverer = threading.Thread(target=self._deliver, daemon=True)
            self._deliverer.start()
            self._opened = opened.pop_all()

    @property
    def lost(self):
        return self._chrome.lost

    def _failed(self, text):
        for run in self.runs:
            run.tally["errors"].append(text)

    def _run_of(self, frame):
        root = self._tabs.root(frame)
        if self._owner.get(root) not in self.runs:
            run = next((run for run in self.runs if run.owns(root)), None)
            if run is None:
                return None
            self._owner[root] = run
        return self._owner[root]

    def _run_at(self, url):
        # Several runs may have an ad's site in frames: the first takes it.
        return next((run for run in self.runs if site(url) in run.sites), None)

    def _script_of(self, info):
        target = info["targetId"]
        run = self._run_of(target)
        if info["type"] in WORKERS:
            # Any run's SCRIPT closes the ways out that Fetch can't see.
            return (run or self._run_at(info["url"]) or self.runs[0]).script
        # A tab is held blank until its run is known, as browserd notes whose it is only once it has its id.
        # Later is too late: Chrome adds no script while a tab's first request is paused.
        end = time.monotonic() + CLAIM
        while run is None and self._running and time.monotonic() < end:
            time.sleep(0.01)
            run = self._run_of(target)
        if run is None:
            self._unclaimed.add(target)
            return None
        return run.script

    def _answer_at(self, chrome, when, request_id, entry, run):
        with self._wake:
            if self._running:
                heapq.heappush(self._due, (when, next(self._order), request_id, entry, run))
                self._wake.notify()
                return
        chrome.post("Fetch.failRequest", requestId=request_id, errorReason="Aborted")

    def _paused(self, chrome, p):
        run = None
        try:
            run = self._run_of(p.get("frameId"))
            if run is None and not self._tabs.in_tab(p.get("frameId")):
                run = self._run_at(self._tabs.source(p))
            self._answer(chrome, p, run)
        except Exception as exc:
            # Left paused, it would go to the real site once the replay ends.
            chrome.post("Fetch.failRequest", requestId=p["requestId"], errorReason="Aborted")
            if run is None:
                raise
            run.tally["errors"].append("paused: %s: %s" % (type(exc).__name__, exc))

    def _answer(self, chrome, p, run):
        tabs = self._tabs
        start, request, frame = time.monotonic(), _request(p), p.get("frameId")
        if tabs.extension(frame):  # no page's: it reaches the extension's service, as in any Chrome, in no tally
            chrome.post("Fetch.continueRequest", requestId=p["requestId"])
            return
        if tabs.live(p):
            if run:
                run.tally["live"] += 1
                run.tally["requests"].append({**request, "post": None, "answer": "live"})
            chrome.post("Fetch.continueRequest", requestId=p["requestId"])
            return
        if run is None:
            for other in self.runs:
                other.tally["strays"].append(request["url"])
            chrome.post("Fetch.failRequest", requestId=p["requestId"], errorReason="ConnectionRefused")
            return
        if frame in self._unclaimed:
            self._unclaimed.remove(frame)
            run.tally["errors"].append("a tab got no clock: no run owned it %d s after it opened" % CLAIM)
        run.taken.append(p["requestId"])
        entry = run.answer(request, self._builds.get(frame))
        if entry is None and request["type"] == "Document" and tabs.top(frame):
            entry = run.not_found(request)
        if entry and request["type"] == "Document" and entry.get("body") and tabs.top(frame):
            body = run.content(entry)
            self._builds[frame] = _build(body)
            tabs.loading(frame)
            chrome.post("Fetch.continueRequest", requestId=p["requestId"],
                        url=self._pages.add(p["requestId"], entry, body, start))
        else:
            when = start + entry["ms"] / 1000 if entry else run.fails_at(request, start)
            self._answer_at(chrome, when, p["requestId"], entry, run)

    def _deliver(self):
        chrome = self._chrome
        while True:
            with self._wake:
                while self._running and (not self._due or self._due[0][0] > time.monotonic()):
                    self._wake.wait(self._due[0][0] - time.monotonic() if self._due else None)
                if not self._running:
                    return
                _, _, request_id, entry, run = heapq.heappop(self._due)
            try:
                if entry is None:
                    chrome.post("Fetch.failRequest", requestId=request_id, errorReason="ConnectionRefused")
                    continue
                params = {"requestId": request_id, "responseCode": entry["status"], "responseHeaders": entry["headers"],
                          # Chrome refuses a status it knows no phrase for, such as 520, unless given one.
                          "responsePhrase": http.client.responses.get(entry["status"], "-")}
                if entry.get("body"):
                    params["body"] = base64.b64encode(run.content(entry)).decode("ascii")
                chrome.post("Fetch.fulfillRequest", **params)  # one the page gave up on meanwhile errs, unread
            except Exception as exc:  # such as a body file gone or a fake's header in bytes; the other answers still go
                run.tally["errors"].append("deliver: %s: %s" % (type(exc).__name__, exc))
                chrome.post("Fetch.failRequest", requestId=request_id, errorReason="Aborted")

    def close(self, run):
        chrome, told, end = self._chrome, set(), time.monotonic() + 30

        def tabs():
            return {tab for tab in self._tabs.replayed() if self._run_of(tab) is run}

        with contextlib.suppress(RuntimeError, OSError, WebSocketError):  # the Chrome is gone, its tabs too
            while time.monotonic() < end:
                for tab in tabs() - told:
                    chrome.post("Target.closeTarget", targetId=tab)  # one closed already errs, unread
                    told.add(tab)
                with contextlib.suppress(RuntimeError):  # Chrome was too busy to answer in time
                    shown = {info["targetId"] for info in chrome.call("Target.getTargets")["targetInfos"]}
                    if shown.isdisjoint(tabs()):  # asked again, as a page may have opened a tab meanwhile
                        break
                time.sleep(0.05)
            else:
                run.tally["errors"].append(
                    "replayed tabs may still be open after 30 s: when the replay ends, they reach the real site")
            time.sleep(0.5)  # the beacons the pages sent as they closed come after that

    def _abort_taken(self, run):
        with contextlib.suppress(OSError, WebSocketError):
            for request_id in list(run.taken):  # Chrome refuses it for one answered already, unread
                self._chrome.post("Fetch.failRequest", requestId=request_id, errorReason="Aborted")

    def leave(self, run):
        self.runs = [other for other in self.runs if other is not run]
        self._abort_taken(run)

    def stop(self):
        run = self.runs[0]
        with self._opened:
            try:
                self.close(run)
            finally:
                with self._wake:
                    self._running = False
                    self._wake.notify()
                self._deliverer.join(timeout=5)
                self._abort_taken(run)


_replayers = {}  # port -> the _Replayer of the Chrome there
_sharing = threading.Lock()


@contextlib.contextmanager
def replaying(port, folder, fake=None, owns=None):
    """Answer each request of a tab off LIVE from folder while the block runs, after its recorded time, and fail one
    folder has no answer to, later each time if the page keeps asking (WAITS); a tab's page it has no answer to gets
    NOT_FOUND instead, and its URL goes in gaps. Yields the tally: {"served": n, "live": n, "requests": [...],
    "gaps": [...], "errors": [...], "strays": [...]}, errors holding what each handler that failed
    raised, the fake's included, what kept an answer from being sent (the local server only prints what stops one of its
    pages), a note for each tab that became the block's more than CLAIM s after it opened, and one when the replayed
    tabs were not all seen to close.

    Blocks of one process may overlap on one Chrome, whose cookies and storage they share, so no site that one opens in
    a tab may be a page's or a frame's in another's recording. Each answers its own tabs: those owns(the tab's DevTools
    target id) is true for, and those their pages open; without owns, every tab. A request in no tab goes to the first
    block whose recording has a page or frame on the site of the shared worker that sent it, or on its own where none is
    known. A request off LIVE that is no block's fails, and its URL is in the strays of every block then running; one on
    LIVE goes through, in no tally. What fails for no one block, such as a lost connection, is in the errors of each.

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
    UNTIMED where there are none, so a fake never sleeps. When one raises, its request fails at once and stays out
    of the tally's requests; what it raised goes to errors."""
    run = _Run(folder, fake, owns)
    with _sharing:
        replayer = _replayers.get(port)
        if replayer is None:
            replayer = _replayers[port] = _Replayer(port, run)
        elif replayer.lost:
            raise RuntimeError("the Chrome on port %d was lost while other runs replayed in it" % port)
        else:
            replayer.runs = [*replayer.runs, run]
    try:
        yield run.tally
    finally:
        with _sharing:
            if len(replayer.runs) > 1:
                try:
                    replayer.close(run)
                finally:
                    replayer.leave(run)
            else:
                del _replayers[port]
                replayer.stop()
