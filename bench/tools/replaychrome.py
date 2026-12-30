#!/usr/bin/env python3
"""Replay one recording (../replay.py) in a headless Chrome of its own, with no network but the replay: to see what a
recording holds, and to try a fake or a task's lines on it, away from the Testbed Chrome.

    python bench/tools/replaychrome.py <task> <url> [--port 9342] [--days 30]

opens url from the task's recording (or from another folder, by its full path), then prints the page's title, how its
requests were answered, each one the recording had no answer to, and the replay's own errors. To click through pages, or
to try a fake or a line (whose requests are evidence.Requests(page.tally["requests"]), ../suites/everyday/evidence.py),
import it, with bench/tools on the path; it puts bench/ and the repo there:

    import replaychrome
    with replaychrome.replayed(folder, "https://www.example.com/item", port=9342, fake=Cart(folder)) as page:
        page.wait("document.querySelector('#add-to-cart')")
        page.click("#add-to-cart")
        page.open("https://www.example.com/cart")
        print(page.evaluate("document.body.innerText"))
    print(page.tally["requests"], page.tally["errors"])    # replaying()'s tally, whole once the block ended

days sets the pages' clock that many days further back, as far behind the real one as it will be that many days from
now: what a replay leaves on the real clock then stands out, where a fresh recording hides it. Only here do the pages
also take an earlier day than the recorded one for today, so a request that names today's date is missed: that miss is
no fault of the recording.

Give each Chrome running at once a port of its own.
"""
import argparse
import base64
import collections
import contextlib
import json
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCH))  # bench/, for the imports below
import abort  # noqa: E402
import manifest  # noqa: E402
import procs  # noqa: E402
import replay  # noqa: E402
from browser import system  # noqa: E402
from browser.chrome import cdp  # noqa: E402
from connection import Chrome  # noqa: E402

PORT = 9342
HEADLESS = "--headless=new"
SETTLE = 3  # seconds the command gives a loaded page to fetch what it loads late
# Chrome reaches no name or address but 127.0.0.1, where replay.py's own server hands it a tab's page, and WebRTC sends
# nothing. What replay.py answers needs no more than that, so this stops only what it leaves alone: a page on
# watching.LIVE, or a GET a replayed page sends as its tab leaves it for one.
OFFLINE = ("--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1",
           "--webrtc-ip-handling-policy=disable_non_proxied_udp")
# The user agent of the Chrome that made the recordings: a headless Chrome's own says it is one, and a site's script may
# then act another way.
AGENT = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
         "Chrome/159.0.0.0 Safari/537.36")
# innerWidth and innerHeight of the tabs the recordings were made in, ../suites/testbed.py's PAGE. Some requests carry
# them, such as Google Maps' directions, and can be missed when the size differs.
INNER = {"width": 1200, "height": 836}


