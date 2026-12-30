"""Tab ids, the session and tab tools, pairing a tab with its own chrome-devtools-mcp, and the tools that start and stop
that process."""

import contextlib
import json
import os
import re
import shutil
import tempfile
import threading
import time
import types
from unittest import mock

from browser import system
from browser.chrome import cdp
from browser.config import paths
from browser.tabs import sessions, worker
from browser.chrome.profiles import Profile
from browser.records import record
from browser.records.state import Tab
from browser.tabs.tabs import LETTERS, Tabs
from browser.tabs.worker import Worker, Workers
from browser.steps import runs
from browser.steps.runs import Runs
from browser.queue_tools import session_tools
from harness import (FakeChrome, FakeConnection, STAND_IN, call, check, logged, open_session, refusal, rpc,
                     serving, stand_in_state)


@contextlib.contextmanager
def two_sessions():
    workdir = tempfile.mkdtemp(prefix="browser-tabs-")
    state = stand_in_state(workdir)
    chrome = FakeChrome()
    chrome.add("https://jobs.ashbyhq.com/a", title="A")  # with no page open, the first open would make a placeholder too
    try:
        yield state, chrome, Tabs(state, chrome.connect), open_session(state, "mine"), open_session(state, "theirs")
        check("every connection opened was closed", chrome.open_connections == 0, repr(chrome.open_connections))
    finally:
        state.close()
        shutil.rmtree(workdir, ignore_errors=True)


def tabs_sessions_offline():
    with two_sessions() as (state, chrome, tabs, mine, theirs):
        by_hand = chrome.targets[0]
        chrome.add("devtools://devtools/bundled/inspector.html")
        chrome.add("chrome-extension://abc/popup.html")
        chrome.add("https://example.com/worker.js", kind="service_worker")
        chrome.add("https://incognito.example", context="other")
        found, outside = tabs.list(mine)
        check("a tab opened by hand is in no session's list", found == [], repr(found))
        check("a tab in another browser context is counted, not listed", outside == 1, repr(outside))
        hand = state.tab_for_target("School", by_hand["targetId"])
        check("but it has a tab id, of no session", hand is not None and hand.session is None, repr(hand))

        tab, info = tabs.open(mine, "https://jobs.ashbyhq.com/new")
        check("open makes a background tab, blank first, so the load is heard",
              chrome.created[-1] == {"url": "about:blank", "background": True}, repr(chrome.created[-1]))
        check("open answers with where the tab landed, under a tab id", info["url"] == "https://jobs.ashbyhq.com/new"
              and len(tab) == 4 and set(tab) <= set(LETTERS), repr((tab, info)))
        check("the tab is its session's, listed under that id", [t for t, _ in tabs.list(mine)[0]] == [tab])
        check("and in no other session's list", tabs.list(theirs)[0] == [])
        check("another session is refused it as no tab of its own", "no tab of this session" in refusal(lambda: tabs.target(theirs, tab)))
        check("an id of the wrong shape is refused as no tab id at all", "'../..' is not a tab id" in refusal(lambda: tabs.target(mine, "../..")))
        check("an id no tab has is refused, pointing at tab_list", "tab_list" in refusal(lambda: tabs.target(mine, "zzzz")))

        popup = chrome.add("https://accounts.example/sign-in", title="Sign in", opener=chrome.find(tabs.target(mine, tab))["targetId"])
        chrome.add("https://accounts.example/second", title="Second", opener=popup["targetId"])
        chrome.add("https://example.com/from-hand", title="From hand", opener=by_hand["targetId"])
        listed = {info["title"]: t for t, info in tabs.list(mine)[0]}
        check("a page a session's tab opened is the session's, and so is the page that one opened",
              set(listed) == {"Loaded", "Sign in", "Second"}, repr(listed))
        check("a page a tab of no session opened is no session's", "From hand" not in listed
              and all(info["title"] != "From hand" for _, info in tabs.list(theirs)[0]))
        chrome.targets.remove(popup)
        late = chrome.add("https://accounts.example/late", title="Late", opener=popup["targetId"])
        check("a page opened by a tab since closed is still its session's",
              "Late" in {info["title"] for _, info in tabs.list(mine)[0]}, repr(late))

        chrome.targets.remove(chrome.find(tabs.target(mine, listed["Second"])))
        check("a tab closed outside the server is refused as closed", "is closed" in refusal(lambda: tabs.target(mine, listed["Second"])))
        check("and stays closed, its row marked so", state.tab(listed["Second"]).closed is not None)


