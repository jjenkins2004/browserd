"""What the files of checks/ share: check and its tallies, how groups are picked and run, and the stand-ins more than one
file uses."""

import concurrent.futures
import contextlib
import http.client
import http.server
import json
import os
import re
import shutil
import sys
import threading
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from browser import system
from browser.chrome import cdp
from browser.protocol import mcp
from browser.records import record
from browser.steps import steps
from browser.tabs import devtools, sessions
from browser.chrome.profiles import Profile
from browser.records.state import Session, State


passed, failed, skipped = [], [], []
_held = threading.local()
AT_ONCE = 4


STAND_IN = Profile("School", "/nowhere/Chrome-School", 9223)
SERVE_POLL = 0.01  # seconds; serve_forever's own 0.5 would hold each stand-in server's shutdown that long
EVENT_WAIT = 0.05  # seconds, in place of downloads.POLL's 0.5 in a live group, so one it stops ends at once


def stand_in_state(workdir, profile=STAND_IN):
    state = unsynced(State(os.path.join(workdir, "state.db")))
    state.add_profile(profile)
    return state


def unsynced(state):
    # Each write waiting on the disk costs some ms on Windows. Not for a check that reopens the file.
    state._db.execute("PRAGMA synchronous=OFF")
    state._db.execute("PRAGMA journal_mode=MEMORY")
    return state


def logged(home, session):
    log = record.paths(home, session)[0]
    if not os.path.exists(log):
        return []
    with open(log, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def open_session(state, label="check run", profile=STAND_IN):
    now = time.time()
    session = Session(record.new_id(sessions.ID_LENGTH), profile.name, label, now, now, None)
    state.add_session(session)
    return session


class Clock:
    def __init__(self):
        self.now = 1000.0

    def time(self):
        return self.now

    monotonic = time

    def sleep(self, seconds):
        self.now += seconds


def _show(line):
    held = getattr(_held, "lines", None)
    if held is None:
        print(line)
    else:
        held.append(line)


def check(name, condition, detail=""):
    (passed if condition else failed).append(name)
    _show("%s %s%s" % ("ok  " if condition else "FAIL", name, ("  -- " + detail) if detail and not condition else ""))


def timing(name, within, detail=""):
    # A miss fails nothing: whatever else the machine is running can cause one.
    if within:
        check(name, True)
    else:
        _show("SLOW %s  -- not conclusive, outside load can cause it: %s" % (name, detail))


def run_group(name, group, *given):
    try:
        group(*given)
    except (Exception, SystemExit):
        check("%s runs to its end" % name, False, traceback.format_exc().rstrip())


def totals():
    print()
    for name in failed:
        print("FAIL %s" % name)
    print("%d passed, %d failed%s" % (len(passed), len(failed), ", skipped: %s" % ", ".join(skipped) if skipped else ""))
    return 1 if failed else 0


def parallel(*blocks):
    # The blocks share this process: a module global one changes must be one no other reads.
    def run(block):
        _held.lines = lines = []
        run_group(block.__name__, block)
        _held.lines = None
        return lines

    with concurrent.futures.ThreadPoolExecutor(AT_ONCE) as pool:
        for lines in pool.map(run, blocks):
            for line in lines:
                print(line)
            sys.stdout.flush()


def chosen(argv, groups, aliases, flags=()):
    unknown = [arg for arg in argv if arg not in {*groups, *aliases, *flags, "--list"}]
    if unknown or "--list" in argv:
        out = sys.stderr if unknown else sys.stdout
        if unknown:
            print("no group or flag %s; the groups are:" % ", ".join(unknown), file=out)
        for name in groups:
            print(name, file=out)
        for alias, names in aliases.items():
            print("%s: %s" % (alias, " ".join(names)), file=out)
        sys.exit(2 if unknown else 0)
    named = {name for arg in argv if not arg.startswith("--") for name in aliases.get(arg, [arg])}
    return [name for name in groups if not named or name in named]


def refusal(run, kind: type[BaseException] = cdp.CdpError):
    try:
        run()
    except kind as exc:
        return str(exc)
    return ""


def serving(tools, name="check"):
    httpd = mcp.Server("127.0.0.1", 0, tools, name)
    threading.Thread(target=httpd.serve_forever, args=(SERVE_POLL,), daemon=True).start()
    setattr(httpd, "session", initialize(httpd))
    return httpd


def initialize(httpd):
    conn = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=10)
    conn.request("POST", mcp.PATH, json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
                 {"Content-Type": "application/json"})
    response = conn.getresponse()
    response.read()
    conn.close()
    return response.getheader(mcp.SESSION)


def post(httpd, body, headers=None, path=mcp.PATH, method="POST") -> "tuple[int, Any]":
    conn = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=120)
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    sent = {"Content-Type": "application/json", mcp.SESSION: getattr(httpd, "session", None)}
    sent.update(headers or {})
    conn.request(method, path, data if method == "POST" else None, {k: v for k, v in sent.items() if v is not None})
    response = conn.getresponse()
    raw = response.read()
    conn.close()
    if response.getheader("Content-Type") == "text/event-stream":
        return response.status, [json.loads(line[len("data: "):]) for line in raw.decode().splitlines() if line.startswith("data: ")]
    return response.status, (json.loads(raw) if raw else None)


