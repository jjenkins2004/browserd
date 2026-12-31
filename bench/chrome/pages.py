"""What is done to the pages of the Chrome on a port, beside its agent."""
import contextlib
import functools
import time
from pathlib import Path

import machine
from chrome.devtools import Connection

# A page's innerWidth and innerHeight as the sites were recorded: some requests carry them (Google Maps' do), and at
# another size would miss their recorded answers.
PAGE = (1200, 836)
SAVED = Path(__file__).with_name("saved.js")
# What a site keeps that Chrome 159 clears by name. Its "all" also deletes the device-bound sessions of every site, and
# signed Testbed's Chrome out of Google, five times of five on Windows; these did not.
KEPT = "cookies,file_systems,indexeddb,local_storage,shader_cache,service_workers,cache_storage"


def _open(chrome):
    return [info for info in chrome.call("Target.getTargets")["targetInfos"] if info["type"] == "page"]


def _attached(chrome, target):
    return chrome.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]


def evaluate(chrome, session, expression, **options):
    got = chrome.call("Runtime.evaluate", session, expression=expression, returnByValue=True, awaitPromise=True,
                      **options)
    if "exceptionDetails" in got:
        details = got["exceptionDetails"]
        thrown = details.get("exception", {})
        raise RuntimeError(thrown.get("description") or thrown.get("value") or details["text"])
    return got["result"].get("value")


def _wait(found, seconds, what):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        # The tab between two documents, a Chrome too busy to answer, or a page not ready for what it is asked.
        with contextlib.suppress(RuntimeError):
            if value := found():
                return value
        time.sleep(0.05)
    raise RuntimeError("waited %d s for %s" % (seconds, what))


def until(evaluate, expression, seconds):
    return _wait(lambda: evaluate(expression), seconds, expression[:100])


# Leaves the Chrome one blank tab, its page PAGE in size, as those of its later tabs are then too.
def blank(port):
    with Connection(port) as chrome:
        # Opened before the others are closed: a kept Chrome whose last tab had closed froze for good as the next one
        # opened, in one live run of four. In a window of its own, as making a minimized one normal may be what brings
        # a Mac's Chrome forward (a guess).
        tab = chrome.call("Target.createTarget", url="about:blank", newWindow=True, background=True,
                          **machine.WINDOW_AT)["targetId"]
        told = {tab}

        def alone():
            tabs = {info["targetId"] for info in _open(chrome)}  # looked at again, as a page may open one as it closes
            # Each is told once: told again, Chrome starts its wait for a busy page over, and one in an endless loop
            # never closed (measured), where it takes 0.5 s.
            for other in tabs - told:
                chrome.post("Target.closeTarget", targetId=other)  # one closed meanwhile errs, unread
            told.update(tabs)
            return tabs == {tab}

        _wait(alone, 30, "the other tabs to close")
        window = chrome.call("Browser.getWindowForTarget", targetId=tab)["windowId"]
        chrome.call("Browser.setContentsSize", windowId=window, width=PAGE[0], height=PAGE[1])
        until(functools.partial(evaluate, chrome, _attached(chrome, tab)),
              "innerWidth === %d && innerHeight === %d" % PAGE, 10)


def left(port) -> list[dict]:
    with Connection(port) as chrome:
        return [evaluate(chrome, _attached(chrome, info["targetId"]), SAVED.read_text(encoding="utf-8"))
                for info in _open(chrome)]


def clear(port, origins):
    hosts = [origin.split("://", 1)[1] for origin in origins]
    with Connection(port) as chrome:
        # clearDataForOrigin deletes no cookie set for a parent domain (.walmart.com), so each cookie a host is sent is
        # set again, expired.
        for cookie in chrome.call("Storage.getCookies")["cookies"]:
            domain = cookie["domain"].lstrip(".")
            if any(host == domain or host.endswith("." + domain) for host in hosts):
                chrome.call("Storage.setCookies", cookies=[dict({key: cookie[key] for key in (
                    "name", "value", "domain", "path", "secure", "httpOnly", "sameSite", "partitionKey")
                    if key in cookie}, expires=1)])
    clear_storage(port, origins, KEPT)


def clear_storage(port, origins, types):
    # Through a tab, as Storage.clearDataForOrigin fails on the browser itself ("Internal error").
    with Connection(port) as chrome, _tab(chrome, "about:blank") as session:
        for origin in origins:
            chrome.call("Storage.clearDataForOrigin", session, wait=60, origin=origin, storageTypes=types)


@contextlib.contextmanager
def _tab(chrome, url):
    target = chrome.call("Target.createTarget", url=url, background=True)["targetId"]
    try:
        yield _attached(chrome, target)
    finally:
        chrome.call("Target.closeTarget", targetId=target)


@contextlib.contextmanager
def page(port, url="about:blank"):
    with Connection(port) as chrome, _tab(chrome, url) as session:
        chrome.call("Emulation.setFocusEmulationEnabled", session, enabled=True)
        yield functools.partial(evaluate, chrome, session)


# For a tool that attaches to a Chrome and does not emulate focus itself: a page in a covered or minimized window, or on
# a locked screen, draws no frame without it. A page sees the same as under browserd, which does it in every tab it
# works in (measured: visible, focused, about 60 frames a second).
@contextlib.contextmanager
def focused(port):
    def attached(params, session):
        if params["targetInfo"]["type"] == "page":
            chrome.post("Emulation.setFocusEmulationEnabled", params["sessionId"], enabled=True)
            # Nothing reads this screencast: it has Chrome draw a tab behind another, which on Windows otherwise draws
            # one frame a second, and its screenshots took over 6 s (measured). The Claude extension does the same on
            # Windows, browserd while a queue or a screenshot runs.
            chrome.post("Page.startScreencast", params["sessionId"], format="jpeg", quality=1, maxWidth=16,
                        maxHeight=16, everyNthFrame=1000)
            # Needed though no tab is held at its start: where no connection sent it, a click that opened a popup hung,
            # and so did both pages (measured on macOS and Windows). Not for a shared worker, which would then run
            # before the replay has given it its script.
            chrome.post("Runtime.runIfWaitingForDebugger", params["sessionId"])

    with Connection(port, {"Target.attachedToTarget": attached}) as chrome:
        chrome.call("Target.setAutoAttach", autoAttach=True, waitForDebuggerOnStart=False, flatten=True)
        yield


@contextlib.contextmanager
def downloading(port, folder):
    with Connection(port) as chrome:  # Chrome keeps the setting only as long as the connection that made it
        chrome.call("Browser.setDownloadBehavior", behavior="allow", downloadPath=str(folder))
        yield
