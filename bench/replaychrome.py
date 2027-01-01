#!/usr/bin/env python3
"""Replay one recording (chrome/replay.py) in a headless Chrome of its own, with no network but the replay: to see what
a recording holds, and to try a fake or a task's lines on it, away from the Testbed Chrome.

    python bench/replaychrome.py <task> <url> [--port 9342] [--days 30]

opens url from the task's recording (or from another folder, by its full path), then prints the page's title, how its
requests were answered, each one the recording had no answer to, and the replay's own errors. To click through pages, or
to try a fake or a line (whose requests are evidence.Requests(page.tally["requests"]), suites/everyday/evidence.py),
import it, with bench on the path:

    import replaychrome
    with replaychrome.replayed(folder, "https://www.example.com/item", port=9342, fake=Cart(folder)) as page:
        page.wait("document.querySelector('#add-to-cart')")
        page.click("#add-to-cart")
        page.open("https://www.example.com/cart")
        print(page.evaluate("document.body.innerText"))
    print(page.tally["requests"], page.tally["errors"])    # matching.ReplayedRun's tally, whole once the block ended

days sets the pages' clock that many days further back, as far behind the real one as it will be that many days from
now: what a replay leaves on the real clock then stands out, where a fresh recording hides it. Only here do the pages
also take an earlier day than the recorded one for today, so a request that names today's date is missed: that miss is
no fault of the recording.

Give each Chrome running at once a port of its own. It ends with the block, or with a caller that is killed.
"""
import argparse
import base64
import collections
import contextlib
import json
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import machine
import manifest
import matching
import paths
from chrome import browsers, pages, replay
from chrome.devtools import Connection

PORT = 9342
SETTLE = 3  # seconds the command gives a loaded page to fetch what it loads late


class Page:
    """A tab of a replay's Chrome. tally is the replay's."""

    def __init__(self, chrome, session, tally):
        self._chrome, self._session, self.tally = chrome, session, tally

    def call(self, method, **params):
        """Any DevTools command on the tab, such as page.call("Input.insertText", text="lamp")."""
        return self._chrome.call(method, self._session, **params)

    def evaluate(self, expression):
        """The expression's value as JSON holds it, a promise's awaited; RuntimeError with what it threw."""
        return pages.evaluate(self._chrome, self._session, expression, userGesture=True)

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
            raise RuntimeError("; ".join([str(exc), *self.tally["errors"]])) from exc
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


def _wait_for_caller(port, own):
    # What stops the caller may ask this process to stop too, as Claude Code does with a command's every descendant.
    for number in machine.STOPS:
        signal.signal(number, signal.SIG_IGN)
    sys.stdin.read()  # ends as the caller does, however that ends
    browsers.quit(int(port), Path(own, "chrome"))
    shutil.rmtree(own, ignore_errors=True)


@contextlib.contextmanager
def _closed_if_killed(port, own):
    # Should this process be killed, the Chrome, a process tree of its own, would stay open and hold over 1 GB: another
    # waits beside this one, to quit it then. Not machine.start's: such a tree may end with the process that started it.
    waiting = subprocess.Popen(
        [sys.executable, "-c", "import sys, replaychrome; replaychrome._wait_for_caller(*sys.argv[1:])",
         str(port), own], cwd=paths.BENCH, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
    try:
        yield
    finally:
        waiting.kill()
        waiting.communicate()


@contextlib.contextmanager
def _tab(port, tally):
    with Connection(port) as chrome:
        # A new one, as every tab an agent opens is: the replay holds it until its pages get their clock.
        target = chrome.call("Target.createTarget", url="about:blank")["targetId"]
        session = chrome.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        page = Page(chrome, session, tally)
        page.call("Page.enable")
        page.call("Emulation.setFocusEmulationEnabled", enabled=True)
        # Some requests carry the size, such as Google Maps' directions, and are missed at another.
        page.wait("innerWidth === %d && innerHeight === %d" % browsers.PAGE)
        yield page


@contextlib.contextmanager
def replayed(folder, url, port=PORT, fake=None, days=0):
    """A Page showing url in a Chrome of its own on port, each request offered to fake first, if given, and answered
    from the recording in folder."""
    # What a Chrome that has quit still holds for a moment stays behind, for the OS to clear.
    with (tempfile.TemporaryDirectory(prefix="replaychrome-", ignore_cleanup_errors=True) as own,
          _closed_if_killed(port, own),
          browsers.opened(port, Path(own, "chrome"), reach=(), kept=False, headless=True)):
        if days:
            folder = shutil.copytree(folder, Path(own, "recording"))
            clock = folder / "clock.json"
            anchor = json.loads(clock.read_text(encoding="utf-8"))["anchor"] - days * 86400000
            clock.write_text(json.dumps({"anchor": anchor}), encoding="utf-8")
        with replay.replaying(port, matching.ReplayedRun(Path(folder), fake)) as tally, _tab(port, tally) as page:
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
