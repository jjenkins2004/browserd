"""Answers a tab's dialog over a connection of browserd's own, the moment a step opens it.
README.md, "Agent Gotchas & Invariants", says when and why."""

import json

from ..chrome import cdp, listener

LATE = 5.0  # seconds a dialog may still open after the step before its handle_dialog, like an alert a script delays
POLL = 0.5


def ask(browser, method, session, wait):
    try:
        return browser.call(method, session, wait)
    except cdp.Late:
        raise cdp.Late("the page did not answer in %gs, as when a dialog is open on it: answer it with a handle_dialog "
                       "step first" % wait)


class Answerer(listener.Listener):
    def __init__(self, target, handle, connect):
        super().__init__(target, connect)
        self._handle, self._said = handle, None

    def listen(self, browser, session):
        self.ready.set()
        while not self.stopping.is_set():
            try:
                opened = browser.wait_for("Page.javascriptDialogOpening", session, POLL)
            except cdp.CdpError:
                continue  # none yet
            accept = self._handle.get("action") == "accept"
            prompt = {"promptText": self._handle["promptText"]} if "promptText" in self._handle else {}
            browser.call("Page.handleJavaScriptDialog", session, accept=accept, **prompt)
            typed = " with %s" % json.dumps(prompt["promptText"]) if accept and prompt else ""
            self._said = "the %s %s was %s%s as it opened" % (
                opened.get("type", "dialog"), json.dumps(opened.get("message", "")),
                "accepted" if accept else "dismissed", typed)
            return

    def answered(self, late):
        self.join(late)
        self.stop()
        self.join()
        return self._said
