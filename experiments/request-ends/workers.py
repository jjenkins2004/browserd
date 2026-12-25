"""Which script requests does a tab's DevTools session hear asked for and never answered, and what tells them apart?
Local pages in a headless throwaway Chrome, about 40 seconds: python3 workers.py"""
import contextlib
import http.server
import signal
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adaptive-wait" / "live"))
import record

PORT = 9465
WATCHED = 2.5
LATE = 1
# The site answers every script's address with this: a page and a worker post to their page, a shared worker answers
# whoever connects.
SCRIPT = "globalThis.onconnect = e => e.ports[0].postMessage(1); globalThis.postMessage?.(1)"
RAN = "() => document.title = 'ran'"
FAILED = "() => document.title = 'failed'"
ADDED = "onmessage = %s; document.head.append(Object.assign(document.createElement('script'), {src: '%s'}))"
SETUPS = {
    "page's own script": ADDED % (RAN, "/script.js"),
    "page's own script, 1 s late": ADDED % (RAN, "/late.js"),
    "worker": "new Worker('/script.js').onmessage = " + RAN,
    "worker, blob:": "new Worker(URL.createObjectURL(new Blob(['postMessage(1)']))).onmessage = " + RAN,
    "worker, data:": "new Worker('data:text/javascript,postMessage(1)').onmessage = " + RAN,
    "worker, module": "new Worker('/script.js', {type: 'module'}).onmessage = " + RAN,
    "worker, redirected": "new Worker('/moved.js').onmessage = " + RAN,
    "worker, 1 s late": "new Worker('/late.js').onmessage = " + RAN,
    "worker, 404": "new Worker('/missing.js').onerror = " + FAILED,
    "worker, connection cut": "new Worker('/cut.js').onerror = " + FAILED,
    "worker, stopped at once": "new Worker('/late.js').terminate(); document.title = 'stopped'",
    "shared worker": "new SharedWorker('/script.js').port.onmessage = " + RAN,
    "service worker": "navigator.serviceWorker.register('/script.js', {scope: '/none/'}).then(%s)" % RAN,
    "audio worklet": "new OfflineAudioContext(1, 1, 44100).audioWorklet.addModule('/script.js').then(%s)" % RAN,
    "paint worklet": "CSS.paintWorklet.addModule('/script.js').then(%s)" % RAN,
}
PAGES = {"/%d" % number: "<!doctype html><title>started</title><script>%s</script>" % script
         for number, script in enumerate(SETUPS.values())}
STATUS = {"/missing.js": 404, "/moved.js": 302}
ENDS = {"Network.responseReceived": "an answer", "Network.loadingFinished": "its end",
        "Network.loadingFailed": "a failure"}


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/cut.js":
            return
        if self.path == "/late.js":
            time.sleep(LATE)
        with contextlib.suppress(ConnectionError):  # the worker stopped at once has hung up by now
            self.send_response(STATUS.get(self.path, 200))
            self.send_header("Content-Type", "text/html" if self.path in PAGES else "text/javascript")
            if self.path == "/moved.js":
                self.send_header("Location", "/script.js")
            self.end_headers()
            self.wfile.write(PAGES.get(self.path, SCRIPT).encode())

    def log_message(self, format, *args):
        pass


def watch(profile, url):
    tab = record.Tab(profile)
    tab.call("Target.setDiscoverTargets", None, discover=True)
    tab.call("Network.enable", tab.session)
    tab.call("Page.navigate", tab.session, url=url)
    targets, scripts, ends = {}, {}, {}
    until = time.monotonic() + WATCHED
    while (left := until - time.monotonic()) > 0:
        event = tab.browser.next_event(left) or {}
        method, params = event.get("method"), event.get("params", {})
        if method == "Target.targetCreated":
            targets[params["targetInfo"]["targetId"]] = params["targetInfo"]["type"]
        elif method == "Network.requestWillBeSent" and params.get("type") == "Script":
            # Looked up now, not at the end: browserd too can go only by the targets announced before the request.
            scripts[params["requestId"]] = (targets.get(params["requestId"], "none"),
                                            "given" if params["loaderId"] else "empty")
        elif method in ENDS:
            ends.setdefault(params["requestId"], ENDS[method])
    title = tab.evaluate("document.title")
    tab.call("Target.closeTarget", None, targetId=tab.target)
    tab.browser.close()
    return title, [(ends.get(request, "nothing more"), *told) for request, told in scripts.items()]


def main():
    # Without this, a SIGTERM skips the cleanup and the Chrome lives on, holding the port.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=site.serve_forever, daemon=True).start()
    row = "%-28s %-8s %-13s %-14s %s"
    print(row % ("setup", "script", "the tab heard", "id is that of", "loader id"))
    with record.chrome(PORT) as profile:
        for number, setup in enumerate(SETUPS):
            title, scripts = watch(profile, "http://127.0.0.1:%d/%d" % (site.server_address[1], number))
            for heard in scripts or [("no request", "", "")]:
                print(row % (setup, title, *heard), flush=True)


if __name__ == "__main__":
    main()
