"""Record the sites a task visits, live, and replay them on every later run of it, inside a Chrome over its DevTools
port, so every tool's run of a task sees the same frozen web, loading at the pace it loaded live. watching.py catches
the requests with DevTools' Fetch domain.

    with recording(port, folder) as tally:     a live run; each response a tab off LIVE gets is kept in folder, with
                                               how long it took to arrive
    with replaying(port, answers) as tally:    a counted run; each request of a tab off LIVE gets, after its recorded
                                               time, what answers has for it; one it has nothing for fails, but
                                               a tab's page gets answers.not_found

Either's tally holds "requests", every http(s) request a tab made while the block ran, in order: {"method", "url",
"post", "type", "answer"}. post is the body as text, None when there is none and incomplete where it is binary, such as
an uploaded file; type is DevTools' resource type (Document, Script, XHR, which fetch() calls are too, Fetch, which is
a prefetch, ...); answer is "live" (a request let through to the real site, its post left out), or else "recorded" in
recording and what answers says of it in replaying.

A tab's page on watching.LIVE (Google Docs, Gmail, Calendar, Drive, Outlook) is left alone: every request of it, its
frames' and its workers' goes to the real site. A request that is not http(s) (file://, chrome-extension://) is never
caught. A replay lets every request of an extension's own pages and workers through, in no tally. The rest of a tab's
requests are recorded or replayed, its ads and CDN files with them.

Recording asks for each response's body and keeps the times from request to first and to last byte. Replay holds each
answer for the time its entry says. A tab's page is the exception, as a page fetches the files its HTML names while the
HTML streams in, and Fetch.fulfillRequest gives a body only whole: its request is sent on, unseen by the page
(Fetch.continueRequest's url), to a local server that sends the headers at the time to first byte and the body in even
pieces up to the time to last byte. Chrome reads 'self' in the page's Content-Security-Policy as that server's origin,
so the server adds the page's own beside it; an iframe's page comes whole, since one served from the local server would
fail its parent's same-origin checks. Chrome keeps Set-Cookie out of the headers Fetch shows, so no recorded response
sets a cookie; a page's own script still sets its cookies.

A Chrome that replays may have the network and be signed in to the sites it replays, as a live task's is, so nothing of
a replayed page may reach the real site; watching.py closes off what never passes through Fetch. Before a replay lets
go of Fetch it closes every tab and fails every request it took that is still paused, which Chrome would send on. Three
gaps are left. A tab that does not close (pages.blank) sends its requests to the real site, and the tally's errors say
so. An interrupt (Ctrl-C) while the tabs close lets what they send last through. And when a tab goes from a replayed
page to one on LIVE, a GET the old page sends while it is left goes out, as nothing in it tells the two pages apart; its
POSTs are caught.

A recording's folder holds entries.jsonl (one line per response, in the order they came), bodies/<sha1> and clock.json.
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

from chrome import pages, watching
from chrome.devtools import LOST

# The response headers that describe a body as the network sent it, not the decoded body kept here.
DROPPED = {"content-encoding", "content-length", "transfer-encoding"}
PIECE = 16384  # bytes of a streamed document sent at a time


def _request(p):
    request = p["request"]
    post = request.get("postData")
    # postData leaves out the bytes that are no UTF-8, so a gzipped body (YouTube's API) is read from its raw bytes.
    raw = b"".join(base64.b64decode(part.get("bytes", "")) for part in request.get("postDataEntries", []))
    if raw.startswith(b"\x1f\x8b\x08"):
        # A decompressobj also reads a gzip cut short, such as the first piece of an upload.
        post = zlib.decompressobj(zlib.MAX_WBITS | 16).decompress(raw).decode("utf-8", "replace")
    return {"method": request["method"], "url": request["url"], "post": post, "type": p["resourceType"]}


# What it keeps in folder comes after what that holds already. A tally with errors means that requests were left
# hanging.
@contextlib.contextmanager
def recording(port, folder):
    (folder / "bodies").mkdir(parents=True, exist_ok=True)
    clock = folder / "clock.json"
    if not clock.exists():
        clock.write_text(json.dumps({"anchor": int(time.time() * 1000)}) + "\n", encoding="utf-8")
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
        with watching.watching(port, tabs, watching.script(folder), paused, tally["errors"].append):
            yield tally
    finally:
        entries.close()


class _PageServer:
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
    def __init__(self, answers, server):
        self.tabs = watching.Tabs()
        self._answers, self._server = answers, server
        self._taken = []  # the requestId of every request off LIVE
        self._due = []  # (when, n, requestId, entry): answers waiting out their time, entry None for a miss
        self._order = itertools.count()
        self._wake = threading.Condition()
        self._running = True
        self._builds = {}

    def _answer_at(self, chrome, when, request_id, entry):
        with self._wake:
            if self._running:
                heapq.heappush(self._due, (when, next(self._order), request_id, entry))
                self._wake.notify()
                return
        chrome.post("Fetch.failRequest", requestId=request_id, errorReason="Aborted")

    def paused(self, chrome, p):
        try:
            self._answer(chrome, p)
        except Exception as exc:
            # Left paused, it would go to the real site once the replay ends.
            chrome.post("Fetch.failRequest", requestId=p["requestId"], errorReason="Aborted")
            self._answers.tally["errors"].append("paused: %s: %s" % (type(exc).__name__, exc))

    def _answer(self, chrome, p):
        answers, start, request, frame = self._answers, time.monotonic(), _request(p), p.get("frameId")
        if self.tabs.extension(frame):  # no page's: it reaches the extension's service, as in any Chrome, in no tally
            chrome.post("Fetch.continueRequest", requestId=p["requestId"])
            return
        if self.tabs.live(p):
            answers.tally["live"] += 1
            answers.tally["requests"].append({**request, "post": None, "answer": "live"})
            chrome.post("Fetch.continueRequest", requestId=p["requestId"])
            return
        self._taken.append(p["requestId"])
        page = request["type"] == "Document" and self.tabs.top(frame)
        entry = answers.answer(request, self._builds.get(frame))
        if entry is None and page:  # where any other request fails: a failed page looks like a site that is down
            entry = answers.not_found(request)
        if entry and page and entry.get("body"):
            body = answers.content(entry)
            self._builds[frame] = answers.build_of(body)
            chrome.post("Fetch.continueRequest", requestId=p["requestId"],
                        url=self._server.add(p["requestId"], entry, body, start))
        else:
            when = start + entry["ms"] / 1000 if entry else answers.fails_at(request, start)
            self._answer_at(chrome, when, p["requestId"], entry)

    def deliver(self, chrome):
        while True:
            with self._wake:
                while self._running and (not self._due or self._due[0][0] > time.monotonic()):
                    self._wake.wait(self._due[0][0] - time.monotonic() if self._due else None)
                if not self._running:
                    return
                _, _, request_id, entry = heapq.heappop(self._due)
            try:
                if entry is None:
                    chrome.post("Fetch.failRequest", requestId=request_id, errorReason="ConnectionRefused")
                    continue
                params = {"requestId": request_id, "responseCode": entry["status"], "responseHeaders": entry["headers"],
                          # Chrome refuses a status it knows no phrase for, such as 520, unless given one.
                          "responsePhrase": http.client.responses.get(entry["status"], "-")}
                if entry.get("body"):
                    params["body"] = base64.b64encode(self._answers.content(entry)).decode("ascii")
                chrome.post("Fetch.fulfillRequest", **params)  # one the page gave up on meanwhile errs, unread
            except Exception as exc:  # such as a body file gone or a fake's header in bytes; the other answers still go
                self._answers.tally["errors"].append("deliver: %s: %s" % (type(exc).__name__, exc))
                chrome.post("Fetch.failRequest", requestId=request_id, errorReason="Aborted")

    def stop(self, chrome):
        with self._wake:
            self._running = False  # each request caught from here on fails
            self._wake.notify()
        with contextlib.suppress(OSError):
            for request_id in list(self._taken):  # Chrome refuses it for one answered already, unread
                chrome.post("Fetch.failRequest", requestId=request_id, errorReason="Aborted")


# answers is the driver's matching.ReplayedRun. Its tally's errors hold what each handler that failed raised, what kept
# an answer from being sent (the local server only prints what stops one of its pages), a lost connection, which lost()
# is told of too, and a tab that did not close at the end.
@contextlib.contextmanager
def replaying(port, answers, lost=lambda: None):
    errors = answers.tally["errors"]

    def failed(text):
        errors.append(text)
        if text == LOST:
            lost()

    with contextlib.closing(_PageServer()) as server:
        replayer = _Replayer(answers, server)
        with watching.watching(port, replayer.tabs, answers.script, replayer.paused, failed) as chrome:
            deliverer = threading.Thread(target=replayer.deliver, args=(chrome,), daemon=True)
            deliverer.start()
            try:
                yield answers.tally
            finally:
                try:
                    pages.blank(port)
                    time.sleep(0.5)  # the beacons the pages sent as they closed come after that
                except (OSError, RuntimeError) as exc:
                    errors.append("a replayed tab may still be open and reach the real site: %s" % exc)
                finally:
                    replayer.stop(chrome)
                    deliverer.join(timeout=5)
