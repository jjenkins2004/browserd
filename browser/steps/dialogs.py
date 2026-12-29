"""Answers a tab's dialog over a connection of browserd's own, the moment a step opens it.
README.md, "Agent Gotchas & Invariants", says when and why."""

import json
import threading

from ..chrome import cdp
from ..protocol.ws import WebSocketError

LATE = 5.0  # seconds a dialog may still open after the step before its handle_dialog, like an alert a script delays
READY_WAIT = 10.0
POLL = 0.5


class Answerer(threading.Thread):
    def __init__(self, target, handle, connect):
        super().__init__(daemon=True)
        self._target, self._handle = target, handle
        self._connect = connect
        self._stopping = threading.Event()  # not _stop, which Thread itself uses before Python 3.13
        self._ready = threading.Event()
        self.opened = None

    def start_listening(self):
        self.start()
        self._ready.wait(READY_WAIT)

    def run(self):
        try:
            browser = self._connect()
            try:
                session = browser.call("Target.attachToTarget", targetId=self._target, flatten=True)["sessionId"]
                browser.call("Page.enable", session)
                self._ready.set()
                while not self._stopping.is_set():
                    try:
                        opened = browser.wait_for("Page.javascriptDialogOpening", session, timeout=POLL)
                    except cdp.CdpError:
                        continue  # none yet
                    answer = {"accept": self._handle.get("action") == "accept"}
                    if "promptText" in self._handle:
                        answer["promptText"] = self._handle["promptText"]
                    browser.call("Page.handleJavaScriptDialog", session, **answer)
                    self.opened = opened
                    return
            finally:
                browser.close()
        except (cdp.CdpError, WebSocketError, OSError):
            pass  # nothing answered, so the handle_dialog step goes to chrome-devtools-mcp as it would have
        finally:
            self._ready.set()

    def stop(self):
        self._stopping.set()

    def answered(self, late):
        self.join(late)
        self.stop()
        self.join()
        if self.opened is None:
            return None
        said = "accepted" if self._handle.get("action") == "accept" else "dismissed"
        if said == "accepted" and "promptText" in self._handle:
            said += " with %s" % json.dumps(self._handle["promptText"])
        return "the %s %s was %s as it opened" % (
            self.opened.get("type", "dialog"), json.dumps(self.opened.get("message", "")), said)
