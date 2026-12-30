"""Checks a queue's run and its report against a stand-in chrome-devtools-mcp: what stops it, what it waits for, how it is
cancelled."""

import json
import os
import re
import tempfile
import threading
import time
import types
from unittest import mock

from browser.chrome import cdp
from browser.records import record, recording, settle
from browser.steps import runs, steps
from browser.tabs.worker import Workers
from harness import FakeDevtools, STAND_IN, check, text_of


def folder():
    return tempfile.TemporaryDirectory(prefix="browser-steps-", ignore_cleanup_errors=True)


def recorded(workdir):
    return record.Call(os.path.join(workdir, "log.jsonl"), workdir, "k3f9", 1, "queue")


def unreachable():
    raise cdp.CdpError("no Chrome is behind this check, so no input was sent")


def run_queue(devtools, page_id, planned, call, restarted=False, target="T1", connect=unreachable, watcher=None,
              progress=None, recorder=None):
    worker = types.SimpleNamespace(page_id=page_id, target_id=target, connect=connect, watcher=watcher,
                                   recorder=recorder)
    progress = progress or types.SimpleNamespace(cancelled=threading.Event(), stopped=False, begin=lambda *_: None,
                                                 returned=lambda _: None)
    return steps.run(devtools, worker, planned, call, progress, restarted)


class Unready(FakeDevtools):
    def __init__(self, answers, found):
        super().__init__(answers)
        self.found = found

    def text(self, tool, arguments, wait=None):
        if arguments.get("function") != steps.NOT_INTERACTIVE_JS:
            return super().text(tool, arguments, wait)
        self.calls.append((tool, arguments))
        return "Script ran on page and returned:\n```json\n%s\n```" % json.dumps(self.found)


class Lost(FakeDevtools):
    def text(self, tool, arguments, wait=None):
        self.calls.append((tool, arguments))
        raise cdp.CdpError("Error: No page found")


class Blocked:
    def text(self, tool, arguments, wait=None):
        raise cdp.CdpError("# Open dialog\nalert: Heads up.\nCall handle_dialog to handle it before continuing.")


class Waits:
    def __init__(self, *answers):
        self.answers, self.settled = list(answers), []

    def open(self, began):
        return recording.Recording(began)

    def settle(self, made, acted, cancelled=None):
        self.settled.append(made)
        return self.answers.pop(0)

    def ended(self, made, at):
        pass


class Cancelled:
    def __init__(self):
        self.cancelled, self.begun, self.stopped = threading.Event(), [], False

    def begin(self, number, report, images):
        self.begun.append(number)
        self.cancelled.set()

    def returned(self, number):
        pass


