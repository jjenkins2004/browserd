"""A profile's Chrome, driven over its DevTools port apart from the browserd under test, for everyday's prepare,
during and collect: it clears sites' cookies and storage, and resets the test Google account before a run through the
web app of testbed_reset.gs, so each run of a task starts from the same state. It also reads what a run left: its open
tabs (tabs, saved) and the test Google account (snapshot_google). start opens that Chrome, through the browserd under
test, at the page size the recordings were made at (PAGE); size gives it to any running Chrome, leaving it one blank
tab, and connected reaches a Chrome by its port. check_google and check_replay say, before a batch, whether the two
profiles are fit for one: Testbed signed in to the test Google account, Replay to nothing.

    start(mcp_url, session, "Testbed")
    with devtools("Testbed") as call:
        clear(call, ["https://www.walmart.com"])
        reset_google(call, "email-03")
"""
import contextlib
import hashlib
import json
import os
import pathlib
import re
import shlex
import sqlite3
import threading
import time
import urllib.request

import abort
import browserd_call
import connection
import paths
from browser import system
from browser.chrome import cdp, profiles
from browser.protocol.ws import WebSocket, WebSocketError

# The file holding the URL of testbed_reset.gs's web app: the test account's own, so it lives in the data folder.
GOOGLE_RESET = paths.DATA / "testbed-google-reset.txt"
GOOGLE_ACCOUNT = paths.DATA / "testbed-google-account.txt"
GOOGLE_SIGN_IN = "accounts.google.com"
DRIVE = "drive.google.com"
SCRIPT = pathlib.Path(__file__).with_name("testbed_reset.gs")
USED_UP = "Service invoked too many times"
# The cookie each site keeps a sign-in in: all of them in Testbed's Chrome, none in Replay's (2026-12-29).
SIGN_INS = {"LSID": "accounts.google.com", "WLSSC": "live.com", "sessionKey": "claude.ai", "user_session": "github.com",
            "li_at": "linkedin.com", "token_v2": "notion.com", "d": "slack.com", "at-main": "amazon.com",
            "reddit_session": "reddit.com", "SOCK": "indeed.com", "__Host-instacart_sid": "instacart.com"}
# The test account's tile on Google's list of accounts to sign in with, which may list other accounts too.
TILE = "[...document.querySelectorAll('[data-identifier], [data-email]')].find(" \
       "tile => (tile.dataset.identifier || tile.dataset.email).toLowerCase() === %s)"
SAVED = pathlib.Path(__file__).with_name("testbed_tabs.js")
PAGE = [1200, 836]  # a page's innerWidth and innerHeight, which everyday's sites are recorded and replayed at
# The window, in DIP, whose pages are PAGE: Chrome's own bars take 87.
WINDOW = {"left": 22, "top": 52, "right": 1222, "bottom": 975, "maximized": False}
# What a tab's first step fails with when a run beside this one closes a tab while the new tab's chrome-devtools-mcp
# starts: it lists every page, and Puppeteer keeps the closed one without its frame.
CLOSED_BESIDE = "Requesting main frame too early"
OPENS = 5
BAR_LEAVES = 15  # seconds shown() waits for an extension's debugging bar to leave
_starting = threading.Lock()


def chrome_folder(profile):
    """The folder of profile's Chrome."""
    return os.path.join(profiles.GOOGLE, profiles.PREFIX + profile)


def port(profile):
    """The DevTools port of the running Chrome holding profile's folder; RuntimeError when none is."""
    pid = cdp.owner(chrome_folder(profile))
    if pid is None:
        raise RuntimeError("the %s Chrome is not running" % profile)
    found = cdp.port_of(pid)
    if found is None:
        raise RuntimeError("the %s Chrome has no DevTools port" % profile)
    return found


def by_hand(profile, url):
    return shlex.join([system.CHROME, "--user-data-dir=" + chrome_folder(profile), url])


