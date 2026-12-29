"""What a recording and a replay (replay.py) both do to a Chrome: catch every request its tabs make, know which tab each
is from, and give the pages the SCRIPT that has them ask for and show the same each time.

Both catch requests with the Fetch domain of the browser itself, so each request of every tab, frame and worker reaches
them before it starts, a tab's first included when it opens straight onto its URL. Both also attach to every page and
worker as Chrome makes it, before it runs (Target.setAutoAttach), to learn which tab each frame is in and to give every
one off LIVE the same SCRIPT: a clock that starts at the recording's time, a seeded Math.random and a refusal of the
visitor's location, so a page asks for what it asked for when recorded and shows what it showed.

Requests that never pass through Fetch would reach the real site, so they are closed off, in recording too, so that a
page is recorded as it will be replayed:
SCRIPT makes WebSockets that never connect, takes WebTransport, service workers and FedCM sign-in away and leaves
WebRTC no way to a peer, and Chrome's "Preload pages" setting is off while watching()'s block runs, since a page's
speculation rules load pages out of Fetch's sight. A service worker installed earlier is bypassed.
"""

import contextlib
import json
import re
import urllib.parse

import connection
from browser.protocol.ws import WebSocketError

# Hosts whose tabs run live: the apps the tasks change in the test accounts, their sign-in pages, and sheets.new,
# Google's address that opens a new sheet in Docs.
LIVE = re.compile(r"^(docs|mail|calendar|drive|accounts)\.google\.com$|^sheets\.new$"
                  r"|^outlook\.(live|office)\.com$|^login\.(live|microsoftonline)\.com$")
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


def _host(url):
    return urllib.parse.urlsplit(url.removeprefix("blob:")).hostname or ""


def _live(url):
    return bool(LIVE.match(_host(url)))


def site(url):
    # All of co.uk counts as one site: that only makes more sites look shared.
    return ".".join(_host(url).split(".")[-2:])

PRELOAD = """(async () => {
  const name = 'net.network_prediction_options', {value} = await chrome.settingsPrivate.getPref(name);
  await chrome.settingsPrivate.setPref(name, %d);
  return value;
})()"""


class Tabs:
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


def script(folder):
    return SCRIPT % {"live": "/" + LIVE.pattern.replace("/", "\\/") + "/",
                     "anchor": json.loads((folder / "clock.json").read_text())["anchor"]}


def _preload(port, value):
    """Set the "Preload pages" setting of the Chrome on port (2 is off), from a tab of its own that it closes, and
    return what it was."""
    with contextlib.closing(connection.Chrome(port, {})) as chrome:  # not watching()'s, which gives a tab SCRIPT
        tab = chrome.call("Target.createTarget", url="about:blank", background=True)["targetId"]
        session = chrome.call("Target.attachToTarget", targetId=tab, flatten=True)["sessionId"]
        # Not a settings page itself: its script writes this setting as it loads.
        chrome.call("Page.navigate", session, url="chrome://settings/strings.m.js")
        was = chrome.call("Runtime.evaluate", session, awaitPromise=True, returnByValue=True,
                          expression=PRELOAD % value)["result"]["value"]
        chrome.call("Target.closeTarget", targetId=tab)
        return was


@contextlib.contextmanager
def watching(port, tabs, script_of, paused, failed):
    """A connection to the Chrome on port that keeps tabs, a Tabs, gives every page and worker off LIVE the SCRIPT that
    script_of(info) returns for its target's info (None: it gets none), and hands paused(chrome, params) each
    Fetch.requestPaused (a request before it starts, or its response when asked for), until the block ends. failed is
    connection.Chrome's."""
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
    chrome = connection.Chrome(port, {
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