def queue_reports():
    with folder() as workdir:
        image = {"type": "image", "data": "AAAA", "mimeType": "image/png"}
        fake = FakeDevtools([([{"type": "text", "text": "Filled"}], False), ([{"type": "text", "text": "shot"}, image], False),
                             ([{"type": "text", "text": "Element uid 9_9 not found"}], True)])
        planned = [{"tool": "fill", "uid": "1_2", "value": "x"}, {"tool": "take_screenshot", "fullPage": True},
                   {"tool": "click", "uid": "9_9"}, {"tool": "fill", "uid": "1_3", "value": "y"}]
        called = record.Call(os.path.join(workdir, "run.jsonl"), workdir, "k3f9", 4, "queue")
        result = run_queue(fake, 7, planned, called)
        content = result["content"]
        report = text_of(content)
        check("a queue that stopped at a failure says so in its first line, and is not an error result, so its "
              "images reach Claude Code's agent", report.startswith("--- stopped at step 3 (click FAILED); ")
              and "isError" not in result, report)
        check("every step is sent with the tab's page id", all(args.get("pageId") == 7 for _, args in fake.calls))
        check("a fill reads its element before it runs", fake.calls[0][0] == "evaluate_script"
              and fake.calls[0][1]["args"] == ["1_2"], repr(fake.calls[0]))
        check("a step's own arguments are passed through", fake.calls[1] == ("fill", {"uid": "1_2", "value": "x", "pageId": 7}))
        check("the queue stops at the first failure", [tool for tool, _ in fake.calls] == [
            "evaluate_script", "fill", "take_screenshot", "click", "take_snapshot"], repr(fake.calls))
        check("the report heads each step with its number, tool and outcome",
              "--- 1 fill ok" in report and "--- 3 click FAILED" in report, report)
        check("its first line names the steps not run", report.splitlines()[0].endswith("; not run: 4 fill"), report)
        found = re.search(r"\n--- the page now is saved whole to (\S+); a take_snapshot or take_screenshot step "
                          r"shows it$", report)
        now = found.group(1) if found else ""
        check("the report ends with where the page now is saved, in the outputs folder, not a view of it",
              os.path.dirname(now) == workdir and "RootWebArea" not in report, report)
        check("and saves that snapshot whole",
              bool(now) and open(now, encoding="utf-8").read().endswith("  uid=1_1 generic\n"))
        with open(called.log, encoding="utf-8") as handle:
            lines = [json.loads(line) for line in handle]
        check("each step that ran is a line of the call's log: when it began, what it took, its outcome and its reply",
              [(line["event"], line["step"], line["tool"], line["outcome"]) for line in lines] == [
                  ("step", 1, "fill", "ok"), ("step", 2, "take_screenshot", "ok"), ("step", 3, "click", "FAILED")]
              and all(line["began"] > time.time() - 60 and 0 <= line["took"] < 60 for line in lines)
              and "Element uid 9_9 not found" in lines[2]["reply"], repr(lines))
        shot = lines[1]["arguments"].get("filePath", "") if len(lines) == 3 else ""
        check("a screenshot given no filePath is saved in the outputs folder, and its step's line names the file; the "
              "page now is no step's", os.path.dirname(shot) == workdir and lines[1].get("files") == [shot]
              and "files" not in lines[0] and now not in json.dumps(lines), repr(lines))
        check("an image a step returned comes back as an image", content[1:] == [image])


def queue_places_screenshots():
    planned = [{"tool": "click", "uid": "1_1"}, {"tool": "take_screenshot", "fullPage": True},
               {"tool": "take_screenshot", "format": "jpeg"}, {"tool": "take_screenshot", "filePath": "/tmp/mine.png"}]
    asked = []
    save = lambda extension: asked.append(extension) or "/job/outputs/k3f9" + extension
    placed = [steps._placed(step, save) for step in planned]
    check("a take_screenshot with no filePath is given a new file in the outputs folder",
          placed[1] == {"tool": "take_screenshot", "fullPage": True, "filePath": "/job/outputs/k3f9.png"},
          repr(placed))
    check("with the extension its format asks for", placed[2].get("filePath") == "/job/outputs/k3f9.jpeg",
          repr(placed))
    check("a filePath the step gives, and every other step, is left as it is, and saves nothing",
          placed[0] == planned[0] and placed[3] == planned[3] and asked == [".png", ".jpeg"], repr(asked))
    placed = steps._placed({"tool": "take_screenshot"}, save)
    check("a screenshot of the viewport with no format is saved as browserd takes it, a JPEG",
          placed.get("filePath") == "/job/outputs/k3f9.jpeg", repr(placed))


