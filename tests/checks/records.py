"""A session's log and outputs folder, and what the queue writes in them.
"""

import json
import os
import shutil
import tempfile
import threading
import time

from browser import system
from browser.records import record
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
