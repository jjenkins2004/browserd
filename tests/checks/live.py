"""The live checks but the queue's, on the throwaway Chrome: tabs, windows and the focus (--headed only),
chrome-devtools-mcp as each tab's process starts it, downloads, and what the recorder writes of a page after each step."""

import contextlib
import http.server
import json
import os
import re
import shutil
import tempfile
import threading
import time
import urllib.parse
from unittest import mock

from browser import server, system
from browser.chrome import cdp, chromes, downloads, opens
from browser.config import paths
from browser.protocol.ws import WebSocketError
from browser.records import recorder, settle
from browser.steps import plan, view
from browser.steps.runs import Runs
from browser.tabs.devtools import Devtools
from browser.tabs.tabs import Tabs
from browser.tabs.worker import PAGE_LINE, Workers, returned
from browser.queue_tools import session_tools
import popups
from harness import (EVENT_WAIT, SERVE_POLL, call, cannot_run, check, logged, open_session, refusal, remove_strays,
                     serving, uid)


def front_app():
    try:
        return system.front()
    except system.Unanswered:
        return None


def window_state(browser, target):
    return browser.call("Browser.getWindowForTarget", targetId=target)["bounds"].get("windowState")


def live(profile, state):
    said = refusal(lambda: cdp.require(profile))
    check("a Chrome of the checks' own, on a new folder, passes require", not said, said)
    check("the folder's owner is the process on its port", cdp.listener(profile.port) == cdp.owner(profile.folder))
    connect = lambda: cdp.Browser(profile)
    browser = connect()
    target = opens.tab(browser)
    try:
        attached = browser.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        browser.call("Page.enable", session=attached)
        browser.call("Page.navigate", session=attached, url="data:text/html,<title>cdp scratch</title>")
        said = refusal(lambda: browser.wait_for("Page.loadEventFired", session=attached, timeout=5))
        check("a tab's load is heard over the browser connection, not waited out", not said, said)
    finally:
        browser.call("Target.closeTarget", targetId=target)
        browser.close()
    said = refusal(lambda: cdp.check_folder(profile.folder))
    check("once a tab has loaded its profile, the folder lists only Default and still passes", not said, said)

    tabs, session = Tabs(state, cdp.Browser), open_session(state, "live", profile)
    before = front_app()
    tab, info = tabs.open(session, "data:text/html,<title>server scratch</title><h1>hi</h1>")
    try:
        check("a tab opens and reports its title", info.get("title") == "server scratch", repr(info.get("title")))
        check("opening a tab leaves the user's focus where it was", before is None or front_app() == before,
              "%s -> %s" % (before, front_app()))
        found, _ = tabs.list(session)
        check("the new tab is listed under its id", tab in [t for t, _ in found])
        browser = connect()
        try:
            browser.call("Runtime.evaluate", session=browser.call("Target.attachToTarget", targetId=tabs.target(session, tab),
                                                                  flatten=True)["sessionId"],
                         expression="window.open('data:text/html,<title>popped</title>')", userGesture=True)
        finally:
            browser.close()
        opener = tabs.target(session, tab)
        popped = [t for t, info in tabs.list(session)[0] if info.get("openerId") == opener]
        check("a popup the session's tab opened is listed as the session's", len(popped) == 1, repr(tabs.list(session)[0]))
        for extra in popped:
            tabs.close(session, extra)
    finally:
        tabs.close(session, tab)
    check("a closed tab is gone from the list", tab not in [t for t, _ in tabs.list(session)[0]])
    check("and its id is refused as closed", "is closed" in refusal(lambda: tabs.target(session, tab)))

    browser = connect()
    context = browser.call("Target.createBrowserContext")["browserContextId"]
    try:
        hidden = opens.window(browser, "about:blank", context)
        found, outside = tabs.list(session)
        check("an Incognito-like tab gets no id", hidden not in {info["targetId"] for _, info in found})
        check("and is counted as in another browser context", outside >= 1)
    finally:
        browser.call("Target.disposeBrowserContext", browserContextId=context)
        browser.close()