def preload_pages(folder, **browser):
    path = pathlib.Path(folder, cdp.PROFILE, "Preferences")
    prefs = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    prefs.get("net", {}).pop("network_prediction_options", None)
    prefs.setdefault("browser", {}).update(browser)
    path.parent.mkdir(exist_ok=True)
    part = path.with_suffix(".bench")  # an abort may end this process in the middle of the write
    part.write_text(json.dumps(prefs), encoding="utf-8")
    os.replace(part, path)


def _size_windows(folder):
    """Have the Chrome of folder open its windows at WINDOW, through the placement it keeps in its Preferences; a new
    folder has none, and Chrome would take a size from the screen."""
    preload_pages(folder, window_placement=WINDOW)
    state = pathlib.Path(folder, "Local State")
    if not state.exists():  # a new folder: browserd refuses one that holds anything without it
        state.write_text("{}", encoding="utf-8")


def sign_ins(folder):
    places = [pathlib.Path(folder, cdp.PROFILE, where) for where in ("Cookies", "Network/Cookies")]
    kept = [path for path in places if path.exists()]
    if not kept:
        return []
    with contextlib.closing(sqlite3.connect(kept[0].as_uri() + "?mode=ro&immutable=1", uri=True)) as cookies:
        found = cookies.execute("select name, host_key from cookies").fetchall()
    return sorted({SIGN_INS[name] for name, host in found
                   if name in SIGN_INS and ("." + host.lstrip(".")).endswith("." + SIGN_INS[name])})


def check_replay():
    if found := sign_ins(chrome_folder("Replay")):
        raise RuntimeError("the Replay Chrome is signed in to %s, and replayed tasks must run signed out. Open it "
                           "with\n  %s\nsign out there, and quit it"
                           % (", ".join(found), by_hand("Replay", "https://" + found[0])))


def start(mcp_url, session, profile):
    """Start the Chrome holding profile's folder, its windows at WINDOW, unless it is running; RuntimeError unless a
    page browserd opens there in session is PAGE: some requests for page data carry the size (Google Maps' do), and at
    another would miss their recorded answers."""
    folder = chrome_folder(profile)
    with _starting:  # runs side by side: a second would write the Preferences of a Chrome the first is starting
        if closed := cdp.owner(folder) is None:
            _size_windows(folder)
        opens = 0
        while True:
            opens += 1
            text, failed = browserd_call.evaluate_once(mcp_url, session, "about:blank",
                                                       "() => [innerWidth, innerHeight]")
            if CLOSED_BESIDE not in text or opens == OPENS:
                break
        if closed and (pid := cdp.owner(folder)):
            abort.note(abort.SERVED, pid)
    if failed:
        raise RuntimeError("could not open a page in the %s Chrome: %s" % (profile, text[:300]))
    size = browserd_call.returned(text)
    if size != PAGE:
        raise RuntimeError("a page in the %s Chrome is %s, and everyday's sites are recorded at %s: quit that Chrome, "
                           "and the next run starts it at that size" % (profile, size, PAGE))


def devtools(profile, timeout=300):
    """connected, to the running Chrome holding profile's folder."""
    return connected(port(profile), timeout)


@contextlib.contextmanager
def connected(port, timeout=300):
    """call(method, target_session=None, **params) on the Chrome whose DevTools are on port."""
    version = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json/version" % port, timeout=10).read())
    with WebSocket(version["webSocketDebuggerUrl"], timeout=timeout) as ws:
        sent = 0

        def call(method, target_session=None, **params):
            nonlocal sent
            sent += 1
            ws.send(json.dumps(dict({"id": sent, "method": method, "params": params},
                                    **({"sessionId": target_session} if target_session else {}))))
            while (answer := json.loads(ws.recv())).get("id") != sent:
                pass
            if "error" in answer:
                raise RuntimeError("%s: %s" % (method, answer["error"]))
            return answer["result"]

        yield call