class Page:
    """A tab of a replay's Chrome. tally is replaying()'s."""

    def __init__(self, chrome, session, tally):
        self._chrome, self._session, self.tally = chrome, session, tally

    def call(self, method, **params):
        """Any DevTools command on the tab, such as page.call("Input.insertText", text="lamp")."""
        return self._chrome.call(method, self._session, **params)

    def evaluate(self, expression):
        """The expression's value as JSON holds it, a promise's awaited; RuntimeError with what it threw."""
        got = self.call("Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True,
                        userGesture=True)
        if "exceptionDetails" in got:
            details = got["exceptionDetails"]
            thrown = details.get("exception", {})
            raise RuntimeError(thrown.get("description") or thrown.get("value") or details["text"])
        return got["result"].get("value")

    def wait(self, expression, timeout=20):
        """expression's first truthy value (true for an element), one that throws counting as not yet; TimeoutError
        after timeout seconds."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            with contextlib.suppress(RuntimeError):  # it threw, or the tab was between two documents
                value = self.evaluate("Promise.resolve(%s).then(v => v instanceof Node ? true : v)" % expression)
                if value:
                    return value
            time.sleep(0.05)
        raise TimeoutError("never true: " + expression)

    def open(self, url, timeout=40):
        """Go to url and wait for its load, or for timeout: a page that never ends loading is there to look at."""
        try:
            if self.call("Page.navigate", url=url, wait=timeout).get("errorText") == "net::ERR_ABORTED":
                raise RuntimeError("Page.navigate: net::ERR_ABORTED")  # as when the fake raised on it
        except RuntimeError as exc:
            raise RuntimeError("; ".join([str(exc), *self.tally.get("errors", [])])) from exc
        with contextlib.suppress(TimeoutError):
            self.wait("document.readyState === 'complete' && location.href !== 'about:blank'", timeout)

    def click(self, selector):
        """A mouse click at the middle of the first element selector matches."""
        middle = self.evaluate("""(() => { const e = document.querySelector(%s); if (!e) return null;
            e.scrollIntoView({block: 'center', behavior: 'instant'}); const r = e.getBoundingClientRect();
            return [r.x + r.width / 2, r.y + r.height / 2]; })()""" % json.dumps(selector))
        if middle is None:
            raise RuntimeError("nothing matches " + selector)
        self.click_at(*middle)

    def click_at(self, x, y):
        self.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
        for kind in ("mousePressed", "mouseReleased"):
            self.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)

    def screenshot(self, path):
        Path(path).write_bytes(base64.b64decode(self.call("Page.captureScreenshot")["data"]))


def _hold(profile, folder, *flags):
    signal.signal(signal.SIGTERM, signal.default_int_handler)  # raises KeyboardInterrupt
    args = ["--user-data-dir=" + profile, *flags]
    process = None
    with contextlib.suppress(KeyboardInterrupt):
        if HEADLESS in flags:
            process = subprocess.Popen([system.CHROME, *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, **procs.TREE)
        else:
            # Not as above: on a Mac that Chrome takes the front as it starts and at each tab a tool shows (measured).
            system.launch_chrome(args)
        sys.stdin.read()
    if process:
        process.terminate()
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.wait(5)  # stop_tree then takes 3 s to kill one that hangs, before the 10 s abort.close() gives this
        procs.stop_tree(process.pid)  # what is left of it: helpers, or a hung Chrome
        process.wait(10)
    elif pid := _until(lambda: cdp.owner(profile), 6):  # it may still be starting
        system.kill_chrome(pid)
        _until(lambda: not procs.births([pid]), 3)  # 9 s in all: abort.close() gives this 10
        procs.kill_tree(pid)  # what is left of it: helpers, or a hung Chrome
    if folder:
        shutil.rmtree(folder, ignore_errors=True)


def _until(found, seconds):
    end = time.monotonic() + seconds
    while not (value := found()) and time.monotonic() < end:
        time.sleep(0.1)
    return value


@contextlib.contextmanager
def chrome(port, headless=True, profile=None, reach=()):
    """A Chrome with no network and its DevTools on port, headless or with no window yet (../suites/testbed.py's size
    opens one). Yields its new folder, a Path. However the block or the caller's process ends, the Chrome is stopped and
    the folder removed. Given profile, a Chrome folder that holds an extension signed in to its own service, the Chrome
    runs on that folder, which is kept and yielded, and still reaches the hosts of reach (--host-resolver-rules
    patterns, like *.example.com)."""
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError("port %d is taken" % port)
    folder = "" if profile else tempfile.mkdtemp(prefix="replaychrome-")
    # A kept folder's cookies are sealed with the real keychain's key, and the mock one would read none of them. Its
    # extension drives the tabs as a debugger, whose bar under the address bar would make the window's other pages
    # shorter.
    own = ["--silent-debugger-extension-api", "--hide-crash-restore-bubble"] if profile else ["--use-mock-keychain"]
    holder = abort.start(
        abort.CHROME,
        [sys.executable, "-c", "import sys, replaychrome; replaychrome._hold(*sys.argv[1:])",
         str(profile or Path(folder, "profile")), folder,
         *([HEADLESS, "about:blank"] if headless else system.CHROME_FLAGS),
         "--remote-debugging-port=%d" % port, "--user-agent=" + AGENT, "--no-first-run",
         "--no-default-browser-check", "--mute-audio", *own,
         OFFLINE[0] + "".join(" , EXCLUDE " + host for host in reach), *OFFLINE[1:]],
        cwd=Path(__file__).parent, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
    try:
        for _ in range(200):
            with contextlib.suppress(OSError):
                urllib.request.urlopen("http://127.0.0.1:%d/json/version" % port, timeout=2).read()
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("Chrome never opened port %d" % port)
        abort.note(abort.CHROME, cdp.listener(port))
        yield Path(profile or folder)
    finally:
        holder.communicate()  # closes its stdin, and waits for it to clean up


@contextlib.contextmanager
def tab(port, tally):
    """A Page on a new tab of the Chrome on port, INNER in size."""
    connection = Chrome(port, {})
    try:
        target = connection.call("Target.createTarget", url="about:blank")["targetId"]
        session = connection.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        page = Page(connection, session, tally)
        page.call("Page.enable")
        page.call("Emulation.setFocusEmulationEnabled", enabled=True)
        window = page.call("Browser.getWindowForTarget")["windowId"]
        page.call("Browser.setContentsSize", windowId=window, **INNER)
        page.wait("innerWidth === %(width)d && innerHeight === %(height)d" % INNER)
        yield page
    finally:
        connection.close()


@contextlib.contextmanager
def replayed(folder, url, port=PORT, fake=None, days=0):
    """A Page showing url in a Chrome of its own on port, each request offered to fake first, if given, and answered
    from the recording in folder."""
    with chrome(port) as own:
        if days:
            folder = shutil.copytree(folder, own / "recording")
            clock = folder / "clock.json"
            clock.write_text(json.dumps({"anchor": json.loads(clock.read_text())["anchor"] - days * 86400000}))
        with replay.replaying(port, Path(folder), fake) as tally, tab(port, tally) as page:
            page.open(url)
            yield page


def main():
    parser = argparse.ArgumentParser(description="Open a page of a recording and say how its requests were answered.")
    parser.add_argument("recording", help="a task of everyday's, or the full path of a recording's folder")
    parser.add_argument("url")
    parser.add_argument("--port", type=int, default=PORT, help="the Chrome's DevTools port (%(default)s)")
    parser.add_argument("--days", type=int, default=0, help="replay as if the recording were this many days older")
    args = parser.parse_args()
    # A full path replaces RECORDINGS in the join.
    with replayed(manifest.RECORDINGS / args.recording, args.url, args.port, days=args.days) as page:
        time.sleep(SETTLE)
        print("%s\n%s" % (page.evaluate("document.title"), page.evaluate("location.href")))
    requests = page.tally["requests"]
    print(", ".join("%d %s" % (n, answer) for answer, n in collections.Counter(r["answer"] for r in requests).items()))
    for request in requests:
        if request["answer"] == "missed":
            print("missed: %(method)s %(url).200s" % request)
    for error in page.tally["errors"]:
        print("error: " + error)


if __name__ == "__main__":
    main()