def windows_live(profile, state):
    tabs, session = Tabs(state, cdp.Browser), open_session(state, "windows", profile)
    before = front_app()
    tab, _ = tabs.open(session, "data:text/html,<title>window scratch</title>"
                                "<a id=link target=_blank href='data:text/html,<title>linked</title>'>link</a>")
    browser = cdp.Browser(profile)
    popped = []
    try:
        opener = tabs.target(session, tab)
        check("the first tab a session opens is in a minimized window",
              window_state(browser, opener) == "minimized", window_state(browser, opener))
        attached = browser.call("Target.attachToTarget", targetId=opener, flatten=True)["sessionId"]
        with popups.allowing():
            browser.call("Runtime.evaluate", session=attached, userGesture=True,
                         expression="window.open('data:text/html,<title>popped</title>', 'popped', 'popup,width=400')")
            time.sleep(opens.TAKE_WAIT + 0.5)
        with popups.allowing():
            browser.call("Runtime.evaluate", session=attached, userGesture=True,
                         expression="document.getElementById('link').click()")
            time.sleep(opens.TAKE_WAIT + 0.5)
        popped = [(t, info) for t, info in tabs.list(session)[0] if info.get("openerId") == opener]
        check("a tab or window a page opened is put back: its window minimized again and the user's focus where it was",
              len(popped) == 2 and {window_state(browser, info["targetId"]) for _, info in popped}
              | {window_state(browser, opener)} == {"minimized"} and (before is None or front_app() == before),
              repr([(info["url"], window_state(browser, info["targetId"])) for _, info in popped]))
    finally:
        browser.close()
        for extra, _ in popped:
            with contextlib.suppress(cdp.CdpError, WebSocketError, OSError):
                tabs.close(session, extra)
        tabs.close(session, tab)


# As a bot check does: Chrome formats a logged Error's stack only to serialize the console call for a CDP client that has
# sent Runtime.enable (measured: once with one, never without).
PROBE = ("<title>runtime probe</title><button onclick='clicks++'>Count</button><script>window.clicks = 0; "
         "window.formats = 0; Error.prepareStackTrace = () => { formats++; return 'Error'; }</script>")
LOGGED = ("async () => { formats = 0; console.debug(new Error()); await new Promise(done => setTimeout(done, 100)); "
          "return formats; }")


def runtime_live(profile, state):
    if cannot_run("runtime", "Runtime.enable"):
        return
    workdir = tempfile.mkdtemp(prefix="browser-runtime-")
    browser = cdp.Browser(profile)
    target = opens.tab(browser)
    try:
        attached = browser.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        browser.call("Page.enable", session=attached)
        browser.call("Page.navigate", session=attached, url="data:text/html," + urllib.parse.quote(PROBE))
        browser.wait_for("Page.loadEventFired", session=attached, timeout=5)
        formats, clicked, reloaded = {}, None, None
        for no_runtime_enable in (True, False):
            devtools = Devtools(os.path.join(workdir, "devtools.log"), profile.endpoint,
                                no_runtime_enable=no_runtime_enable)
            try:
                page = next(int(found.group(1)) for found in PAGE_LINE.finditer(devtools.text("list_pages", {}))
                            if "runtime probe" in found.group(2))
                formats[no_runtime_enable] = returned(devtools.text("evaluate_script", {"pageId": page,
                                                                                        "function": LOGGED}))
                if no_runtime_enable:
                    snapshot = devtools.text("take_snapshot", {"pageId": page})
                    devtools.text("click", {"pageId": page, "uid": uid(snapshot, "button", "Count")})
                    clicked = returned(devtools.text("evaluate_script", {"pageId": page, "function": "() => clicks"}))
                    devtools.text("navigate_page", {"pageId": page, "type": "reload"})
                    reloaded = returned(devtools.text("evaluate_script", {"pageId": page, "function": LOGGED}))
            finally:
                devtools.close()
    finally:
        browser.call("Target.closeTarget", targetId=target)
        browser.close()
        shutil.rmtree(workdir, ignore_errors=True)
    check("without no_runtime_enable, chrome-devtools-mcp has a page's console calls serialized, which bot checks see",
          (formats[False] or 0) > 0, repr(formats))
    check("with it, they are not", formats[True] == 0, repr(formats))
    check("and a step still clicks the page's elements and reads its own globals", clicked == 1, repr(clicked))
    check("and reads them in the new document after a reload, still unserialized", reloaded == 0, repr(reloaded))