def rpc(httpd, method, params=None, message_id=1):
    return post(httpd, {"jsonrpc": "2.0", "id": message_id, "method": method, "params": params or {}})


def call(httpd, tool, **arguments):
    status, answer = rpc(httpd, "tools/call", {"name": tool, "arguments": arguments})
    result = (answer or {}).get("result", {})
    text = "\n".join(item.get("text", "") for item in result.get("content", []))
    # A queue that stopped short, tab_open's steps too, is not an error result.
    return text, bool(result.get("isError")) or any(line.startswith(steps.STOPPED) for line in text.splitlines())


class FakeChrome:
    def __init__(self):
        self.targets = []
        self.created = []
        self.activated = []
        self.window_state = "minimized"
        self.navigate_error: str | None = None
        self.navigate_raises: Exception | None = None
        self.loads = True
        self.default: str | None = "school"
        self.open_connections = 0
        self.made = 0
        self.on_create = lambda: None  # runs as Target.createTarget answers, as another call's listing could

    def add(self, url, kind="page", context="school", title="", opener=None):
        self.made += 1
        target = {"targetId": "T%d" % self.made, "type": kind, "url": url, "title": title, "browserContextId": context}
        if opener:
            target["openerId"] = opener
        self.targets.append(target)
        return target

    def find(self, target_id):
        return next(t for t in self.targets if t["targetId"] == target_id)

    def connect(self, profile=STAND_IN):
        self.open_connections += 1
        return FakeConnection(self)


class FakeConnection:
    pid = 4242
    profile = STAND_IN

    def __init__(self, chrome):
        self.chrome = chrome

    def call(self, method, session=None, **params):
        chrome = self.chrome
        if method == "Target.getBrowserContexts":
            return {"defaultBrowserContextId": chrome.default}
        if method == "Target.getTargets":
            return {"targetInfos": [dict(t) for t in chrome.targets]}
        if method == "Target.createTarget":
            chrome.created.append(params)
            made = chrome.add(params["url"])["targetId"]
            chrome.on_create()
            return {"targetId": made}
        if method == "Target.attachToTarget":
            return {"sessionId": "S" + params["targetId"]}
        if method == "Page.enable":
            return {}
        if method == "Page.navigate":
            if chrome.navigate_raises:
                raise chrome.navigate_raises
            if chrome.navigate_error:
                return {"errorText": chrome.navigate_error}
            target = chrome.find((session or "")[1:])
            target["url"], target["title"] = params["url"], "Loaded"
            return {}
        if method == "Target.getTargetInfo":
            return {"targetInfo": dict(chrome.find(params["targetId"]))}
        if method == "Target.activateTarget":
            chrome.activated.append(params["targetId"])
            return {}
        if method == "Browser.getWindowForTarget":
            chrome.find(params["targetId"])
            return {"windowId": 1, "bounds": {"windowState": chrome.window_state}}
        if method == "Browser.setWindowBounds":
            chrome.window_state = params["bounds"]["windowState"]
            return {}
        if method == "Target.closeTarget":
            chrome.targets.remove(chrome.find(params["targetId"]))
            return {"success": True}
        raise AssertionError("unexpected call %s" % method)

    def wait_for(self, event, session=None, timeout=20.0):
        if not self.chrome.loads:
            raise cdp.CdpError("%s never arrived" % event)
        return {}

    def close(self):
        self.chrome.open_connections -= 1


class FakeDevtools:
    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def call(self, tool, arguments, wait=None):
        self.calls.append((tool, arguments))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def text(self, tool, arguments, wait=None) -> str:
        self.calls.append((tool, arguments))
        return '## Latest page snapshot\nuid=1_0 RootWebArea "Form"\n  uid=1_1 generic'


def text_of(content):
    return "\n".join(item.get("text", "") for item in content if item.get("type") == "text")


def chrome_folder(parent, name, names=("Default",)):
    folder = os.path.join(parent, name)
    os.makedirs(folder)
    with open(os.path.join(folder, "Local State"), "w") as handle:
        json.dump({"profile": {"info_cache": {n: {"name": n} for n in names}}}, handle)
    return folder


def uid(snapshot, role, label):
    found = re.search(r'uid=(\S+) %s "%s' % (role, re.escape(label)), snapshot)
    return found.group(1) if found else ""


def cannot_run(name, what=None):
    problem = None if os.path.exists(devtools.PACKAGE) else "chrome-devtools-mcp is not installed; run npm ci"
    if problem is None:
        node = shutil.which("node")
        problem = "node is not installed" if node is None else devtools._node_problem(node)
    if problem:
        skipped.append(name)
        print("skipped the live %s checks: %s" % (what or name, problem))
    return problem is not None


def remove_strays(*prefixes):
    # A download check that fails leaves its files where Chrome's own settings save: the user's Downloads.
    real = os.path.expanduser(os.path.join("~", "Downloads"))
    if system.NAME == "Windows":
        from browser.system import windows
        real = windows._known_folder("374DE290-123F-4565-9164-39C4925E467B", real)
    with contextlib.suppress(OSError):
        for name in os.listdir(real):
            if name.startswith(prefixes) and str(os.getpid()) in name:
                os.remove(os.path.join(real, name))