def queue_cuts_replies():
    with folder() as workdir:
        long = "x" * (steps.REPLY_MOST + 10)
        report = text_of(run_queue(FakeDevtools([([{"type": "text", "text": long}], False)]), 3, [{"tool": "evaluate_script"}],
                                   recorded(workdir))["content"])
        found = re.search(r"\(10 characters more; the whole reply is saved to (\S+)\)$", report)
        check("a step's reply longer than REPLY_MOST is cut, and the whole of it saved",
              found is not None and os.path.dirname(found.group(1)) == workdir
              and open(found.group(1), encoding="utf-8").read() == long + "\n", report[-200:])
        report = text_of(run_queue(FakeDevtools([([{"type": "text", "text": long + " cut \ud83d"}], False)]), 3,
                                   [{"tool": "evaluate_script"}], recorded(workdir))["content"])
        found = re.search(r"the whole reply is saved to (\S+)\)$", report)
        check("and a long reply holding a lone surrogate is saved with it escaped",
              found is not None and open(found.group(1), encoding="utf-8").read() == long + " cut \\ud83d\n", report[-200:])
        lines = "\n".join("line %05d %s" % (n, "y" * 80) for n in range(1000))
        report = text_of(run_queue(FakeDevtools([([{"type": "text", "text": lines}], False)]), 3, [{"tool": "evaluate_script"}],
                                   recorded(workdir))["content"])
        kept = report.split("\n--- (")[0].split("\n")[-1]
        check("a reply of many lines is cut after a whole line", re.fullmatch(r"line \d{5} y{80}", kept) is not None, kept)
        long_json = "Script ran on page and returned:\n```json\n" + "x" * (steps.REPLY_MOST + 10) + "\n```"
        report = text_of(run_queue(FakeDevtools([([{"type": "text", "text": long_json}], False)]), 3,
                                   [{"tool": "evaluate_script"}], recorded(workdir))["content"])
        check("a long one-line script result is cut mid-line, not dropped", report.count("x") >= steps.REPLY_MOST - 100,
              repr(len(report)))

        class LongPage(FakeDevtools):
            def text(self, tool, arguments, wait=None):
                return "## Latest page snapshot\n" + "\n".join('uid=1_%d button "Button %d"' % (n, n) for n in range(2000))

        report = text_of(run_queue(LongPage([([{"type": "text", "text": "Error: Element uid 9_9 not found"}], True)]), 3,
                                   [{"tool": "click", "uid": "9_9"}], recorded(workdir))["content"])
        check("a stopped queue's report holds none of a long page now, only where it is saved",
              "Button 1999" not in report and "the page now is saved whole to %s" % os.path.join(workdir, "") in report
              and len(report) < 500,
              "%d: %s" % (len(report), report[-200:]))


def queue_meets_dialogs():
    with folder() as workdir:
        called = recorded(workdir)
        dialog = "# Open dialog\nalert: Heads up.\nCall handle_dialog to handle it before continuing."
        fake = FakeDevtools([([{"type": "text", "text": "Error: Failed to interact with the element with uid 1_1.\n" + dialog}], True),
                             ([{"type": "text", "text": "Successfully accepted the dialog\n## Pages\n1: Other tab (https://example.com) [selected]\n2: Mine\n"
                                                        "Note: the previously selected page was closed. Page 3 is now selected."}], False)])
        result = run_queue(fake, 7, [{"tool": "click", "uid": "1_1"}, {"tool": "handle_dialog", "action": "accept"}], called)
        report = text_of(result["content"])
        check("a click that opened a dialog counts as done, so the handle_dialog after it runs",
              not report.startswith(steps.STOPPED) and "--- 1 click ok" in report and "--- 2 handle_dialog ok" in report, report)
        check("and chrome-devtools-mcp's list of every page, and its note on which it selected, are left out of a report",
              "Other tab" not in report and "previously selected" not in report, report)
        fake = FakeDevtools([([{"type": "text", "text": "Error: A dialog is open (alert: Heads up.).\n" + dialog}], True)])
        report = text_of(run_queue(fake, 7, [{"tool": "click", "uid": "1_1"}], called)["content"])
        check("a step refused because a dialog was already open still fails", "--- 1 click FAILED" in report, report)
        blocked = Blocked()
        report = text_of(run_queue(blocked, 7, [{"tool": "expect", "uid": "1_1", "value": "x"}], called)["content"])
        check("a checked step a dialog stopped still fails, since its read-back never ran", "--- 1 expect FAILED" in report, report)


