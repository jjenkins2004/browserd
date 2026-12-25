"""A session's log and outputs folder, what the queue writes in them, the page field of a step's line, and the wait
after an action step (settle).
"""

import concurrent.futures
import json
import math
import os
import shutil
import tempfile
import threading
import time

from browser import system
from browser.chrome import cdp
from browser.protocol.ws import WebSocketError
from browser.records import record, recorder, recording, settle
from browser.tabs import devtools, sessions
from browser.records.state import Session, Tab
from browser.steps.runs import Runs
from browser.tabs.tabs import Tabs
from browser.tabs.worker import Workers
from browser.tools import queue_tool
from harness import FakeChrome, call, check, logged, open_session, serving, stand_in_state


class Letters:
    """Stands in for record's random: choice gives the letters of the ids given, in turn."""

    def __init__(self, *ids):
        self.letters = list("".join(ids))

    def choice(self, letters):
        return self.letters.pop(0)


def _parses(line):
    try:
        json.loads(line)
    except ValueError:
        return False
    return True


def records_offline():
    """record.paths, record.Call's lines and files, State.next_call, and sessions.paused."""
    root = tempfile.mkdtemp(prefix="browser-records-")
    try:
        session = Session("k3f9x2", "School", "  Apply: Acme / Backend!! ", 0, 0, None)
        log, outputs = record.paths(root, session)
        check("a session's log and outputs folder sit under logs/ and outputs/ by profile, named by its id and its "
              "label's words",
              log == os.path.join(root, "logs", "School", "k3f9x2-apply-acme-backend.jsonl")
              and outputs == os.path.join(root, "outputs", "School", "k3f9x2-apply-acme-backend"), repr((log, outputs)))
        check("a label with no words still names them",
              record.paths(root, session._replace(label="!!"))[1] == os.path.join(root, "outputs", "School",
                                                                                  "k3f9x2-session"))
        first = record.Call(log, outputs, "k3f9", 7, "queue")
        check("a call writes nothing until it has something to say",
              not os.path.exists(log) and not os.path.exists(outputs))
        first.asked({"tab": "k3f9", "steps": [{"tool": "take_snapshot", "note": "é"}]})
        saved = first.save(".txt")
        check("save makes a new, empty file in the outputs folder, named by an id of the tab ids' letters",
              os.path.dirname(saved) == outputs and os.path.getsize(saved) == 0 and saved.endswith(".txt")
              and len(os.path.basename(saved)) == record.ID_LENGTH + 4
              and set(os.path.basename(saved)[:record.ID_LENGTH]) <= set(record.LETTERS), saved)
        first.step(1, {"tool": "take_snapshot", "full": True}, 1000.5, 0.25, "ok", "uid=1_0 RootWebArea")
        first.answered("--- 1 take_snapshot ok 0.2s\nuid=1_0 RootWebArea")
        with open(log, encoding="utf-8") as handle:
            text = handle.read()
        lines = [json.loads(line) for line in text.splitlines()]
        check("each line is one JSON object, at first, with the call's tab and number, the text kept as written",
              len(lines) == 3 and all(list(line)[:3] == ["at", "tab", "call"] and line["tab"] == "k3f9"
                                      and line["call"] == 7 for line in lines) and "é" in text, text)
        check("asked holds the tool and what it was given",
              lines[0]["event"] == "asked" and lines[0]["tool"] == "queue"
              and lines[0]["arguments"]["steps"][0]["note"] == "é", repr(lines[0]))
        check("a step's line holds its number, tool, arguments, when it began, what it took, its outcome and reply, "
              "and the files saved since the line before",
              {key: value for key, value in lines[1].items() if key not in ("at", "tab", "call")} == {
                  "event": "step", "step": 1, "tool": "take_snapshot", "arguments": {"full": True}, "began": 1000.5,
                  "took": 0.25, "outcome": "ok", "reply": "uid=1_0 RootWebArea", "files": [saved]}, repr(lines[1]))
        check("and a file is listed on one line only",
              lines[2]["event"] == "answered" and "files" not in lines[2]
              and lines[2]["text"] == "--- 1 take_snapshot ok 0.2s\nuid=1_0 RootWebArea", repr(lines[2]))

        open(os.path.join(outputs, "aaaa.png"), "w").close()
        held, record.random = record.random, Letters("aaaa", "bbbb")
        try:
            again = first.save(".jpeg")
        finally:
            record.random = held
        check("an id any file in the folder has, whatever its extension, is not given again",
              again == os.path.join(outputs, "bbbb.jpeg"), again)

        made = []
        threads = [threading.Thread(target=lambda: made.append(first.save(".txt"))) for _ in range(20)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        check("files saved at once each get their own id",
              len({os.path.basename(path).split(".")[0] for path in made}) == 20, repr(sorted(made)))
        threads = [threading.Thread(target=record.write, args=(log, {"event": "call", "reply": "x" * 100000}))
                   for _ in range(10)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        with open(log, encoding="utf-8") as handle:
            whole = handle.read().splitlines()
        check("lines written at once never mix", len(whole) == 13 and all(map(_parses, whole)))
        record.write(log, {"event": "call", "reply": "cut \ud83d"})
        with open(log, encoding="utf-8") as handle:
            last = json.loads(handle.read().splitlines()[-1])
        check("a lone surrogate, as a page's text cut inside an emoji holds, is written as its JSON escape and read back",
              last["reply"] == "cut \ud83d", repr(last))

        workdir = tempfile.mkdtemp(prefix="browser-state-", dir=root)
        state = stand_in_state(workdir)
        numbers = [state.next_call("k3f9"), state.next_call("k3f9"), state.next_call("m2x7"), state.next_call("k3f9")]
        state.close()
        check("calls are numbered on their tab from 1, each tab on its own", numbers == [1, 2, 1, 3], repr(numbers))

        check("a session is paused after 30 minutes without a call, and not before",
              sessions.paused(session._replace(last_call=100), 100 + 30 * 60 + 1)
              and not sessions.paused(session._replace(last_call=100), 100 + 30 * 60 - 1))
        check("a closed session is not paused", not sessions.paused(session._replace(last_call=0, closed=1), 10 ** 6))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def recording_offline():
    """A queue's lines in its session's log, against a stand-in Chrome: a queue refused for its tab, and what is
    recorded as sent and as loaded; and the queue's description."""
    root = tempfile.mkdtemp(prefix="browser-records-")
    workdir = tempfile.mkdtemp(prefix="browser-state-")
    state = stand_in_state(workdir)
    session, other = open_session(state, "Record me"), open_session(state, "other")
    state.add_tab(Tab("zzzz", "School", "T404", session.id, time.time(), None))  # its page is gone from Chrome
    state.add_tab(Tab("yyyy", "School", "T405", other.id, time.time(), None))
    tabs, workers = Tabs(state, FakeChrome().connect), Workers(workdir)
    tools = [queue_tool(state, tabs, workers, {"take_snapshot": {}, "take_screenshot": {}}, Runs(), root)]
    httpd = serving(tools)
    try:
        described = tools[0]["inputSchema"]["properties"]["steps"]["description"]
        # The folders it names are named, not spelled out, so its length never hangs on the user's paths.
        whole = len(tools[0]["description"])
        check("the queue's description fits under Claude Code's cut at about 2,000 characters, naming the folders "
              "file tools may use", devtools.ROOTS_TEXT in tools[0]["description"] and whole < 1900, repr(whole))
        check("and names no path of this machine's, whose length would move it",
              devtools.DESKTOP not in tools[0]["description"] or system.NAME == "macOS", repr(whole))
        check("and the steps argument's description holds the step catalog",
              "\n  pick(" in described and "\n  take_snapshot(" in described, described[-300:])
        said = [call(httpd, "queue", session=session.id, steps=[{"tool": "take_snapshot"}], **given)
                for given in ({"tab": "zzzz/.."}, {"tab": "yyyy"}, {})]
        lines = [(line["event"], line["arguments"].get("tab"), line["error"], "call" in line)
                 for line in logged(root, session)]
        check("a queue refused for its tab, one not shaped like a tab id, another session's or none, is a call line of "
              "its session's log, numbered on no tab, and writes nothing else",
              all(is_error for _, is_error in said) and "is not a tab id" in said[0][0]
              and "no tab of this session" in said[1][0] and "tab is required" in said[2][0]
              and lines == [("call", "zzzz/..", said[0][0], False), ("call", "yyyy", said[1][0], False),
                            ("call", None, said[2][0], False)]
              and os.listdir(root) == ["logs"] and logged(root, other) == [], repr(lines))
        text, is_error = call(httpd, "queue", session=session.id, tab="zzzz", workspace=root, steps=[{"tool": "take_snapshot"}])
        check("a queue given a workspace is refused, naming it and asking for a /mcp reconnect",
              is_error and "workspace" in text and "reconnect browserd with /mcp" in text, text)
        refusal, is_error = call(httpd, "queue", session=session.id, tab="zzzz", steps=[{"tool": "new_page"}])
        lines = [(line["call"], line["event"], line.get("arguments"), line.get("text"))
                 for line in logged(root, session)[3:]]
        check("a queue refused for its arguments or its steps is recorded as sent, with the refusal as what came back, "
              "each call numbered on its tab",
              is_error and lines == [
                  (1, "asked", {"session": session.id, "tab": "zzzz", "workspace": root,
                                "steps": [{"tool": "take_snapshot"}]}, None),
                  (1, "answered", None, "error: %s" % text),
                  (2, "asked", {"session": session.id, "tab": "zzzz", "steps": [{"tool": "new_page"}]}, None),
                  (2, "answered", None, "error: %s" % refusal)], repr(lines))

        outputs = record.paths(root, session)[1]
        os.makedirs(outputs)
        with open(os.path.join(outputs, "steps.json"), "w") as handle:
            json.dump([{"tool": "take_snapshot"}, {"tool": "take_screenshot"}], handle)
        text, is_error = call(httpd, "queue", session=session.id, tab="zzzz", file="steps.json")
        lines = logged(root, session)[7:]
        check("a file named by a relative path is read from the session's outputs folder, and its steps recorded as "
              "loaded; a queue that cannot reach its tab is still recorded, with the error as what came back",
              is_error and [(line["call"], line["event"]) for line in lines] == [
                  (3, "asked"), (3, "loaded"), (3, "answered")]
              and lines[1]["steps"] == [{"tool": "take_snapshot"}, {"tool": "take_screenshot"}]
              and "is closed" in lines[2]["text"], repr(lines))
        with open(os.path.join(outputs, "bad.json"), "w") as handle:
            json.dump([{"tool": "new_page"}], handle)
        text, is_error = call(httpd, "queue", session=session.id, tab="zzzz", file="bad.json")
        lines = logged(root, session)[10:]
        check("a queue whose file holds a refused step records the file's steps with it",
              is_error and [(line["event"], line.get("steps")) for line in lines] == [
                  ("asked", None), ("loaded", [{"tool": "new_page"}]), ("answered", None)], repr(lines))
    finally:
        httpd.shutdown()
        httpd.server_close()
        state.close()
        shutil.rmtree(root, ignore_errors=True)
        shutil.rmtree(workdir, ignore_errors=True)


def recorder_offline():
    """record.Call holding a step's line until its recording closes, recording.cut, and recording.page built from a
    stand-in recording and read."""
    root = tempfile.mkdtemp(prefix="browser-records-")
    try:
        log, outputs = os.path.join(root, "log.jsonl"), os.path.join(root, "outputs")
        lines = lambda: [json.loads(line) for line in open(log, encoding="utf-8")] if os.path.exists(log) else []
        held, other = record.Call(log, outputs, "k3f9", 1, "queue"), record.Call(log, outputs, "m2p8", 1, "queue")
        held.asked({"tab": "k3f9"})
        open_one = recording.Recording(time.time())
        held.step(1, {"tool": "click", "uid": "1_2"}, open_one.began, 0.2, "ok", "clicked", open_one)
        held.step(2, {"tool": "take_snapshot"}, time.time(), 0.1, "ok", "a snapshot")
        held.answered("done")
        other.asked({"tab": "m2p8"})
        before = [(line["tab"], line["event"]) for line in lines()]
        open_one.page.set_result({"until": 300, "by": "step"})
        after = [(line["tab"], line["event"], line.get("page")) for line in lines()]
        check("a step's line with a recording waits for it to close, and the call's later lines wait behind it, but "
              "another call's do not",
              before == [("k3f9", "asked"), ("m2p8", "asked")]
              and after[2:] == [("k3f9", "step", {"until": 300, "by": "step"}), ("k3f9", "step", None),
                                ("k3f9", "answered", None)], repr((before, after)))

        check("a url keeps its host and path, never its user, query or fragment",
              recording.cut("https://me:pw@shop.example.com/cart/items?id=5&secret=1#top")
              == "shop.example.com/cart/items")
        check("and is cut to URL_MOST characters; a data: url keeps its media type alone",
              len(recording.cut("https://a.example/" + "x" * 300)) == recording.URL_MOST
              and recording.cut("data:text/html;base64,PGgxPg==") == "data:text/html")

        began = 1000.0
        made = recording.Recording(began)
        made.until, made.by = began + 2.0, "time"
        early = recording.Request("Fetch", "POST", "api.example/poll", "MAIN", began - 0.5, "one")
        early.response, early.status, early.done = began - 0.1, 200, began + 0.1
        made.requests["early"] = early
        for at in range(recording.REQUESTS_MOST + 5):
            made.requests[at] = recording.Request("Image", "GET", "img.example/%d.png" % at, "MAIN", began + 0.5, "one")
        # html (2) added with a div (3) and its p (4) inside; the span (5)'s text at 100, 200 and 500 ms and its
        # aria-busy at 600; the head (6)'s children at 700, which show nothing; and a ring that says it holds every
        # change only from 1.5 s on.
        events = [began * 1000 + 10, 2, 0, began * 1000 + 10, 3, 0, began * 1000 + 20, 4, 0,
                  began * 1000 + 100, 5, 3, began * 1000 + 200, 5, 3, began * 1000 + 500, 5, 3,
                  began * 1000 + 600, 5, 6, began * 1000 + 700, 6, recording.CHILDREN + recording.UNSHOWN]
        read = {"frame": "MAIN", "token": "abc123", "at": began + 2.5, "events": events,
                "elements": {"2": ["html", 1, 2], "3": ["div", 2, 1], "4": ["p", 3, 0], "5": ["span", 1, 0],
                             "6": ["head", 2, 0]},
                "names": ["class", "aria-busy"],
                "animations": [[began * 1000 + 50, 5, "animation", 1000, 0, "Infinity"]],
                "visibility": [[began * 1000 - 5000, "visible"]], "complete": began * 1000 + 1500}
        page = recording.page(made, "MAIN", {}, [read])
        group = page["changes"][0]
        rows = {row[1]: row for row in group["elements"]}
        columns = page["columns"]["elements"]
        check("a request in flight as the step began is sent below 0, and past REQUESTS_MOST the rest are counted",
              page["requests"][0] == ["Fetch", "POST", "api.example/poll", 0, -500, -100, 200, 100]
              and len(page["requests"]) == recording.REQUESTS_MOST
              and page["dropped"] == {"requests": 6}, repr(page["requests"][:2]))
        check("elements added into an element added in the same step are folded into it",
              set(rows) == {"html", "span", "head"} and rows["html"][columns.index("n")] == 2
              and rows["html"][columns.index("built")] == 20, repr(group))
        check("an element's row gives its kinds by place, its count, and its shortest and median gaps",
              group["kinds"][rows["span"][columns.index("kinds")]] == ["text", "aria-busy"]
              and rows["span"][columns.index("count")] == 4
              and rows["span"][columns.index("gaps")] == [100, 100], repr(group))
        unshown = columns.index("unshown")
        check("and how many of its changes showed nothing on the page, left out when none did",
              rows["head"][unshown:] == [1] and group["kinds"][rows["head"][columns.index("kinds")]] == ["children"]
              and len(rows["span"]) <= unshown, repr(group))
        check("the page's visibility as the step began comes from the history, and a loop's iterations are Infinity",
              page["visible"] == "visible" and page["animations"] == [[0, 5, "span", "animation", 50, 1000, 0,
                                                                       "Infinity"]], repr(page))
        check("changes the ring dropped are named in a note, by frame", any(
            "frame 0 before 1500 ms" in note for note in page["notes"]), repr(page.get("notes")))
    finally:
        shutil.rmtree(root, ignore_errors=True)


class Reads:
    """Stands in for the recorder's connection to a tab whose main frame's reads answer with no change, or with late
    are too late, as on a page whose main thread is busy; a frame on session GONE is one Chrome has dropped."""

    def __init__(self, late, events=(), lost=False):
        self.late, self.events, self.lost = late, list(events), lost

    def call(self, method, session=None, wait=None, **params):
        if self.lost:
            raise WebSocketError("the connection is closed")
        if session == "GONE":
            raise cdp.CdpError("%s: No frame for given id found" % method)
        if session == "SILENT":
            time.sleep(0.1)
            raise cdp.Late("%s did not answer in time" % method)
        if method == "Runtime.evaluate" and self.late:
            raise cdp.Late("Runtime.evaluate did not answer in time")
        if method == "Runtime.evaluate" and params["expression"] == recorder.FRAMED:
            return {"result": {"value": False}}
        if method == "Runtime.evaluate":
            return {"result": {"value": {"token": "t", "next": 0, "events": [], "elements": {}, "names": [],
                                         "animations": [], "visibility": [], "complete": 0}}}
        return {"executionContextId": 1, "bounds": {}, "targetInfo": {"url": "https://a.example/now"}}

    def next_event(self, timeout):
        return self.events.pop(0) if self.events else None

    def put_back(self, events):
        self.events[:0] = events

    def close(self):
        pass


def requests_offline():
    """How long the recorder follows a request: until Chrome says it ended, or the document that sent it has gone, on
    stand-in events of a tab whose main frame MAIN holds document one, and frame CHILD document inner."""
    now = time.time()

    def stepping():
        made = recorder.Recorder("MAIN", None)
        made._browser, made._main, made._attached = Reads(False), "S", now - 5
        made._learn({"id": "MAIN", "url": "https://a.example/", "loaderId": "one"}, "S")
        made._learn({"id": "CHILD", "parentId": "MAIN", "url": "https://a.example/in", "loaderId": "inner"}, "S")
        step = recording.Recording(now - 1)
        made._opened(step)
        return made, step

    def hear(made, method, session: str | None = "S", **params):
        made._hear({"method": method, "params": params, "sessionId": session})

    def send(made, request_id, loader, frame="MAIN", kind="Fetch"):
        hear(made, "Network.requestWillBeSent", requestId=request_id, loaderId=loader, frameId=frame, type=kind,
             wallTime=now - 0.5, timestamp=1.0, request={"url": "https://a.example/" + request_id})

    def replace(made, loader, frame="MAIN"):
        hear(made, "Page.frameNavigated", frame={"id": frame, "url": "https://a.example/" + loader, "loaderId": loader})

    def waited_on(made):
        return {hop.key for hop in made._settling._hops if settle._open_until(hop) == math.inf}

    def key(request_id):
        return hash("https://a.example/" + request_id)

    made, step = stepping()
    send(made, "old", "one")
    send(made, "preload", "two", kind="Script")
    send(made, "two", "two", kind="Document")
    send(made, "three", "three", kind="Document")
    replace(made, "two")
    old = step.requests["old"]
    check("a replaced document's requests end as it goes, for the step's line and for the wait",
          old.done is not None and old.error == recorder.UNFOLLOWED and key("old") not in waited_on(made), repr(old.error))
    check("the new document's, sent before it was there, do not, nor does the next navigation's",
          set(made._requests) == {"preload", "two", "three"}
          and waited_on(made) == {key("preload"), key("two"), key("three")}, repr(set(made._requests)))

    made, step = stepping()
    hear(made, "Target.targetCreated", session=None, targetInfo={"targetId": "worker", "type": "worker"})
    send(made, "worker", "", kind="Script")
    check("a web worker's own script is in the step's line but holds nothing, in this step or a later one",
          "worker" in step.requests and not made._requests and not waited_on(made))
    send(made, "worklet", "", kind="Script")
    replace(made, "two")
    check("a request Chrome names no document for ends with the one its frame held", not made._requests)

    made, step = stepping()
    send(made, "inside", "inner", frame="CHILD")
    send(made, "next", "next", frame="CHILD", kind="Document")
    send(made, "beside", "one")
    hear(made, "Page.frameDetached", frameId="CHILD", reason="remove")
    check("a removed frame's requests end with it, its next document's too, and no other frame's",
          set(made._requests) == {"beside"} and "CHILD" not in made._latest, repr(set(made._requests)))

    made, step = stepping()
    send(made, "inside", "inner", frame="CHILD")
    hear(made, "Network.webSocketCreated", requestId="socket", url="wss://a.example/live")
    replace(made, "two")
    check("the frames inside a replaced document go with it, and so do its websockets", not made._requests,
          repr(set(made._requests)))

    made, step = stepping()
    made._learn({"id": "CHILD", "parentId": "MAIN", "url": "https://b.example/", "loaderId": "far"}, "FAR")
    made._learn({"id": "GRAND", "parentId": "CHILD", "url": "https://b.example/in", "loaderId": "deep"}, "FAR")
    send(made, "loading", "loading", frame="GRAND", kind="Document")
    hear(made, "Page.frameDetached", frameId="CHILD", reason="remove")
    check("what a frame inside a removed one was loading ends with it, its navigation too",
          not made._requests and "GRAND" not in made._latest, repr((set(made._requests), set(made._latest))))

    made, step = stepping()
    made._followed["TAB"] = "T"
    send(made, "opened", "opened", frame="TAB", kind="Document")
    hear(made, "Target.targetDestroyed", session=None, targetId="TAB")
    check("a tab the page opened that closes as it loads holds nothing more",
          not made._requests and key("opened") not in waited_on(made), repr(set(made._requests)))

    made, step = stepping()
    made._followed["TAB"] = "T"
    made._learn({"id": "TAB", "url": "https://a.example/tab", "loaderId": "tab"}, "T")
    made._learn({"id": "AD", "parentId": "TAB", "url": "https://b.example/", "loaderId": "ad"}, "AD")
    send(made, "ad", "ad", frame="AD")
    made._unfollow()
    check("and one no longer followed takes the frames on sessions of their own with it",
          not made._requests and made._frames["AD"].gone, repr(set(made._requests)))

    made, step = stepping()
    for at in range(recorder.REQUESTS_HELD + 1):
        send(made, "many%d" % at, "one")
    check("past REQUESTS_HELD the oldest ends for the wait as for the log",
          "many0" not in made._requests and key("many0") not in waited_on(made)
          and step.requests["many0"].error == recorder.UNFOLLOWED)

    made, step = stepping()
    made._learn({"id": "CHILD", "parentId": "MAIN", "url": "https://b.example/", "loaderId": "far"}, "FAR")
    send(made, "inside", "far", frame="CHILD")
    hear(made, "Target.detachedFromTarget", session=None, sessionId="FAR")
    check("and so do those of a frame whose session is lost", not made._requests, repr(set(made._requests)))


def settle_offline():
    """settle.Settling, design1.ts's rule, judged on stand-in events, and the page field's wait."""
    acted = 1000.0  # seconds since the epoch; A is the same in ms
    A = acted * 1000

    def settling():
        return settle.Settling(A - 200)

    def judged(made, covered=A + 20000, framed=False) -> settle.Settled:
        made.start(A, framed)
        return made.judge(covered, covered) or settle.Settled("none", None, "no verdict")

    quiet = judged(settling())
    check("a step after which nothing happens ends QUIET after its action, quiet",
          (quiet.by, quiet.end - A, quiet.saw) == ("quiet", settle.QUIET, "quiet"), repr(vars(quiet)))

    made = settling()
    made.sent("r1", "Fetch", "MAIN", False, "a", A + 10)
    made.responded("r1", A + 200)
    made.finished("r1", A + 300)
    made.sent("r2", "Image", "MAIN", False, "b", A + 20)
    done = judged(made)
    check("a counted request holds the wait until its response, then QUIET more; an image counts for nothing",
          done.end - A == 200 + settle.QUIET, repr(vars(done)))

    made = settling()
    made.sent("r1", "Fetch", "MAIN", False, "poll", A)
    made.finished("r1", A + 100)
    made.sent("r2", "Fetch", "MAIN", False, "poll", A + 120)
    made.finished("r2", A + 900)
    repeat = judged(made)
    check("a url requested again since the step began is a repeat, and counts for nothing",
          repeat.end - A == 150, repr(vars(repeat)))

    made = settling()
    made.sent("r1", "Fetch", "MAIN", False, "stream", A + 10)
    made.responded("r1", A + 100)
    streamed = judged(made)
    check("one with a response that never finishes lets the wait go at its response",
          (streamed.by, streamed.end - A, streamed.saw) == ("quiet", 100 + settle.QUIET, "quiet"), repr(vars(streamed)))

    made = settling()
    made.sent("r1", "XHR", "MAIN", False, "slow", A - 150)
    capped = judged(made)
    check("one with no response holds the wait to the cap, which says what still held it",
          (capped.by, capped.end - A, capped.saw) == ("cap", settle.CAP, "1 requests open"), repr(vars(capped)))

    made = settling()
    made.sent("r1", "Fetch", "MAIN", False, "a", A + 10)
    made.start(A, False)
    check("the wait goes on while the reads have not reached the end, and stops at the cap all the same",
          made.judge(A + 30, A + 30) is None
          and getattr(made.judge(A + 30, A + settle.CAP), "by", None) == "cap")

    made = settling()
    made.changed(("MAIN", "t"), False, [A + 30, 7, recording.TEXT, A + 70, 8, recording.ADDED])
    changed = judged(made)
    check("a change holds the wait QUIET past it; an added element is its parent's change",
          changed.end - A == 30 + settle.QUIET, repr(vars(changed)))

    made = settling()
    made.changed(("MAIN", "t"), False, [A + 30, 7, recording.TEXT + recording.UNSHOWN,
                                        A + 70, 9, recording.CHILDREN + recording.UNSHOWN])
    check("a change that shows nothing on the page holds nothing", judged(made).end - A == settle.QUIET)

    made = settling()
    times = [A + 20 + 30 * place for place in range(40)]
    made.changed(("MAIN", "t"), False, [value for at in times for value in (at, 7, recording.STYLE)])
    churn = judged(made)
    check("an element changed CHURN_COUNT times under CHURN_GAP apart is churn, and its later changes hold nothing",
          (churn.end - A, churn.saw) == (100, "1 churning elements"), repr(vars(churn)))

    made = settling()
    made.changed(("FRAME", "t"), True, [A + 40, 7, recording.TEXT])
    made.sent("r1", "Fetch", None, False, "a", A + 10)
    made.finished("r1", A + 500)
    check("a cross-site frame's changes and a frame's requests count only when the step acted in a frame",
          judged(made).end - A == settle.QUIET and judged(made, framed=True).end - A == 550)

    made = settling()
    made.navigated("MAIN", "started", A + 5)
    made.sent("doc", "Document", "MAIN", True, "next", A + 8)
    made.responded("doc", A + 90)
    made.navigated("MAIN", "committed", A + 100)
    made.navigated("MAIN", "dcl", A + 400)
    made.finished("doc", A + 400)
    navigated = judged(made)
    check("a main-frame navigation holds the wait until DOMContentLoaded",
          navigated.end - A == 450, repr(vars(navigated)))

    made = settling()
    made.navigated("POP", "opened", A + 30)
    made.navigated("MAIN", "committed", A + 100)
    made.navigated("MAIN", "dcl", A + 120)
    made.navigated("POP", "committed", A + 200)
    made.navigated("POP", "dcl", A + 600)
    made.sent("r1", "Fetch", "POP", False, "a", A + 610)
    made.finished("r1", A + 900)
    opened = judged(made)
    check("a tab the page opened holds the wait until its own DOMContentLoaded, not the opener's, then its requests "
          "count",
          opened.end - A == 950, repr(vars(opened)))

    made = settling()
    made.navigated("POP", "opened", A + 30)
    made.navigated("POP", "closed", A + 300)
    closed = judged(made)
    check("one that closes before its document loads holds the wait no longer", closed.end - A == 350,
          repr(vars(closed)))

    made = settling()
    made.sent("r1", "Fetch", "MAIN", False, "a", A + 10)
    made.dialog(A + 200)
    made.tab(A + 30)
    dialog = judged(made)
    check("a dialog ends the wait as it opens, and the verdict says the page opened a tab",
          (dialog.by, dialog.end - A, dialog.tab) == ("dialog", 200, True), repr(vars(dialog)))

    made = settling()
    # The first transition read twice, a second property's the same ms, a loop, one that runs more than LOOPS
    # times, and an animation with no timing.
    made.animated(("MAIN", "t"), [[A + 10, 7, "transition", 300, 100, 1], [A + 10, 7, "transition", 300, 100, 1],
                                  [A + 10, 7, "transition", 500, 0, 1], [A + 20, 8, "animation", 1000, 0, "Infinity"],
                                  [A + 25, 10, "animation", 200, 0, settle.LOOPS + 1],
                                  [A + 30, 9, "animation", None, None, None]])
    animated = judged(made)
    check("a finite transition holds the wait to its delay and duration's end, each property's its own; a loop, one "
          "that runs more than LOOPS times, or one with no timing, does not",
          animated.end - A == 510 + settle.QUIET, repr(vars(animated)))

    made = settling()
    made.animated(("MAIN", "t"), [[A + 10, 7, "animation", 200, 0, settle.LOOPS]])
    check("one that runs LOOPS times holds the wait to its end",
          judged(made).end - A == 10 + 200 * settle.LOOPS + settle.QUIET)

    page = recording.Recording(acted - 0.2)
    page.until, page.by = acted + 2, "time"
    page.settled = animated
    built = recording.page(page, "MAIN", {}, [])
    check("the page field's wait gives when the action ended and the wait did, in ms after the step began, and why",
          built.get("wait") == {"acted": 200, "end": 760, "by": "quiet", "saw": "quiet"}, repr(built.get("wait")))

    def acting(browser, moved=None, ago=0.9):
        made = recorder.Recorder("MAIN", None)
        made._browser, made._main, made._attached = browser, "S", time.time() - 10
        made._learn({"id": "MAIN", "url": "https://a.example/", "loaderId": "one"}, "S")
        made._frame("OLD").session = "GONE"
        step, answer = recording.Recording(time.time() - ago - 0.1), concurrent.futures.Future()
        made._opened(step)
        if moved:
            made._moved({"frameId": "MAIN", "url": moved}, "S")
        made._start_settling(step, step.began + 0.1, None, answer)
        return made, answer

    def waiting(late, moved=None):
        made, answer = acting(Reads(late), moved)
        made._due(time.time())
        return answer

    quiet_page, busy_page = waiting(False), waiting(True)
    check("the recorder ends a wait once every frame has been read past its end, or failed at once as one Chrome dropped "
          "does, but never on a frame too late to answer",
          quiet_page.done() and quiet_page.result()[0].by == "quiet" and not busy_page.done())
    check("and gives the main frame's url, for the reply, only when it changed since the step began",
          quiet_page.result()[1] is None and waiting(False, "https://a.example/").result()[1] is None
          and waiting(False, "https://a.example/#next").result()[1] == "https://a.example/now")

    chrome = Reads(False)
    made, answer = acting(chrome, "https://a.example/#next")
    chrome.lost = True
    try:
        made._end("the recorder lost the tab")
    except WebSocketError:
        pass
    check("a wait ends when Chrome quits, also once the page's url has changed",
          answer.done() and answer.result()[0].by == "end" and answer.result()[1] is None)

    silent = {"method": "Target.attachedToTarget", "sessionId": "S",
              "params": {"sessionId": "SILENT", "targetInfo": {"type": "iframe"}}}
    moved = {"method": "Page.navigatedWithinDocument", "sessionId": "S",
             "params": {"frameId": "MAIN", "url": "https://a.example/#next"}}
    chrome = Reads(False, [silent] * 20 + [moved])
    made, answer = acting(chrome, ago=settle.CAP / 1000 - 0.2)
    began = time.time()
    made._due(began)
    check("a wait puts off the new frames left once its cap has come, however many do not answer, and says it gave up",
          answer.done() and time.time() - began < 1 and answer.result()[0].by == "cap" and silent in chrome.events,
          "%.1fs" % (time.time() - began))
    check("but still hears the rest, as that the page moved",
          answer.done() and answer.result()[1] == "https://a.example/now" and moved not in chrome.events)
