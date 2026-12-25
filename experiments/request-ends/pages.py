"""What does browserd still wait for and follow once the page, frame or tab that sent a request is gone? Each way to go,
and a few that only look like it, on local pages in a headless throwaway Chrome, 1 to 2 minutes: python3 pages.py"""
import collections
import contextlib
import http.server
import signal
import sys
import threading
import time
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parent / "adaptive-wait" / "live")]
import record
from browser.chrome import cdp
from browser.records import recorder

PORT = 9466
LOADED = 0.5
ASKED = 3
AFTER = 0.5
DELAYS = {"/hang": 8, "/slow": 1}  # /hang has to outlast the wait's 5 s, or its answer would end the wait
HOSTS = "<script>HOME = 'http://127.0.0.1:' + location.port; OTHER = 'http://localhost:' + location.port</script>"
PAGES = {path: "<!doctype html>" + HOSTS + body for path, body in {
    "/start": "start",
    "/next": "next",
    "/slow": "slow",
    "/form": "<form id=f method=post action=/slow></form>",
    # A query of its own, or the wait would skip the request as a repeat of the first.
    "/parting": "<script>onbeforeunload = () => { fetch('/hang?parting') }</script>",
    # The recorder reaches another site's frame only after it has loaded, and would not hear a request sent before.
    "/asks": "<script>setTimeout(() => fetch('/hang'), 700)</script>",
    "/empty": "<iframe id=f></iframe>",
    "/frame": "<iframe id=f src=/asks></iframe>",
    "/far": "<iframe id=f></iframe><script>f.src = OTHER + '/asks'</script>",
    "/middle": "<iframe src=/asks></iframe><iframe id=a></iframe><iframe id=b></iframe>"
               "<script>a.src = HOME + '/asks'; setTimeout(() => b.src = '/hang?document', 700)</script>",
    "/nested": "<iframe id=f src=/middle></iframe>",
    "/far-nested": "<iframe id=f></iframe><script>f.src = OTHER + '/middle'</script>",
}.items()}
FETCH = "fetch('/hang')"


class Case(NamedTuple):
    name: str
    pages: str
    ask: str
    requests: int
    act: str


CASES = [
    Case("link, same site", "/start", FETCH, 1, "location.href = '/next'"),
    Case("link, other site", "/start", FETCH, 1, "location.href = OTHER + '/next'"),
    Case("reload", "/start", FETCH, 1, "location.reload()"),
    Case("link, one more request as it goes", "/parting", FETCH, 1, "location.href = '/next'"),
    Case("link, then another before it came", "/start", FETCH, 1,
         "location.href = '/slow'; setTimeout(() => location.href = '/next', 300)"),
    Case("form, answered after 1 s", "/form", FETCH, 1, "f.submit()"),
    Case("back button", "/start /next", FETCH, 1, "history.back()"),
    Case("websocket still connecting, link", "/start", "new WebSocket('ws://' + location.host + '/hang')", 1,
         "location.href = '/next'"),
    Case("frame replaced", "/frame", "", 1, "f.src = '/next'"),
    Case("frame replaced by another site's", "/frame", "", 1, "f.src = OTHER + '/next'"),
    Case("frame removed", "/frame", "", 1, "f.remove()"),
    Case("empty frame filled", "/empty", "f.contentWindow.fetch(HOME + '/hang')", 1, "f.src = '/next'"),
    Case("srcdoc frame replaced", "/empty", "f.srcdoc = \"<script>fetch('/hang')</script>\"", 1,
         "f.removeAttribute('srcdoc'); f.src = '/next'"),
    Case("other site's frame replaced", "/far", "", 1, "f.src = OTHER + '/next'"),
    Case("other site's frame, by the page's site", "/far", "", 1, "f.src = '/next'"),
    Case("other site's frame removed", "/far", "", 1, "f.remove()"),
    Case("nested frames, outer removed", "/nested", "", 3, "f.remove()"),
    Case("other site's nested, outer removed", "/far-nested", "", 3, "f.remove()"),
    Case("other site's nested, outer replaced", "/far-nested", "", 3, "f.src = '/next'"),
    Case("other site's nested, page replaced", "/far-nested", "", 3, "location.href = '/next'"),
    Case("opened tab, left open", "/start", "tab = open('/far-nested')", 3, ""),
    Case("opened tab, closed", "/start", "tab = open('/far-nested')", 3, "tab.close()"),
    Case("opened tab, closed before it loads", "/start", "", 0,
         "tab = open('/hang'); setTimeout(() => tab.close(), 300)"),
    Case("page stays: link answered 204", "/start", FETCH, 1, "location.href = '/none'"),
    Case("page stays: download", "/start", FETCH, 1, "location.href = '/file'"),
    Case("page stays: pushState", "/start", FETCH, 1, "history.pushState(null, '', '/moved')"),
    Case("page stays: document.open", "/start", FETCH, 1,
         "document.open(); document.write('<p>new'); document.close()"),
    Case("page stays: web worker and a fetch", "/start", "new Worker('/worker.js'); " + FETCH, 1, ""),
]
ROW = "%-39s %-6s  %-34s %-14s %-10s %s"


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.partition("?")[0]
        time.sleep(DELAYS.get(path, 0))
        with contextlib.suppress(ConnectionError):  # the page that asked has often gone by now
            self.send_response(204 if path == "/none" else 200)
            self.send_header("Content-Type", "text/javascript" if path == "/worker.js" else "text/html")
            if path == "/file":
                self.send_header("Content-Disposition", "attachment")
            self.end_headers()
            self.wfile.write(PAGES.get(path, "").encode())

    do_POST = do_GET

    def log_message(self, format, *args):
        pass