def queue_loses_its_page():
    with folder() as workdir:
        called = recorded(workdir)
        lost = ("Note: the browser was restarted or reconnected since the last call. Page ids have changed. Call "
                "list_pages to see open pages.\nError: No page found")
        report = text_of(run_queue(FakeDevtools([([{"type": "text", "text": lost}], True)]), 7,
                                   [{"tool": "click", "uid": "1_1"}], called)["content"])
        check("a step whose page chrome-devtools-mcp lost says what the next queue does, never to call list_pages, "
              "and only once", "--- 1 click FAILED" in report and report.count(steps.LOST_PAGE) == 1
              and "list_pages" not in report, report)
        report = text_of(run_queue(Lost([]), 7, [{"tool": "move_at", "x": 1, "y": 1}], called)["content"])
        check("and so does a queue whose page only the snapshot after a failed step finds lost",
              "--- the page now: no snapshot (%s)" % steps.LOST_PAGE in report, report)
        own = "Error: No page found for /jobs/123"
        report = text_of(run_queue(FakeDevtools([([{"type": "text", "text": own}], True)]), 7,
                                   [{"tool": "evaluate_script", "function": "() => go()"}], called)["content"])
        check("but a page's own error that begins the same way is left as it is",
              own in report and steps.LOST_PAGE not in report, report)
        fake = FakeDevtools([cdp.CdpError("chrome-devtools-mcp exited during tools/call; see x.log")])
        report = text_of(run_queue(fake, 1, [{"tool": "click", "uid": "1_1"}], called, restarted=True)["content"])
        check("a process that dies mid-step is a failed step, not a crash", "--- 1 click FAILED" in report and "exited" in report, report)
        check("a queue on a restarted process says old uids are gone", steps.RESTARTED in report, report)


def queue_explains_not_interactive():
    with folder() as workdir:
        called = recorded(workdir)
        unready = ("Error: Failed to interact with the element with uid 4_19. The element did not become interactive "
                   "within the configured timeout.")
        for label, found, step, said in (
                ("a click on a hidden input whose label shows gets the click_at that presses the label",
                 {"kind": "hidden", "at": [412, 388], "words": "Yes"}, {"tool": "click", "uid": "4_19"},
                 "uid 4_19 is hidden (it has no size, or its style hides it), and chrome-devtools-mcp acts only on an "
                 "element that shows; its label is now at 412,388 in the viewport (CSS pixels), so press it with "
                 '{"tool": "click_at", "x": 412, "y": 388, "on": "Yes"}'),
                ("a double click gets only where the label is",
                 {"kind": "hidden", "at": [10, 20], "words": "Name"},
                 {"tool": "click", "uid": "4_19", "dblClick": True},
                 "its label is now at 10,20 in the viewport (CSS pixels)\n"),
                ("a fill on an element fill takes nothing in is told what to do instead",
                 {"kind": "ready", "fills": False},
                 {"tool": "fill", "uid": "4_19", "value": "Yes"}, "uid 4_19 is not a text box, select, checkbox or "
                 "radio, so chrome-devtools-mcp's fill cannot fill it; click it to open it, or use pick"),
                ("a click on a tab Chrome drew no frame of says so", {"kind": "undrawn"},
                 {"tool": "click", "uid": "4_19"}, "Chrome drew no frame of this tab in 3s, so browserd could not look "
                 "at uid 4_19"),
                ("one with no label that shows is said to show nowhere", {"kind": "clipped"},
                 {"tool": "click", "uid": "4_19"}, "uid 4_19 shows nowhere, even scrolled into view (a box around it "
                 "hides it, or it sits off the page), and chrome-devtools-mcp acts only on an element that shows: "
                 "press what the page shows in its place, with click_at on a screenshot"),
                ("a disabled control is said to be one", {"kind": "disabled"}, {"tool": "click", "uid": "4_19"},
                 "uid 4_19 is disabled: do first what enables it")):
            fake = Unready([([{"type": "text", "text": unready}], True)], found)
            report = text_of(run_queue(fake, 7, [step], called)["content"])
            looked = [arguments["args"] for _, arguments in fake.calls
                      if arguments.get("function") == steps.NOT_INTERACTIVE_JS]
            check("an element that never became interactive is looked at, and why said: " + label,
                  said in report and looked == [["4_19"]], report)