def tabs_opening_offline():
    with two_sessions() as (state, chrome, tabs, mine, theirs):
        profile = tabs.profile(mine)
        before_open = tabs._pages(profile)
        raced, _ = tabs.open(mine, "https://jobs.ashbyhq.com/raced")
        with tabs._lock:
            tabs._sync(profile, before_open[0], before_open[2])  # a listing Chrome answered before that open
        check("a listing older than an open leaves the tab open", not refusal(lambda: tabs.target(mine, raced)))
        chrome.on_create = lambda: tabs.list(theirs)
        caught, _ = tabs.open(mine, "https://jobs.ashbyhq.com/caught")
        chrome.on_create = lambda: None
        rows = [row for row in state.open_tabs("School") if row.target == state.tab(caught).target]
        check("a listing between Chrome making a tab and open taking it gives the tab one id, the opening session's",
              [row.session for row in rows] == [mine.id], repr(rows))

        chrome.loads = False
        slow, _ = tabs.open(mine, "https://slow.example")
        check("a tab whose load never finishes is still opened", slow in [t for t, _ in tabs.list(mine)[0]])
        chrome.navigate_raises = cdp.Late("Page.navigate did not answer in time")
        later, _ = tabs.open(mine, "https://slower.example")
        check("a tab whose site has not answered its navigation yet is still opened", later in [t for t, _ in tabs.list(mine)[0]])
        chrome.navigate_raises, chrome.loads = cdp.CdpError("Page.navigate: Cannot navigate to invalid URL"), True
        count = len(chrome.targets)
        said = refusal(lambda: tabs.open(mine, "not a url"))
        check("a URL Chrome will not navigate to is refused naming it and why, and its tab closed",
              said == "could not open not a url: Cannot navigate to invalid URL" and len(chrome.targets) == count, said)
        chrome.navigate_raises = None
        chrome.navigate_error = "net::ERR_NAME_NOT_RESOLVED"
        said = refusal(lambda: tabs.open(mine, "https://nowhere.invalid"))
        chrome.navigate_error = None
        check("a URL that cannot be opened says why", "ERR_NAME_NOT_RESOLVED" in said, said)
        check("and the tab made for it is closed again, its row too", len(chrome.targets) == count
              and all(row.session != mine.id or row.target in {t["targetId"] for t in chrome.targets}
                      for row in state.open_tabs("School")))


def tabs_show_close_offline():
    brought = []
    with (mock.patch.object(system, "bring", lambda pid: brought.append(pid) or True),
          two_sessions() as (_, chrome, tabs, mine, theirs)):
        tab, _ = tabs.open(mine, "https://jobs.ashbyhq.com/new")
        shown = tabs.show(mine, tab)
        check("show brings the tab and its Chrome to the front and answers with where it is",
              chrome.activated == [tabs.target(mine, tab)] and brought == [FakeConnection.pid]
              and shown["url"] == "https://jobs.ashbyhq.com/new", repr((chrome.activated, brought)))
        check("show refuses another session's tab", "no tab of this session" in refusal(lambda: tabs.show(theirs, tab)))
        system.bring = lambda pid: False
        check("show fails when %s does not bring the Chrome to the front" % system.NAME, "did not bring that Chrome" in refusal(lambda: tabs.show(mine, tab)))
        system.bring = lambda pid: brought.append(pid) or True

        check("close refuses another session's tab", "no tab of this session" in refusal(lambda: tabs.close(theirs, tab)))
        tabs.close(mine, tab)
        check("close closes the tab", all(t["url"] != "https://jobs.ashbyhq.com/new" for t in chrome.targets))
        check("and its id is refused as closed", "is closed" in refusal(lambda: tabs.close(mine, tab)))