def size(call):
    """Leave the Chrome one blank tab, its page PAGE in size as those of its later tabs are then too; RuntimeError
    unless it takes that size. The tab a Chrome starts with is closed: Chrome's warning about a flag it was started
    with (replaychrome's --host-resolver-rules) is a bar on that tab alone, which makes its page 56 px shorter than
    any other in the window (measured)."""
    started = [info["targetId"] for info in call("Target.getTargets")["targetInfos"] if info["type"] == "page"]
    target = call("Target.createTarget", url="about:blank")["targetId"]
    for other in started:
        with contextlib.suppress(RuntimeError):  # one closed meanwhile
            call("Target.closeTarget", targetId=other)
    window = call("Browser.getWindowForTarget", targetId=target)["windowId"]
    # A window browserd opened is minimized, and keeps its size until it is made normal.
    call("Browser.setWindowBounds", windowId=window, bounds={"windowState": "normal"})
    call("Browser.setContentsSize", windowId=window, width=PAGE[0], height=PAGE[1])
    _await_page(call, target, 10)


def _await_page(call, target, seconds):
    """Wait until the page of the tab target is PAGE in size; RuntimeError after seconds."""
    attached = call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
    until(lambda expression: call("Runtime.evaluate", attached, expression=expression,
                                  returnByValue=True)["result"].get("value"),
          "innerWidth === %d && innerHeight === %d" % tuple(PAGE), seconds)
    call("Target.detachFromTarget", sessionId=attached)


@contextlib.contextmanager
def focused(port):
    """Emulate focus on every tab of the Chrome on port while the block runs. Playwright does that itself in a browser
    it starts, and not in one it attaches to, where its clicks then wait for an animation frame that a page in a
    covered or minimized window, or on a locked screen, never runs (measured on a locked screen: 5 s and a timeout,
    against 0.5 s). browserd's engine does it in every tab it works in, and a page sees the same under either
    (measured: visible, focused, about 60 frames a second)."""
    def attached(params, session):
        if params["targetInfo"]["type"] == "page":
            chrome.post("Emulation.setFocusEmulationEnabled", params["sessionId"], enabled=True)

    chrome = connection.Chrome(port, {"Target.attachedToTarget": attached})
    try:
        chrome.call("Target.setAutoAttach", autoAttach=True, waitForDebuggerOnStart=False, flatten=True)
        yield
    finally:
        chrome.close()


@contextlib.contextmanager
def shown(port, focus=True):
    """Give the Chrome on port, a profile's, to a server that works in every tab of it, while the block runs: one blank
    tab at PAGE in a window on screen as it begins, focused() meanwhile if focus, and one blank tab again as it ends, in
    place of any still open, so that the page browserd opens there for the next run is PAGE too. Yields the run's owns,
    for collect: every tab but a blank one that its first call opens, which keeps the window open while collect closes
    the run's. Before, the window closed with the run's last tab and a blank tab was opened at once. In one live run of
    four, Chrome then loaded the profile again while its old History database was still being written, waited in a
    native alert and answered DevTools no more; the alert's text, and so the cause, is not known."""
    with focused(port) if focus else contextlib.nullcontext():
        with connected(port) as call:
            size(call)
        kept = []

        def owns(target):
            if not kept:
                with connected(port) as call:
                    kept.append(call("Target.createTarget", url="about:blank")["targetId"])
            return target != kept[0]

        yield owns
        # The next run's start refuses a page of another size, so a failure here must not cost this run its result.
        with contextlib.suppress(OSError, RuntimeError, WebSocketError), connected(port) as call:
            if kept:
                # The bar Chrome shows on the other tabs while an extension debugs one (Claude in Chrome's) stays for
                # some seconds after the run's tabs close, 6 measured, and makes a page 56 px shorter: a window
                # sized under it is too tall once it leaves.
                with contextlib.suppress(RuntimeError):
                    _await_page(call, kept[0], BAR_LEAVES)
            size(call)