def queue_shortens_navigations():
    with folder() as workdir:
        called = recorded(workdir)
        navigations = ["https://docs.example/d/1/edit?s=a#s=a", "https://docs.example/d/1/edit?s=b#s=b",
                       "https://docs.example/d/1/edit#only", "https://other.example/", "https://docs.example/d/1/edit?s=c"]
        fake = FakeDevtools([([{"type": "text", "text": "Pressed.\nPage navigated to %s." % url}], False) for url in navigations[:3]]
                            + [([{"type": "text", "text": "Successfully navigated to %s." % navigations[3]}], False),
                               ([{"type": "text", "text": "Clicked.\nPage navigated to %s." % navigations[4]}], False)])
        report = text_of(run_queue(fake, 7, [{"tool": "press_key", "key": "ArrowDown"}] * 3
                                   + [{"tool": "navigate_page", "url": navigations[3]}, {"tool": "click", "uid": "1_1"}],
                                   called)["content"])
        check("a navigation with a query, on the scheme, host and path the one before it named, is cut to its query and "
              "fragment; the first, one with no query, and one after a navigate_page stay whole",
              "Page navigated to %s." % navigations[0] in report and "Page navigated to ?s=b#s=b (scheme, host and path as "
              "before)." in report and "Page navigated to %s." % navigations[2] in report
              and "Page navigated to %s." % navigations[4] in report, report)


def queue_types_tabs():
    with folder() as workdir:
        called = recorded(workdir)
        typed = lambda said: ([{"type": "text", "text": 'Typed text "%s"' % said}], False)
        fake = FakeDevtools([typed("a + Tab"), typed(" + Tab"), typed("b\nc + Tab"), typed("d + Enter")])
        report = text_of(run_queue(fake, 7, [{"tool": "type_text", "text": "a\t\tb\nc\td", "submitKey": "Enter"}],
                                   called)["content"])
        check("a type_text whose text holds tabs is one step, each part between them typed by a type_text whose "
              "submitKey is Tab, the last part given the step's own",
              fake.calls == [("type_text", {"pageId": 7, "text": part, "submitKey": key})
                             for part, key in (("a", "Tab"), ("", "Tab"), ("b\nc", "Tab"), ("d", "Enter"))]
              and report.startswith('--- 1 type_text ok') and report.endswith(
                  'Typed text "a + Tab"\nTyped text " + Tab"\nTyped text "b\nc + Tab"\nTyped text "d + Enter"'),
              repr(fake.calls) + report)
        fake = FakeDevtools([typed("a + Tab"), ([{"type": "text", "text": "Error: no page"}], True)])
        report = text_of(run_queue(fake, 7, [{"tool": "type_text", "text": "a\tb\tc"}], called)["content"])
        check("a part that fails stops the step there, saying how many parts went in",
              report.startswith(steps.STOPPED) and "--- 1 type_text FAILED" in report and "Error: no page\n(typed the "
              "first 1 of the text's 3 parts between tabs, each followed by Tab; the next failed)" in report
              and [tool for tool, _ in fake.calls] == ["type_text", "type_text", "take_snapshot"], report)