def tabs_no_window_offline():
    with two_sessions() as (state, chrome, tabs, mine, _):
        chrome.default = None
        check("a Chrome that names no browser context as its Chrome profile is refused", "its Chrome profile" in refusal(lambda: tabs.list(mine)))
        open_targets, chrome.targets = chrome.targets, []
        check("a Chrome with no window open lists no tabs", tabs.list(mine) == ([], 0))
        first, _ = tabs.open(mine, "https://example.com/first")
        chrome.default = "school"
        check("no listing includes the placeholder, so it gets no tab id", [t for t, _ in tabs.list(mine)[0]] == [first]
              and state.tab_for_target("School", chrome.targets[0]["targetId"]) is None, repr(chrome.targets))
        tabs.close(mine, first)
        count = len(chrome.created)
        tabs.open(mine, "https://example.com/second")
        check("open in a Chrome whose one page is the placeholder opens no second placeholder",
              chrome.created[count:] == [{"url": "about:blank", "background": True}], repr(chrome.created[count:]))
        chrome.targets = open_targets
        chrome.default = "school"

        started = []
        starting = Tabs(state, chrome.connect, lambda profile: started.append((profile.name, len(chrome.created))))
        starting.open(mine, "https://example.com/started")
        check("open starts the session's profile's Chrome before it opens the tab",
              started == [("School", len(chrome.created) - 1)], repr(started))

        def not_running(profile):
            raise cdp.NotRunning("the School Chrome is not running: nothing is listening on port 9223. tab_open starts it")

        down = Tabs(state, not_running, lambda profile: started.append("started"))
        check("a Chrome that is not running lists no tabs, and is not started by a list", down.list(mine) == ([], 0)
              and started[-1] != "started")
        state.add_tab(Tab("k3f9", "School", "T999", mine.id, time.time(), None))
        check("and a tab of it is refused as closed", "is closed" in refusal(lambda: down.target(mine, "k3f9")))


def start_session(httpd, label):
    return call(httpd, "session_start", profile="School", label=label)[0].split()[1].rstrip(",")


def tab_opened(httpd, session, url):
    return call(httpd, "tab_open", session=session, url=url)[0].split()[0]


@contextlib.contextmanager
def session_server():
    workdir = tempfile.mkdtemp(prefix="browser-sessions-")
    state = stand_in_state(workdir)
    state.add_profile(Profile("Jobs", "/nowhere/Chrome-Jobs", 9224))
    chrome = FakeChrome()
    httpd = serving(session_tools(state, Tabs(state, chrome.connect), Workers(workdir), {}, Runs()))
    try:
        with mock.patch.object(system, "bring", lambda pid: True), mock.patch.object(paths, "RUN", workdir):
            yield workdir, state, httpd
    finally:
        httpd.shutdown()
        httpd.server_close()
        state.close()
        shutil.rmtree(workdir, ignore_errors=True)


def session_tools_start_offline():
    with session_server() as (_, state, httpd):
        text, is_error = call(httpd, "session_start", profile="school", label="  Apply to Acme  ")
        found = re.match(r"session (\S+), on the School profile", text)
        check("session_start names the session and its profile, whatever case the name was given in",
              not is_error and found is not None and sessions.is_id(found.group(1)), text)
        session = found.group(1) if found else ""
        check("and keeps the label, trimmed", state.session(session).label == "Apply to Acme")
        text, is_error = call(httpd, "session_start", profile="Research", label="look around")
        check("an unknown profile is refused, naming the profiles there are", is_error and "Jobs, School" in text, text)
        for label, said in ((None, "label is required"), ("   ", "label is required"), ("x" * 61, "at most 60")):
            text, is_error = call(httpd, "session_start", profile="Jobs", label=label)
            check("a label of %r is refused" % (label if label is None else label[:5],), is_error and said in text, text)

        text, is_error = call(httpd, "tab_list")
        check("a tool without a session says to call session_start", is_error and "session_start" in text, text)
        text, is_error = call(httpd, "tab_list", session="k3f9")
        check("a session id of the wrong shape is refused as none", is_error and "not a session id" in text, text)
        text, is_error = call(httpd, "tab_list", session="zzzzzz")
        check("a session id no session has is refused", is_error and "no session has the id" in text, text)