def wait_live(profile, state):
    if cannot_run("wait", "no_wait"):
        return
    workdir = tempfile.mkdtemp(prefix="browser-wait-")
    pages = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Recorded)
    threading.Thread(target=pages.serve_forever, args=(SERVE_POLL,), daemon=True).start()
    base = "http://127.0.0.1:%d" % pages.server_address[1]
    browser = cdp.Browser(profile)
    target = opens.tab(browser)
    try:
        attached = browser.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        browser.call("Page.enable", session=attached)
        browser.call("Page.navigate", session=attached, url=base + "/busy")
        browser.wait_for("Page.loadEventFired", session=attached, timeout=5)
        took = {}  # no_wait to (seconds the click took, seconds navigate_page took)
        for no_wait in (True, False):
            devtools = Devtools(os.path.join(workdir, "devtools.log"), profile.endpoint, no_wait=no_wait)
            try:
                page = next(int(found.group(1)) for found in PAGE_LINE.finditer(devtools.text("list_pages", {}))
                            if base + "/busy" in found.group(2))
                snapshot = devtools.text("take_snapshot", {"pageId": page})
                began = time.time()
                devtools.text("click", {"pageId": page, "uid": uid(snapshot, "button", "Busy")})
                clicked_in = time.time() - began
                began = time.time()
                devtools.text("navigate_page", {"pageId": page, "url": base + "/held"})
                took[no_wait] = (clicked_in, time.time() - began)
                # Back to /busy, by whose url the next pass finds the tab.
                devtools.text("navigate_page", {"pageId": page, "url": base + "/busy"})
            finally:
                devtools.close()
    finally:
        browser.call("Target.closeTarget", targetId=target)
        browser.close()
        pages.shutdown()
        pages.server_close()
        shutil.rmtree(workdir, ignore_errors=True)
    check("without no_wait, a click waits until the page has stopped changing, and navigate_page until an image held "
          "%ss has loaded" % HELD, took[False][0] > 1.5 and took[False][1] >= HELD, repr(took))
    check("with it, a click returns once it has acted, and navigate_page at DOMContentLoaded",
          took[True][0] < took[False][0] - 1 and took[True][1] < took[False][1] - 1, repr(took))