def queue_tells_of_its_waits():
    with folder() as workdir:
        called = recorded(workdir)
        clicked = ([{"type": "text", "text": "Successfully clicked on the element"}], False)
        shot = ([{"type": "text", "text": '## Latest page snapshot\nuid=2_0 RootWebArea "Next"'}], False)
        busy = settle.Settled("quiet", 1.0, "new tab", tab=True)
        waits, fake = Waits((busy, "https://shop.example/next")), FakeDevtools([clicked, shot, shot])
        report = text_of(run_queue(fake, 7, [{"tool": "click", "uid": "1_1", "includeSnapshot": True},
                                             {"tool": "take_snapshot"}], called, recorder=waits)["content"])
        check("an action step waits once it has acted, and a step that only reads does not",
              len(waits.settled) == 1 and fake.calls[0] == ("click", {"uid": "1_1", "pageId": 7}), repr(fake.calls))
        check("its includeSnapshot's snapshot is taken after the wait",
              fake.calls[1] == ("take_snapshot", {"pageId": 7}) and 'RootWebArea "Next"' in report, report)
        check("a navigation the wait saw is named as chrome-devtools-mcp names one, before the snapshot",
              "Successfully clicked on the element\nPage navigated to https://shop.example/next.\n" in report, report)
        check("and the report says the page opened a tab", "\n--- after this step: the page opened a new tab" in report,
              report)

        verdicts = [settle.Settled("cap", 1.0, "2 requests open"), settle.Settled("dialog", 1.0, "dialog"),
                    settle.Settled("quiet", 1.0, "quiet"), settle.Settled("end", None, "the recorder lost the tab: gone")]
        waits = Waits(*[(verdict, None) for verdict in verdicts])
        report = text_of(run_queue(FakeDevtools([clicked] * 4), 7, [{"tool": "click", "uid": "1_%d" % at}
                                                                    for at in range(4)], called, recorder=waits)["content"])
        check("a wait cut short at its cap, a dialog, and a wait never run each have a line, a quiet page none",
              "\n--- browserd stopped waiting 5s after this step, with the page still busy (2 requests open)\n" in report
              and "\n--- after this step: a dialog opened; answer it with a handle_dialog step\n" in report
              and report.count("\n--- after this step") == 1 and report.endswith(
                  "\n--- browserd could not wait for the page to settle after this step (the recorder lost the tab: "
                  "gone)"), report)

        fake = FakeDevtools([clicked])
        report = text_of(run_queue(fake, 7, [{"tool": "click", "uid": "1_1", "includeSnapshot": True}], called,
                                   recorder=Waits((settle.Settled("dialog", 1.0, "dialog"), None)))["content"])
        check("no snapshot is taken after a wait a dialog ended, as chrome-devtools-mcp would refuse it",
              [tool for tool, _ in fake.calls] == ["click"] and "--- 1 click ok" in report
              and "a dialog opened" in report, report)
        unclicked = ([{"type": "text", "text": "Error: Element uid 1_1 not found"}], True)
        report = text_of(run_queue(FakeDevtools([unclicked]), 7, [{"tool": "click", "uid": "1_1"}], called,
                                   recorder=Waits((settle.Settled("cap", 1.0, "2 requests open"), None)))["content"])
        check("a failed step has no line from its wait", "click FAILED" in report and "stopped waiting" not in report,
              report)


def queue_gives_timeouts():
    with folder() as workdir:
        called = recorded(workdir)

        class Waited(FakeDevtools):
            def call(self, tool, arguments, wait=None):
                self.waited = wait
                return super().call(tool, arguments, wait)

        fake = Waited([([{"type": "text", "text": "Found"}], False)])
        run_queue(fake, 7, [{"tool": "navigate_page", "url": "https://example.com/", "timeout": 40000}], called)
        check("a chrome-devtools-mcp step keeps its own timeout, and is waited on up to STEP_MOST",
              fake.calls[0][1]["timeout"] == 40000 and fake.waited == steps.STEP_MOST, repr(fake.calls[0]))
        fake = FakeDevtools([([{"type": "text", "text": "Successfully navigated"}], False)] * 2)
        run_queue(fake, 7, [{"tool": "navigate_page", "url": "https://example.com/"},
                            {"tool": "navigate_page", "type": "reload", "timeout": 5000}], called)
        check("a navigate_page that names no timeout is given NAVIGATE_TIMEOUT, and one that names its own keeps it",
              [arguments.get("timeout") for tool, arguments in fake.calls if tool == "navigate_page"]
              == [steps.NAVIGATE_TIMEOUT, 5000], repr(fake.calls))


def queue_cancelled():
    with folder() as workdir:
        called = recorded(workdir)
        progress = Cancelled()
        fake = FakeDevtools([([{"type": "text", "text": "Successfully clicked on the element"}], False)] * 3)
        report = text_of(run_queue(fake, 7, [{"tool": "click", "uid": "1_1"}, {"tool": "click", "uid": "1_2"},
                                             {"tool": "click", "uid": "1_3"}], called, progress=progress)["content"])
        check("a queue whose run is cancelled begins no further step, and says so first, naming the steps not run",
              report.startswith("--- stopped before step 2: queue_cancel stopped the run; not run: 2 click, 3 click")
              and progress.begun == [1] and [tool for tool, _ in fake.calls] == ["click", "take_snapshot"], report)

        progress = Cancelled()
        progress.stopped = True  # as queue_cancel sets it, then stops chrome-devtools-mcp under the step running
        exited = cdp.CdpError("chrome-devtools-mcp exited during tools/call; see /logs/devtools-t.log")
        fake = FakeDevtools([exited])
        report = text_of(run_queue(fake, 7, [{"tool": "evaluate_script", "function": "() => 1"},
                                             {"tool": "click", "uid": "1_1"}], called, progress=progress)["content"])
        check("a step queue_cancel stopped is reported as stopped, with what that means for the tab in place of its "
              "own text, and no page now to read",
              report.startswith("--- stopped at step 1 (evaluate_script stopped by queue_cancel); not run: 2 click")
              and "--- 1 evaluate_script stopped by queue_cancel " in report and steps.STOPPED_STEP in report
              and ".log" not in report and "the page now" not in report
              and [tool for tool, _ in fake.calls] == ["evaluate_script"], report)
        progress = Cancelled()
        progress.stopped = True
        report = text_of(run_queue(FakeDevtools([]), 7, [{"tool": "move_at", "x": 1, "y": 1}], called,
                                   progress=progress)["content"])
        check("but a pointer step, which never reaches chrome-devtools-mcp, keeps its own text",
              "--- 1 move_at stopped by queue_cancel " in report and "no input was sent" in report
              and steps.STOPPED_STEP not in report, report)