def session_tools_tabs_offline():
    with session_server() as (workdir, state, httpd):
        session = start_session(httpd, "Apply to Acme")
        text, is_error = call(httpd, "tab_open", session=session, url="https://example.com/c")
        opened = text.split()[0] if text else ""
        check("tab_open answers with the tab id first", not is_error and re.fullmatch(r"[%s]{4}" % LETTERS, opened), text)
        text, is_error = call(httpd, "tab_list", session=session)
        check("tab_list lists it by that id", not is_error and opened in text, text)
        other = start_session(httpd, "other")
        text, is_error = call(httpd, "tab_list", session=other)
        check("another session's list does not show it", not is_error and opened not in text and "no open tabs" in text, text)
        text, is_error = call(httpd, "tab_close", session=other, tabs=[opened])
        check("another session cannot close it", is_error and "no tab of this session" in text, text)
        lines = logged(workdir, state.session(other))
        check("each call in a session is a line of its log: what it was given, and what came back or the error raised",
              [(line["event"], line["tool"]) for line in lines] == [
                  ("call", "session_start"), ("call", "tab_list"), ("call", "tab_close")]
              and lines[1]["answer"] == "session %s has no open tabs" % other and "answer" not in lines[2]
              and lines[2]["arguments"] == {"session": other, "tabs": [opened]}
              and lines[2]["error"] == text and lines[2]["took"] >= 0, repr(lines))
        status, answer = rpc(httpd, "tools/call", {"name": "tab_show", "arguments": {"session": session, "tab": opened}})
        check("tab_show is no tool of an agent's: only the page brings a tab to the front",
              "unknown tool" in json.dumps(answer), repr(answer))


def session_tools_needs_input_offline():
    with session_server() as (_, state, httpd):
        session, other = start_session(httpd, "Apply to Acme"), start_session(httpd, "other")
        opened = tab_opened(httpd, session, "https://example.com/c")
        text, is_error = call(httpd, "tab_needs_input", session=session, tab=opened, note="  sign in to Workday  ")
        marked = state.needs_input().get(opened)
        check("tab_needs_input marks a tab of the session with its note, trimmed, and says how to clear it",
              not is_error and marked is not None and marked[0] == "sign in to Workday" and "resolved: true" in text, text)
        call(httpd, "tab_needs_input", session=session, tab=opened, note="solve the captcha")
        check("marking it again takes the new note and keeps since when",
              state.needs_input().get(opened) == ("solve the captcha", marked[1] if marked else None), repr(state.needs_input()))
        text, is_error = call(httpd, "tab_needs_input", session=other, tab=opened, note="mine now")
        check("another session cannot mark it", is_error and "no tab of this session" in text, text)
        text, is_error = call(httpd, "tab_needs_input", session=other, tab=opened, resolved=True)
        check("nor clear its mark", is_error and "no tab of this session" in text and opened in state.needs_input(), text)
        text, is_error = call(httpd, "tab_needs_input", session=session, tab=opened, note="check the form",
                              resolved=False)
        check("a note with resolved: false marks it", not is_error and state.needs_input()[opened][0] == "check the form", text)
        for given in ({}, {"note": "  "}, {"note": "x", "resolved": True}, {"resolved": False}):
            text, is_error = call(httpd, "tab_needs_input", session=session, tab=opened, **given)
            check("tab_needs_input given %r is refused, saying what it takes" % given, is_error and "resolved: true" in text, text)
        text, is_error = call(httpd, "tab_needs_input", session=session, tab=opened, note="x" * 201)
        check("a note over 200 characters is refused", is_error and "at most 200" in text, text)
        text, is_error = call(httpd, "tab_needs_input", session=session, tab=opened, resolved=True)
        check("resolved: true clears the mark", not is_error and opened not in state.needs_input(), text)


def session_tools_close_offline():
    with session_server() as (_, state, httpd):
        session = start_session(httpd, "Apply to Acme")
        opened = tab_opened(httpd, session, "https://example.com/c")
        call(httpd, "tab_needs_input", session=session, tab=opened, note="check the form")
        state.touch(session, 0)
        check("tab_close closes by id", call(httpd, "tab_close", session=session, tabs=[opened]) == ("closed %s" % opened, False))
        check("and closing a tab clears its mark", opened not in state.needs_input(), repr(state.needs_input()))
        first, second = (tab_opened(httpd, session, "https://example.com/%s" % n) for n in "de")
        text, is_error = call(httpd, "tab_close", session=session, tabs=[first, second, first])
        check("tab_close closes several tabs in one call, a tab named twice once",
              (text, is_error) == ("closed %s, %s" % (first, second), False) and first not in call(httpd, "tab_list", session=session)[0],
              text)
        third = tab_opened(httpd, session, "https://example.com/f")
        text, is_error = call(httpd, "tab_close", session=session, tabs=[opened, third])
        check("one it cannot close still lets the rest close, and makes the result an error naming it and why",
              is_error and text == "closed %s\ncould not close %s: tab %s is closed" % (third, opened, opened), text)
        for tabs_given in ([], opened, [""]):
            text, is_error = call(httpd, "tab_close", session=session, tabs=tabs_given)
            check("tab_close given tabs=%r is refused, showing a list" % (tabs_given,),
                  is_error and 'tabs must be a list of one or more tab ids, like ["k3f9", "m2x7"]' in text, text)
        check("and any call moves the session's last call to now", time.time() - state.session(session).last_call < 5)
        state.close_all(time.time())
        text, is_error = call(httpd, "tab_list", session=session)
        check("a closed session is refused, pointing at session_start", is_error and "is closed" in text
              and "session_start" in text, text)