@contextlib.contextmanager
def downloading(port, folder):
    """Have the Chrome on port save what its pages download in folder, unasked, while the block runs: Chrome keeps the
    setting only as long as the connection that made it."""
    with connected(port) as call:
        call("Browser.setDownloadBehavior", behavior="allow", downloadPath=str(folder))
        yield


def clear(call, origins):
    """Delete the cookies and storage of origins (like https://www.walmart.com)."""
    hosts = [origin.split("://", 1)[1] for origin in origins]
    # clearDataForOrigin deletes no cookie set for a parent domain (.walmart.com), so each cookie a host is sent is set
    # again, expired.
    for cookie in call("Storage.getCookies")["cookies"]:
        domain = cookie["domain"].lstrip(".")
        if any(host == domain or host.endswith("." + domain) for host in hosts):
            call("Storage.setCookies", cookies=[dict({key: cookie[key] for key in (
                "name", "value", "domain", "path", "secure", "httpOnly", "sameSite", "partitionKey")
                if key in cookie}, expires=1)])
    clear_storage(call, origins, "all")


def clear_storage(call, origins, types):
    """Delete what origins keep in the browser of DevTools' storage types given, such as "indexeddb,cache_storage"."""
    # Storage.clearDataForOrigin fails on the browser target ("Internal error"), so it goes through a tab: one of its
    # own, as any other may be closed meanwhile by the run it belongs to.
    tab = call("Target.createTarget", url="about:blank", background=True)["targetId"]
    try:
        attached = call("Target.attachToTarget", targetId=tab, flatten=True)["sessionId"]
        for origin in origins:
            call("Storage.clearDataForOrigin", attached, origin=origin, storageTypes=types)
    finally:
        call("Target.closeTarget", targetId=tab)


@contextlib.contextmanager
def page(call, url):
    """evaluate(expression): its value, awaited, in a new background tab opened at url and closed after."""
    target = call("Target.createTarget", url=url, background=True)["targetId"]
    try:
        attached = call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        call("Emulation.setFocusEmulationEnabled", attached, enabled=True)

        def evaluate(expression):
            return call("Runtime.evaluate", attached, expression=expression, returnByValue=True,
                        awaitPromise=True)["result"].get("value")

        yield evaluate
    finally:
        call("Target.closeTarget", targetId=target)


def tabs(call, owns):
    infos = {info["targetId"]: info for info in call("Target.getTargets")["targetInfos"] if info["type"] == "page"}

    def ours(target):
        return owns(target) or target in infos and "openerId" in infos[target] and ours(infos[target]["openerId"])

    return [target for target in infos if ours(target)]


def saved(call, target):
    attached = call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
    got = call("Runtime.evaluate", attached, expression=SAVED.read_text(encoding="utf-8"), returnByValue=True)
    if "exceptionDetails" in got:
        raise RuntimeError("could not read a tab: %s" % got["exceptionDetails"])
    return got["result"]["value"]


def until(evaluate, expression, seconds):
    """expression's first truthy value, tried every half second for up to seconds."""
    end = time.time() + seconds
    while time.time() < end:
        with contextlib.suppress(RuntimeError):  # the tab between two documents
            value = evaluate(expression)
            if value:
                return value
        time.sleep(0.5)
    raise RuntimeError("waited %ds for %s" % (seconds, expression[:100]))


class GoogleError(RuntimeError):
    pass


class SignedOut(GoogleError):
    pass


