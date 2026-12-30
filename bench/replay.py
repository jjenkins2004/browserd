"""Record the sites a task visits, live, and replay them on every later run of it, inside the profile's Chrome over
its DevTools port, so each arm's run of a task sees the same frozen web, loading at the pace it loaded live. watching.py
catches the requests with DevTools' Fetch domain, through connection.py, and matching.py finds each one's answer.

    with recording(port, folder) as tally:    a live run; each response a tab off LIVE gets is kept in folder, with
                                              how long it took to arrive
    with replaying(port, folder) as tally:    a counted run; each request of a tab off LIVE is answered from folder
                                              after its recorded time, and one not there fails, or gets
                                              matching.NOT_FOUND where it asks for a tab's page; given a fake, such as
                                              a store's cart, each is offered to it first. Several may share a Chrome,
                                              each answering its own tabs

Either's tally holds "requests", every http(s) request a tab made while the block ran, in order: {"method", "url",
"post", "type", "answer"}. post is the body as text, None when there is none and incomplete where it is binary, such as
an uploaded file; type is DevTools' resource type (Document, Script, XHR, which fetch() calls are too, Fetch, which is
a prefetch, ...); answer is "live" (a request let through to the real site, its post left out), or else "recorded" in
recording and "served" (from folder), "missed" (failed, or given NOT_FOUND) or "fake" in replaying. A replay's tally
also holds "gaps", the URL of each tab's page that got NOT_FOUND.

A tab's page on watching.LIVE (Google Docs, Gmail, Calendar, Drive, Outlook) is left alone: every request of it, its
frames' and its workers' goes to the real site. A request that is not http(s) (file://, chrome-extension://) is never
caught. A replay lets every request of an extension's own pages and workers through, in no tally. The rest of a tab's
requests are recorded or replayed, its ads and CDN files with them.

Recording asks for each response's body and keeps the times from request to first and to last byte. Replay holds each
answer for the median of the times to last byte its URL took across the folder's recordings: a task recorded a few times
answers at a typical pace, not at one run's cold server cache or slow moment. A tab's page is the exception, as a page
fetches the files its HTML names while the HTML streams in, and Fetch.fulfillRequest gives a body only whole: its
request is sent on, unseen by the page (Fetch.continueRequest's url), to a local server that sends the recorded headers
at the median time to first byte and the body in even pieces up to the median time to last byte. Chrome reads 'self' in
the page's Content-Security-Policy as that server's origin, so the server adds the page's own beside it; an iframe's
page comes whole, since one served from the local server would fail its parent's same-origin checks. Chrome keeps
Set-Cookie out of the headers Fetch shows, so no recorded response sets a cookie; a page's own script still sets its
cookies. Where runs share the Chrome, each with its recording's clock, a new tab is held until its run is known, up to
CLAIM s; one still unknown then gets no watching.SCRIPT, and the tally's errors say so if a run takes it later.

A replay may run in a Chrome signed in to the sites it replays, so nothing of a replayed page may reach the real site;
watching.py closes off what never passes through Fetch. Before a replay lets go of Fetch it closes its tabs that still
show a replayed page and fails every request it took that is still paused, which Chrome would send on. Three gaps are
left. A tab still open 30 s after the last run there began closing its tabs sends its requests to the real site, and the
tally's errors say so. An interrupt (Ctrl-C) while the tabs close lets what they send last through. And when a tab goes
from a replayed page to one on LIVE, a GET the old page sends while it is left goes out, as nothing in it tells the two
pages apart; its POSTs are caught.

The folder holds entries.jsonl (one line per response, in the order they came), bodies/<sha1> and clock.json.
Recordings of real sites hold their content and stay in the data folder, never the repo.
"""

import base64
import contextlib
import hashlib
import heapq
import http.client
import http.server
import itertools
import json
import math
import threading
import time
import urllib.parse
import zlib

import matching
import watching
from browser.protocol.ws import WebSocketError

# The response headers that describe a body as the network sent it, not the decoded body kept here.
DROPPED = {"content-encoding", "content-length", "transfer-encoding"}
PIECE = 16384  # bytes of a streamed document sent at a time
CLAIM = 2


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


@contextlib.contextmanager
def recording(port, folder):
    """Keep in folder every response a tab off LIVE gets while the block runs, after what it holds already. Yields the
    tally: {"recorded": n, "requests": [...], "errors": [...]}, a run with errors having left requests hanging."""
    (folder / "bodies").mkdir(parents=True, exist_ok=True)
    clock = folder / "clock.json"
    if not clock.exists():
        clock.write_text(json.dumps({"anchor": int(time.time() * 1000)}) + "\n")
    tabs = watching.Tabs()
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
        script = watching.script(folder)
        with watching.watching(port, tabs, lambda info: script, paused, tally["errors"].append):
            yield tally
    finally:
        entries.close()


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
        self._tabs = watching.Tabs()
        with contextlib.ExitStack() as opened:
            self._pages = _PageServer()
            opened.callback(self._pages.close)
            self._chrome = opened.enter_context(
                watching.watching(port, self._tabs, self._script_of, self._paused, self._failed))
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
        return next((run for run in self.runs if watching.site(url) in run.sites), None)

    def _script_of(self, info):
        target = info["targetId"]
        run = self._run_of(target)
        if info["type"] in watching.WORKERS:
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
            self._builds[frame] = matching.build_of(body)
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
    folder has no answer to, later each time if the page keeps asking (matching.WAITS); a tab's page it has no answer to
    gets matching.NOT_FOUND instead, and its URL goes in gaps. Yields the tally: {"served": n, "live": n,
    "requests": [...], "gaps": [...], "errors": [...], "strays": [...]}, errors holding what each handler that failed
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
    matching.UNTIMED where there are none, so a fake never sleeps. When one raises, its request fails at once and stays
    out of the tally's requests; what it raised goes to errors."""
    run = matching.ReplayedRun(folder, fake, owns)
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
