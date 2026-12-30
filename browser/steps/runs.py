"""A queue's steps on a thread of their own, so a call answers within ANSWER_WAIT however long they take; queue_wait and
queue_cancel reach a run still going by its id. README.md, "Agent Gotchas & Invariants", says why ANSWER_WAIT."""

import threading
import time

from . import steps
from ..protocol import mcp

ANSWER_WAIT = 50.0  # seconds
STOP_WAIT = 5.0  # seconds
RUNNING = "--- still running: "


class Run:
    def __init__(self, session, tab, planned, call, work, touch, stop):
        self.id = "%s-%03d" % (tab, call.number)
        self.session, self.tab, self.call = session, tab, call
        self.cancelled = threading.Event()
        self._planned, self._work, self._touch, self._stop = planned, work, touch, stop
        self._lock, self._ended = threading.Lock(), threading.Event()
        self._report, self._step, self._began = ("", []), 0, 0.0  # its text and images as of the step that began last
        self._busy = False  # True from a step's begin until it returns
        self.stopped = False  # cancel stopped the tab's chrome-devtools-mcp under the step running
        self.given = None  # the text, and how many images, answers gave with the run's id; None while no agent has it
        self._result = None  # what the steps gave, or the exception that ended them, until an answer gives it

    def go(self):
        try:
            result = self._work(self)
        except Exception as exc:  # the steps never ran, or broke off; whoever waits on the run gets it, as a call would
            result = exc
        with self._lock:
            self._result, self._report, shown = result, ("", []), self.given is not None
            self._ended.set()
        if shown:  # the call was logged as still running, so the whole report goes to the session's log here
            report = "error: %s" % result if isinstance(result, Exception) else result["content"][0]["text"]
            self.call.line("ran", text=report)

    def begin(self, number, report, images):
        self._touch()
        with self._lock:
            self._report, self._step, self._began = ("\n".join(report), list(images)), number, time.monotonic()
            self._busy = True

    def returned(self):
        self._busy = False

    def going(self):
        return not self._ended.is_set()

    def answer(self, wait):
        self._ended.wait(max(0.0, wait))
        with self._lock:
            return self._so_far() if self.going() else self._end()

    def cancel(self):
        self.cancelled.set()
        # A step that has returned is only being reported.
        if not self._ended.wait(STOP_WAIT) and self._busy:
            self.stopped = True
            self._stop()

    def _end(self):
        result, self._result = self._result, None  # given once, so a run kept for its id holds no images
        if result is None:
            said = "--- run %s has ended, and an earlier answer gave the last of its report" % self.id
            return {"content": mcp.said(said)}
        if isinstance(result, Exception):
            raise result
        if self.given is None:
            return result
        text, head = result["content"][0]["text"], "--- run %s has ended" % self.id
        if text.startswith(steps.STOPPED):
            head, _, text = text.partition("\n")
        return self._rest(head, text, result["content"][1:])

    def _so_far(self):
        now = "its tab's chrome-devtools-mcp is still starting"
        if self._step:
            now = "step %d (%s) has run %.0fs" % (self._step, self._planned[self._step - 1]["tool"],
                                                  time.monotonic() - self._began)
        later = ["%d %s" % (at, step["tool"]) for at, step in enumerate(self._planned, 1) if at > self._step]
        return self._rest("%srun %s: %s; not run yet: %s" % (RUNNING, self.id, now, ", ".join(later) or "nothing"),
                          *self._report,
                          "--- queue_wait with run %s waits for it, up to %gs a call; queue_cancel stops it; a queue "
                          "on tab %s is refused until it ends" % (self.id, ANSWER_WAIT, self.tab))

    def _rest(self, head, text, images, tail=""):
        given, seen = self.given or ("", 0)
        self.given = text, len(images)
        # The report only grows, but for the first line a stop puts before it.
        parts = head, text[len(given):].lstrip("\n"), tail
        return {"content": mcp.said("\n".join(part for part in parts if part)) + images[seen:]}


class Runs:
    def __init__(self):
        self._lock, self._runs = threading.Lock(), {}

    def start(self, run):
        with self._lock:
            going = next((other.id for other in self._runs.values() if other.tab == run.tab and other.going()), None)
            if going:
                raise mcp.ToolError("tab %s is still running %s: queue_wait with run %s waits for it, and queue_cancel "
                                    "stops it" % (run.tab, going, going))
            self._runs[run.id] = run
            threading.Thread(target=run.go, daemon=True).start()
        return run

    def get(self, session, run_id):
        run = self._runs.get(run_id)
        if run is None or run.session != session:
            raise mcp.ToolError("your session has no run %s: a queue gives a run's id when its steps are still running "
                                "after %gs, and browserd forgets its runs when it restarts" % (run_id, ANSWER_WAIT))
        return run

    def answer(self, run, began):
        try:
            return run.answer(ANSWER_WAIT - (time.monotonic() - began))
        finally:
            if run.given is None:  # no answer gave its id, so no call can ask for it again
                with self._lock:
                    self._runs.pop(run.id, None)