def _google(call, query):
    """What testbed_reset.gs's web app replies to query, after its "ok "."""
    with page(call, GOOGLE_RESET.read_text(encoding="utf-8").strip() + query) as evaluate:
        # The web app's reply is the page's whole text; a long one's first part shows before the rest has loaded.
        try:
            text = until(evaluate, "document.readyState === 'complete' && (location.host === '%s' ? location.host :"
                                   " /^(ok|error) /.test(document.body?.textContent) && document.body.textContent)"
                         % GOOGLE_SIGN_IN, 120)
        except RuntimeError as exc:
            # Never the web app's address, which holds its id: some of Chrome's error pages print it whole.
            shown = until(evaluate, "(location.host || 'no page yet') + ': ' + document.body?.innerText"
                                    r".replace(/\S*\/macros\/\S*/g, '(its address)')"
                                    r".replace(/\S+@\S+/g, '(an address)').slice(0, 200)", 5)
            raise GoogleError("the Google web app gave no answer in 120s; its tab shows %s" % shown) from exc
    if text == GOOGLE_SIGN_IN:
        raise SignedOut("the test Google account is signed out")
    if USED_UP in text:
        raise GoogleError("Google's daily limit for the script that resets the test account is used up: %s"
                          % text[:300])
    if not text.startswith("ok "):
        raise GoogleError("the Google web app failed on %s: %s" % (query, text[:300]))
    return text[len("ok "):]


def _tile():
    if not GOOGLE_ACCOUNT.exists():
        raise GoogleError("%s is missing: it holds the test Google account's address, alone on one line, by which the "
                          "account is signed in again" % GOOGLE_ACCOUNT)
    return TILE % json.dumps(GOOGLE_ACCOUNT.read_text(encoding="utf-8").strip().lower())


def sign_in_google(call):
    tile = _tile()
    arrived = "document.readyState === 'complete' && location.host === '%s'" % DRIVE
    with page(call, "https://%s/drive/my-drive" % DRIVE) as evaluate:
        with contextlib.suppress(RuntimeError):
            until(evaluate, "%s || document.readyState === 'complete' && !!%s" % (arrived, tile), 60)
            for _ in range(2):  # a click that came before the page's script was ready does nothing
                with contextlib.suppress(RuntimeError):
                    evaluate("%s?.click()" % tile)
                    until(evaluate, arrived, 30)
                    return
        shown = until(evaluate, "location.host + ', ' + (document.querySelector('h1')?.innerText || document.title)", 5)
        raise SignedOut("the test Google account is signed out, and a click on its tile did not sign it in: its page "
                        "shows %s. Open its Chrome with\n  %s\nsign in to the test account there, and quit it"
                        % (re.sub(r"\S+@\S+", "(an address)", shown)[:200],
                           by_hand("Testbed", "https://%s/drive/my-drive" % DRIVE)))


def _signed_in(call, query):
    try:
        return _google(call, query)
    except SignedOut:
        sign_in_google(call)
        return _google(call, query)


def script():
    text = SCRIPT.read_text(encoding="utf-8")
    version = hashlib.sha256(text.encode()).hexdigest()[:8]
    return text.replace("const VERSION = '';", "const VERSION = '%s';" % version), version


def check_google(call):
    _tile()
    live = json.loads(_signed_in(call, "?snapshot=check")).get("version")
    text, version = script()
    if live == version:
        return
    copy = paths.DATA / SCRIPT.name
    copy.write_text(text, encoding="utf-8")
    raise GoogleError("""the script deployed in the test Google account is not this repo's (its version is %s, not %s).
Deploy the repo's:
  1. Open its Chrome: %s
  2. Open the project "browserd bench reset", put all of %s
     in place of all of Code.gs, and save it.
  3. Deploy > Manage deployments > Edit (the pencil) > Version: New version > Deploy, which keeps the web app's
     address (New deployment would make another). If Google asks to authorize it, allow it.
  4. Quit that Chrome.""" % (live or "missing", version, by_hand("Testbed", "https://script.google.com/home"), copy))


def reset_google(call, task_id):
    _signed_in(call, "?task=" + task_id)


def snapshot_google(call, task_id):
    # Never signed in again here: the run may have met the sign-out too.
    return json.loads(_google(call, "?snapshot=" + task_id))
