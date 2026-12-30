"""Every way a profile's Chrome gets a new window or tab, and the one way one comes to the front. README.md, "Agent
Gotchas & Invariants", says who must open them only through these, and why each is opened as it is."""

import collections
import contextlib
import threading
import time
import urllib.parse

from .. import system
from . import cdp

# A data: page, so nothing need serve it, and no tab listing includes it.
PLACEHOLDER = "data:text/html," + urllib.parse.quote(
    "<title>browserd placeholder</title>browserd opened this tab so the tabs it opens go into this window, not a new "
    "one. Closing it is safe: browserd opens another when it needs one.")
TAKE_WAIT = 0.5  # seconds
# Seconds: Windows tells of Chrome taking the focus or showing a window for a tab 10 to 55ms before Chrome tells of the
# tab (measured).
LOOK_BACK = 0.25
POLL = 0.01

_placing = {}
_shown = {}
_opened = collections.deque(maxlen=256)


def _create(browser, **params):
    target = browser.call("Target.createTarget", **params)["targetId"]
    _opened.append(target)
    return target


def window(browser, url, context=None):
    more = {"background": True} if system.BACKGROUND_WINDOWS else {}
    if context:
        more["browserContextId"] = context
    return _create(browser, url=url, newWindow=True, windowState="minimized", **more)


def tab(browser, url="about:blank"):
    # A tab Chrome opens in a window of its own fails to pair with chrome-devtools-mcp; README.md, "Agent Gotchas &
    # Invariants".
    with _placing.setdefault(browser.profile.folder, threading.Lock()):  # so two opened at once make one placeholder
        default = browser.call("Target.getBrowserContexts").get("defaultBrowserContextId")
        infos = browser.call("Target.getTargets")["targetInfos"]
        if not any(info.get("type") == "page" and info.get("browserContextId") == default for info in infos):
            window(browser, PLACEHOLDER)
    # background keeps the tab from being picked in its window, and Chrome from taking the user's focus.
    return _create(browser, url=url, background=True)


def show(browser, target, pick=True):
    try:
        _set_minimized(browser, target, False)
        if pick:
            browser.call("Target.activateTarget", targetId=target)
        # activateTarget alone does not raise a Chrome never yet in front; README.md, "Agent Gotchas & Invariants".
        return system.bring(browser.pid)
    finally:
        # from_page leaves alone what this did on screen, which Windows tells of late.
        _shown[browser.pid] = time.monotonic() + LOOK_BACK


def _had_focus(browser, info, since):
    events = system.happened(browser.pid, since)
    # Chrome taking the focus is this tab's doing when the same window was also un-minimized or shown, or when the tab's
    # opener is one window() or tab() opened (an agent's link, in a window already on screen, moves no window).
    # Otherwise it was the user's own click.
    moved = {window for kind, window, _ in events if kind != "front"}
    for kind, window, before in events:
        if kind == "front" and (window in moved or info["openerId"] in _opened):
            return before
    # On a Mac Chrome tells of the tab 10 to 30ms after the click and takes the focus 50 to 90ms after it (measured),
    # and system.happened keeps nothing, so the app in front now is the one that had the focus.
    return system.front()


def from_page(browser, info, heard):
    opened = info.get("url") or "a tab"
    since = max(heard - LOOK_BACK, _shown.get(browser.pid, 0.0))
    before = _had_focus(browser, info, since)
    if before is None:
        return "could not tell which app had the focus when a page opened %s" % opened
    if before == browser.pid:
        return "left this Chrome as it was: it had the focus when a page opened %s" % opened
    minimized, gave = _undo(browser, info, since, before)
    done = ["minimized %d window%s" % (minimized, "" if minimized == 1 else "s")] if minimized else []
    if gave is not None:
        done.append("%s the focus back to pid %d" % ("gave" if gave else "could not give", before))
    return "%s, after a page opened %s" % (" and ".join(done), opened) if done else None


def _undo(browser, info, since, before):
    # A shown window can be this tab's only if it is in a window of its own: a link's tab shares its opener's.
    try:
        popup = _window_of(browser, info["targetId"])["windowId"] != _window_of(browser, info["openerId"])["windowId"]
    except cdp.CdpError:
        popup = True  # its opener closed
    minimized, gave = [], None
    deadline = time.monotonic() + TAKE_WAIT
    while True:
        for kind, window, _ in system.happened(browser.pid, since):
            if window in minimized:
                continue
            if kind == "restored":
                minimized.append(window)
                # The OS's own, at once: a window Chrome un-minimized for a tab put in it.
                system.minimize(window)
            elif kind == "shown" and popup:
                minimized.append(window)
                # Minimized through Chrome, not the OS: if the OS minimizes a window Chrome is still showing, Chrome
                # shows it again where a minimized window sits, off every screen and not minimized (measured).
                with contextlib.suppress(cdp.CdpError):  # closed as soon as it opened
                    _set_minimized(browser, info["targetId"], True)
        if system.front() == browser.pid:
            gave = system.bring(before)
        if time.monotonic() >= deadline:
            return len(minimized), gave
        time.sleep(POLL)


def _window_of(browser, target):
    return browser.call("Browser.getWindowForTarget", targetId=target)


def _set_minimized(browser, target, minimized):
    window = _window_of(browser, target)
    if (window["bounds"].get("windowState") == "minimized") == minimized:
        return False
    browser.call("Browser.setWindowBounds", windowId=window["windowId"],
                 bounds={"windowState": "minimized" if minimized else "normal"})
    return True


def _by_user(browser, info):
    # A window the user opens (Ctrl+N) opens minimized in a Chrome launch started. It is the user's when Chrome had the
    # focus as it opened, and neither window nor tab opened it.
    if system.front() != browser.pid:
        return None
    # window and tab learn their target's id only as Chrome answers them, which can come after this event.
    deadline = time.monotonic() + LOOK_BACK
    while info["targetId"] not in _opened and time.monotonic() < deadline:
        time.sleep(POLL)
    try:
        if info["targetId"] in _opened or not _set_minimized(browser, info["targetId"], False):
            return None
    except cdp.CdpError:
        return None  # closed as soon as it opened
    return "un-minimized the window the user opened on %s" % (info.get("url") or "a tab")


def watch(browser):
    system.happened(browser.pid, time.monotonic())  # starts the OS's record, so it is kept before the first tab
    # setDiscoverTargets first reports every target already open as created; those are passed over.
    known = {info["targetId"] for info in browser.call("Target.getTargets")["targetInfos"]}
    browser.call("Target.setDiscoverTargets", discover=True)
    began = ended = 0.0
    while True:
        event = browser.next_event(60)
        if not event or event.get("method") != "Target.targetCreated":
            continue
        info = event["params"]["targetInfo"]
        if info["targetId"] in known or info.get("type") != "page":
            continue
        if info.get("openerId"):
            # Read within LOOK_BACK of from_page's last return, it was told of while from_page watched the tab before
            # (two popups at once), so it takes that tab's heard.
            heard = began if time.monotonic() - ended < LOOK_BACK else time.monotonic()
            line = from_page(browser, info, heard)
            began, ended = heard, time.monotonic()
        else:
            line = _by_user(browser, info)  # tabs window() and tab() opened, and the user's own, have no opener
        if line:
            yield line