class Attachments(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        name = self.path.split("/file/", 1)[1] if self.path.startswith("/file/") else None
        body = ("hello " + name).encode() if name else b"<title>downloads scratch</title><p>page"
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream" if name else "text/html")
        if name:
            self.send_header("Content-Disposition", 'attachment; filename="%s"' % name)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@mock.patch.object(downloads, "POLL", EVENT_WAIT)
def downloads_live(profile, state):
    workdir = tempfile.mkdtemp(prefix="browser-downloads-live-")
    files = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Attachments)
    threading.Thread(target=files.serve_forever, args=(SERVE_POLL,), daemon=True).start()
    base = "http://127.0.0.1:%d" % files.server_address[1]
    retry = downloads.RETRY
    # As the server has it: Chromes finds the running Chrome and starts its Folder.
    keeper = chromes.Chromes(workdir)
    keeper.adopt([profile])
    folder = keeper.downloads(profile)
    browser = cdp.Browser(profile)
    opened = []

    def begin(*names):
        target = opens.tab(browser, base + "/")
        opened.append(target)
        session = browser.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and browser.call("Runtime.evaluate", session, expression="document.readyState")[
                "result"].get("value") != "complete":
            time.sleep(0.02)
        browser.call("Runtime.evaluate", session, expression="""for (const name of %s) {
            const link = document.createElement('a'); link.href = '/file/' + name; link.download = name;
            document.body.append(link); link.click(); }""" % json.dumps(names))
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            held = [name for name in names if os.path.exists(os.path.join(folder.folder, name))]
            if len(held) == len(names):
                break
            time.sleep(0.02)
        return held

    try:
        check("Chromes.adopt starts a Folder for a Chrome already running, set before it returns, in "
              "downloads/<profile>", folder is not None and folder.ready(0) and folder.alive()
              and folder.folder == os.path.join(workdir, profile.name), repr(folder and folder.folder))
        # Asked of Chrome itself, or the checks below would pass on one that never asks where to save.
        settings = opens.tab(browser, "chrome://settings/downloads")
        opened.append(settings)
        session = browser.call("Target.attachToTarget", targetId=settings, flatten=True)["sessionId"]
        asks, deadline = None, time.monotonic() + 10
        while asks is None and time.monotonic() < deadline:
            answer = browser.call("Runtime.evaluate", session, awaitPromise=True, returnByValue=True, expression=(
                "new Promise(done => chrome.settingsPrivate ? chrome.settingsPrivate.getPref("
                "'download.prompt_for_download', pref => done(pref.value)) : done(null))"))
            asks = answer.get("result", {}).get("value")
            if asks is None:
                time.sleep(0.02)
        check("the throwaway Chrome asks where to save each file, as its profile says from its first start",
              asks is True, repr(asks))
        names = ["browserd-many-%d-%d.txt" % (os.getpid(), n) for n in range(3)]
        held = begin(*names)
        check("every file a page begins at once is saved in the profile's folder, with no Save As window though the "
              "profile asks where to save each file, and no \"download multiple files\" prompt holding back all but the "
              "first", held == names, repr(held))
        downloads.RETRY = 0.05
        folder._browser.close()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and folder.ready(0):
            time.sleep(0.02)  # until it hears its connection dropped
        again = folder.ready(5)
        name = "browserd-again-%d.txt" % os.getpid()
        held = begin(name)
        check("when the Folder's connection drops, it sets the folder again, and downloads still go there",
              again and held == [name], repr(held))
    finally:
        for target in opened:
            with contextlib.suppress(cdp.CdpError, WebSocketError, OSError):
                browser.call("Target.closeTarget", targetId=target)
        browser.close()
        folder.stop()
        folder.join(5)
        downloads.RETRY = retry
        remove_strays("browserd-many-", "browserd-again-")
        files.shutdown()
        files.server_close()
        shutil.rmtree(workdir, ignore_errors=True)


# PORT is the server's port, so a frame on localhost is on another site than its page on 127.0.0.1.
RECORDED = {
    "/fetch": ("<title>fetch</title><style>button { transition: opacity 0.3s } .busy { opacity: 0.5 }</style>"
               "<button onclick=\"this.classList.add('busy'); fetch('/data?q=secret').then(r => r.json())"
               ".then(items => "
               "setTimeout(() => { for (const item of items) { const li = document.createElement('li'); "
               "li.textContent = item; list.append(li); } }, 100))\">Load</button><ul id=list></ul>"),
    "/data": '["a", "b", "c", "d", "e"]',
    "/nav": ("<title>nav</title><p>hello</p><img src='/pixel.png?x=1'>"
             "<iframe src='http://localhost:PORT/frame'></iframe>"),
    "/frame": "<p>inside</p>",
    "/ticker": ("<title>ticker</title><span id=count>0</span><button>Nothing</button><script>let n = 0; "
                "setInterval(() => { count.firstChild.data = String(++n); }, 100);</script>"),
    "/opener": ("<title>opener</title><button onclick=\"window.open('/popup')\">Open</button>"
                "<a href='/popup' target=_blank>Link</a><button onclick=\"window.open()\">Blank</button>"
                "<button onclick=\"window.open('/hang')\">Hung</button>"),
    "/popup": "<title>popup</title>",
    "/dialog": "<title>dialog</title><button onclick=\"alert('hi')\">Alert</button>",
    "/probe": PROBE,
    "/slow": "<title>slow</title><button onclick=\"fetch('/hang')\">Hang</button>",
    "/streaming": "<title>streaming</title><button onclick=\"fetch('/stream')\">Stream</button>",
    "/link": "<title>link</title><a href='/frame'>Go</a>",
    "/workers": ("<title>workers</title><button onclick=\"const script = window.URL.createObjectURL(new Blob(['']));"
                 " new Worker(script); new SharedWorker(script); fetch('/popup')\">Start</button>"),
    "/leaving": ("<title>leaving</title><button onclick=\"fetch('/hang'); location.href = 'http://localhost:PORT/frame'\">"
                 "Leave</button>"),
    # Shown changes only what shows, two of its elements with no box of their own; Plumb only what shows nothing. Each
    # goes round a few elements, or it would count as churn.
    "/plumbing": ("<title>plumbing</title><p><span id=a>0</span> <span id=b style='display: contents'>0</span></p>"
                  "<select id=pick></select><div id=box>box</div>"
                  "<div hidden><span id=c>0</span><span id=d>0</span></div><script>"
                  "function every(each) { let n = 0; const tick = setInterval(() => { each(++n); "
                  "if (n === 30) clearInterval(tick); }, 30); }</script>"
                  "<button onclick=\"every((n) => { if (n % 3 === 2) pick.add(new Option(n)); "
                  "else (n % 3 ? a : b).textContent = n; })\">Shown</button>"
                  "<button onclick=\"every((n) => { (n % 2 ? c : d).textContent = n; box.dataset.tick = n; "
                  "const tag = document.createElement('script'); tag.type = 'text/plain'; document.body.append(tag); "
                  "if (n % 2) tag.remove(); })\">Plumb</button>"),
    # its animation runs on the page's scroll, so its duration is a percentage
    "/scrolled": ("<title>scrolled</title><style>@keyframes grow { to { width: 100px } } body { height: 3000px } "
                  ".bar { animation: grow linear; animation-timeline: scroll(root) }</style>"
                  "<button onclick=\"const bar = document.createElement('div'); bar.className = 'bar'; "
                  "document.body.append(bar)\">Grow</button>"),
    "/busy": ("<title>busy</title><p id=out></p><button onclick=\"let left = 40; const tick = setInterval(() => "
              "{ out.textContent = left; if (!--left) clearInterval(tick); }, 50)\">Busy</button>"),
    "/held": "<title>held</title><img src='/hang'>",
}
HELD = 3.0  # seconds
POPUP_HELD = 0.6  # seconds, so a wait that follows /popup's tab is told from one that does not