class Marks:
    def __init__(self, url):
        self.url, self.marker = url, None

    def call(self, method, session=None, **params):
        if method == "Target.getTargetInfo":
            return {"targetInfo": {"url": self.url}}
        if method == "Target.attachToTarget":
            return {"sessionId": "S1"}
        if params.get("expression", "").startswith("window["):
            self.marker = json.loads(params["expression"].split(" = ", 1)[1])
        if params.get("expression", "").startswith("delete window["):
            self.marker = None
        return {}

    def close(self):
        pass


class Gone(Marks):
    def call(self, method, session=None, **params):
        if method == "Target.getTargetInfo":
            raise cdp.CdpError("Target.getTargetInfo: No target with given id found")
        return super().call(method, session, **params)


class Listing:
    def __init__(self, marks, listing):
        self.marks, self.listing, self.asked = marks, listing, []

    def text(self, tool, arguments, wait=None):
        self.asked.append(tool)
        if tool == "list_pages":
            return self.listing
        held = self.marks.marker if arguments["pageId"] == 2 else None
        return "Script ran on page and returned:\n```json\n%s\n```" % json.dumps(held)

    def alive(self):
        return True


def pairing_offline():
    url = "http://example.test/a"
    marks = Marks(url)
    listing = Listing(marks, "## Pages\n1: Other (http://other.test/)\n2: A (%s) [selected]" % url)
    paired = Worker("k3f9", "T1", STAND_IN, tempfile.gettempdir(), lambda: marks)._pair(listing)
    check("a tab is paired with the page that holds its marker, the page at its url probed first, and its marker "
          "deleted after", paired == 2 and listing.asked == ["list_pages", "evaluate_script"] and marks.marker is None,
          repr((paired, listing.asked)))
    marks = Marks(url)
    listing = Listing(marks, "## Pages\n1: Other (http://other.test/)")
    said = refusal(lambda: Worker("k3f9", "T1", STAND_IN, tempfile.gettempdir(), lambda: marks)._pair(listing))
    check("a tab not among the listed pages fails after one listing, the one page probed, saying to open its url "
          "again before closing it, and its marker deleted after",
          listing.asked == ["list_pages", "evaluate_script"]
          and "Open %s again with tab_open first, then close this tab with tab_close" % url in said
          and marks.marker is None, said)
    said = refusal(lambda: Worker("k3f9", "T1", STAND_IN, tempfile.gettempdir(), lambda: Gone(url))._pair(listing))
    check("a tab whose page Chrome no longer has is said to be gone, with what to do, not in DevTools' words",
          said == "tab k3f9's page is gone from Chrome; tab_open opens a new tab", said)


class Process:
    wait = 0.0  # seconds each step takes to answer

    def __init__(self, log_path, endpoint=None, no_runtime_enable=False, no_wait=False):
        self.running = True
        self.no_runtime_enable, self.no_wait = no_runtime_enable, no_wait

    def call(self, tool, arguments, wait=None):
        time.sleep(Process.wait)
        if tool == "take_snapshot":
            snapshot = '## Latest page snapshot\nuid=1_0 RootWebArea "Form"\n  uid=1_1 textbox "Name"'
            return [{"type": "text", "text": snapshot}], False
        return [{"type": "text", "text": "Successfully clicked on the element"}], False

    def text(self, tool, arguments, wait=None):
        return ""  # select_page, as ensure asks it

    def alive(self):
        return self.running

    def close(self):
        self.running = False


