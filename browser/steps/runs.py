"""A queue's steps on a thread of their own, so a call answers within ANSWER_WAIT however long they take: a run still
going by then answers with its id and its report so far, and queue_wait and queue_cancel reach it by that id.
README.md, "Agent Gotchas & Invariants", says why ANSWER_WAIT.
"""

import threading
import time

from ..records import record
from . import steps

ANSWER_WAIT = 50.0  # seconds a call waits for a run to end before answering with its report so far
STOP_WAIT = 5.0  # seconds queue_cancel gives the step running to end before it stops the tab's chrome-devtools-mcp
RUNNING = "--- still running: "  # how the report of a run still going begins


class Run:
    """One queue's steps, run on a thread of their own, and the report they have made so far.

    steps.run tells it the report so far as each step begins (begin), and begins no step once cancelled is set. answer
    gives an agent the report: the whole result when the run ends before any answer said it was still running; after
    one did, only what the steps did since the last answer. A run that ends after such an answer writes its whole
    report to the queue's record (record.Call.ran).
    """

    def __init__(self, session, tab, planned, call, work, touch, stop):
        """
        Args:
            session (str): the id of the session whose queue it is.
            tab (str): the tab its steps run on.
            planned (list[dict]): the steps, as checked.
            call (record.Call): the queue's record; its number makes the run's id, <tab>-<number>.
            work (callable): work(run) runs the steps, passing run to steps.run as progress, and returns its MCP
                result; it holds the tab's lock while it runs.
            touch (callable): marks the session as at work, as each step begins, so it never counts as paused.
            stop (callable): stops the tab's chrome-devtools-mcp, for cancel.
        """
        self.id = "%s-%s" % (tab, call.number)
        self.session, self.tab, self.call = session, tab, call
        self.cancelled = threading.Event()
        self._planned, self._work, self._touch, self._stop = planned, work, touch, stop
        self._lock, self._ended = threading.Lock(), threading.Event()
        self._result = self._error = None
        self._lines, self._images, self._running = [], [], None  # as of the step that began last
        self._returned = 0  # the number of the step that returned last
        self.stopped = False  # cancel stopped the tab's chrome-devtools-mcp under the step running
        self._given_lines = self._given_images = 0  # how much of _lines and _images answers have given
        self.shown = False  # an answer said it was still running, so the agent holds its id
        self._spent = False  # an answer gave its end

    def start(self):
        threading.Thread(target=self._go, daemon=True).start()

    def _go(self):
        try:
            result, error = self._work(self), None
        except Exception as exc:  # the steps never ran, or broke off; whoever waits on the run gets it, as a call would
            result, error = None, exc
        with self._lock:
            self._result, self._error, shown = result, error, self.shown
            self._ended.set()
        if shown:
            self.call.ran("error: %s" % error if result is None else result["content"][0]["text"])

    def begin(self, number, report, images):
        """Step number begins, with report and images as the steps before it left them; from steps.run."""
        self._touch()
        with self._lock:
            self._lines, self._images, self._running = list(report), list(images), (number, time.monotonic())

    def returned(self, number):
        """Step number has returned, though the run may still be reporting it; from steps.run."""
        self._returned = number

    def going(self):
        return not self._ended.is_set()

    def answer(self, wait):
        """The MCP result an agent gets after waiting up to wait seconds for the run to end; raises the error that
        ended it, as the call would have."""
        self._ended.wait(max(0.0, wait))
        with self._lock:
            if self._ended.is_set():
                return self._end()
            self.shown = True
            return self._so_far()

    def cancel(self):
        """Begin no further step, and stop the tab's chrome-devtools-mcp when the step running has not returned after
        STOP_WAIT, so that it fails at once."""
        self.cancelled.set()
        if not self._ended.wait(STOP_WAIT) and self._running is not None and self._running[0] != self._returned:
            self.stopped = True
            self._stop()

    def _end(self):
        if self._spent:
            said = "--- run %s has ended, and an earlier answer gave its report; the whole report is in %s" % (
                self.id, self.call.path(record.RAN))
            return {"content": [{"type": "text", "text": said}]}
        self._spent = True
        result, given = self._result, "\n".join(self._lines[:self._given_lines])
        self._result, self._lines, self._images = None, [], []  # given once, so a run kept for its id holds no images
        if self._error is not None:
            raise self._error
        assert result is not None  # _go sets one of the two
        if not self.shown:
            return result
        text, images = result["content"][0]["text"], result["content"][1:]
        if text.startswith(steps.STOPPED):
            head, _, rest = text.partition("\n")
        else:
            head, rest = "--- run %s has ended" % self.id, text
        new = rest[len(given):].lstrip("\n")  # the report only grows, but for the first line a stop puts before it
        return {"content": [{"type": "text", "text": head + ("\n" + new if new else "")}]
                + images[self._given_images:]}

    def _so_far(self):
        lines, images = self._lines[self._given_lines:], self._images[self._given_images:]
        self._given_lines, self._given_images = len(self._lines), len(self._images)
        if self._running is None:
            now, after = "its tab's chrome-devtools-mcp is still starting", 0
        else:
            number, began = self._running
            now, after = ("step %d (%s) has run %.0fs" % (number, self._planned[number - 1]["tool"],
                                                            time.monotonic() - began), number)
        later = ["%d %s" % (at, self._planned[at - 1]["tool"]) for at in range(after + 1, len(self._planned) + 1)]
        report = ["%srun %s: %s; not run yet: %s" % (RUNNING, self.id, now, ", ".join(later) or "nothing")] + lines
        report.append("--- queue_wait with run %s waits for it, up to %gs a call; queue_cancel stops it; a queue on "
                      "tab %s is refused until it ends" % (self.id, ANSWER_WAIT, self.tab))
        return {"content": [{"type": "text", "text": "\n".join(report)}] + images}


class Runs:
    """The runs going, and those an answer said were still running, by id; at most one going on a tab."""

    def __init__(self):
        self._lock = threading.Lock()
        self._runs = {}

    def start(self, run):
        """Start run, or start nothing and return the id of the run already going on its tab."""
        with self._lock:
            going = next((other.id for other in self._runs.values() if other.tab == run.tab and other.going()), None)
            if going is None:
                self._runs[run.id] = run
        if going is None:
            run.start()
        return going

    def get(self, run_id):
        with self._lock:
            return self._runs.get(run_id)

    def answer(self, run, began):
        """run.answer for a call that began at time.monotonic() began, so it answers ANSWER_WAIT after that at most;
        the run is forgotten once that gave its whole result, since no answer named its id."""
        try:
            return run.answer(ANSWER_WAIT - (time.monotonic() - began))
        finally:
            if not run.shown:
                with self._lock:
                    self._runs.pop(run.id, None)
