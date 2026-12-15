"""A session's record in the records folder: its log, logs/<profile>/<session>-<label>.jsonl, one JSON object a line,
and the files saved for its agent, outputs/<profile>/<session>-<label>/<id><extension>.

Every line starts with at, when it was written, in seconds since the epoch. A queue, queue_wait or queue_cancel call
is a Call, numbered on its tab (state.State.next_call); each of its lines carries its tab and call number, and its
event: asked, what it was given, as sent; loaded, the steps its file held; step, one per step that ran; answered, what
came back, or the error raised; ran, the whole report of a run that ended after the call had answered without it. A
line lists in files the files the call saved since its line before. An action step's line also holds page, what the
page did after it (recording.py), so it is written once its recording closes, and the call's later lines wait for it.
Every other tool's call in a session, and a queue, queue_wait or queue_cancel refused before it has a tab, is one line,
event call, written by called: the tool, its arguments, took, how many seconds it took, and answer, the text that came
back, or error, the error raised. A tab_open given steps logs them first as a queue call on its new tab.
"""

import json
import os
import random
import re
import threading
import time

LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"  # ids' letters, here and for tabs and sessions: none reads as another
ID_LENGTH = 4
_writing = threading.Lock()  # one line at a time, so lines from calls at once never mix
_naming = threading.Lock()  # one new file at a time, so two never take the same id


def paths(home, session):
    """(log, outputs): a session's log file and outputs folder in the records folder home, under its profile and named
    by its id, then its label as lowercase words joined by dashes, cut to 40 characters, or "session" when the label
    has no words."""
    words = re.sub(r"[^a-z0-9]+", "-", session.label.lower()).strip("-")[:40].strip("-")
    name = "%s-%s" % (session.id, words or "session")
    return (os.path.join(home, "logs", session.profile, name + ".jsonl"),
            os.path.join(home, "outputs", session.profile, name))


def write(log, entry):
    """Add entry to the log file as one line, after at, the time it is written."""
    line = json.dumps(dict({"at": round(time.time(), 3)}, **entry), ensure_ascii=False)
    with _writing:
        os.makedirs(os.path.dirname(log), exist_ok=True)
        # A lone surrogate, as a page's text cut inside an emoji holds, goes in as its JSON escape: it can't be UTF-8.
        with open(log, "a", encoding="utf-8", errors="backslashreplace", newline="\n") as handle:
            handle.write(line + "\n")


def called(log, tool, arguments, took, **outcome):
    """Write the call line of a call no Call records."""
    write(log, dict({"event": "call", "tool": tool, "arguments": arguments, "took": round(took, 3)}, **outcome))


class Call:
    """One queue, queue_wait or queue_cancel call on a tab, as its session's log records it."""

    def __init__(self, log, outputs, tab, number, tool):
        """
        Args:
            log (str): the session's log file.
            outputs (str): the session's outputs folder, made when the call saves its first file.
            tab (str): the tab the call is on.
            number (int): the call's number on its tab.
            tool (str): the tool called.
        """
        self.log, self.outputs, self.tab, self.number, self.tool = log, outputs, tab, number, tool
        self._saved = []  # files saved since the call's last line
        self._held = []  # (line, its step's recording or None) not yet written, in order
        self._holding = threading.Lock()

    def asked(self, arguments):
        self._write({"event": "asked", "tool": self.tool, "arguments": arguments})

    def loaded(self, steps):
        self._write({"event": "loaded", "steps": steps})

    def save(self, extension):
        """The path of a new, empty file in the outputs folder, named by an id no file there has, like k3f9.jpeg."""
        with _naming:
            os.makedirs(self.outputs, exist_ok=True)
            taken = {name.split(".")[0] for name in os.listdir(self.outputs)}
            while True:
                made = "".join(random.choice(LETTERS) for _ in range(ID_LENGTH))
                if made not in taken:
                    break
            path = os.path.join(self.outputs, made + extension)
            open(path, "x").close()
        self._saved.append(path)
        return path

    def step(self, number, step, began, took, outcome, reply, recording=None):
        """Write a step's line: began is when it began, in seconds since the epoch; took, how many seconds it took; and
        reply, what the report says of it under its heading. Given the step's recording.Recording, the line holds its
        page."""
        self._write({"event": "step", "step": number, "tool": step["tool"],
                     "arguments": {key: value for key, value in step.items() if key != "tool"},
                     "began": round(began, 3), "took": round(took, 3), "outcome": outcome, "reply": reply}, recording)

    def answered(self, text):
        self._write({"event": "answered", "text": text})

    def ran(self, text):
        self._write({"event": "ran", "text": text})

    def _write(self, entry, recording=None):
        entry = dict({"tab": self.tab, "call": self.number}, **entry)
        if self._saved:
            entry["files"], self._saved = self._saved, []
        with self._holding:
            self._held.append((entry, recording))
        if recording is not None:
            recording.page.add_done_callback(lambda _: self._flush())
        self._flush()

    def _flush(self):
        """Write the held lines, in order, up to the first whose recording's page is not yet built."""
        with self._holding:
            while self._held:
                entry, recording = self._held[0]
                if recording is not None:
                    if not recording.page.done():
                        return
                    entry["page"] = recording.page.result()
                del self._held[0]
                write(self.log, entry)