def unreachable():
    raise cdp.CdpError("nothing listens on the stand-in's port")  # so each tab's downloads.Watcher hears nothing


@contextlib.contextmanager
def queue_server():
    workdir = tempfile.mkdtemp(prefix="browser-queue-tools-")
    state = stand_in_state(workdir)
    chrome, root = FakeChrome(), os.path.join(workdir, "records")
    tabs = Tabs(state, chrome.connect)
    workers = Workers(workdir, unreachable)
    allowed = {"take_snapshot": {},
               "click": {"inputSchema": {"required": ["uid"], "properties": {"uid": {"type": "string"}}}}}
    httpd = serving(session_tools(state, tabs, workers, allowed, Runs()))
    saved = (worker.Devtools, Worker._pair, runs.ANSWER_WAIT, runs.STOP_WAIT, paths.RUN)
    worker.Devtools, Worker._pair, paths.RUN = Process, lambda self, devtools: 1, root
    try:
        session = start_session(httpd, "queue tools")
        yield types.SimpleNamespace(workdir=workdir, chrome=chrome, root=root, tabs=tabs, workers=workers, httpd=httpd,
                                    session=session, mine=state.session(session))
    finally:
        worker.Devtools, Worker._pair, runs.ANSWER_WAIT, runs.STOP_WAIT, paths.RUN = saved
        Process.wait = 0.0
        httpd.shutdown()
        httpd.server_close()
        workers.stop_all()
        state.close()
        shutil.rmtree(workdir, ignore_errors=True)


def queue_tools_tab_open_offline():
    with queue_server() as on:
        httpd, session, mine, root, tabs, workers = on.httpd, on.session, on.mine, on.root, on.tabs, on.workers
        text, is_error = call(httpd, "tab_open", session=session, url="https://example.com/a",
                              steps=[{"tool": "take_snapshot"}])
        a = text.split()[0] if text else ""
        check("tab_open given steps opens the tab, then runs them on it: its tab id, title and URL, then the queue's report",
              not is_error and text.startswith(a + "  Loaded  https://example.com/a\n--- 1 take_snapshot ok")
              and 'textbox "Name"' in text, text)
        lines = logged(root, mine)
        snapshot = lines[2].get("files", [""])[0] if len(lines) == 5 else ""
        check("and records them in the session's log as that tab's first queue call, between session_start's line and "
              "tab_open's, the whole snapshot saved in the session's outputs folder",
              [(line["event"], line.get("tool")) for line in lines] == [
                  ("call", "session_start"), ("asked", "queue"), ("step", "take_snapshot"), ("answered", None),
                  ("call", "tab_open")]
              and all(line.get("tab") == a and line["call"] == 1 for line in lines[1:4])
              and lines[4]["arguments"]["url"] == "https://example.com/a" and lines[4]["answer"] == text
              and os.path.dirname(snapshot) == record.paths(root, mine)[1]
              and 'textbox "Name"' in open(snapshot, encoding="utf-8").read(), repr(lines))
        process = workers.get(a, tabs.target(mine, a), STAND_IN)._devtools
        check("a School tab's process is started to send pages no Runtime.enable, and to leave the wait after a step to "
              "the recorder", isinstance(process, Process) and process.no_runtime_enable and process.no_wait)
        jobs = Worker("j0bs", "T9", Profile("Jobs", "/nowhere/Chrome-Jobs", 9224), on.workdir, unreachable)
        process = jobs.ensure()[0]
        check("and so is another profile's tab's process",
              isinstance(process, Process) and process.no_runtime_enable)
        jobs.stop()
        text, is_error = call(httpd, "tab_open", session=session, url="https://example.com/b",
                              steps=[{"tool": "new_page", "url": "about:blank"}])
        b = text.split()[0] if text else ""
        check("tab_open whose steps are refused still opens the tab and names it, with why they did not run",
              is_error and text.startswith(b + "  Loaded  https://example.com/b\nthe tab is open, but its steps failed")
              and "new_page" in text and b in call(httpd, "tab_list", session=session)[0], text)
        sent = [{"tool": "click", "uid": "uid=1_1"}]
        text, is_error = call(httpd, "tab_open", session=session, url="https://example.com/c", steps=sent)
        opened = logged(root, mine)[-1]
        check("a tab_open's line holds its steps as sent, which the queue rewrites as it loads them",
              opened["tool"] == "tab_open" and opened["arguments"]["steps"] == sent, repr(opened))