def cancel_after_a_step_returned():
    class Call:
        number = 1

    def work(run):
        run.begin(1, [], [])
        run.returned(1)
        time.sleep(0.3)  # still reporting step 1, as the snapshot of the page after a stop is
        return {"content": [{"type": "text", "text": "--- 1 click ok"}]}

    stopped = []
    with mock.patch.object(runs, "STOP_WAIT", 0.05):
        run = runs.Run("s", "t", [{"tool": "click"}], Call(), work, lambda: None, lambda: stopped.append(1))
        runs.Runs().start(run)
        time.sleep(0.05)
        run.cancel()
    check("queue_cancel leaves the tab's chrome-devtools-mcp running when the step running has returned, however "
          "long its report takes", not stopped)


def workers_kept():
    with folder() as workdir:
        workers = Workers(workdir)
        first = workers.get("ab12", "T1", STAND_IN)
        check("a tab keeps one worker", workers.get("ab12", "T1", STAND_IN) is first)
        stopped = []
        setattr(first, "stop", lambda: stopped.append(True))
        workers.drop("ab12")
        check("dropping a tab stops its worker and forgets it",
              stopped == [True] and workers.get("ab12", "T1", STAND_IN) is not first)
        kept, gone = workers.get("keep", "T2", STAND_IN), workers.get("gone", "T3", STAND_IN)
        setattr(gone, "stop", lambda: stopped.append("gone"))
        setattr(kept, "stop", lambda: stopped.append("kept"))
        workers.drop_closed(lambda tab: tab == "gone")
        check("a listing stops the worker of every tab found closed, and only those", stopped[1:] == ["gone"], repr(stopped))

        class Process:
            def __init__(self, alive):
                self.running = alive

            def alive(self):
                return self.running

            def close(self):
                self.running = False

        carried = workers.get("cary", "T6", STAND_IN, workers.started - 1)
        fresh = workers.get("frsh", "T7", STAND_IN, workers.started + 1)
        check("a tab older than this server is carried over, so its first report says its uids are gone",
              carried._carried and not fresh._carried)
        paused, idle = workers.get("paus", "T4", STAND_IN), workers.get("idle", "T5", STAND_IN)
        setattr(paused, "_devtools", Process(True))
        setattr(idle, "_devtools", Process(False))
        check("pausing stops the process of each running tab named, counting them",
              workers.pause(["paus", "idle", "none"], lambda: True) == 1 and not paused._devtools.alive(), repr(stopped))
        check("and leaves the dead process, so the next queue's report says the uids are gone",
              paused._devtools is not None and workers.pause(["paus"], lambda: True) == 0)
        setattr(paused, "_devtools", Process(True))
        check("but stops none of a session a call has resumed since", workers.pause(["paus"], lambda: False) == 0
              and paused._devtools.alive())


GROUPS = (queue_reports, queue_places_screenshots, queue_cuts_replies, queue_meets_dialogs, queue_loses_its_page,
          queue_explains_not_interactive, queue_shortens_navigations, queue_types_tabs, queue_tells_of_its_waits,
          queue_gives_timeouts, queue_cancelled, cancel_after_a_step_returned, workers_kept)
