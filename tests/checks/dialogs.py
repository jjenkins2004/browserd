"""Checks the answers a queue gives a page's dialogs, over a stand-in connection to the tab."""

import time
from unittest import mock

from browser.chrome import cdp
from browser.steps import dialogs, steps
from checks.steps import folder, recorded, run_queue
from harness import FakeDevtools, check, text_of


class FakeDialogs:
    def __init__(self, opens=None):
        self.opens, self.waits, self.calls = opens, 0, []

    def call(self, method, session=None, **params):
        self.calls.append((method, params))
        return {"sessionId": "S1"} if method == "Target.attachToTarget" else {}

    def wait_for(self, event, session=None, timeout=20.0):
        self.waits += 1
        if self.opens is not None and self.waits >= self.opens:
            return {"type": "prompt", "message": "Your name?"}
        time.sleep(0.01)
        raise cdp.CdpError("%s never arrived" % event)

    def close(self):
        pass


def dialogs_answered():
    connection = FakeDialogs(opens=3)
    answerer = dialogs.Answerer("T1", {"tool": "handle_dialog", "action": "accept", "promptText": "Joshua"}, lambda: connection)
    answerer.start_listening()
    said = answerer.answered(2)
    check("a dialog that opens while the answerer listens is answered as the handle_dialog step asks",
          said == 'the prompt "Your name?" was accepted with "Joshua" as it opened'
          and ("Page.handleJavaScriptDialog", {"accept": True, "promptText": "Joshua"}) in connection.calls, repr((said, connection.calls)))
    connection = FakeDialogs()
    answerer = dialogs.Answerer("T1", {"tool": "handle_dialog", "action": "dismiss"}, lambda: connection)
    answerer.start_listening()
    check("no dialog within the late wait leaves nothing answered", answerer.answered(0.02) is None
          and all(method != "Page.handleJavaScriptDialog" for method, _ in connection.calls), repr(connection.calls))

    def unreachable():
        raise cdp.CdpError("nothing is listening")

    answerer = dialogs.Answerer("T1", {"tool": "handle_dialog", "action": "accept"}, unreachable)
    answerer.start_listening()
    check("an answerer that cannot reach the tab answers nothing", answerer.answered(0.2) is None)


def dialogs_in_a_queue():
    saved = dialogs.Answerer
    with folder() as workdir, mock.patch.object(dialogs, "Answerer", saved):  # only so it is put back
        called = recorded(workdir)
        later = FakeDialogs(opens=5)
        fake = FakeDevtools([([{"type": "text", "text": "Successfully clicked on the element"}], False)])
        result = run_queue(fake, 7, [{"tool": "click", "uid": "1_1"}, {"tool": "handle_dialog", "action": "dismiss"}],
                           called, target="T1", connect=lambda: later)
        report = text_of(result["content"])
        check("a dialog that opens after its click is done is still answered by the handle_dialog step after it, "
              "dismissed as it asks",
              not report.startswith(steps.STOPPED) and "--- 2 handle_dialog ok" in report
              and 'the prompt "Your name?" was dismissed as it opened' in report
              and [tool for tool, _ in fake.calls] == ["click"]
              and ("Page.handleJavaScriptDialog", {"accept": False}) in later.calls, report)
        dialogs.Answerer = lambda target, handle, connect: saved(target, handle, lambda: FakeDialogs(opens=1))
        fake = FakeDevtools([([{"type": "text", "text": "Successfully clicked on the element"}], False)])
        result = run_queue(fake, 7, [{"tool": "click", "uid": "1_1"}, {"tool": "handle_dialog", "action": "accept"}],
                           called, target="T1")
        report = text_of(result["content"])
        check("the dialog a handle_dialog step waits on is answered by the queue's own answerer, not chrome-devtools-mcp",
              not report.startswith(steps.STOPPED) and "--- 2 handle_dialog ok" in report and "was accepted as it opened" in report
              and [tool for tool, _ in fake.calls] == ["click"], report)
        dialogs.Answerer = lambda target, handle, connect: saved(target, handle, lambda: FakeDialogs())
        fake = FakeDevtools([([{"type": "text", "text": "Successfully clicked on the element"}], False),
                             ([{"type": "text", "text": "Error: No open dialog found"}], True)])
        with mock.patch.object(dialogs, "LATE", 0.02):
            result = run_queue(fake, 7, [{"tool": "click", "uid": "1_1"}, {"tool": "handle_dialog", "action": "accept"}],
                               called, target="T1")
        check("when no dialog opens, the handle_dialog step goes to chrome-devtools-mcp and fails as it says",
              text_of(result["content"]).startswith(steps.STOPPED) and "No open dialog found" in text_of(result["content"])
              and [tool for tool, _ in fake.calls][:2] == ["click", "handle_dialog"], text_of(result["content"]))
        made = []
        dialogs.Answerer = lambda target, handle, connect: made.append(handle) or saved(target, handle, lambda: FakeDialogs())
        fake = FakeDevtools([([{"type": "text", "text": "ran"}], False),
                             ([{"type": "text", "text": "Successfully accepted the dialog"}], False)])
        result = run_queue(fake, 7, [{"tool": "evaluate_script", "function": "() => confirm('x')"},
                                     {"tool": "handle_dialog", "action": "accept"}], called, target="T1")
        check("no answerer races a tool that answers its own dialogs",
              made == [] and not text_of(result["content"]).startswith(steps.STOPPED) and [tool for tool, _ in fake.calls] == ["evaluate_script", "handle_dialog"],
              text_of(result["content"]))
        dialogs.Answerer = lambda target, handle, connect: saved(target, handle, lambda: FakeDialogs(opens=1))
        fake = FakeDevtools([([{"type": "text", "text": "Error: Element uid 1_1 not found"}], True)])
        report = text_of(run_queue(fake, 7, [{"tool": "click", "uid": "1_1"}, {"tool": "handle_dialog", "action": "accept"},
                                             {"tool": "handle_dialog", "action": "dismiss"}], called, target="T1")["content"])
        check("a dialog answered for a step that then failed is still reported",
              "was accepted as it opened, though its handle_dialog step did not run" in report, report)


GROUPS = (dialogs_answered, dialogs_in_a_queue)