def queue_tools_at_once_offline():
    with queue_server() as on:
        httpd, session, mine, tabs, workers = on.httpd, on.session, on.mine, on.tabs, on.workers
        a, b = (tab_opened(httpd, session, "https://example.com/%s" % n) for n in "ab")
        Process.wait, spans = 0.2, {}

        def run(tab):
            began = time.monotonic()
            text, is_error = call(httpd, "queue", session=session, tab=tab, steps=[{"tool": "click", "uid": "1_1"},
                                                                                  {"tool": "click", "uid": "1_2"}])
            spans[tab] = (began, text, is_error, time.monotonic())

        threads = [threading.Thread(target=run, args=(tab,)) for tab in (a, b)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        Process.wait = 0.0
        worked = sum(float(took) for _, text, _, _ in spans.values()
                     for took in re.findall(r"^--- \d+ \S+ \w+ ([\d.]+)s$", text, re.M))
        wall = max(end for *_, end in spans.values()) - min(began for began, *_ in spans.values())
        check("queues on two tabs run at the same time, not in turn",
              len(spans) == 2 and not any(is_error for _, _, is_error, _ in spans.values()) and wall < worked,
              "%.1fs of %.1fs: %r" % (wall, worked, spans))

        first = workers.get(a, tabs.target(mine, a), STAND_IN)._devtools
        if first is not None:
            first.close()
        text, is_error = call(httpd, "queue", session=session, tab=a, steps=[{"tool": "take_snapshot"}])
        again = workers.get(a, tabs.target(mine, a), STAND_IN)._devtools
        check("a tab whose chrome-devtools-mcp died gets a new one on its next queue",
              not is_error and again is not first and again.alive(), text)
        check("and the report says its old uids are gone", text.startswith("note:"), text[:120])


def queue_tools_running_offline():
    with queue_server() as on:
        httpd, session, mine, root = on.httpd, on.session, on.mine, on.root
        a = tab_opened(httpd, session, "https://example.com/a")
        runs.ANSWER_WAIT, Process.wait = 0.3, 0.2
        clicks = [{"tool": "click", "uid": "1_%d" % at} for at in (1, 2, 3)]
        text, is_error = call(httpd, "queue", session=session, tab=a, steps=clicks)
        found = re.search(r"^%srun (\S+): step \d \(click\) has run \d+s; not run yet: " % re.escape(runs.RUNNING),
                          text)
        run_id = found.group(1) if found else ""
        check("a queue whose steps still run when it must answer says so first: its run id, the step running and the "
              "steps not run yet, then the steps so far, then how to wait or cancel",
              not is_error and run_id.startswith(a + "-")
              and text.endswith("queue_wait with run %s waits for it, up to 0.3s a call; queue_cancel stops it; a queue "
                                "on tab %s is refused until it ends" % (run_id, a)), text)
        refused, is_error = call(httpd, "queue", session=session, tab=a, steps=[{"tool": "take_snapshot"}])
        check("a queue on that tab is refused while the run goes on, naming it",
              is_error and "tab %s is still running %s" % (a, run_id) in refused, refused)
        answers = [text]
        while answers[-1].startswith(runs.RUNNING) and len(answers) < 20:
            answers.append(call(httpd, "queue_wait", session=session, run=run_id)[0])
        whole = "\n".join(answers)
        check("queue_wait gives what the steps did since the last answer, until it gives the run's end",
              answers[-1].startswith("--- run %s has ended" % run_id)
              and all(whole.count("--- %d click ok" % at) == 1 for at in (1, 2, 3)), whole)
        number = int(run_id.split("-")[1]) if "-" in run_id else 0
        lines = [line for line in logged(root, mine) if line.get("tab") == a]
        ran = "".join(line["text"] for line in lines if line["call"] == number and line["event"] == "ran")
        waits = [line["call"] for line in lines if line["event"] == "asked" and line["tool"] == "queue_wait"]
        check("a run that ended after its queue answered writes its whole report to that queue's lines, and each "
              "queue_wait call is a call of its own on the tab",
              all("--- %d click ok" % at in ran for at in (1, 2, 3)) and len(waits) == len(answers) - 1
              and all(wait > number for wait in waits), repr(lines[-6:]))
        text, is_error = call(httpd, "queue_wait", session=session, run=run_id)
        check("queue_wait on a run whose end was given says so",
              not is_error
              and text == "--- run %s has ended, and an earlier answer gave the last of its report" % run_id, text)
        text, is_error = call(httpd, "queue_wait", session=session, run=a + "-999")
        check("queue_wait refuses an id no queue of the session gave", is_error and "your session has no run" in text,
              text)
        cancelled, is_error = call(httpd, "queue_cancel", session=session, run=a + "-999")
        lines = logged(root, mine)[-2:]
        check("queue_wait and queue_cancel refused for their run are each a call line of the session's log, with what "
              "they were given and why",
              is_error and [(line["event"], line["tool"], line["arguments"], line["error"]) for line in lines] == [
                  ("call", "queue_wait", {"session": session, "run": a + "-999"}, text),
                  ("call", "queue_cancel", {"session": session, "run": a + "-999"}, cancelled)], repr(lines))


def queue_tools_cancel_offline():
    with queue_server() as on:
        httpd, session, mine, tabs, workers = on.httpd, on.session, on.mine, on.tabs, on.workers
        a = tab_opened(httpd, session, "https://example.com/a")
        answer_wait, stop_wait = runs.ANSWER_WAIT, runs.STOP_WAIT
        # Step 1 still runs when the queue answers and when the cancel comes, and outlasts STOP_WAIT.
        runs.ANSWER_WAIT, runs.STOP_WAIT, Process.wait = 0.3, 0.05, 0.6
        clicks = [{"tool": "click", "uid": "1_%d" % at} for at in (1, 2)]
        text, _ = call(httpd, "queue", session=session, tab=a, steps=clicks)
        found = re.search(r"run (\S+): ", text)
        run_id = found.group(1) if found else ""
        stopping = workers.get(a, tabs.target(mine, a), STAND_IN)._devtools
        answers = [call(httpd, "queue_cancel", session=session, run=run_id)[0]]
        while answers[-1].startswith(runs.RUNNING) and len(answers) < 20:
            answers.append(call(httpd, "queue_wait", session=session, run=run_id)[0])
        runs.STOP_WAIT = stop_wait
        check("queue_cancel begins no further step, and answers with the rest of the report, which says so first, "
              "with no page now to read once it stopped the tab's chrome-devtools-mcp",
              answers[-1].startswith("--- stopped before step 2: queue_cancel stopped the run; not run: 2 click")
              and "the page now" not in answers[-1], "\n".join(answers))
        check("and stops the tab's chrome-devtools-mcp when the step running outlasts STOP_WAIT",
              stopping is not None and not stopping.alive())
        runs.ANSWER_WAIT, Process.wait = answer_wait, 0.0
        text, is_error = call(httpd, "queue", session=session, tab=a, steps=[{"tool": "take_snapshot"}])
        check("so the tab's next queue runs, saying its uids are gone", not is_error and text.startswith("note:"),
              text[:120])


def queue_tools_closed_offline():
    with queue_server() as on:
        httpd, session, mine, tabs, workers = on.httpd, on.session, on.mine, on.tabs, on.workers
        a, b = (tab_opened(httpd, session, "https://example.com/%s" % n) for n in "ab")
        for tab in (a, b):
            call(httpd, "queue", session=session, tab=tab, steps=[{"tool": "take_snapshot"}])
        process = workers.get(b, tabs.target(mine, b), STAND_IN)._devtools
        on.chrome.targets.remove(on.chrome.find(tabs.target(mine, b)))
        call(httpd, "tab_list", session=session)
        check("tab_list stops the chrome-devtools-mcp of a tab closed outside the server",
              process is not None and not process.alive())
        again = workers.get(a, tabs.target(mine, a), STAND_IN)._devtools
        call(httpd, "tab_close", session=session, tabs=[a])
        check("closing a tab stops its chrome-devtools-mcp", not again.alive())


GROUPS = (tabs_sessions_offline, tabs_opening_offline, tabs_show_close_offline, tabs_no_window_offline,
          session_tools_start_offline, session_tools_tabs_offline, session_tools_needs_input_offline,
          session_tools_close_offline, pairing_offline, queue_tools_tab_open_offline, queue_tools_at_once_offline,
          queue_tools_running_offline, queue_tools_cancel_offline, queue_tools_closed_offline)