class Recorded(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            self._answer(urllib.parse.urlsplit(self.path).path)
        except (BrokenPipeError, ConnectionResetError):
            pass  # the page went on before /hang or /stream answered

    def _answer(self, path):
        if path == "/hang":
            time.sleep(HELD)
        if path == "/popup":
            time.sleep(POPUP_HELD)
        if path == "/stream":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            for _ in range(int(HELD * 10)):
                self.wfile.write(b"x" * 100)
                self.wfile.flush()
                time.sleep(0.1)
            return
        body = RECORDED.get(path, "").replace("PORT", self.headers.get("Host", "").rpartition(":")[2]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json" if path == "/data" else "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


@mock.patch.object(recorder, "AFTER", 1.0)
@mock.patch.object(settle, "CAP", 1500)
@mock.patch.object(paths, "RUN", paths.RUN)  # only so it is put back
def recorder_live(profile, state):
    if cannot_run("recorder"):
        return
    workdir = tempfile.mkdtemp(prefix="browser-recorder-")
    pages = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Recorded)
    threading.Thread(target=pages.serve_forever, args=(SERVE_POLL,), daemon=True).start()
    base = "http://127.0.0.1:%d" % pages.server_address[1]
    devtools = Devtools(os.path.join(workdir, "tools.log"))
    try:
        allowed = plan.chrome_tools(devtools)
    finally:
        devtools.close()
    tabs, workers = Tabs(state, cdp.Browser), Workers(workdir)
    root = paths.RUN = os.path.join(workdir, "records")
    httpd = serving(session_tools(state, tabs, workers, allowed, Runs()), server.NAME)
    try:
        session = call(httpd, "session_start", profile=profile.name, label="recorder live")[0].split()[1].rstrip(",")
        mine = state.session(session)
        tab = call(httpd, "tab_open", session=session, url=base + "/fetch")[0].split()[0]

        def queue(*given):  # each call's recordings closed by time before the next call's first step
            answer = call(httpd, "queue", session=session, tab=tab, steps=list(given))
            time.sleep(recorder.AFTER + 0.5)
            return answer

        queue({"tool": "click", "name": "Load"})
        queue({"tool": "navigate_page", "url": base + "/nav"})
        queue({"tool": "navigate_page", "url": base + "/ticker"}, {"tool": "click", "name": "Nothing"},
              {"tool": "expect", "text": "2", "timeout": 5})
        queue({"tool": "navigate_page", "url": base + "/opener"}, {"tool": "click", "name": "Open"})
        opener = tabs.target(mine, tab)
        popped = [t for t, info in tabs.list(mine)[0] if info.get("openerId") == opener]
        queue({"tool": "navigate_page", "url": base + "/dialog"}, {"tool": "click", "name": "Alert"},
              {"tool": "handle_dialog", "action": "accept"})
        probed = queue({"tool": "navigate_page", "url": base + "/probe"}, {"tool": "click", "name": "Count"},
                       {"tool": "evaluate_script", "function": LOGGED})
        hung = queue({"tool": "navigate_page", "url": base + "/slow"}, {"tool": "click", "name": "Hang"})
        streamed = queue({"tool": "navigate_page", "url": base + "/streaming"}, {"tool": "click", "name": "Stream"})
        linked = queue({"tool": "navigate_page", "url": base + "/link"}, {"tool": "click", "name": "Go"})
        loaded = queue({"tool": "navigate_page", "url": base + "/fetch"},
                       {"tool": "click", "name": "Load", "includeSnapshot": True})
        grown = queue({"tool": "navigate_page", "url": base + "/scrolled"}, {"tool": "click", "name": "Grow"})
        blank = queue({"tool": "navigate_page", "url": base + "/opener"}, {"tool": "click", "name": "Link"})
        empty = queue({"tool": "navigate_page", "url": base + "/opener"}, {"tool": "click", "name": "Blank"})
        queue({"tool": "navigate_page", "url": base + "/opener"}, {"tool": "click", "name": "Hung"})
        queue({"tool": "navigate_page", "url": base + "/plumbing"}, {"tool": "click", "name": "Shown"})
        queue({"tool": "navigate_page", "url": base + "/plumbing"}, {"tool": "click", "name": "Plumb"})
        queue({"tool": "navigate_page", "url": base + "/workers"}, {"tool": "click", "name": "Start"})
        queue({"tool": "navigate_page", "url": base + "/leaving"}, {"tool": "click", "name": "Leave"})
        queue({"tool": "press_key", "key": "Shift"})
        opened = [t for t, info in tabs.list(mine)[0] if info.get("openerId") == opener]
        call(httpd, "tab_close", session=session, tabs=[tab] + opened)  # stops the recorder, which writes what it holds
        lines = [line for line in logged(root, mine) if line.get("tab") == tab]
        step = {(line["call"], line["step"]): line for line in lines if line["event"] == "step"}
        port = pages.server_address[1]

        clicked = step[1, 1]["page"]
        columns = clicked.get("columns", {})
        fetched = [row for row in clicked.get("requests", []) if row[0] == "Fetch"]
        rows = [row for group in clicked.get("changes", []) for row in group.get("elements", [])]
        check("a click's line holds the request it made, cut to host and path, with its times and status",
              len(fetched) == 1 and fetched[0][2] == "127.0.0.1:%d/data" % port and fetched[0][6] == 200
              and 0 <= fetched[0][4] <= fetched[0][7] and "secret" not in json.dumps(step[1, 1]), repr(clicked))
        check("and the elements the page then added, and the transition that started",
              [row[1:3] for row in rows if row[1] == "li"] == [["li", "added"]] * 5
              and [row[2:4] for row in clicked.get("animations", [])] == [["button", "transition"]]
              and columns.get("elements", [])[:3] == ["id", "tag", "how"], repr(clicked))
        check("its recording ran AFTER past the step's end, and its line is a few KB",
              clicked["by"] == "time" and len(json.dumps(clicked)) < 4000, repr(len(json.dumps(clicked))))
        waited = clicked.get("wait", {})
        transition = clicked.get("animations", [[0] * 6])[0]
        check("the click waited until the page settled: past the reply, the items it then added, and the transition",
              waited.get("by") == "quiet" and fetched and waited["end"] >= fetched[0][7] + 100
              and waited["end"] >= transition[4] + transition[5] and step[1, 1]["took"] * 1000 >= waited["end"],
              repr((waited, step[1, 1]["took"])))

        navigated = step[2, 1]["page"]
        main = [each for each in navigated.get("navigations", []) if each["frame"] == 0]
        framed = [each for each in navigated.get("frames", []) if each.get("cross")]
        # A document the wait read before it changed has a group with no elements.
        built = [row for group in navigated.get("changes", []) if group["frame"] == 0
                 for row in group.get("elements", []) if row[1] == "html"]
        check("a navigation's line holds its times in order, its status, its requests and its cross-site frame",
              len(main) == 1 and main[0]["url"] == "127.0.0.1:%d/nav" % port and main[0]["status"] == 200
              and main[0]["start"] <= main[0]["commit"] <= main[0]["dom"] <= main[0]["load"]
              and {row[0] for row in navigated["requests"]} >= {"Document", "Image"}
              and [each["url"] for each in framed] == ["localhost:%d/frame" % port], repr(navigated))
        check("and the new document's parse, as one row for its html element, under 30 KB",
              len(built) == 1 and built[0][2] == "added" and len(json.dumps(navigated)) < 30000, repr(navigated))

        ticked = step[3, 2]["page"]
        ticks = [row for group in ticked.get("changes", []) for row in group.get("elements", []) if row[1] == "span"]
        gaps = ticks[0][8] if ticks else None
        check("a read-only step does not end a recording: a ticker's every change while it ran, about 100 ms apart",
              ticked["by"] == "time" and ticked["until"] >= 1000 and "page" not in step[3, 3]
              and len(ticks) == 1 and ticks[0][7] >= 8 and gaps is not None and 80 <= gaps[1] <= 120, repr(ticked))

        check("a click that opens a tab names it, its time and its opener's frame",
              len(popped) == 1 and [(each["url"], each["frame"]) for each in step[4, 2]["page"].get("tabs", [])]
              == [("127.0.0.1:%d/popup" % port, 0)] and step[4, 2]["page"]["tabs"][0]["at"] >= 0,
              repr((popped, step[4, 2]["page"])))
        dialogs = step[5, 2]["page"].get("dialogs", [])
        check("a click that opens a dialog names it, and when it opened and closed",
              [each["type"] for each in dialogs] == ["alert"] and 0 <= dialogs[0]["opened"] <= dialogs[0]["closed"],
              repr(step[5, 2]["page"]))
        check("a new tab and a dialog are reported after the wait, which a dialog ends",
              "\n--- after this step: the page opened a new tab" in step[4, 2]["reply"]
              and step[5, 2]["page"].get("wait", {}).get("by") == "dialog", repr((step[4, 2], step[5, 2])))
        check("a request with no response holds the wait to the cap, and the report says what still held it",
              step[7, 2]["page"].get("wait", {}).get("by") == "cap"
              and "\n--- browserd stopped waiting 1s after this step, with the page still busy (1 requests open)"
              in hung[0] and step[7, 2]["took"] < HELD, repr((step[7, 2], hung[0])))
        check("a request whose response is still coming lets the wait go at its response",
              step[8, 2]["page"].get("wait", {}).get("by") == "quiet" and "still busy" not in streamed[0]
              and step[8, 2]["took"] < settle.CAP / 1000, repr((step[8, 2], streamed[0])))
        check("a link's click waits for the next page, which the report names",
              "Page navigated to %s/frame." % base in linked[0]
              and step[9, 2]["page"].get("wait", {}).get("by") == "quiet", repr((step[9, 2], linked[0])))
        check("an includeSnapshot's snapshot is taken once the page has settled: it shows the items the click added",
              re.search(r'StaticText "a"|"a b c d e"|StaticText "e"', loaded[0].partition(view.SNAPSHOT)[2]) is not None,
              loaded[0])
        scrolled = step[11, 2]["page"]
        check("a scroll-driven animation, whose duration is a percentage, has no duration, and the wait still settles",
              [row[3] for row in scrolled.get("animations", [])] == ["animation"]
              and [row[5] for row in scrolled["animations"]] == [None]
              and scrolled.get("wait", {}).get("by") == "quiet" and "could not wait" not in grown[0],
              repr((scrolled, grown[0])))
        waits = [step[call_at, 2]["page"].get("wait", {}) for call_at in (4, 12)]
        check("a click that opens a tab, by window.open or a target=_blank link, waits until that tab's page has loaded",
              all(each.get("by") == "quiet" and each.get("end", 0) >= POPUP_HELD * 1000 for each in waits)
              and "\n--- after this step: the page opened a new tab" in blank[0], repr((waits, blank[0])))
        check("and one opened with no url, which stays empty, holds the wait no longer than the page's own",
              step[13, 2]["page"].get("wait", {}).get("by") == "quiet", repr((step[13, 2], empty[0])))
        check("and one whose page does not commit before the cap stops the wait there",
              step[14, 2]["page"].get("wait", {}).get("by") == "cap" and step[14, 2]["took"] < HELD, repr(step[14, 2]))
        shown, plumbed = (step[call_at, 2]["page"].get("wait", {}) for call_at in (15, 16))
        check("changes that show on the page hold the wait; the same pace of changes that show nothing does not",
              shown.get("by") in ("quiet", "cap") and shown["end"] - shown["acted"] >= 800
              and plumbed.get("by") == "quiet" and plumbed["end"] - plumbed["acted"] < 300, repr((shown, plumbed)))
        columns = step[16, 2]["page"].get("columns", {}).get("elements", [])
        unshown = {row[1]: row[columns.index("unshown")] for group in step[16, 2]["page"].get("changes", [])
                   for row in group.get("elements", []) if len(row) > columns.index("unshown")}
        check("and the step's record counts, per element, the changes that showed nothing",
              unshown.get("div", 0) >= 20 and unshown.get("body", 0) >= 20, repr(step[16, 2]["page"].get("changes")))

        started = step[17, 2]["page"]
        check("web workers' own scripts, whose responses the tab never hears, hold no wait; a request beside them does",
              [row[0] for row in started.get("requests", [])].count("Script") == 2
              and started.get("wait", {}).get("by") == "quiet" and started["wait"]["end"] >= POPUP_HELD * 1000,
              repr(started))

        left, later = step[18, 2]["page"], step[19, 1]["page"]
        asked = [row for row in left.get("requests", []) if row[0] == "Fetch"]
        check("a request the page leaves behind as a click replaces it holds no wait, and ends with it",
              left.get("wait", {}).get("by") == "quiet" and len(asked) == 1 and asked[0][7] is not None
              and asked[0][8] == recorder.UNFOLLOWED, repr(left))
        check("and the next step's line lists nothing as still open", not later.get("requests")
              and not later.get("navigations"), repr((later.get("requests"), later.get("navigations"))))

        order = {}
        for line in lines:
            order.setdefault(line["call"], []).append(line["event"] if line["event"] != "step" else line["step"])
        check("each call's lines stay in order though its step lines wait for their recordings",
              order == {1: ["asked", 1, "answered"], 2: ["asked", 1, "answered"], 3: ["asked", 1, 2, 3, "answered"],
                        4: ["asked", 1, 2, "answered"], 5: ["asked", 1, 2, 3, "answered"],
                        6: ["asked", 1, 2, 3, "answered"], 7: ["asked", 1, 2, "answered"],
                        8: ["asked", 1, 2, "answered"], 9: ["asked", 1, 2, "answered"],
                        10: ["asked", 1, 2, "answered"], 11: ["asked", 1, 2, "answered"],
                        12: ["asked", 1, 2, "answered"], 13: ["asked", 1, 2, "answered"],
                        14: ["asked", 1, 2, "answered"], 15: ["asked", 1, 2, "answered"],
                        16: ["asked", 1, 2, "answered"], 17: ["asked", 1, 2, "answered"],
                        18: ["asked", 1, 2, "answered"], 19: ["asked", 1, "answered"]}, repr(order))
        check("the page sees no Runtime.enable with the recorder on its tab: its console calls are not serialized",
              returned(probed[0]) == 0, probed[0][-300:])
    finally:
        workers.stop_all()
        httpd.shutdown()
        httpd.server_close()
        pages.shutdown()
        pages.server_close()
        shutil.rmtree(workdir, ignore_errors=True)


LIVE = (live, windows_live, runtime_live, downloads_live, recorder_live, wait_live)
