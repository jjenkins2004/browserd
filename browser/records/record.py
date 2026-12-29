"""A session's record in the records folder: its log, a JSON line for each call and step (README.md, "The log's lines"),
and the files saved for its agent."""

import json
import os
import random
import re
import threading
import time

LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"  # tab and session ids use them too; none reads as another
ID_LENGTH = 4
_writing = threading.Lock()  # one line at a time, so lines from calls at once never mix
_naming = threading.Lock()  # one new file at a time, so two never take the same id


def paths(home, session):
    words = re.sub(r"[^a-z0-9]+", "-", session.label.lower()).strip("-")[:40].strip("-")
    name = "%s-%s" % (session.id, words or "session")
    return (os.path.join(home, "logs", session.profile, name + ".jsonl"),
            os.path.join(home, "outputs", session.profile, name))


def write(log, entry):
    line = json.dumps(dict({"at": round(time.time(), 3)}, **entry), ensure_ascii=False)
    with _writing:
        os.makedirs(os.path.dirname(log), exist_ok=True)
        # A lone surrogate, as a page's text cut inside an emoji holds, goes in as its JSON escape: it can't be UTF-8.
        with open(log, "a", encoding="utf-8", errors="backslashreplace", newline="\n") as handle:
            handle.write(line + "\n")


def called(log, tool, arguments, took, **outcome):
    write(log, dict({"event": "call", "tool": tool, "arguments": arguments, "took": round(took, 3)}, **outcome))


class Call:
    def __init__(self, log, outputs, tab, number, tool):
        self.log, self.outputs, self.tab, self.number, self.tool = log, outputs, tab, number, tool
        self._saved = []
        self._held = []
        self._holding = threading.Lock()

    def asked(self, arguments):
        self._write({"event": "asked", "tool": self.tool, "arguments": arguments})

    def loaded(self, steps):
        self._write({"event": "loaded", "steps": steps})

    def save(self, extension):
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
        with self._holding:
            while self._held:
                entry, recording = self._held[0]
                if recording is not None:
                    if not recording.page.done():
                        return
                    entry["page"] = recording.page.result()
                del self._held[0]
                write(self.log, entry)