def hanging(requests):
    return [request for request in list(requests.values()) if request.url.endswith("/hang")]


def ending(request):
    return "open" if request.done is None else request.error or "answered"


def paths(entries):
    return " ".join("/" + (entry.url or "").partition("/")[2] for entry in entries) or "-"


def measure(profile, home, case):
    tab = record.Tab(profile)

    def run(script):
        answer = tab.call("Runtime.evaluate", tab.session, expression=script, userGesture=True)
        assert "exceptionDetails" not in answer, "%s: %s" % (case.name, answer["exceptionDetails"])

    # Else the download lands in the user's own Downloads folder.
    tab.call("Browser.setDownloadBehavior", None, behavior="allow", downloadPath=profile.folder)
    rec = recorder.Recorder(tab.target, lambda: cdp.Browser(profile))
    rec.start()
    # A request sent before the recorder is attached is never followed, and would pass for one let go.
    while rec._attached is None and rec.is_alive():
        time.sleep(0.02)
    for page in case.pages.split():
        tab.call("Page.navigate", tab.session, url=home + page)
        time.sleep(LOADED)
    step = rec.open(time.time())
    run(case.ask)
    give_up = time.time() + ASKED
    while len(hanging(rec._requests)) < case.requests:
        assert time.time() < give_up, "%s: the recorder never heard its requests" % case.name
        time.sleep(0.02)
    run(case.act)
    acted = time.time()
    settled, _ = rec.settle(step, acted)
    assert settled.end, "the recorder stopped: %s" % settled.saw
    time.sleep(AFTER)
    endings = collections.Counter(map(ending, hanging(step.requests)))
    row = ROW % (case.name, "%.2f s" % (settled.end / 1000 - acted),
                 "%s: %s" % (settled.by, settled.saw), paths(list(rec._requests.values())),
                 paths([load for load in list(rec._latest.values()) if not load.ended()]),
                 ", ".join("%d %s" % (count, how) for how, count in endings.items()))
    rec.stop()
    tab.call("Target.closeTarget", None, targetId=tab.target)
    tab.browser.close()
    return row


def main():
    # Without this, a SIGTERM skips the cleanup and the Chrome lives on, holding the port.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=site.serve_forever, daemon=True).start()
    home = "http://127.0.0.1:%d" % site.server_address[1]
    print(ROW % ("case", "wait", "ended by: saw", "still followed", "loads open", "how the log ends them"))
    with record.chrome(PORT) as profile:
        for case in CASES:
            print(measure(profile, home, case), flush=True)


if __name__ == "__main__":
    main()
