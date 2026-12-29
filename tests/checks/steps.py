"""The queue and its steps, offline, against a stand-in chrome-devtools-mcp: checked steps, dialogs, screenshots,
the pointer, and what a queue refuses.
"""

import base64
import json
import os
import re
import runpy
import shutil
import tempfile
import threading
import time
from unittest import mock

from browser import system
from browser.chrome import cdp
from browser.config import paths
from browser.dashboard import page
from browser.records import record, recording, settle
from browser.steps import checked, dialogs, hit, pointer, runs, screenshot, steps
from browser.tabs import devtools
from browser.tabs.worker import Workers
from harness import Clock, FakeDevtools, STAND_IN, check, failed, refusal, text_of, uid


SCHEMAS = {  # the queue's tools as chrome-devtools-mcp describes them, cut to what the checks use
    "click": {"inputSchema": {"required": ["pageId", "uid"], "properties": {
        "pageId": {"type": "number"}, "uid": {"type": "string"}, "includeSnapshot": {"type": "boolean"}}}},
    "take_screenshot": {"inputSchema": {"required": ["pageId"], "properties": {
        "pageId": {"type": "number"}, "format": {"type": "string", "enum": ["png", "jpeg", "webp"]},
        "quality": {"type": "number"}, "filePath": {"type": "string"}}}},
    "upload_file": {"inputSchema": {"required": ["pageId", "uid", "filePaths"], "properties": {
        "pageId": {"type": "number"}, "uid": {"type": "string"}, "filePaths": {"type": "array", "items": {"type": "string"}, "minItems": 1}}}},
    "take_snapshot": {"inputSchema": {"required": ["pageId"], "properties": {
        "pageId": {"type": "number"}, "verbose": {"type": "boolean"}, "filePath": {"type": "string"}}}},
    "navigate_page": {"inputSchema": {"properties": {
        "pageId": {"type": "number"}, "url": {"type": "string"}, "timeout": {"type": "integer"}}}},
    "evaluate_script": {"inputSchema": {"required": ["pageId", "function"], "properties": {
        "pageId": {"type": "number"}, "function": {"type": "string"}, "waitForStableDom": {"type": "boolean"}}}},
}


class Unready(FakeDevtools):
    """FakeDevtools whose steps.NOT_INTERACTIVE_JS answers found."""

    def __init__(self, answers, found):
        super().__init__(answers)
        self.found = found

    def text(self, tool, arguments, wait=None):
        if arguments.get("function") != steps.NOT_INTERACTIVE_JS:
            return super().text(tool, arguments, wait)
        self.calls.append((tool, arguments))
        return "Script ran on page and returned:\n```json\n%s\n```" % json.dumps(self.found)


class Lost(FakeDevtools):
    """FakeDevtools whose page chrome-devtools-mcp has lost by its first snapshot."""

    def text(self, tool, arguments, wait=None):
        self.calls.append((tool, arguments))
        raise cdp.CdpError("Error: No page found")


class Blocked:
    """A page where every call finds a dialog open that the call itself raised."""

    def text(self, tool, arguments, wait=None):
        raise cdp.CdpError("# Open dialog\nalert: Heads up.\nCall handle_dialog to handle it before continuing.")


def queue_offline():
    """The queue's own work against a stand-in chrome-devtools-mcp: what steps.load and steps.check refuse and rewrite,
    the steps' description, views, the report and its stops, fills, a type_text's tabs, dialogs a step meets, and
    Workers."""
    workdir = tempfile.mkdtemp(prefix="browser-steps-")
    try:
        def load(**arguments):
            return refusal(lambda: steps.load(arguments, workdir), steps.StepError)

        check("a queue with neither steps nor file is refused", "exactly one" in load())
        check("a queue with both steps and file is refused", "exactly one" in load(steps=[{"tool": "click"}], file="/x"))
        check("a missing file is refused, naming it", "/nope/steps.json" in load(file="/nope/steps.json"))
        path = os.path.join(workdir, "bad.json")
        with open(path, "w") as handle:
            handle.write("[{")
        check("a file that is not JSON is refused", "could not read" in load(file=path))
        check("steps that are not a list are refused, saying what they are", "a list of" in load(steps={"tool": "click"})
              and "not dict" in load(steps={"tool": "click"}), load(steps={"tool": "click"}))
        check("an empty queue is refused", "the steps list is empty" in load(steps=[]))
        check("a step with no tool name is refused, by number", "step 2" in load(steps=[{"tool": "click"}, {"uid": "1_1"}]))
        check("a step that gives pageId is refused", "pageId" in load(steps=[{"tool": "click", "pageId": 3}]))
        bare = steps.load({"steps": [{"tool": "click", "uid": "uid=1_2"}, {"tool": "take_snapshot", "under": "uid=1_3"},
                                     {"tool": "evaluate_script", "function": "(el) => 1", "args": ["uid=1_4"]}]}, workdir)
        check("a uid copied with its uid= from a report is taken without it, wherever a step names one",
              [bare[0]["uid"], bare[1]["under"], bare[2]["args"]] == ["1_2", "1_3", ["1_4"]], repr(bare))
        keyed = steps.load({"steps": [{"tool": "press_key", "key": key} for key in (
            "Shift+Down", "Esc", "Ctrl+a", "Cmd+Shift+Left", "Control++", "Home", "Up")]
            + [{"tool": "type_text", "text": "x", "submitKey": "Return"}, {"tool": "fill", "uid": "1_1", "value": "Down"}]},
            workdir)
        command = system.COMMAND_KEY
        check("a key name chrome-devtools-mcp refuses that means one key is given its name for it, in press_key's key "
              "and type_text's submitKey, Cmd then held with this OS's command key; every other key and argument stays",
              [step.get("key", step.get("submitKey", step.get("value"))) for step in keyed] == [
                  "Shift+ArrowDown", "Escape", "Control+a", command + "+Shift+ArrowLeft", "Control++", "Home", "ArrowUp",
                  "Enter", "Down"], repr(keyed))
        path = os.path.join(workdir, "good.json")
        with open(path, "w") as handle:
            json.dump([{"tool": "take_snapshot"}], handle)
        check("steps load from an absolute file path, whatever folder is given", steps.load({"file": path}, "/elsewhere") == [{"tool": "take_snapshot"}])
        check("a relative file path is read from the folder given", steps.load({"file": "good.json"}, workdir) == [{"tool": "take_snapshot"}])
        said = refusal(lambda: steps.check([{"tool": "click"}, {"tool": "new_page"}], {"click": {}}), steps.StepError)
        check("a step naming a tool the queue leaves out is refused, by number, saying why", "step 2" in said and "left out" in said, said)
        said = refusal(lambda: steps.check([{"tool": "click"}, {"tool": "frobnicate"}], {"click": {}}), steps.StepError)
        check("a step naming a tool that does not exist is refused, by number, naming the tools a queue runs",
              "step 2" in said and "not a tool" in said and "it runs pick, expect, click_at, move_at, click" in said, said)
        check("a step whose tool name is empty is refused", "not an object with a tool name" in load(steps=[{"tool": ""}]))
        inside = os.path.join(workdir, "resume.pdf")
        # Absolute on this OS, /etc/... on macOS and C:\etc\... on Windows, and outside every folder the file tools may use.
        hosts, shot = (os.path.join(os.path.abspath(os.sep), "etc", name) for name in ("hosts", "shot.png"))
        check("the paths outside those folders are absolute here, so what refuses them is where they are",
              os.path.isabs(hosts) and os.path.isabs(shot) and not devtools.may_touch(hosts) and not devtools.may_touch(shot),
              repr((hosts, shot)))
        for label, step, words in (
                ("an argument its tool does not take", {"tool": "click", "uid": "1_1", "bogus": 1}, "does not take bogus"),
                ("an argument of the wrong type", {"tool": "click", "uid": 5}, "click's uid must be string"),
                ("a missing argument", {"tool": "click"}, "click needs uid or name"),
                ("a value its tool does not allow", {"tool": "take_screenshot", "format": "gif"}, "png|jpeg|webp"),
                ("true for a number", {"tool": "take_screenshot", "quality": True}, "quality"),
                ("a file path outside the folders file tools may use", {"tool": "upload_file", "uid": "1_1", "filePaths": [inside, hosts]}, "cannot use %s" % hosts),
                ("a screenshot path outside them", {"tool": "take_screenshot", "filePath": shot}, "cannot use %s" % shot),
                ("a take_snapshot filePath", {"tool": "take_snapshot", "filePath": inside}, "outputs folder"),
                ("a ~ path", {"tool": "upload_file", "uid": "1_1", "filePaths": ["~/Desktop/resume.pdf"]}, "absolute"),
                ("a relative path", {"tool": "take_screenshot", "filePath": "shot.png"}, "absolute"),
                ("an empty list where its tool needs one item", {"tool": "upload_file", "uid": "1_1", "filePaths": []}, "filePaths"),
                ("an argument its tool takes only elsewhere", {"tool": "take_snapshot", "bogus": 1}, "it takes verbose, under, full")):
            said = refusal(lambda: steps.check([{"tool": "take_snapshot"}, step], SCHEMAS), steps.StepError)
            check("a step with %s is refused before any step runs, by number" % label, "step 2: " in said and words in said, said)
        lone = {"tool": "upload_file", "uid": "1_1", "filePaths": inside}
        steps.check([lone], SCHEMAS)
        check("one string where a tool asks for a list of strings is made that list", lone["filePaths"] == [inside], repr(lone))
        check("steps that fit their tools' schemas pass, file paths inside the folders file tools may use included",
              not refusal(lambda: steps.check([{"tool": "click", "uid": "1_1", "includeSnapshot": True},
                                               {"tool": "take_screenshot", "format": "jpeg", "filePath": inside},
                                               {"tool": "upload_file", "uid": "1_1", "filePaths": [inside]},
                                               {"tool": "take_snapshot", "under": "1_1", "full": True, "verbose": True},
                                               {"tool": "navigate_page", "url": "https://example.com/",
                                                "timeout": 5000.0}], SCHEMAS),
                          steps.StepError))

        described = steps.describe({"fill": {"description": "Type text into an input. More detail.", "inputSchema": {
            "properties": {"pageId": {"type": "number"}, "uid": {"type": "string"}, "includeSnapshot": {"type": "boolean"}},
            "required": ["pageId", "uid"]}}})
        check("a tool is described by its arguments without pageId, optional ones marked, a uid it needs as uid or name, "
              "and its first sentence",
              described.endswith("\n  fill(uid or name: string, includeSnapshot?: boolean) - Type text into an input"),
              described)
        check("the queue's own pick, expect, click_at and move_at are described first",
              re.findall(r"^  (\w+)\(", described, re.M) == ["pick", "expect", "click_at", "move_at", "fill"], described)
        line = next(line for line in described.split("\n") if line.startswith("  expect("))
        check("expect's description gives no number of seconds, so no default reads as a deadline to pad",
              not re.search(r"\d\s*s\b|\d+ seconds", line), line)
        said = refusal(lambda: steps.check([{"tool": "pick", "uid": "1_1", "text": "x", "txt": "x"}], {}), steps.StepError)
        check("a pick with a key it does not take is refused before anything runs", "txt" in said, said)
        for label, step, words in (
                ("a pick without text", {"tool": "pick", "uid": "1_1"}, "needs text"),
                ("a pick whose wait is true", {"tool": "pick", "uid": "1_1", "text": "x", "wait": True}, "wait"),
                ("a pick with an empty search", {"tool": "pick", "uid": "1_1", "text": "x", "search": ""}, "search"),
                ("an expect whose value is not a string", {"tool": "expect", "uid": "1_1", "value": 3}, "value must be"),
                ("an expect with two conditions", {"tool": "expect", "text": "x", "uid": "1_1", "value": "y"}, "exactly one"),
                ("an expect with no condition", {"tool": "expect", "timeout": 5}, "exactly one"),
                ("an expect for a value with no uid", {"tool": "expect", "value": "x"}, "uid"),
                ("an expect whose timeout is 0", {"tool": "expect", "gone": "x", "timeout": 0}, "timeout"),
                ("an expect whose timeout reads as milliseconds", {"tool": "expect", "gone": "x", "timeout": 10000},
                 "is seconds, most 45; for 10000 ms give 10"),
                ("a wait, a step expect took over", {"tool": "wait", "gone": "x"}, "not a tool a queue can run"),
                ("a wait_for, left out", {"tool": "wait_for", "text": ["x"]}, "expect with text checks"),
                ("a hover, left out", {"tool": "hover", "uid": "1_1"}, "move_at moves the pointer"),
                ("a drag, left out", {"tool": "drag", "from_uid": "1_1", "to_uid": "1_2"}, "click_at with to_x and to_y"),
                ("a fill_form, left out", {"tool": "fill_form", "elements": []}, "a fill step for each field")):
            said = refusal(lambda: steps.check([{"tool": "take_snapshot"}, step], {"take_snapshot": {}}), steps.StepError)
            check("%s is refused before any step runs, by number" % label, "step 2" in said and words in said, said)
        said = refusal(lambda: steps.check([{"tool": "evaluate_script", "function": "() => 1", "waitForStableDom": True}],
                                           SCHEMAS), steps.StepError)
        check("evaluate_script's waitForStableDom is refused, and left out of its description",
              "does not take waitForStableDom" in said
              and "waitForStableDom" not in steps.describe({"evaluate_script": SCHEMAS["evaluate_script"]}), said)
        check("pick and expect need no chrome-devtools-mcp tool of that name",
              not refusal(lambda: steps.check([{"tool": "pick", "uid": "1_1", "text": "x"}, {"tool": "expect", "uid": "1_1", "value": "y"}], {}),
                          steps.StepError))

        snapshot = "\n".join([
            'uid=1_0 RootWebArea "form"',
            '  uid=1_2 combobox "Auth" expandable haspopup="menu" value="Select"',
            '    uid=1_3 option "Select" selectable selected value="Select"',
            '  uid=2_0 listbox orientation="vertical"',
            '    uid=2_1 generic',
            '      uid=2_2 option "Los Angeles, California, United States" selectable value="Los Angeles, California, United States"',
            '      uid=2_3 option "Currently hold a "Secret" clearance" selectable value="Currently hold a "Secret" clearance"',
            '      uid=2_4 option "Level "3" or above" selectable selected value="Level "3" or above"',
            '      uid=2_5 option "Last"',
            '  uid=3_0 textbox "Name"',
        ])
        found = checked._options(snapshot)
        check("options are read from an option list, however deep, and not from a native select",
              [u for u, _ in found] == ["2_2", "2_3", "2_4", "2_5"], repr(found))
        check("an option's name ends where its value attribute says, quotes and words inside it kept",
              [t for _, t in found] == ["Los Angeles, California, United States", 'Currently hold a "Secret" clearance',
                                        'Level "3" or above', "Last"], repr(found))
        planned = [{"tool": "click", "uid": "1_1"}, {"tool": "take_screenshot", "fullPage": True},
                   {"tool": "take_screenshot", "format": "jpeg"}, {"tool": "take_screenshot", "filePath": "/tmp/mine.png"}]
        asked = []
        save = lambda extension: asked.append(extension) or "/job/outputs/k3f9" + extension  # noqa: E731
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
        check("the tab-managing tools are left out of a queue",
              steps.LEFT_OUT.keys() >= {"new_page", "close_page", "select_page", "list_pages"})

        image = {"type": "image", "data": "AAAA", "mimeType": "image/png"}
        fake = FakeDevtools([([{"type": "text", "text": "Filled"}], False), ([{"type": "text", "text": "shot"}, image], False),
                             ([{"type": "text", "text": "Element uid 9_9 not found"}], True)])
        planned = [{"tool": "fill", "uid": "1_2", "value": "x"}, {"tool": "take_screenshot", "fullPage": True},
                   {"tool": "click", "uid": "9_9"}, {"tool": "fill", "uid": "1_3", "value": "y"}]
        called = record.Call(os.path.join(workdir, "run.jsonl"), workdir, "k3f9", 4, "queue")
        result = steps.run(fake, 7, planned, called)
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

        class Form(FakeDevtools):
            """FakeDevtools whose evaluate_script answers as checked.FILL_JS would: reads maps a uid to its reads,
            given in turn with the last repeated (a plain text box for a uid not in it); one uid gets its read alone,
            several a list."""

            def __init__(self, answers, reads=None):
                super().__init__(answers)
                self.reads = reads or {}

            def text(self, tool, arguments, wait=None):
                if tool != "evaluate_script":
                    return super().text(tool, arguments, wait)
                self.calls.append((tool, arguments))
                turns = [self.reads.get(uid, [{"kind": "box"}]) for uid in arguments["args"]]
                found = [answers.pop(0) if answers[1:] else answers[0] for answers in turns]
                return "```json\n%s\n```" % json.dumps(found if found[1:] else found[0])

        ok = ([{"type": "text", "text": "Filled"}], False)
        run = [{"tool": "fill", "uid": "1_2", "value": "a"}, {"tool": "fill", "uid": "1_3", "value": "b"},
               {"tool": "fill", "uid": "1_4", "value": "c"}]
        fake = Form([ok, ok, ok, ok])
        report = text_of(steps.run(fake, 7, run + [{"tool": "click", "uid": "1_5"}],
                                   recorded(workdir))["content"])
        check("fills in a row are read in one call, and each text box is filled without a read of its own",
              [tool for tool, _ in fake.calls] == ["evaluate_script", "fill", "fill", "fill", "click"]
              and fake.calls[0][1]["args"] == ["1_2", "1_3", "1_4"]
              and all("--- %d fill ok" % n in report for n in (1, 2, 3)), repr(fake.calls) + report)
        fake = Form([ok], {"1_3": [{"kind": "box", "disabled": True}]})
        result = steps.run(fake, 7, run, recorded(workdir))
        report = text_of(result["content"])
        check("a fill the one read refuses is read again at its own step, and fails when its own read refuses too",
              [tool for tool, _ in fake.calls] == ["evaluate_script", "fill", "evaluate_script", "take_snapshot"]
              and fake.calls[2][1]["args"] == ["1_3"] and report.startswith(steps.STOPPED) and "--- 2 fill FAILED" in report
              and "element 1_3 is disabled" in report and "; not run: 3 fill" in report, repr(fake.calls) + report)
        fake = Form([ok, ok, ok], {"1_3": [{"kind": "box", "disabled": True}, {"kind": "box"}]})
        result = steps.run(fake, 7, run, recorded(workdir))
        check("and is filled when its own read, after the fills before it, passes",
              [tool for tool, _ in fake.calls] == ["evaluate_script", "fill", "evaluate_script", "fill", "fill"]
              and not text_of(result["content"]).startswith(steps.STOPPED), repr(fake.calls))
        fake = Form([ok, ok, ok], {"1_3": [{"kind": "select", "options": ["b"]}]})
        steps.run(fake, 7, run, recorded(workdir))
        check("a fill that is not a text box, and each after it, reads its own element, as filling it may change the rest",
              [tool for tool, _ in fake.calls] == ["evaluate_script", "fill", "evaluate_script", "fill", "evaluate_script",
                                                    "fill"], repr(fake.calls))
        fake = Form([ok, ok, ok], {"1_2": [{"kind": "select", "options": ["a"]}]})
        steps.run(fake, 7, run, recorded(workdir))
        check("a run's first fill is judged by the one read whatever it reads, as that read is as fresh as its own",
              [tool for tool, _ in fake.calls] == ["evaluate_script", "fill", "evaluate_script", "fill", "evaluate_script",
                                                    "fill"], repr(fake.calls))
        fake = FakeDevtools([ok, ok])
        steps.run(fake, 7, run[:2], recorded(workdir))
        check("when the one read fails, each fill reads its own element", [tool for tool, _ in fake.calls] == [
            "evaluate_script", "evaluate_script", "fill", "evaluate_script", "fill"], repr(fake.calls))
        dialog = "# Open dialog\nalert: Heads up.\nCall handle_dialog to handle it before continuing."
        fake = FakeDevtools([([{"type": "text", "text": "Error: Failed to interact with the element with uid 1_1.\n" + dialog}], True),
                             ([{"type": "text", "text": "Successfully accepted the dialog\n## Pages\n1: Other tab (https://example.com) [selected]\n2: Mine\n"
                                                        "Note: the previously selected page was closed. Page 3 is now selected."}], False)])
        result = steps.run(fake, 7, [{"tool": "click", "uid": "1_1"}, {"tool": "handle_dialog", "action": "accept"}], called)
        report = text_of(result["content"])
        check("a click that opened a dialog counts as done, so the handle_dialog after it runs",
              not report.startswith(steps.STOPPED) and "--- 1 click ok" in report and "--- 2 handle_dialog ok" in report, report)
        check("and chrome-devtools-mcp's list of every page, and its note on which it selected, are left out of a report",
              "Other tab" not in report and "previously selected" not in report, report)
        fake = FakeDevtools([([{"type": "text", "text": "Error: A dialog is open (alert: Heads up.).\n" + dialog}], True)])
        report = text_of(steps.run(fake, 7, [{"tool": "click", "uid": "1_1"}], called)["content"])
        check("a step refused because a dialog was already open still fails", "--- 1 click FAILED" in report, report)
        lost = ("Note: the browser was restarted or reconnected since the last call. Page ids have changed. Call "
                "list_pages to see open pages.\nError: No page found")
        report = text_of(steps.run(FakeDevtools([([{"type": "text", "text": lost}], True)]), 7,
                                   [{"tool": "click", "uid": "1_1"}], called)["content"])
        check("a step whose page chrome-devtools-mcp lost says what the next queue does, never to call list_pages, "
              "and only once", "--- 1 click FAILED" in report and report.count(steps.LOST_PAGE) == 1
              and "list_pages" not in report, report)
        report = text_of(steps.run(Lost([]), 7, [{"tool": "move_at", "x": 1, "y": 1}], called)["content"])
        check("and so does a queue whose page only the snapshot after a failed step finds lost",
              "--- the page now: no snapshot (%s)" % steps.LOST_PAGE in report, report)
        own = "Error: No page found for /jobs/123"
        report = text_of(steps.run(FakeDevtools([([{"type": "text", "text": own}], True)]), 7,
                                   [{"tool": "evaluate_script", "function": "() => go()"}], called)["content"])
        check("but a page's own error that begins the same way is left as it is",
              own in report and steps.LOST_PAGE not in report, report)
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
            report = text_of(steps.run(fake, 7, [step], called)["content"])
            looked = [arguments["args"] for _, arguments in fake.calls
                      if arguments.get("function") == steps.NOT_INTERACTIVE_JS]
            check("an element that never became interactive is looked at, and why said: " + label,
                  said in report and looked == [["4_19"]], report)
        blocked = Blocked()
        report = text_of(steps.run(blocked, 7, [{"tool": "expect", "uid": "1_1", "value": "x"}], called)["content"])
        check("a checked step a dialog stopped still fails, since its read-back never ran", "--- 1 expect FAILED" in report, report)
        fake = FakeDevtools([cdp.CdpError("chrome-devtools-mcp exited during tools/call; see x.log")])
        report = text_of(steps.run(fake, 1, [{"tool": "click", "uid": "1_1"}], called, restarted=True)["content"])
        check("a process that dies mid-step is a failed step, not a crash", "--- 1 click FAILED" in report and "exited" in report, report)
        check("a queue on a restarted process says old uids are gone", steps.RESTARTED in report, report)
        navigations = ["https://docs.example/d/1/edit?s=a#s=a", "https://docs.example/d/1/edit?s=b#s=b",
                       "https://docs.example/d/1/edit#only", "https://other.example/", "https://docs.example/d/1/edit?s=c"]
        fake = FakeDevtools([([{"type": "text", "text": "Pressed.\nPage navigated to %s." % url}], False) for url in navigations[:3]]
                            + [([{"type": "text", "text": "Successfully navigated to %s." % navigations[3]}], False),
                               ([{"type": "text", "text": "Clicked.\nPage navigated to %s." % navigations[4]}], False)])
        report = text_of(steps.run(fake, 7, [{"tool": "press_key", "key": "ArrowDown"}] * 3
                                   + [{"tool": "navigate_page", "url": navigations[3]}, {"tool": "click", "uid": "1_1"}],
                                   called)["content"])
        check("a navigation with a query, on the scheme, host and path the one before it named, is cut to its query and "
              "fragment; the first, one with no query, and one after a navigate_page stay whole",
              "Page navigated to %s." % navigations[0] in report and "Page navigated to ?s=b#s=b (scheme, host and path as "
              "before)." in report and "Page navigated to %s." % navigations[2] in report
              and "Page navigated to %s." % navigations[4] in report, report)

        typed = lambda said: ([{"type": "text", "text": 'Typed text "%s"' % said}], False)
        fake = FakeDevtools([typed("a + Tab"), typed(" + Tab"), typed("b\nc + Tab"), typed("d + Enter")])
        report = text_of(steps.run(fake, 7, [{"tool": "type_text", "text": "a\t\tb\nc\td", "submitKey": "Enter"}],
                                   called)["content"])
        check("a type_text whose text holds tabs is one step, each part between them typed by a type_text whose "
              "submitKey is Tab, the last part given the step's own",
              fake.calls == [("type_text", {"pageId": 7, "text": part, "submitKey": key})
                             for part, key in (("a", "Tab"), ("", "Tab"), ("b\nc", "Tab"), ("d", "Enter"))]
              and report.startswith('--- 1 type_text ok') and report.endswith(
                  'Typed text "a + Tab"\nTyped text " + Tab"\nTyped text "b\nc + Tab"\nTyped text "d + Enter"'),
              repr(fake.calls) + report)
        fake = FakeDevtools([typed("a + Tab"), ([{"type": "text", "text": "Error: no page"}], True)])
        report = text_of(steps.run(fake, 7, [{"tool": "type_text", "text": "a\tb\tc"}], called)["content"])
        check("a part that fails stops the step there, saying how many parts went in",
              report.startswith(steps.STOPPED) and "--- 1 type_text FAILED" in report and "Error: no page\n(typed the "
              "first 1 of the text's 3 parts between tabs, each followed by Tab; the next failed)" in report
              and [tool for tool, _ in fake.calls] == ["type_text", "type_text", "take_snapshot"], report)

        views(workdir)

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
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


SNAPSHOT = """uid=1_0 RootWebArea "Apply" url="https://example.com/apply"
  uid=1_1 generic
    uid=1_2 heading "Your details" level="2"
    uid=1_3 LabelText
      uid=1_4 StaticText "Country"
    uid=1_5 combobox "Country" expandable haspopup="menu" invalid="true" value="United States"
      uid=1_6 option "Canada" selectable value="Canada"
      uid=1_7 option "United States" selectable selected value="United States"
    uid=1_8 textbox "Why us?" multiline value="Line one
Line two"
    uid=1_9 textbox
  uid=2_0 combobox "Clearance" expandable haspopup="listbox"
  uid=2_1 listbox
    uid=2_2 option "Say "yes" here" selectable value="Say "yes" here"
  uid=2_3 image
  uid=2_4 LineBreak "
"
  uid=2_5 StaticText " "
  uid=3_0 combobox "Skills"
    uid=3_1 option "Python" selectable
      uid=3_2 button "Remove Python"
    uid=3_3 searchbox "Search skills"
  uid=3_4 textbox "Cover letter" multiline value="Dear team,
#LI-Remote
I build things."
  uid=3_5 generic"""


def recorded(workdir):
    """A record.Call for steps.run, which saves its files in workdir and writes its lines to workdir's log.jsonl."""
    return record.Call(os.path.join(workdir, "log.jsonl"), workdir, "k3f9", 1, "queue")


def views(workdir):
    """steps.view over a snapshot holding each kind of line it treats differently."""
    path = os.path.join(workdir, "001-step1-snapshot.txt")
    keep = lambda extension: path  # noqa: E731, the file view saves a snapshot in, whatever it is called
    reply = "Clicked.\n## Latest page snapshot\n" + SNAPSHOT + "\n\n## Console messages\nnone"
    text, missing = steps.view(reply, keep)
    lines = text.split("\n")
    check("a view keeps what came before and after the snapshot", lines[0] == "Clicked." and lines[-2:] == ["## Console messages", "none"], text)
    check("a view's header names the file the whole snapshot is saved in", lines[1] == "## Page view (whole page: 001-step1-snapshot.txt)", lines[1])
    check("the whole snapshot is saved there", open(path, encoding="utf-8").read() == SNAPSHOT + "\n")
    check("a view keeps lines with words and controls, drops the rest, and indents by the kept lines it sits under",
          lines[2:-3] == ['1_0 RootWebArea "Apply" url="https://example.com/apply"',
                          '  1_2 heading "Your details"',
                          '  1_4 "Country"',
                          '  1_5 combobox "Country" = "United States" invalid="true" (2 options)',
                          '  1_8 textbox "Why us?" multiline value="Line one',
                          'Line two"',
                          '  1_9 textbox',
                          '  2_0 combobox "Clearance" expandable haspopup="listbox"',
                          '  2_1 listbox',
                          '    2_2 option "Say "yes" here" value="Say "yes" here"',
                          '  3_0 combobox "Skills"',
                          '    3_1 option "Python"',
                          '      3_2 button "Remove Python"',
                          '    3_3 searchbox "Search skills"',
                          '  3_4 textbox "Cover letter" multiline value="Dear team,',
                          '#LI-Remote',
                          'I build things."'] and not missing,
          "\n".join(lines))
    text, missing = steps.view(reply, keep, under="1_5")
    check("a view under a native select lists its options",
          text.split("\n")[1:5] == ["## Page view under 1_5 (whole page: 001-step1-snapshot.txt)",
                                     '1_5 combobox "Country" expandable haspopup="menu" invalid="true" value="United States"',
                                     '  1_6 option "Canada" value="Canada"',
                                     '  1_7 option "United States" selected value="United States"'], text)
    text, missing = steps.view(reply, keep, under="2_1", full=True)
    check("full under a uid gives that element's lines as they were written",
          text.split("\n")[1:4] == ["## Latest page snapshot (full under 2_1; saved whole to %s)" % path, "  uid=2_1 listbox",
                                     '    uid=2_2 option "Say "yes" here" selectable value="Say "yes" here"'], text)
    text, missing = steps.view(reply, keep, full=True)
    check("full gives the whole snapshot", SNAPSHOT + "\n\n## Console" in text and not missing, text)
    odd = "\n".join(['uid=1_0 RootWebArea "Odd" url="data:text/html,x"',
                     '  uid=1_1 combobox "Pick "one" required" expandable haspopup="menu" required value="foo" bar baz"',
                     '    uid=1_2 option "foo" bar baz" selectable selected value="foo" bar baz"',
                     '    uid=1_3 option "plain" selectable value="plain"',
                     '  uid=1_4 textbox "Letter" multiline value="hello', '', '## Fake heading', 'more"',
                     '  uid=1_5 StaticText "Last"', '    uid=1_6 InlineTextBox "Last"'])
    text, _ = steps.view("## Latest page snapshot\n" + odd, keep)
    check("a collapsed select keeps a name and value holding quotes followed by words",
          '1_1 combobox "Pick "one" required" = "foo" bar baz" required (2 options)' in text, text)
    check("a value's own blank line and ## line do not end the snapshot, in the view or the saved file",
          '1_5 "Last"' in text and open(path, encoding="utf-8").read() == odd + "\n", text)
    check("a verbose snapshot's InlineTextBox copies of the text above them are left out", "InlineTextBox" not in text, text)
    steps.view('## Latest page snapshot\nuid=1_0 RootWebArea "Cut \ud83d"', keep)
    check("a snapshot holding a lone surrogate, as a page's text cut inside an emoji holds, is saved with it escaped",
          open(path, encoding="utf-8").read() == 'uid=1_0 RootWebArea "Cut \\ud83d"\n')
    marked = ('uid=1_0 RootWebArea "M"\n  uid=1_1 combobox "Country" expandable haspopup="menu" value="Canada" '
              '[selected in the DevTools Elements panel]\n    uid=1_2 option "Canada" selectable selected value="Canada"')
    text, _ = steps.view("## Latest page snapshot\n" + marked, keep)
    check("a collapsed select keeps its value when DevTools has it selected", '= "Canada" (1 options)' in text, text)
    dated = "\n".join(['uid=1_0 RootWebArea "D"', '  uid=1_1 StaticText "Birthday"',
                       '  uid=1_2 Date "Birthday" value="1957-08-01"',
                       '    uid=1_3 spinbutton "Month Month" value="8" valuemax="12" valuemin="1" valuetext=""',
                       '    uid=1_4 StaticText "/"',
                       '    uid=1_5 button "Show date picker Show date picker" haspopup="menu"',
                       '  uid=1_6 InputTime "Start"', '    uid=1_7 spinbutton "Hours Hours" value="0"',
                       '  uid=1_8 DateTime "Month"', '    uid=1_9 spinbutton "Year Year" value="0"'])
    text, _ = steps.view("## Latest page snapshot\n" + dated, keep)
    check("a date, time or month field is one line in a view, its parts and picker button left out",
          text.split("\n")[1:] == ['1_0 RootWebArea "D"', '  1_1 "Birthday"',
                                   '  1_2 Date "Birthday" value="1957-08-01"', '  1_6 InputTime "Start"',
                                   '  1_8 DateTime "Month"'], text)
    text, _ = steps.view("## Latest page snapshot\n" + dated, keep, under="1_2")
    check("and a view under its uid shows its parts", '1_3 spinbutton "Month Month"' in text, text)
    fake = FakeDevtools([([{"type": "text", "text": "## Latest page snapshot\n" + 'uid=1_0 RootWebArea "P"\n  uid=1_1 textbox "Notes" multiline value="a\n## Pages\nb"'}], False)])
    report = text_of(steps.run(fake, 3, [{"tool": "take_snapshot"}], recorded(workdir))["content"])
    check("a value's own ## Pages line inside a snapshot is kept", "## Pages" in report, report)
    text, missing = steps.view(reply, keep, under="9_9")
    check("a view under a uid the snapshot lacks says so", missing and "## Page view under 9_9 (" in text
          and "no element has uid=9_9" in text, text)
    os.remove(path)
    check("a reply with no snapshot is left alone and saves nothing",
          steps.view("Clicked.", keep) == ("Clicked.", False) and not os.path.exists(path))

    fake = FakeDevtools([([{"type": "text", "text": "## Latest page snapshot\n" + SNAPSHOT}], False)])
    report = text_of(steps.run(fake, 3, [{"tool": "take_snapshot", "under": "2_1", "full": False, "verbose": True}],
                               recorded(workdir))["content"])
    check("take_snapshot's under and full are not sent on to chrome-devtools-mcp", fake.calls == [("take_snapshot", {"verbose": True, "pageId": 3})],
          repr(fake.calls))
    found = re.search(r"## Page view under 2_1 \(whole page: (\S+\.txt)\)", report)
    check("and its reply comes back as a view, the whole snapshot saved in a new file in the outputs folder",
          found is not None and "uid=2_0" in open(os.path.join(workdir, found.group(1)), encoding="utf-8").read()
          and "2_0" not in report, report)
    fake = FakeDevtools([([{"type": "text", "text": "## Latest page snapshot\n" + SNAPSHOT}], False)])
    report = text_of(steps.run(fake, 3, [{"tool": "take_snapshot", "under": "9_9"}, {"tool": "click", "uid": "1_9"}],
                               recorded(workdir))["content"])
    check("a take_snapshot under a uid it does not find fails the queue", "--- 1 take_snapshot FAILED" in report
          and "; not run: 2 click" in report, report)
    long = "x" * (steps.REPLY_MOST + 10)
    report = text_of(steps.run(FakeDevtools([([{"type": "text", "text": long}], False)]), 3, [{"tool": "evaluate_script"}],
                               recorded(workdir))["content"])
    found = re.search(r"\(10 characters more; the whole reply is saved to (\S+)\)$", report)
    check("a step's reply longer than REPLY_MOST is cut, and the whole of it saved",
          found is not None and os.path.dirname(found.group(1)) == workdir
          and open(found.group(1), encoding="utf-8").read() == long + "\n", report[-200:])
    report = text_of(steps.run(FakeDevtools([([{"type": "text", "text": long + " cut \ud83d"}], False)]), 3,
                               [{"tool": "evaluate_script"}], recorded(workdir))["content"])
    found = re.search(r"the whole reply is saved to (\S+)\)$", report)
    check("and a long reply holding a lone surrogate is saved with it escaped",
          found is not None and open(found.group(1), encoding="utf-8").read() == long + " cut \\ud83d\n", report[-200:])
    lines = "\n".join("line %05d %s" % (n, "y" * 80) for n in range(1000))
    report = text_of(steps.run(FakeDevtools([([{"type": "text", "text": lines}], False)]), 3, [{"tool": "evaluate_script"}],
                               recorded(workdir))["content"])
    kept = report.split("\n--- (")[0].split("\n")[-1]
    check("a reply of many lines is cut after a whole line", re.fullmatch(r"line \d{5} y{80}", kept) is not None, kept)
    for label, step, words in (("an under that is not a string", {"tool": "take_snapshot", "under": 3}, "under"),
                               ("a full that is not true or false", {"tool": "take_snapshot", "full": "yes"}, "full"),
                               ("a find that is not a regex", {"tool": "take_snapshot", "find": "(x"}, "find")):
        said = refusal(lambda: steps.check([step], {"take_snapshot": {}}), steps.StepError)
        check("%s is refused before any step runs" % label, "step 1" in said and words in said, said)

    text, _ = steps.view(reply, keep, find="country|WHY")
    check("find keeps only the view lines its regex matches, ignoring case, and says how many",
          text.split("\n")[1:6] == ['## Page view: 3 of 14 lines match find (whole page: 001-step1-snapshot.txt)',
                                     '  1_4 "Country"',
                                     '  1_5 combobox "Country" = "United States" invalid="true" (2 options)',
                                     '  1_8 textbox "Why us?" multiline value="Line one', 'Line two"'], text)
    words = "\n".join(['uid=5_0 RootWebArea "Deck"', '  uid=5_1 StaticText "Project"', '  uid=5_2 StaticText "objective"',
                       '  uid=5_3 StaticText "Lorem"', '  uid=5_4 StaticText " "', '  uid=5_5 StaticText "ipsum"',
                       '  uid=5_9 StaticText "Size"', '  uid=5_10 StaticText "Width"', '  uid=5_11 StaticText "bold" description="b"',
                       '  uid=5_12 button "Next"', '  uid=5_13 StaticText "Two words"', '  uid=5_14 StaticText "a"',
                       '  uid=5_15 StaticText "b"', '  uid=5_16 StaticText "c"'])
    text, _ = steps.view("## Latest page snapshot\n" + words, keep)
    check("three or more one-word lines whose uids count up are one line; a blank, a gap, two words, an attribute end one",
          text.split("\n")[2:] == ['  5_1..3 "Project objective Lorem"', '  5_5 "ipsum"', '  5_9 "Size"', '  5_10 "Width"',
                                    '  5_11 "bold" description="b"', '  5_12 button "Next"', '  5_13 "Two words"',
                                    '  5_14..16 "a b c"'], text)
    for given in ("5_1..3", "uid=5_1..3", "5_1", "uid=5_1"):
        step = {"tool": "click", "uid": given}
        steps._bare_uids(step)
        check("a step takes a uid as a view prints it, or with uid=, a run's as its first word's: %s" % given,
              step["uid"] == "5_1", step["uid"])

    class LongPage(FakeDevtools):
        def text(self, tool, arguments, wait=None):
            return "## Latest page snapshot\n" + "\n".join('uid=1_%d button "Button %d"' % (n, n) for n in range(2000))

    report = text_of(steps.run(LongPage([([{"type": "text", "text": "Error: Element uid 9_9 not found"}], True)]), 3,
                               [{"tool": "click", "uid": "9_9"}], recorded(workdir))["content"])
    check("a stopped queue's report holds none of a long page now, only where it is saved",
          "Button 1999" not in report and "the page now is saved whole to %s" % os.path.join(workdir, "") in report
          and len(report) < 500,
          "%d: %s" % (len(report), report[-200:]))

    # A handbook of 60 parts, each a heading and 12 lines of text, about 60,000 characters as a view.
    rows, n = [], 1
    for part in range(1, 61):
        rows.append('  uid=1_%d heading "Part %d" level="2"' % (n, part))
        rows.extend('  uid=1_%d StaticText "Row %d of part %d, with some words in it to fill a line"' % (n + k, k, part)
                    for k in range(1, 13))
        n += 13
    big = "## Latest page snapshot\n" + 'uid=1_0 RootWebArea "Handbook" url="https://example.com/"\n' + "\n".join(rows)
    path = os.path.join(workdir, "010-step1-snapshot.txt")
    text, missing = steps.view(big, keep)
    shown = text.split("\n--- cut: ")[0]
    note = text.split("\n--- cut: ")[1] if "\n--- cut: " in text else ""
    last = re.findall(r"^ *(1_\d+)", shown, re.M)[-1]
    kept = len(shown.split("\n")) - 2
    check("a view whose lines before their short form are over VIEW_MOST is cut at a line, its first line not counted",
          not missing and len("\n".join(rows[:kept])) <= steps.VIEW_MOST < len("\n".join(rows[:kept + 1])), str(kept))
    check("and its note says how many lines are left, the call to read on, and names the first HEADINGS_MOST headings "
          "below the cut, counting the rest",
          note.startswith("%d more lines below. Read on with take_snapshot {\"after\": \"%s\"}, or from a heading" % (
              len(rows) + 1 - len(shown.split("\n")) + 1, last))
          and note.split("\n")[1] == '1_144 "Part 12"' and len(note.split("\n")) == 1 + steps.HEADINGS_MOST + 1
          and note.endswith("(and 29 more headings)"), note[:300])
    text, missing = steps.view(big, keep, after=last)
    check("after reads on from the line after that uid, with its own cut",
          not missing and text.split("\n")[0] == "## Page view, after %s (whole page: 010-step1-snapshot.txt)" % last
          and text.split("\n")[1].startswith("  1_%d " % (int(last.split("_")[1]) + 1)) and "--- cut: " in text,
          text[:300])
    runs = "## Latest page snapshot\n" + "\n".join(['uid=1_0 RootWebArea "Words"', '  uid=1_1 heading "Top" level="1"'] + [
        '  uid=1_%d StaticText "w%d"' % (k, k) for k in range(2, 7)] + ['  uid=1_7 StaticText "End of the words"'])
    text, missing = steps.view(runs, keep, after="1_4")
    check("after takes any uid of the snapshot, one folded into a run of words included",
          not missing and text.split("\n")[1:] == ['  1_7 "End of the words"'], text)
    text, missing = steps.view(runs, keep, after="3_4")
    check("an after uid the snapshot lacks fails the step, saying so",
          missing and text.endswith("no element has uid=3_4 in this snapshot"), text)
    mixed = "## Latest page snapshot\n" + "\n".join(['uid=1_0 RootWebArea "Feed"', '  uid=1_1 StaticText "Old post"',
                                                     '  uid=2_7 StaticText "New post"', '  uid=1_2 StaticText "Footer"'])
    text, missing = steps.view(mixed, keep, after="1_1")
    check("after goes by place, as a snapshot taken after the page changed mixes 1_x and 2_x uids",
          not missing and text.split("\n")[1:] == ['  2_7 "New post"', '  1_2 "Footer"'], text)
    text, _ = steps.view(big, keep, find="Row")
    check("the call to read on keeps the view's own options", '{"find": "Row", "after": "1_' in text, text[-400:])
    rooted = big.replace('url="https://example.com/"', 'url="data:text/html,%s"' % ("x" * 12000))
    text, _ = steps.view(rooted, keep)
    check("a long first line, like a data: page's url, does not eat the view",
          text.split("\n")[1].startswith('1_0 RootWebArea') and len(text.split("\n--- cut: ")[0].split("\n")) - 2 == kept, len(text))
    hotels = "https://www.google.com/travel/search?q=" + "h" * 300
    linked = "\n".join(['uid=1_0 RootWebArea "Hotels" url="%s"' % hotels,
                        '  uid=1_1 link "Hotel Lux" description="4 stars" url="%s"' % hotels,
                        '  uid=1_2 link "Ad" url="https://www.google.com/aclk#%s"' % ("a" * 300),
                        '  uid=1_3 link "10-K" url="https://www.sec.gov/Archives/edgar/data/1341439/orcl-20250531.htm?x=1"',
                        '  uid=1_4 link "Deck" url="https://docs.google.com/presentation/d/%s/edit"' % ("d" * 300),
                        '  uid=1_5 Iframe', '    uid=1_6 RootWebArea url="%s"' % hotels])
    text, _ = steps.view("## Latest page snapshot\n" + linked, keep)
    check("a view cuts a url over URL_MOST characters after its scheme, host and path, at its ? or #; a shorter one, one "
          "with no query or fragment, and the page's own stay whole",
          text.split("\n")[2:] == [
              '  1_1 link "Hotel Lux" description="4 stars" url="/travel/search?…"',
              '  1_2 link "Ad" url="/aclk#…"',
              '  1_3 link "10-K" url="https://www.sec.gov/Archives/edgar/data/1341439/orcl-20250531.htm?x=1"',
              '  1_4 link "Deck" url="https://docs.google.com/presentation/d/%s/edit"' % ("d" * 300),
              '  1_6 RootWebArea url=1_1']
          and text.split("\n")[1] == '1_0 RootWebArea "Hotels" url="%s"' % hotels
          and open(path, encoding="utf-8").read() == linked + "\n", text)
    text, _ = steps.view("## Latest page snapshot\n" + linked, keep, find="q=hhh")
    check("find matches a url whole, the part a view cuts included, and shows the line cut",
          text.split("\n")[1:] == ['1_0 RootWebArea "Hotels" url="%s"' % hotels,
                                   '  1_1 link "Hotel Lux" description="4 stars" url="/travel/search?…"',
                                   '  …3',
                                   '  1_6 RootWebArea url=1_1'], text)
    text, _ = steps.view("## Latest page snapshot\n" + linked, keep, full=True)
    check("and full: true keeps every url whole", text.count(hotels) == 3 and "…" not in text, text)
    text, _ = steps.view(big, keep, find=r"^\s*uid=\S+ heading")
    check("a view within VIEW_MOST, like a find's, is not cut", "--- cut: " not in text and text.count(" heading ") == 60, text[:200])
    role = "## Latest page snapshot\n" + "\n".join([
        'uid=1_0 RootWebArea "SYSTEM_PROMPT.txt"', '  uid=1_1 StaticText "You are a helpful agent."',
        '  uid=1_2 StaticText "<ROLE>"', '  uid=1_3 StaticText "Your primary role is to assist users."',
        '  uid=1_4 StaticText "* If the user asks a question, just answer it."', '  uid=1_5 StaticText "</ROLE>"',
        '  uid=1_6 StaticText "Take care."'])
    text, _ = steps.view(role, keep, find="ROLE")
    check("between two lines find matches, a line says how many it left out there; none before the first or after "
          "the last", text.split("\n")[1:] == ['  1_2 "<ROLE>"', '  1_3 "Your primary role is to assist users."',
                                               '  …1', '  1_5 "</ROLE>"'], text)
    text, _ = steps.view(big, keep, find=r"^\s*uid=\S+ heading", after="1_14")
    check("and after keeps those lines, still none before the first match", text.split("\n")[1:4] == [
        '  1_27 heading "Part 3"', '  …12', '  1_40 heading "Part 4"'],
          text[:300])
    text, _ = steps.view(big, keep, find="heading|Row [123] of")
    shown, note = text.split("\n--- cut: ")
    check("a cut find view's note counts the lines it left below, not the lines saying what find left out", int(
        note.split(" ")[0]) + sum(1 for line in shown.split("\n")[1:] if "…" not in line) == 240, note[:80])
    short_views(keep)


def short_views(keep):
    """What the short form of a view leaves out and what it says in its place, on a shop's page."""
    root = 'uid=1_0 RootWebArea "Shop" url="https://shop.com/s?q=v"'

    def shown(*lines, **options):
        text, _ = steps.view("\n".join(("## Latest page snapshot", root) + lines), keep, **options)
        return text.split("\n")

    def prints(label, got, wanted):
        check(label, got == wanted, "\n".join(got))

    said = ('  uid=1_1 link "More info about Brea" url="https://shop.com/brea"', '    uid=1_2 StaticText "More info"',
            '    uid=1_3 heading "Brea" level="3"', '      uid=1_4 StaticText "Brea"', '    uid=1_5 StaticText "Closed"',
            '    uid=1_6 image "Brea" description="A map"', '  uid=1_7 StaticText "Brea"', '  uid=1_8 textbox "Name"',
            '    uid=1_9 StaticText "Name"', '  uid=1_10 link "Shop"', '    uid=1_11 heading "Shop" level="1"')
    prints("text, a picture or a heading inside a link that says its words is left out; not one that says more, sits "
           "beside it or is typed in a box, nor a level 1 heading", shown(*said)[2:], [
               '  1_1 link "More info about Brea" url="/brea"', '    1_5 "Closed"', '    1_6 image "Brea" description="A map"',
               '  1_7 "Brea"', '  1_8 textbox "Name"', '    1_9 "Name"', '  1_10 link "Shop"', '    1_11 heading "Shop"'])
    prints("and it is printed when find leaves its link out", shown(*said, find="^ *uid=1_[2-5] ")[1:], [
        '    1_2 "More info"', '    1_3 heading "Brea"', '    1_5 "Closed"'])
    prints("or when the view starts after its link", shown(*said, after="1_1")[1:3],
           ['    1_2 "More info"', '    1_3 heading "Brea"'])
    prints("a line find leaves out ends the link before it, so text under that line is no text of the link", shown(
        '  uid=1_1 link "Brea"', '  uid=1_2 row "Store"', '    uid=1_3 StaticText "Brea"', find="Brea")[1:],
           ['  1_1 link "Brea"', '    …1', '    1_3 "Brea"'])
    prints("a link says whole words and numbers only", shown(
        '  uid=1_1 link "Order 10423 details, $1,250.50"', *(
            '    uid=1_%d StaticText "%s"' % (2 * n, said) for n, said in enumerate(
                ("2", "50", "1,250", "tail", "10423", "$1,250.50", "details"), 1)))[2:], [
            '  1_1 link "Order 10423 details, $1,250.50"', '    1_2 "2"', '    1_4 "50"', '    1_6 "1,250"', '    1_8 "tail"'])
    prints("find runs on a line's longer form, its role, uid= and states included",
           shown(*said, find='uid=1_3 heading "Brea" level="3"')[1:], ['    1_3 heading "Brea"'])

    name = "Dyson V10 Cordless Vacuum"
    link, heading = '  uid=1_1 link "%s"' % name, '  uid=1_%%d heading "%s" level="%%d"' % name
    card = ('  uid=1_1 link "%s $349.95 Was $499.99" url="https://shop.com/ip/1"' % name,
            '  uid=1_2 image "%s" url="https://img.com/1.png"' % name, '  uid=1_3 button "Add - %s"' % name,
            '  uid=1_4 StaticText "current price $349.95"', heading % (5, 3))
    prints("a card's long name is not said again beside the link that says it, alone or with a price", shown(*card)[2:], [
        '  1_1 link "%s $349.95 Was $499.99" url="/ip/1"' % name, '  1_3 button "Add - %s"' % name,
        '  1_4 "current price $349.95"'])
    for why, lines in (("a name under LONG_NAME characters", ('  uid=1_1 link "Dyson V10"', '  uid=1_2 heading "Dyson V10"')),
                       ("one the link says more of than a price", ('  uid=1_1 link "%s Animal"' % name, heading % (2, 3))),
                       ("one cut short of the link's last word", ('  uid=1_1 link "%s2"' % name, heading % (2, 3))),
                       ("a box's label", (link, '  uid=1_2 checkbox "%s"' % name, heading % (3, 3))),
                       ("one the link says more of than a price, a number", ('  uid=1_1 link "%s 2"' % name, heading % (2, 3))),
                       ("a second product's of the same name", (heading % (1, 3), '  uid=1_2 StaticText "$349.95"',
                                                                heading % (3, 3), '  uid=1_4 StaticText "$299.95"')),
                       ("one after a contents link to it", (link + ' url="https://shop.com/s?q=v#dyson"', heading % (2, 3))),
                       ("a second product's, a link of the first between them", (
                           heading % (1, 3), '  uid=1_2 StaticText "$349.95"', '  uid=1_3 link "%s"' % name,
                           heading % (4, 3), '  uid=1_5 StaticText "$299.95"', '  uid=1_6 link "%s"' % name)),
                       ("a text", ('  uid=1_1 StaticText "Deliver to"', '  uid=1_2 button "123 Main Street, Springfield, IL"',
                                   '  uid=1_3 StaticText "Billing address"',
                                   '  uid=1_4 StaticText "123 Main Street, Springfield, IL"')),
                       ("a text beside a link", (link, '  uid=1_2 StaticText "%s"' % name)),
                       ("a level 1 heading", (link, heading % (2, 1))),
                       ("one further than NEAR lines on", (link,) + tuple(
                           '  uid=1_%d StaticText "Row %d"' % (n, n) for n in range(2, 16)) + (heading % (16, 3),)),
                       ("a link or button", (link, '  uid=1_2 button "%s"' % name))):
        check("but %s is" % why, len(shown(*lines)) == len(lines) + 2, "\n".join(shown(*lines)))

    prints("a url on the page's own site is its path, a place on the page its #, one printed above that line's uid, and a "
           "picture's left out", shown(
               '  uid=1_1 link "Skip" url="https://shop.com/s?q=v#main"', '  uid=1_2 link "Search" url="https://shop.com/s?q=v"',
               '  uid=1_3 image "Logo" url="https://shop.com/logo.png"', '  uid=1_4 link "Dyson" url="https://shop.com/ip/1"',
               '  uid=1_5 link "Reviews" url="https://shop.com/ip/1"', '  uid=1_6 link "Help" url="https://help.shop.com/"',
               '  uid=1_7 link "Menu"', '  uid=1_8 link "Top" url="https://shop.com/s?q=v#"')[2:], [
               '  1_1 link "Skip" url="#main"', '  1_2 link "Search" url="/s?q=v"', '  1_3 image "Logo"',
               '  1_4 link "Dyson" url="/ip/1"', '  1_5 link "Reviews" url=1_4', '  1_6 link "Help" url="https://help.shop.com/"',
               '  1_7 link "Menu"', '  1_8 link "Top" url="#"'])
    prints("a native select's value keeps its words, with a name or none", shown(*(
        line for n, named in ((1, ""), (3, ' "Level"')) for line in (
            '  uid=1_%d combobox%s expandable haspopup="menu" value="High level required here"' % (n, named),
            '    uid=1_%d option "High level required here" selectable selected value="High level required here"' % (n + 1))))[2:], [
                '  1_1 combobox = "High level required here" (1 options)', '  1_3 combobox "Level" = "High level required here" (1 options)'])
    prints("states an agent does nothing with are left out, and none is taken from a value", shown(
        '  uid=1_1 button "Sort" focusable expandable haspopup="menu" pressed="true"',
        '  uid=1_2 slider "Price" focusable orientation="horizontal" value="5" valuemax="9" valuemin="0"',
        '  uid=1_3 textbox "Note" autocomplete="list" busy focused invalid="true" multiline required value="live level="2" x"')[2:], [
            '  1_1 button "Sort" expandable haspopup="menu" pressed="true"', '  1_2 slider "Price" value="5" valuemax="9" valuemin="0"',
            '  1_3 textbox "Note" busy focused invalid="true" multiline required value="live level="2" x"'])

    jobs = tuple(line for n in range(1, 11, 2) for line in (
        '  uid=1_%d link "Job %d" url="https://shop.com/jobs?department=%d"' % (n, n, n), '  uid=1_%d StaticText "Hybrid"' % (n + 1)))
    jobs += ('  uid=1_11 link "All departments"', '    uid=1_12 StaticText "All departments"')
    prints("of the lines find matches only in their url the first three are kept, the rest counted in the header alone, "
           "and lines left out for their words are in neither count", shown(*jobs, find="department"), [
               '## Page view: 4 of 13 lines match find, 2 more only in their address (whole page: 010-step1-snapshot.txt)',
               '  1_1 link "Job 1" url="/jobs?department=1"', '  …1', '  1_3 link "Job 3" url="/jobs?department=3"', '  …1',
               '  1_5 link "Job 5" url="/jobs?department=5"', '  …3', '  1_11 link "All departments"'])
    check("a find that looks for a url keeps them all", len([line for line in shown(*jobs, find="/jobs") if " link " in line]) == 5)
    prints("and full: true keeps the header and lines it had", shown(*jobs, find="department", full=True)[:3], [
        '## Latest page snapshot (full, lines matching "department": 7 of 13; saved whole to %s)' % keep(".txt"),
        jobs[0], '  (1 line left out by find)'])

    results = tuple(line for n in range(1, 160, 3) for line in (
        '  uid=1_%d link "Product %d, a cordless vacuum" url="https://shop.com/%s"' % (n, n, "p" * 150),
        '    uid=1_%d heading "Product %d, a cordless vacuum" level="3"' % (n + 1, n), '  uid=1_%d button "Add %d"' % (n + 2, n)))
    note = "\n".join(shown(*results)).split("\n--- cut: ")[1]
    check("a cut's note lists the headings below it that a link says too", re.search(
        r'; headings below:\n1_\d+ "Product \d+, a cordless vacuum"\n', note) is not None, note)
    note = shown(*(line for line in results if " heading " not in line))[-1]
    check("and with none below, it ends on find", note.startswith("--- cut: ") and note.endswith(
        '}, or search with find: a regex.'), note)

    named = runpy.run_path(os.path.join(paths.ROOT, "experiments", "bench", "transcripts.py"))["_named"]
    lines = ('  uid=1_1 button "Buy"', '  uid=1_11 StaticText "Sold out"', '  uid=1_12 checkbox')
    for form, page in (("a view", shown(*lines)), ("a full snapshot", shown(*lines, full=True))):
        replies = [("a", "k3f9", "\n".join(page)), ("b", "k3f9", "")]
        clicked = [named(each, "b", replies) for each in ("1_1", "1_11", "1_12", "1_2")]
        check("the benchmark's transcripts.py names what a click was on from %s" % form,
              clicked == ['button "Buy"', 'StaticText "Sold out"', 'checkbox ""', "uid 1_2"], repr(clicked))


class Page:
    """A page whose snapshot is page(n) at its nth take_snapshot."""

    def __init__(self, page):
        self.page, self.taken = page, 0

    def text(self, tool, arguments, wait=None):
        self.taken += 1
        return "## Latest page snapshot\n" + self.page(self.taken)


class Swapping(Page):
    """A Page whose snapshot number swap fails with error."""

    def __init__(self, page, swap, error):
        super().__init__(page)
        self.swap, self.error = swap, error

    def text(self, tool, arguments, wait=None):
        if self.taken + 1 == self.swap:
            self.taken += 1
            raise cdp.CdpError(self.error)
        return super().text(tool, arguments, wait)


def waits():
    """checked.expect's text and gone over pages whose text shows, goes or stays, on a Clock."""
    clock = Clock()
    saved, checked.time = checked.time, clock
    try:
        root = 'uid=1_0 RootWebArea "Form" url="https://example.com/Parsing"'
        going = Page(lambda n: root + ('\n  uid=1_1 StaticText "Parsing your resume"' if n < 3 else ""))
        said, failed = checked.run(going, 1, {"tool": "expect", "gone": "Parsing your resume", "timeout": 30})
        check("an expect for text to go passes once a snapshot no longer holds it",
              not failed and "is off the page" in said and going.taken == 3, said)
        late = Page(lambda n: root + ('\n  uid=1_1 StaticText "Parsing your resume"' if 2 <= n < 4 else ""))
        said, failed = checked.run(late, 1, {"tool": "expect", "gone": "Parsing your resume", "timeout": 30})
        check("an expect for text to go waits for it to show first, when the page starts its work late",
              not failed and "is off the page" in said and late.taken == 4, said)
        for text in ("Parsing", "RootWebArea"):
            said, failed = checked.run(Page(lambda n: root), 1, {"tool": "expect", "gone": text, "timeout": 1})
            check("an expect for text found only in a url, uid or role to go fails once its time to show is up (%s)"
                  % text, failed and "did not show on the page in expect's first 1s" in said, said)
        said, failed = checked.run(Page(lambda n: root), 1, {"tool": "expect", "gone": "Form", "timeout": 0.5})
        check("an expect for text that stays to go fails at its timeout, saying so",
              failed and "still on the page after 0.5s" in said, said)
        shown = Page(lambda n: root + ('\n  uid=1_1 heading "Application received"' if n >= 3 else ""))
        said, failed = checked.run(shown, 1, {"tool": "expect", "text": "Application received", "timeout": 10})
        check("an expect for text passes once a snapshot holds it",
              not failed and "is on the page" in said and shown.taken == 3, said)
        said, failed = checked.run(Page(lambda n: root + '\n  uid=1_1 heading "Results" level="1"'), 1,
                                   {"tool": "expect", "text": "1"})
        check("an expect for text found only in an attribute, like a heading's level, fails", failed, said)
        said, failed = checked.run(Page(lambda n: root + '\n  uid=1_1 StaticText "Enter the required details below"'), 1,
                                   {"tool": "expect", "text": "the required details"})
        check("but text holding an attribute's name, like required, still matches", not failed, said)
        said, failed = checked.run(Page(lambda n: root), 1, {"tool": "expect", "text": "Parsing"})
        check("an expect for text found only in a url fails after SETTLE, saying why text can fail to match",
              failed and "is not on the page after %gs" % checked.SETTLE in said and "separate snapshot lines" in said, said)
        swapped = "Protocol error (DOM.resolveNode): Node with given id does not belong to the document"

        def parsing(n):
            return root + ('\n  uid=1_1 StaticText "Parsing your resume"' if n < 4 else "")
        said, failed = checked.run(Swapping(parsing, 2, swapped), 1,
                                   {"tool": "expect", "gone": "Parsing your resume", "timeout": 3})
        check("an expect goes on past a snapshot the page changed under midway", not failed and "off the page" in said,
              said)
        said, failed = checked.run(Swapping(parsing, 2, "Error: No page found"), 1,
                                   {"tool": "expect", "gone": "Parsing your resume", "timeout": 3})
        check("but fails at a snapshot that failed another way", failed and "No page found" in said, said)
    finally:
        checked.time = saved


class FakeDialogs:
    """The connection a dialogs.Answerer holds: a dialog opens at its nth wait, or never."""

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


def dialogs_offline():
    """dialogs.Answerer against a stand-in connection, and steps.run handing it a handle_dialog step."""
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

    saved = dialogs.Answerer
    workdir = tempfile.mkdtemp(prefix="browser-dialogs-")
    try:
        called = recorded(workdir)
        later = FakeDialogs(opens=5)
        fake = FakeDevtools([([{"type": "text", "text": "Successfully clicked on the element"}], False)])
        result = steps.run(fake, 7, [{"tool": "click", "uid": "1_1"}, {"tool": "handle_dialog", "action": "dismiss"}],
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
        result = steps.run(fake, 7, [{"tool": "click", "uid": "1_1"}, {"tool": "handle_dialog", "action": "accept"}],
                           called, target="T1")
        report = text_of(result["content"])
        check("the dialog a handle_dialog step waits on is answered by the queue's own answerer, not chrome-devtools-mcp",
              not report.startswith(steps.STOPPED) and "--- 2 handle_dialog ok" in report and "was accepted as it opened" in report
              and [tool for tool, _ in fake.calls] == ["click"], report)
        dialogs.Answerer = lambda target, handle, connect: saved(target, handle, lambda: FakeDialogs())
        saved_late, dialogs.LATE = dialogs.LATE, 0.02
        fake = FakeDevtools([([{"type": "text", "text": "Successfully clicked on the element"}], False),
                             ([{"type": "text", "text": "Error: No open dialog found"}], True)])
        result = steps.run(fake, 7, [{"tool": "click", "uid": "1_1"}, {"tool": "handle_dialog", "action": "accept"}],
                           called, target="T1")
        dialogs.LATE = saved_late
        check("when no dialog opens, the handle_dialog step goes to chrome-devtools-mcp and fails as it says",
              text_of(result["content"]).startswith(steps.STOPPED) and "No open dialog found" in text_of(result["content"])
              and [tool for tool, _ in fake.calls][:2] == ["click", "handle_dialog"], text_of(result["content"]))
        made = []
        dialogs.Answerer = lambda target, handle, connect: made.append(handle) or saved(target, handle, lambda: FakeDialogs())
        fake = FakeDevtools([([{"type": "text", "text": "ran"}], False),
                             ([{"type": "text", "text": "Successfully accepted the dialog"}], False)])
        result = steps.run(fake, 7, [{"tool": "evaluate_script", "function": "() => confirm('x')"},
                                     {"tool": "handle_dialog", "action": "accept"}], called, target="T1")
        check("no answerer races a tool that answers its own dialogs",
              made == [] and not text_of(result["content"]).startswith(steps.STOPPED) and [tool for tool, _ in fake.calls] == ["evaluate_script", "handle_dialog"],
              text_of(result["content"]))
    finally:
        dialogs.Answerer = saved
        shutil.rmtree(workdir, ignore_errors=True)


class Widget:
    """A tab's chrome-devtools-mcp over a stand-in form, answering checked's scripts as they would read it, and
    recording each call as FakeDevtools does. Its dropdown, 1_1, lists the options holding what its text box holds once
    text is typed, as chrome-devtools-mcp lists them; a click on one closes the list and shows shows(text) beside the
    box, or with in_box puts it in the box, unless takes is False. elsewhere are options already on the page, in
    a <select multiple>. Its other fields are in fields; a click on 1_12, Parse resume, shows a status until its
    `parse`-th call after, which fills City."""

    def __init__(self, options=(), takes=True, shows=lambda text: text, in_box=False, elsewhere=(), parse=4):
        self.options, self.takes, self.shows, self.in_box, self.elsewhere = options, takes, shows, in_box, elsewhere
        self.parse, self.parsing, self.calls = parse, 0, []
        self.typed, self.shown, self.open, self.focus, self.selected = "", "", False, None, False

        def field(kind, value, fill):
            read = dict({"kind": kind, "value": value}, **({"parts": [value]} if kind == "shown" else {}))
            return {"read": read, "fill": fill}

        box = {"kind": "box"}
        self.fields = {  # by uid: Name, I agree, Yes, Auth, Ethnicity, Zip, Locked, Off and City
            "1_2": field("value", "Joshua Jenkins", box),
            "1_3": field("checked", "true", {"kind": "toggle"}),
            "1_4": field("aria-pressed", "true", {"kind": "other"}),
            "1_5": field("select", "Select", {"kind": "select", "options": ["Select", "US Citizen"]}),
            "1_6": field("shown", "White (Not Hispanic or Latino)", {"kind": "other"}),
            "1_7": field("value", "", box),
            "1_9": field("value", "fixed", {"kind": "box", "readonly": True}),
            "1_10": field("value", "off", {"kind": "box", "disabled": True}),
            "1_11": field("value", "", box),
        }

    def listed(self):
        return [text for text in self.options if self.open and self.typed.lower() in text.lower()]

    def call(self, tool, arguments, wait=None):
        return [{"type": "text", "text": self.text(tool, arguments)}], False

    def text(self, tool, arguments, wait=None):
        self.calls.append((tool, arguments))
        if self.parsing:
            self.parsing -= 1
            if not self.parsing:
                self.fields["1_11"]["read"]["value"] = "Los Angeles"
        if tool == "take_snapshot":
            lines = ['uid=1_0 RootWebArea "Widgets"', '  uid=1_1 combobox "Clearance"']
            if self.elsewhere:
                lines.append('  uid=9_0 listbox "Languages known" multiselectable')
                lines += ['    uid=9_%d option "%s" selectable value="%s"' % (n, text, text)
                          for n, text in enumerate(self.elsewhere, 1)]
            if self.parsing:
                lines.append('  uid=3_1 StaticText "Parsing your resume%s"' % ("." * (self.parsing % 4)))
            if self.listed():
                lines.append("  uid=2_0 listbox")
                lines += ['    uid=2_%d option "%s" selectable value="%s"' % (n, text, text)
                          for n, text in enumerate(self.listed(), 1)]
            return "## Latest page snapshot\n" + "\n".join(lines)
        if tool == "evaluate_script":
            return "Script ran on page and returned:\n```json\n%s\n```" % json.dumps(
                self.script(arguments["function"], arguments["args"]))
        if tool == "click":
            at = arguments["uid"]
            if at == "1_12":
                self.parsing, self.fields["1_11"]["read"]["value"] = self.parse, ""
            elif at.startswith("2_") and self.takes:
                chosen = self.listed()[int(at[2:]) - 1]
                self.open = False
                self.typed, self.shown = (self.shows(chosen), self.shown) if self.in_box else ("", self.shows(chosen))
            elif at == "1_1" or at in self.fields:
                self.focus, self.selected = at, False
        elif tool == "type_text":
            self.put(lambda held: held + arguments["text"])
            self.open = self.open or self.focus == "1_1"
        elif tool == "press_key" and arguments["key"] == "Backspace":
            self.put(lambda held: held[:-1])
        elif tool == "press_key" and arguments["key"] == "Escape":
            self.open = False
        return "Successfully did %s" % tool

    def put(self, edit):
        """Edit what the focused text box holds, its selected text deleted first."""
        if self.focus == "1_1":
            self.typed = edit("" if self.selected else self.typed)
        elif self.focus in self.fields:
            read = self.fields[self.focus]["read"]
            read["value"] = edit("" if self.selected else read["value"])
        self.selected = False

    def script(self, function, uids):
        """What one of checked's scripts returns for the elements uids name."""
        at = uids[0]
        if function == checked.CENTER_JS:
            return None  # a stand-in page has no window to scroll
        if function == checked.READ_JS:
            if at != "1_1":
                return self.fields[at]["read"]
            if self.typed:
                return {"kind": "value", "value": self.typed}
            return {"kind": "shown", "value": self.shown, "parts": [self.shown] if self.shown else []}
        if function == checked.CLEAR_JS:
            self.focus, self.selected = at, True
            return len(self.typed if at == "1_1" else self.fields[at]["read"]["value"])
        if checked.FILL_JS not in function:
            raise AssertionError("not one of checked's scripts: %s" % function[:80])
        found = [self.fields[element]["fill"] for element in uids]  # fill_refused's read, or read_fills'
        return found if function.startswith("(...els)") else found[0]


def checked_offline():
    """checked's pick, expect and wait, and the fills a queue judges itself, against a Widget;
    live.checked_live has what only Chrome can say."""
    waits()
    workdir = tempfile.mkdtemp(prefix="browser-checked-")
    saved, checked.time = checked.time, Clock()
    try:
        queue = lambda widget, *planned, **more: steps.run(widget, 7, list(planned), recorded(workdir), **more)
        tools = lambda widget: [tool for tool, _ in widget.calls]
        clicked = lambda widget: [arguments["uid"] for tool, arguments in widget.calls if tool == "click"]
        near = ["East Los Angeles, California, United States", "Los Angeles, California, United States",
                "Los Angeles County, California, United States"]
        widget = Widget(near, in_box=True)
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": near[1], "search": "Los Angeles"})
        check("pick types search and chooses the exact option among near matches",
              not failed and said == 'picked "%s"; the field holds "%s"' % (near[1], near[1])
              and clicked(widget) == ["1_1", "2_2"], said)
        widget = Widget(["United States +1", "United Kingdom +44"], shows=lambda text: text.split(" ")[-1])
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": "United States +1"})
        check("pick accepts a field that shows a short form of the choice, and says what it shows",
              not failed and said.endswith('the field now shows "+1"'), said)
        times = ["10:00am (0 mins)", "10:30am (30 mins)"]
        widget = Widget(times, in_box=True, shows=lambda text: text.split(" ")[0])
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": times[1], "search": "10:30am"})
        check("pick accepts a text box that takes a short form of the choice, the part typed, once its list closed",
              not failed and said == 'picked "10:30am (30 mins)"; the field holds "10:30am"', said)
        widget = Widget(times, takes=False)
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": times[1], "search": "10:30am"})
        check("but not while the option list is still open",
              failed and 'holds "10:30am" (read as value; that is only what was typed, and the option list is still '
              'open)' in said, said)
        roles = ["Software Engineer", "Software Engineer II"]
        widget = Widget(roles, in_box=True, shows=lambda text: roles[0])
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": roles[1], "search": "Software Eng"})
        check("nor when the text box holds another option the list offered, though its text is part of the choice",
              failed and 'expected "Software Engineer II", but the field holds "Software Engineer" (read as value)'
              in said, said)
        islands = "United States Minor Outlying Islands"
        widget = Widget([islands], in_box=True, shows=lambda text: "United States")
        widget.typed = "United States"  # held before the pick, and put back by the click
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": islands,
                                                "search": "United States Minor"})
        check("nor when it holds again what it held before the pick, saying so",
              failed and 'but the field holds "United States" (read as value); it held that before this pick, so the '
              'pick cannot be confirmed' in said, said)

        widget = Widget(near, in_box=True)
        result = queue(widget, {"tool": "pick", "uid": "1_1", "text": "Los Angeles, Chile", "search": "Los Angeles"},
                       {"tool": "expect", "uid": "1_3", "value": "true"})
        report = text_of(result["content"])
        check("a pick with no exact option fails the queue and says what typing showed",
              report.startswith(steps.STOPPED) and 'no option is exactly "Los Angeles, Chile"' in report
              and 'typing "Los Angeles" showed %s' % ", ".join(json.dumps(text) for text in near) in report, report)
        check("and the steps after it do not run", "; not run: 2 expect" in report, report)
        check("a failed pick leaves no typed text behind to pass for an answer, and closes the list",
              widget.typed == "" and not widget.listed() and "the text box was emptied" in report, report)
        widget = Widget(["Python"], takes=False)
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": "Python"})
        check("a pick whose option click takes nothing fails, though the box holds the typed text",
              failed and 'but the field holds "Python" (read as value; that is only what was typed' in said, said)
        check("and the typed text is cleared", widget.typed == "" and said.endswith("the text box was emptied"), said)
        widget = Widget(["Python", "Rust"], elsewhere=["Python"])
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": "Python"})
        check("pick chooses in its own dropdown, not an option with the same words elsewhere on the page",
              not failed and clicked(widget) == ["1_1", "2_1"] and said == 'picked "Python"; the field holds "Python"',
              said)
        widget = Widget()
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_7", "text": "90210"})
        check("pick on a field that lists nothing as you type says to fill it, and empties the field",
              failed and "so fill it" in said and widget.fields["1_7"]["read"]["value"] == "", said)
        widget = Widget()
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_5", "text": "US Citizen"})
        check("pick refuses a native select before clicking or typing into it, so its choice is left alone",
              failed and "element 1_5 is a native select, so nothing was typed" in said
              and tools(widget) == ["evaluate_script"], said)

        widget = Widget()
        held = [checked.run(widget, 7, {"tool": "expect", "uid": element, "value": value})
                for element, value in (("1_3", "true"), ("1_4", "true"), ("1_5", "Select"), ("1_2", "Joshua Jenkins"))]
        check("expect passes on what a checkbox, a pressed button, a select and a text box hold, as READ_JS reads them",
              not any(failed for _, failed in held), repr(held))
        said, failed = checked.run(widget, 7, {"tool": "expect", "uid": "1_6", "value": "Hispanic or Latino"})
        check("expect does not pass on a value that is only part of what a dropdown shows", failed, said)
        said, failed = checked.run(widget, 7, {"tool": "expect", "uid": "1_6", "value": "White (Not Hispanic or Latino)"})
        check("expect passes on the whole of what a dropdown shows", not failed, said)
        said, failed = checked.run(widget, 7, {"tool": "expect", "uid": "1_2", "value": "Someone Else"})
        check("expect fails on a value the field does not hold, naming what it holds",
              failed and 'expected "Someone Else", but the field holds "Joshua Jenkins"' in said, said)

        widget = Widget()
        report = text_of(queue(widget, {"tool": "click", "uid": "1_12"},
                               {"tool": "expect", "uid": "1_11", "value": "Los Angeles", "timeout": 2})["content"])
        reads = [arguments for tool, arguments in widget.calls if tool == "evaluate_script"]
        check("expect for a value waits until the field holds it, read again as the page changes it",
              "--- 2 expect ok" in report and 'the field holds "Los Angeles"' in report and len(reads) == widget.parse
              and all(read["function"] == checked.READ_JS for read in reads), report)

        widget = Widget()
        reports = [text_of(queue(widget, {"tool": "fill", "uid": element, "value": "x"})["content"])
                   for element in ("1_9", "1_10")]
        check("fill refuses a read-only box, which it would empty, and a disabled one, from a read of each, filling neither",
              "element 1_9 is read-only, and fill would empty it, so nothing was filled" in reports[0]
              and "element 1_10 is disabled, so nothing was filled" in reports[1] and "fill" not in tools(widget),
              "\n".join(reports))
        result = queue(widget, {"tool": "fill", "uid": "1_5", "value": "Atlantis"})
        report = text_of(result["content"])
        check("fill refuses a select given text none of its options has",
              report.startswith(steps.STOPPED) and 'no option of the select 1_5 is exactly "Atlantis"' in report
              and "fill" not in tools(widget), report)
    finally:
        checked.time = saved
        shutil.rmtree(workdir, ignore_errors=True)


class Shots:
    """A connection to a profile's Chrome whose tab has a viewport of css CSS pixels at a device pixel ratio, scrolled
    down 300; it records what it is asked, and answers a screenshot with the bytes b"img". With undrawn, it refuses
    the screencast that has Chrome draw the tab."""

    def __init__(self, css=(1200, 792), ratio=2, fails=False, undrawn=False):
        self.calls, self.css, self.ratio, self.fails, self.undrawn = [], css, ratio, fails, undrawn
        self.closed = False

    def call(self, method, session=None, wait=None, **params):
        self.calls.append((method, params))
        if self.fails:
            raise cdp.CdpError("Page.captureScreenshot did not answer in time")
        if self.undrawn and method == "Page.startScreencast":
            raise cdp.CdpError("Page.startScreencast: not supported")
        if method == "Target.attachToTarget":
            return {"sessionId": "S1"}
        if method == "Page.getLayoutMetrics":
            width, height = self.css
            return {"cssVisualViewport": {"pageX": 0, "pageY": 300, "clientWidth": width, "clientHeight": height},
                    "visualViewport": {"clientWidth": width * self.ratio, "clientHeight": height * self.ratio}}
        return {"data": base64.b64encode(b"img").decode()}

    def close(self):
        self.closed = True


def screenshot_offline():
    """screenshot.viewport, and a queue's viewport take_screenshot, with a stand-in for the connection to the tab."""
    workdir = tempfile.mkdtemp(prefix="browser-shot-")
    try:
        path = os.path.join(workdir, "001-step1-screenshot.jpeg")
        shots = Shots()
        content, failed_ = screenshot.viewport({"tool": "take_screenshot", "scale": 1, "filePath": path}, "T1",
                                               lambda: shots)
        captured = [params for method, params in shots.calls if method == "Page.captureScreenshot"]
        check("a scale of 1 clips the screenshot to the scrolled viewport at one pixel per CSS pixel, as a JPEG, asked "
              "once, of a tab Chrome draws", not failed_ and captured == [{
                  "nudge": None, "format": "jpeg", "quality": screenshot.QUALITY, "clip": {
                      "x": 0, "y": 300, "width": 1200, "height": 792, "scale": 0.5}}], repr(shots.calls))
        methods = [method for method, _ in shots.calls]
        check("Chrome draws the tab for the capture, a screencast begun before it that ends as its connection closes, "
              "so a tab in a minimized window keeps its size",
              methods[-2:] == ["Page.startScreencast", "Page.captureScreenshot"]
              and shots.calls[-2][1] == screenshot.DRAWN and shots.closed, repr(shots.calls))
        check("it is saved to the step's filePath", open(path, "rb").read() == b"img")
        nudged = []
        for ratio in (1, 2):
            shots = Shots(ratio=ratio, undrawn=True)
            screenshot.viewport({"tool": "take_screenshot", "scale": 1, "filePath": path}, "T1", lambda: shots)
            nudged += [params["nudge"] for method, params in shots.calls if method == "Page.captureScreenshot"]
        check("where Chrome will not draw the tab, a capture at one image pixel per device pixel is asked again while "
              "Chrome holds it, but a scaled one only once, since one asked again can leave the tab laid out at its scale",
              nudged == [screenshot.NUDGE, None], repr(nudged))
        check("and sent back as an image after a line giving its size in CSS pixels and where it is saved",
              content[1:] == [{"type": "image", "data": base64.b64encode(b"img").decode(), "mimeType": "image/jpeg"}]
              and "1200x792 px, one pixel per CSS pixel" in content[0]["text"]
              and content[0]["text"].endswith("Saved screenshot to %s." % path), repr(content))
        shots = Shots(css=(2560, 1440), ratio=1)
        content, failed_ = screenshot.viewport({"tool": "take_screenshot", "scale": 1, "format": "png",
                                                "filePath": path}, "T1", lambda: shots)
        captured = [params for method, params in shots.calls if method == "Page.captureScreenshot"]
        check("a viewport wider than LONGEST is shrunk to it, and the line gives the factor to multiply a point by",
              not failed_ and captured[0]["clip"]["scale"] == screenshot.LONGEST / 2560
              and "2000x1125 px, each pixel 1.28 CSS pixels" in content[0]["text"]
              and "multiply a point's pixel coordinates by 1.28" in content[0]["text"], content[0]["text"])
        check("a PNG is asked for with no quality", "quality" not in captured[0] and content[1]["mimeType"] == "image/png")
        shots = Shots()
        content, failed_ = screenshot.viewport({"tool": "take_screenshot", "scale": 0.5, "filePath": path}, "T1",
                                               lambda: shots)
        captured = [params for method, params in shots.calls if method == "Page.captureScreenshot"]
        check("a scale of 0.5 takes the viewport at half an image pixel per CSS pixel, and the line gives the factor of 2",
              not failed_ and captured[0]["clip"]["scale"] == 0.25 and "600x396 px, each pixel 2 CSS pixels" in content[0]["text"]
              and "multiply a point's pixel coordinates by 2 " in content[0]["text"], content[0]["text"])
        shots = Shots(css=(1185, 1279))
        content, failed_ = screenshot.viewport({"tool": "take_screenshot", "filePath": path}, "T1", lambda: shots)
        captured = [params for method, params in shots.calls if method == "Page.captureScreenshot"]
        check("and so does a take_screenshot with no scale, an odd side's half pixel rounded up as Chrome does",
              not failed_ and captured[0]["clip"]["scale"] == 0.25 and "593x640 px, each pixel 2 CSS pixels" in content[0]["text"],
              content[0]["text"])
        screenshot_tool = {"take_screenshot": {"inputSchema": {"properties": {
            "pageId": {"type": "number"}, "uid": {"type": "string"}, "fullPage": {"type": "boolean"},
            "format": {"type": "string"}, "filePath": {"type": "string"}}}}}
        for step, wrong in (({"tool": "take_screenshot", "scale": 0}, "take_screenshot's scale must be a number above 0"),
                            ({"tool": "take_screenshot", "scale": 2}, "take_screenshot's scale must be a number above 0"),
                            ({"tool": "take_screenshot", "scale": 0.5, "fullPage": True}, "take_screenshot's scale is for a screenshot of the viewport"),
                            ({"tool": "take_screenshot", "scale": 0.5, "uid": "1_1"}, "take_screenshot's scale is for a screenshot of the viewport")):
            check("a queue refuses %s" % json.dumps(step),
                  wrong in refusal(lambda: steps.check([dict(step)], screenshot_tool), steps.StepError))
        check("and passes a viewport screenshot's scale of 0.5, listed in the steps argument's description",
              refusal(lambda: steps.check([{"tool": "take_screenshot", "scale": 0.5}], screenshot_tool), steps.StepError) == ""
              and "take_screenshot(uid?: string, fullPage?: boolean, format?: string, filePath?: string, scale?: number)"
              in steps.describe(screenshot_tool), steps.describe(screenshot_tool))
        content, failed_ = screenshot.viewport({"tool": "take_screenshot", "filePath": path}, "T1", lambda: Shots(fails=True))
        check("a screenshot Chrome does not answer fails its step, saying why",
              failed_ and content == [{"type": "text", "text": "could not take the screenshot: Page.captureScreenshot did "
                                                               "not answer in time"}], repr(content))
        check("browserd takes only the viewport's screenshot, leaving an element's and the whole page's to "
              "chrome-devtools-mcp", screenshot.taken({"tool": "take_screenshot"})
              and not screenshot.taken({"tool": "take_screenshot", "uid": "1_1"})
              and not screenshot.taken({"tool": "take_screenshot", "fullPage": True}))
        fake, shots = FakeDevtools([]), Shots()
        result = steps.run(fake, 7, [{"tool": "take_screenshot", "filePath": path}], recorded(workdir),
                           target="T1", connect=lambda: shots)
        check("a queue's viewport screenshot never reaches chrome-devtools-mcp, and its image comes back",
              fake.calls == [] and not text_of(result["content"]).startswith(steps.STOPPED) and result["content"][1]["type"] == "image", repr(result))
        check("a queue has Chrome draw its tab while it runs, on a connection of its own, so a click waits out no 3s",
              shots.calls[:2] == [("Target.attachToTarget", {"targetId": "T1", "flatten": True}),
                                  ("Page.startScreencast", screenshot.DRAWN)], repr(shots.calls[:2]))
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def ax(role, name="", node=1, parent=None, backend=None, **more):
    """One node of Chrome's accessibility tree, as Accessibility.getPartialAXTree gives it."""
    return dict({"nodeId": str(node), "role": {"value": role}, "name": {"value": name}}, **(
        {"parentId": str(parent)} if parent else {}), **({"backendDOMNodeId": backend} if backend else {}), **more)


# A button "Go" in a page: what a stand-in Chrome has at every point unless a check gives it another tree.
GO = [ax("button", "Go", 2, 1, backend=7), ax("RootWebArea", "page", 1), ax("StaticText", "Go", 3, 2)]


class Hand:
    """A connection to a profile's Chrome that records each mouse event it is sent; with late or a dialog, each goes
    unanswered in time (cdp.Late), or only those of the type late names, and with a dialog, that dialog's event is heard; with held, a dialog open already
    leaves Page.enable unanswered. Every point holds the element whose backend node id is hit, in the tree nodes (GO
    by default); with hit None, none, as off the page; the page is scrolled by scroll, and frame is a frame's src.
    With unread, the tree is never given. dom is the words the page's own DOM gives an element (hit.DOM_WORDS's), and
    resolved the backend node ids it was asked them for."""

    def __init__(self, dialog=None, late=False, held=False, nodes=GO, hit=7, scroll=(0, 0), frame=None, unread=False,
                 dom=()):
        self.events, self.dialog, self.late, self.held = [], dialog, late or dialog is not None, held
        self.nodes, self.hit, self.scroll, self.frame, self.asked = nodes, hit, scroll, frame, []
        self.unread, self.dom, self.resolved = unread, list(dom), []

    def call(self, method, session=None, wait=None, **params):
        if method == "Target.attachToTarget":
            return {"sessionId": "S1"}
        if method == "Page.enable" and self.held:
            raise cdp.Late("Page.enable did not answer in time")
        if method == "Page.getLayoutMetrics":
            return {"cssVisualViewport": {"pageX": self.scroll[0], "pageY": self.scroll[1]}}
        if method == "DOM.getNodeForLocation":
            self.asked.append((params["x"], params["y"]))
            if self.hit is None:
                raise cdp.CdpError("DOM.getNodeForLocation: No node found at given location")
            return {"backendNodeId": self.hit, "frameId": "F1"}
        if method == "Accessibility.getPartialAXTree":
            if self.unread:
                raise cdp.CdpError("Accessibility.getPartialAXTree: the page went away")
            return {"nodes": self.nodes}
        if method == "DOM.describeNode":
            return {"node": {"nodeName": "IFRAME", "attributes": ["src", self.frame] if self.frame else []}}
        if method == "DOM.resolveNode":
            self.resolved.append(params["backendNodeId"])
            return {"object": {"objectId": "O%d" % params["backendNodeId"]}}
        if method == "Runtime.callFunctionOn":
            return {"result": {"type": "object", "value": self.dom}}
        if method == "Input.dispatchMouseEvent":
            self.events.append(params)
            if self.late in (True, params["type"]):
                raise cdp.Late("Input.dispatchMouseEvent did not answer in time")
        return {}

    def wait_for(self, event, session=None, timeout=20.0):
        if self.dialog is None:
            raise cdp.CdpError("%s never arrived" % event)
        return self.dialog

    def close(self):
        pass


def pointer_offline():
    """pointer's steps: what they refuse, and the mouse events they send over a stand-in connection."""
    at = lambda **more: dict({"tool": "click_at", "x": 10, "y": 20, "on": "Go"}, **more)
    for step, wrong in (({"tool": "move_at", "x": 10}, "move_at needs x and y"),
                        ({"tool": "move_at", "x": -1, "y": 5}, "move_at needs x and y"),
                        ({"tool": "move_at", "x": True, "y": 5}, "move_at needs x and y"),
                        ({"tool": "move_at", "x": 1, "y": 5, "uid": "1_1"}, "move_at does not take uid"),
                        ({"tool": "click_at", "on": "Go"}, "click_at needs x and y"),
                        ({"tool": "click_at", "x": 1, "y": 5}, "click_at needs on"),
                        (at(on=3), "click_at needs on"),
                        (at(button="side"), "click_at's button must be left, right or middle"),
                        (at(count=4), "click_at's count must be 1, 2 or 3"),
                        (at(count=True), "click_at's count must be 1, 2 or 3"),
                        (at(hold=11), "click_at's hold must be a number of seconds from 0 to 10"),
                        (at(hold="1"), "click_at's hold must be a number of seconds from 0 to 10"),
                        (at(to_x=5), "click_at's to_x and to_y go together"),
                        (at(to_x=5, to_y=-1), "click_at's to_x and to_y go together")):
        check("pointer refuses %s" % json.dumps(step), (pointer.problem(step) or "").startswith(wrong), pointer.problem(step))
    check("and passes a move_at of fractional pixels, a right double click, a drag held half a second, and a press "
          "naming nothing", [pointer.problem(step) for step in (
              {"tool": "move_at", "x": 10.5, "y": 0}, at(button="right", count=2), at(to_x=0, to_y=5, hold=0.5),
              at(on=""))] == [None] * 4)

    moved = {"type": "mouseMoved", "x": 10, "y": 20, "buttons": 0, "button": "none"}
    down = lambda **more: dict({"type": "mousePressed", "x": 10, "y": 20, "buttons": 1, "button": "left", "clickCount": 1}, **more)
    up = lambda **more: dict({"type": "mouseReleased", "x": 10, "y": 20, "buttons": 0, "button": "left", "clickCount": 1}, **more)
    hand = Hand()
    content, failed = pointer.run(at(), "P1", lambda: hand)
    check("a click_at moves the pointer there, presses and lets go, with a line for each",
          not failed and hand.events == [moved, down(), up()] and content[0]["text"].split("\n") == [
              "the pointer is at 10,20", 'pressed the left button at 10,20 on button "Go"',
              "let go of the left button at 10,20"], repr((content, hand.events)))
    hand = Hand()
    content, failed = pointer.run(at(to_x=50.5, to_y=60), "P1", lambda: hand)
    check("one with to_x and to_y is a drag: the move to there carries the button held, and it lets go there",
          not failed and hand.events == [moved, down(), {"type": "mouseMoved", "x": 50.5, "y": 60, "buttons": 1, "button": "left"},
                                         up(x=50.5, y=60)]
          and content[0]["text"].split("\n")[2:] == ["the pointer is at 50.5,60, the left button down",
                                                     "let go of the left button at 50.5,60"], repr((content, hand.events)))
    hand = Hand()
    content, failed = pointer.run(at(button="right", count=2), "P1", lambda: hand)
    right = {"button": "right", "buttons": 2}
    check("a right double click is two presses and let-gos, counted 1 and 2",
          not failed and hand.events == [moved, down(**right), up(button="right"), down(**right, clickCount=2),
                                         up(button="right", clickCount=2)]
          and "as click 2 of a double click" in content[0]["text"], repr((content, hand.events)))
    hand, slept = Hand(), []
    with mock.patch.object(pointer.time, "sleep", lambda seconds: slept.append((seconds, hand.events[-1]["type"]))):
        pointer.run(at(hold=1.5), "P1", lambda: hand)
    check("hold keeps the button down that long before it lets go", slept == [(1.5, "mousePressed")], repr(slept))
    hand, there = Hand(), {"x": 30, "y": 40}
    pointer.run(at(to_x=30, to_y=40, count=2), "P1", lambda: hand)
    check("a drag with count 2 clicks once, then drags from the second press",
          hand.events == [moved, down(), up(), down(clickCount=2),
                          {"type": "mouseMoved", **there, "buttons": 1, "button": "left"}, up(**there, clickCount=2)],
          repr(hand.events))
    opened = []
    pointer.run(at(count=3), "P1", lambda: opened.append(1) or Hand())
    check("a triple click takes one connection", len(opened) == 1, repr(opened))
    hand = Hand({"type": "alert", "message": "hi"}, late="mousePressed")
    content, failed = pointer.run(at(count=2), "P1", lambda: hand)
    check("a dialog that opens before the last mouse event ends the step, which counts as done",
          not failed and hand.events == [moved, down()] and content[0]["text"].startswith("the pointer is at 10,20\npressed")
          and 'the alert "hi" it opened blocks the page' in content[0]["text"], repr((content, hand.events)))
    hand = Hand()
    with mock.patch.object(pointer.time, "sleep", lambda _: vars(hand).update(held=True, dialog={"type": "confirm", "message": "Sure?"})):
        content, failed = pointer.run(at(hold=1), "P1", lambda: hand)
    check("and so does one that opens during a hold, with no line for a let-go that was not sent",
          not failed and hand.events == [moved, down()] and 'the confirm "Sure?" it opened blocks' in content[0]["text"]
          and "let go" not in content[0]["text"], repr((content, hand.events)))
    hand = Hand(late="mousePressed")
    content, failed = pointer.run(at(), "P1", lambda: hand)
    check("a page too busy to take the press fails the step, saying the rest of the click was not sent",
          failed and hand.events == [moved, down()] and content[0]["text"] == "the pointer is at 10,20\nsent the input, but "
          "the page had not taken it after 5s, and takes it once free; the rest of the click was not sent", repr(content))
    content, failed = pointer.run({"tool": "move_at", "x": 1, "y": 2}, "P2", lambda: Hand({"type": "alert", "message": "hi"}))
    check("input the page could not take for a dialog it opened counts as done, and says so",
          not failed and 'the alert "hi" it opened blocks the page, so the step counts as done' in content[0]["text"],
          repr(content))
    content, failed = pointer.run({"tool": "move_at", "x": 1, "y": 2}, "P3", lambda: Hand(late=True))
    check("input a busy page has not taken in time, with no dialog open, fails, saying it lands once the page is free",
          failed and content[0]["text"] == "sent the input, but the page had not taken it after 5s, and takes it once "
                                           "free", repr(content))
    hand = Hand(held=True)
    content, failed = pointer.run({"tool": "move_at", "x": 3, "y": 4}, "P3", lambda: hand)
    check("a page that does not answer before any input is sent, as with a dialog open, fails the step and sends nothing",
          failed and "as when a dialog is open on it: answer it with a handle_dialog step first" in content[0]["text"]
          and hand.events == [], repr(content))
    try:
        steps.check([{"tool": "move_at", "x": 1, "y": 2}, at(count=2)], {})
        passed_check = True
    except steps.StepError:
        passed_check = False
    check("a queue of pointer steps passes the queue's check", passed_check)
    check("and one with a bad pointer step is refused before any step runs",
          "step 1: move_at needs x and y" in refusal(lambda: steps.check([{"tool": "move_at"}], {}), steps.StepError))
    check("the steps argument's description lists them", all("  %s(" % name in steps.describe({}) for name in pointer.STEPS))
    fake, workdir = FakeDevtools([]), tempfile.mkdtemp(prefix="browser-pointer-")
    try:
        result = steps.run(fake, 7, [{"tool": "move_at", "x": 5, "y": 6}], recorded(workdir), target="P4",
                           connect=lambda: Hand())
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    check("a queue's pointer step never reaches chrome-devtools-mcp", fake.calls == [] and not text_of(result["content"]).startswith(steps.STOPPED),
          repr(result))
    shots = []
    image = {"type": "image", "data": "AAAA", "mimeType": "image/jpeg"}

    def viewport(step, target, connect):
        shots.append(step)
        return [{"type": "text", "text": "Took a screenshot"}, image], False

    workdir = tempfile.mkdtemp(prefix="browser-pointer-")
    try:
        called = recorded(workdir)
        with mock.patch.object(screenshot, "viewport", viewport):
            result = steps.run(FakeDevtools([]), 7, [{"tool": "click_at", "x": 5, "y": 6, "on": "Buy"}],
                               called, target="P6", connect=lambda: Hand())
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    report = text_of(result["content"])
    check("a queue stopped by a refused press ends with a screenshot of the page now at SHOT_SCALE, after the line "
          "naming where it is saved",
          len(shots) == 1 and os.path.dirname(shots[0].get("filePath", "")) == workdir
          and shots[0] == {"tool": "take_screenshot", "filePath": shots[0]["filePath"], "scale": steps.SHOT_SCALE}
          and shots[0]["filePath"].endswith(".jpeg")
          and report.endswith("take_snapshot or take_screenshot step shows it\nTook a screenshot")
          and result["content"][1:] == [image], report)


def hit_offline():
    """What a press lands on, read off a stand-in Chrome's accessibility tree, and how its report names it."""
    def landed(nodes, hit_=7, **more):
        return hit.described(hit.read(Hand(nodes=nodes, hit=hit_, **more), "S1", 10.4, 20.6))

    check("a press on an icon in a button lands on the button, by its name",
          landed([ax("RootWebArea", "page", 1), ax("button", "Bold (Ctrl+B)", 2, 1), ax("image", "", 3, 2),
                  ax("none", "", 4, 3, backend=7, ignored=True)]) == 'button "Bold (Ctrl+B)"')
    menu = [ax("RootWebArea", "page", 1), ax("menu", "", 2, 1, backend=5), ax("menuitem", "Table", 3, 2, backend=7),
            ax("StaticText", "Table", 4, 3), ax("menuitem", "Image", 5, 2), ax("StaticText", "Image", 6, 5)]
    check("a press on a menu item lands on it", landed(menu) == 'menuitem "Table"')
    gap = hit.read(Hand(nodes=menu, hit=5), "S1", 1, 2)
    check("and one in the menu between its items lands on none of them, and carries none of their words",
          hit.described(gap) == "menu, which has no words" and gap.words == [], repr(gap))
    check("a press on plain text lands on that text, by its words",
          landed([ax("RootWebArea", "page", 1), ax("paragraph", "", 2, 1, backend=7),
                  ax("StaticText", "About Seattle weather.", 3, 2)]) == 'text "About Seattle weather."')
    check("a press on a canvas names it, which has no words",
          landed([ax("RootWebArea", "page", 1), ax("Canvas", "", 2, 1, backend=7)]) == "canvas, which has no words")
    check("a press on the page itself names no control or words of the page's",
          landed([ax("RootWebArea", "page", 1), ax("generic", "", 2, 1, backend=7), ax("button", "Go", 3, 2)])
          == "a part of the page, which has no words")
    long = "word " * 30
    check("a long name is cut", landed([ax("RootWebArea", "page", 1), ax("link", long, 2, 1, backend=7)])
          == 'link "%s…"' % long[:hit.SHOWN - 1].rstrip())
    check("a frame from another site, which Chrome keeps in another process, is named by where it is from",
          landed([ax("RootWebArea", "page", 1), ax("Iframe", "", 2, 1, backend=7)], frame="https://consent.example/x")
          == "a frame from consent.example, which browserd cannot read into")
    check("a point off the page lands on nothing", landed(GO, None) == "nothing browserd could name")
    tile = [ax("RootWebArea", "page", 1), ax("generic", "", 2, 1), ax("none", "", 3, 2, backend=7, ignored=True)]
    hand = Hand(nodes=tile, dom=["Segment"])
    read = hit.read(hand, "S1", 1, 2)
    check("an element the tree names nothing, like a tool tile drawn as plain divs or a dialog under aria-hidden, is "
          "named by the page's own words for it", hit.described(read) == 'text "Segment"' and hit.carries(read, "Segment")
          and hand.resolved == [7], "%r %r" % (read, hand.resolved))
    thumb = [ax("RootWebArea", "page", 1), ax("link", "", 2, 1, backend=9), ax("none", "", 3, 2, backend=7, ignored=True)]
    hand = Hand(nodes=thumb, dom=["Rectangle"])
    read = hit.read(hand, "S1", 1, 2)
    check("and so is a control the tree names nothing, by its own element's words",
          hit.described(read) == 'link "Rectangle"' and hand.resolved == [9], "%r %r" % (read, hand.resolved))
    hand = Hand(dom=["Never asked"])
    hit.read(hand, "S1", 1, 2)
    check("a control the tree names is never asked of the DOM", hand.resolved == [], repr(hand.resolved))
    check("and a canvas, with no words in the DOM either, still has none",
          landed([ax("RootWebArea", "page", 1), ax("Canvas", "", 2, 1, backend=7)]) == "canvas, which has no words")
    hand = Hand(scroll=(0, 500))
    hit.read(hand, "S1", 10.4, 20.6)
    check("a scrolled page's point is read at its place in the document, in whole pixels", hand.asked == [(10, 521)],
          repr(hand.asked))

    def carries(said, on):
        return hit.carries(hit.What("text", said, [said], False, None), on)

    check("on is carried by a name holding its words, whole, in order, case aside",
          carries("Bold (Ctrl+B)", "bold") and carries("Clicks so far: 12", "so far") and carries("CAFÉ", "café"))
    check("but not by one holding them only inside other words, or out of order",
          not carries("Clicks so far: 12", "1") and not carries("Clicks so far: 12", "far so")
          and not carries("Insert link", "Ins"))
    check("an on of no words, a symbol, is carried by a name holding it", carries("+ New", "+") and not carries("Close", "x"))
    check("an on's word of 4 letters or more may begin a longer word of the name, a shorter one may not",
          carries("Closer", "Close") and carries("Accept all cookies", "Accept all") and not carries("Insert", "Ins")
          and not carries("12 items", "1") and not carries("Room 10245", "1024"))


def on_offline():
    """click_at's on: a press is sent only when what is at the point carries its words."""
    press = lambda on, hand, **more: pointer.run(dict({"tool": "click_at", "x": 5, "y": 6, "on": on}, **more), "P5", lambda: hand)
    pressed = lambda hand: [event["type"] for event in hand.events].count("mousePressed")
    hand = Hand()
    content, failed = press("go", hand)
    check("a press whose on names what is there goes out",
          not failed and pressed(hand) == 1 and 'on button "Go"' in content[0]["text"], repr(content))
    hand = Hand()
    content, failed = press("Buy", hand)
    check("one whose on names something else is not sent, and says what is there",
          failed and not pressed(hand) and content[0]["text"].startswith(
              'Not pressed: at 5,6 is button "Go", not "Buy". The page may have changed since your screenshot'),
          repr(content))
    content, failed = press("", hand)
    check("and a press with on \"\" goes out there", not failed and pressed(hand) == 1, repr(content))

    class Answered(Hand):
        def call(self, method, session=None, wait=None, **params):
            if params.get("type") == "mouseReleased":
                self.nodes = [ax("RootWebArea", "page", 1), ax("textbox", "Rename", 2, 1, backend=7)]
            return super().call(method, session, wait, **params)

    hand = Answered()
    content, failed = press("Go", hand, count=2)
    check("the second press of a double click goes out unchecked, since the first may have changed what is there",
          not failed and pressed(hand) == 2 and 'on textbox "Rename", as click 2' in content[0]["text"], repr(content))
    title = [ax("RootWebArea", "page", 1), ax("textbox", "Rename", 2, 1, backend=7,
                                              value={"type": "string", "value": "Untitled spreadsheet"}), ax("generic", "", 3, 2)]
    hand = Hand(nodes=title)
    content, failed = press("Untitled spreadsheet", hand)
    check("a press whose on names what a text box shows, its value, goes out, naming the box by its name",
          not failed and pressed(hand) and 'on textbox "Rename"' in content[0]["text"], repr(content))
    content, failed = press("Untitled spreadsheet", Hand(nodes=[
        ax("RootWebArea", "page", 1),
        ax("textbox", "", 2, 1, backend=7, value={"type": "string", "value": "Untitled spreadsheet"})]))
    check("and a text box nothing else names is named by its value",
          not failed and 'on textbox "Untitled spreadsheet"' in content[0]["text"], repr(content))
    editor = [ax("RootWebArea", "page", 1),
              ax("textbox", "Body", 2, 1, value={"type": "string", "value": "Dear team, please press Bold to save"}),
              ax("paragraph", "", 3, 2, backend=7), ax("StaticText", "Thanks", 4, 3)]
    hand = Hand(nodes=editor)
    content, failed = press("Bold", hand)
    check("but one whose on is only further in a text box's value, as in an editor's text, is not sent",
          failed and not pressed(hand) and content[0]["text"].startswith('Not pressed: at 5,6 is textbox "Body", not "Bold"'),
          repr(content))
    frame = [ax("RootWebArea", "page", 1), ax("Iframe", "", 2, 1, backend=7)]
    content, failed = press("Accept all", Hand(nodes=frame, frame="https://consent.example/"))
    check("one at a frame from another site is not sent for any on but \"\", naming where the frame is from",
          failed and "is a frame from consent.example, which browserd cannot read into" in content[0]["text"],
          repr(content))
    for where, hand in (("at a frame from another site", Hand(nodes=frame, frame="https://consent.example/")),
                        ("on a canvas", Hand(nodes=[ax("RootWebArea", "page", 1), ax("Canvas", "", 2, 1, backend=7)]))):
        content, failed = press(" ", hand)
        check("nor one whose on is only a space %s" % where, failed and not pressed(hand), repr(content))
    content, failed = press("Go", Hand(unread=True))
    check("nor at a point browserd could not read",
          failed and content[0]["text"].startswith('Not pressed: browserd could not read what is at 5,6'), repr(content))
    hand = Hand(unread=True)
    content, failed = press("", hand)
    check("but with on \"\" it goes out there, saying it could not read what is there",
          not failed and pressed(hand) and "(browserd could not read what is there:" in content[0]["text"], repr(content))


MENU = """uid=1_0 RootWebArea "Deck"
  uid=1_1 menubar
    uid=1_2 menuitem "Format"
    uid=1_3 menuitem "Insert"
  uid=2_0 menu
    uid=2_1 menuitem "Table b ►"
      uid=2_2 StaticText "Table b ►"
    uid=2_3 menuitem "Image i ►"
    uid=2_4 menuitem "Format options"
  uid=2_5 button "Insert Image"
  uid=2_6 button "New slide (Ctrl+M)"
  uid=2_7 menuitem "New slide n Ctrl+M"
  uid=2_8 heading "Tables"
  uid=2_9 textbox "Width" value="5\""""
DIALOG = """uid=1_0 RootWebArea "Deck"
  uid=1_1 button "Copy"
  uid=3_0 dialog "Share"
    uid=3_1 heading "Share"
    uid=3_2 button "Copy link"
    uid=3_3 button "Copy image\""""


class Named(FakeDevtools):
    """FakeDevtools whose take_snapshot gives each of snapshots in turn, the last repeated, and whose evaluate_script
    reads every element as a plain text box, as checked.FILL_JS would."""

    def __init__(self, answers, snapshots):
        super().__init__(answers)
        self.snapshots = list(snapshots)

    def text(self, tool, arguments, wait=None):
        self.calls.append((tool, arguments))
        if tool == "evaluate_script":
            return "```json\n%s\n```" % json.dumps([{"kind": "box"}] * len(arguments["args"])
                                                   if arguments["args"][1:] else {"kind": "box"})
        return steps.SNAPSHOT + "\n" + (self.snapshots.pop(0) if self.snapshots[1:] else self.snapshots[0])


def names_offline():
    """A step given name, not uid: what check takes and refuses, how hit.fit ranks a name, and the control a queue then
    acts on, waits for, or will not guess between."""
    schemas = dict(SCHEMAS, fill={"inputSchema": {"required": ["pageId", "uid", "value"], "properties": {
        "pageId": {"type": "number"}, "uid": {"type": "string"}, "value": {"type": "string"}}}})
    check("a click, fill or upload_file may give name instead of uid",
          not refusal(lambda: steps.check([{"tool": "click", "name": "Table"}, {"tool": "fill", "name": "Width", "value": "9"},
                                           {"tool": "upload_file", "name": "Upload", "filePaths": [__file__]}], schemas),
                      steps.StepError))
    for label, step, words in (
            ("both uid and name", {"tool": "click", "uid": "1_1", "name": "Table"}, "takes uid or name, not both"),
            ("an empty name", {"tool": "click", "name": " "}, "click's name must be words"),
            ("a name on a tool that needs no uid", {"tool": "take_screenshot", "name": "Logo"}, "does not take name"),
            ("an unknown key on a tool that takes name", {"tool": "click", "uid": "1_1", "bogus": 1},
             "it takes uid, includeSnapshot, name")):
        said = refusal(lambda: steps.check([step], schemas), steps.StepError)
        check("a step with %s is refused before any step runs" % label, words in said, said)
    loaded = steps.load({"steps": [{"tool": "click", "uid": "", "name": "Font size"}]}, "")
    check("an empty uid beside name counts as none, so the step is not refused for giving both",
          loaded == [{"tool": "click", "name": "Font size"}]
          and not refusal(lambda: steps.check(loaded, schemas), steps.StepError), repr(loaded))

    check("a name is ranked by where its words sit: all of the name, its start, or further in",
          [hit.fit("Format", "format"), hit.fit("Table b ►", "Table"), hit.fit("Insert Image", "Image"),
           hit.fit("Insert", "Ins"), hit.fit("+ New", "+")] == [0, 1, 2, None, 1])
    check("a word that only begins a longer one is no exact fit, so Comment fits \"Comment\" before \"Comments\"",
          [hit.fit("Comment", "Comment"), hit.fit("Comments", "Comment"), hit.fit("Format", "Form")] == [0, 1, 1])

    workdir = tempfile.mkdtemp(prefix="browser-names-")
    clock = Clock()
    try:
        with mock.patch.object(steps, "time", clock), mock.patch.object(checked, "time", clock):
            def run(planned, snapshots, answers=1):
                fake = Named([([{"type": "text", "text": "Successfully clicked on the element"}], False)] * answers,
                             snapshots)
                report = text_of(steps.run(fake, 7, planned, recorded(workdir))["content"])
                return fake, report

            fake, report = run([{"tool": "click", "name": "Table"}], ['uid=1_0 RootWebArea "Deck"', MENU])
            check("a click by name waits for a snapshot to show its control, then clicks that control's uid",
                  [call for call in fake.calls if call[0] == "click"] == [("click", {"uid": "2_1", "pageId": 7})]
                  and [tool for tool, _ in fake.calls].count("take_snapshot") == 2, repr(fake.calls))
            check("and its line says which control the name fit, not text inside it",
                  'name "Table" is uid=2_1 menuitem "Table b ►"\nSuccessfully clicked' in report
                  and "--- 1 click ok" in report, report)
            for name, uid_ in (("Format options", "2_4"), ("Image", "2_3")):
                fake, report = run([{"tool": "click", "name": name}], [MENU])
                check("a name that is a control's whole name, or else begins it, fits best: %s" % name,
                      ("click", {"uid": uid_, "pageId": 7}) in fake.calls, repr(fake.calls))
            fake, report = run([{"tool": "click", "name": "Format"}], [MENU])
            check("a control in an open menu whose name begins with a name wins over a page control whose name is it",
                  ("click", {"uid": "2_4", "pageId": 7}) in fake.calls, repr(fake.calls))
            fake, report = run([{"tool": "click", "name": "Insert"}], [MENU])
            check("a name no control in the open menu carries is ranked among the page's: \"Insert\" before "
                  "\"Insert Image\"", ("click", {"uid": "1_3", "pageId": 7}) in fake.calls, repr(fake.calls))
            fake, report = run([{"tool": "click", "name": "New slide"}, {"tool": "click", "uid": "1_3"}], [MENU])
            check("controls that fit equally well are never guessed between: the step fails, listing them with their uids",
                  report.startswith(steps.STOPPED) and not [call for call in fake.calls if call[0] == "click"]
                  and '2 controls fit name "New slide" equally well: uid=2_6 button "New slide (Ctrl+M)", '
                      'uid=2_7 menuitem "New slide n Ctrl+M". Give its uid' in report, report)
            # Slides' toolbar: a combobox wrapping a textbox of the same name.
            nested = ('uid=1_0 RootWebArea "Deck"\n  uid=1_1 toolbar\n    uid=1_2 combobox "Font size" expandable '
                      'haspopup="listbox"\n      uid=1_3 textbox "Font size" value="18"')
            fake, report = run([{"tool": "click", "name": "Font size"}], [nested])
            check("of a combobox and the text box inside it that fit equally well, the text box is acted on",
                  ("click", {"uid": "1_3", "pageId": 7}) in fake.calls and "--- 1 click ok" in report, report)
            fake, report = run([{"tool": "click", "name": "Font size"}], [nested + '\n  uid=1_4 button "Font size"'])
            check("but with a third beside them that fits as well, the step fails, listing the text box and the third",
                  "--- 1 click FAILED" in report and '2 controls fit name "Font size" equally well: uid=1_3 textbox '
                                                    '"Font size", uid=1_4 button "Font size"' in report, report)
            for label, snapshot, listed in (
                    ("a native select and its placeholder option of the same name", 'uid=1_0 RootWebArea "Signup"\n'
                     '  uid=1_1 combobox "Month" expandable haspopup="menu" value="Month"\n'
                     '    uid=1_2 option "Month" selectable selected value="Month"\n'
                     '    uid=1_3 option "January" selectable value="January"', ("1_1", "1_2")),
                    ("a treeitem and one of the same name inside it", 'uid=1_0 RootWebArea "Repo"\n'
                     '  uid=1_1 tree "Files"\n    uid=1_2 treeitem "Month" expandable expanded\n      uid=1_3 group\n'
                     '        uid=1_4 treeitem "Month" expandable', ("1_2", "1_4"))):
                fake, report = run([{"tool": "click", "name": "Month"}], [snapshot])
                check("controls that fit equally well, nested any other way, still fail as a tie: %s" % label,
                      "--- 1 click FAILED" in report and '2 controls fit name "Month" equally '
                      'well: uid=%s ' % listed[0] in report and ', uid=%s ' % listed[1] in report, report)
            fake, report = run([{"tool": "click", "name": "Copy"}], [DIALOG])
            check("and neither are two in an open dialog, though a page control's name is the name; the failure, "
                  "already about the dialog, does not name it again",
                  "--- 1 click FAILED" in report and '2 controls fit name "Copy" equally well: uid=3_2 button "Copy link", '
                                                    'uid=3_3 button "Copy image"' in report
                  and "Open over the page" not in report, report)
            fake, report = run([{"tool": "click", "name": "Copy"}], [
                'uid=1_0 RootWebArea "Deck"\n  uid=1_1 button "Copy"\n  uid=1_2 dialog "Share"\n    uid=1_3 button "Copy link"'])
            check("but a dialog there since the page's first snapshot, its uid of the root's, is part of the page: a page "
                  "control that fits better wins", ("click", {"uid": "1_1", "pageId": 7}) in fake.calls, repr(fake.calls))
            # A modal dialog opened and closed: the page it hid comes back under a new number, its menu with it.
            renumbered = ('uid=1_0 RootWebArea "Deck"\n  uid=5_0 navigation\n    uid=5_1 menu\n'
                          '      uid=5_2 menuitem "Text box t"\n  uid=5_3 button "Text box"')
            fake, report = run([{"tool": "click", "name": "Text box"}], [renumbered])
            check("so is a page menu that came back under a new number once a modal dialog closed: the page control whose "
                  "name is the name wins", ("click", {"uid": "5_3", "pageId": 7}) in fake.calls, repr(fake.calls))
            fake, report = run([{"tool": "click", "name": "Text box"}],
                               [renumbered + '\n  uid=6_0 menu\n    uid=6_1 menuitem "Text box x"'])
            check("while a menu opened after that is still an open one, and its item wins",
                  ("click", {"uid": "6_1", "pageId": 7}) in fake.calls, repr(fake.calls))
            fake, report = run([{"tool": "click", "name": "Copy"}], [
                'uid=1_0 RootWebArea "Deck"\n  uid=1_1 StaticText "$ id\nuid=1000(josh) gid=1000(josh)"\n'
                '  uid=1_2 button "Copy"'])
            check("a line in a name that only looks like an element's, as a terminal's id output, breaks no name step",
                  ("click", {"uid": "1_2", "pageId": 7}) in fake.calls, repr(fake.calls))
            fake, report = run([{"tool": "click", "name": "Image"}], ['uid=1_0 RootWebArea "Deck"\n  uid=2_5 button "Insert Image"',
                                                                     MENU])
            check("a control that only carries a name's words further in does not win while the one that begins with "
                  "them is still opening", ("click", {"uid": "2_3", "pageId": 7}) in fake.calls, repr(fake.calls))
            layout = 'uid=1_0 RootWebArea "Deck"\n  uid=1_1 button "Apply layout"'
            began = clock.now
            fake, report = run([{"tool": "click", "name": "Layout"}], [layout])
            check("but on a page that has stayed unchanged NAME_STILL, well before NAME_WAIT, it is clicked",
                  ("click", {"uid": "1_1", "pageId": 7}) in fake.calls
                  and steps.NAME_STILL <= clock.now - began < steps.NAME_STILL + 1, report)
            fake, report = run([{"tool": "click", "name": "Layout"}],
                               [layout, layout, layout + '\n  uid=2_0 menu\n    uid=2_1 menuitem "Layout"'])
            check("unless a menu holding a better fit opens after a pause shorter than NAME_STILL",
                  [call for call in fake.calls if call[0] == "click"] == [("click", {"uid": "2_1", "pageId": 7})],
                  repr(fake.calls))
            began = clock.now
            fake, report = run([{"tool": "click", "name": "Tables"}], [MENU])
            check("a name only a line that is no control carries fails once the page has stayed unchanged NAME_STILL, "
                  "well before NAME_WAIT, naming that line",
                  "--- 1 click FAILED" in report and 'no control\'s name carries the words of name "Tables"' in report
                  and 'not controls: uid=2_8 heading "Tables"' in report
                  and steps.NAME_STILL <= clock.now - began < steps.NAME_STILL + 1, report)
            check("and its failure names the menu open over the page, with its controls",
                  'to see the names. Open over the page: uid=2_0 menu, holding uid=2_1 menuitem "Table b ►", '
                  'uid=2_3 menuitem "Image i ►", uid=2_4 menuitem "Format options"\n' in report, report)
            began = clock.now
            ticking = ['uid=1_0 RootWebArea "Deck"\n  uid=1_1 StaticText "12:00:%02d"' % second for second in range(60)]
            fake, report = run([{"tool": "click", "name": "Tables"}], ticking)
            check("while on a page that keeps changing, as a clock does, it waits NAME_WAIT out",
                  "--- 1 click FAILED" in report and steps.NAME_WAIT <= clock.now - began < steps.NAME_WAIT + 1, report)
            # Sheets' own, from a real run: its dialog hid the page but a live region.
            problem = ('uid=2_0 RootWebArea "Capex - Google Sheets"\n  uid=2_77 generic atomic live="assertive"\n'
                       '    uid=2_78 StaticText "To enable screen reader support, press Ctrl+Alt+Z"\n'
                       '  uid=18_0 alertdialog "There was a problem" description="The name given to this range is '
                       'invalid." focusable focused\n    uid=18_1 heading "There was a problem" level="2"\n'
                       '    uid=18_2 button "Close"\n'
                       '    uid=18_3 StaticText "The name given to this range is invalid."\n    uid=18_4 button "OK"')
            fake, report = run([{"tool": "click", "name": "Insert chart"}], [problem])
            check("a name that fits nothing while a dialog is open fails naming the dialog, its message and controls",
                  "--- 1 click FAILED" in report and '. Open over the page: uid=18_0 alertdialog "There was a problem" '
                  'description="The name given to this range is invalid.", holding uid=18_2 button "Close", uid=18_4 '
                  'button "OK"\n' in report, report)
            fake, report = run([{"tool": "click", "name": "Insert chart"}], [
                'uid=1_0 RootWebArea "Deck"\n  uid=1_1 dialog modal\n    uid=1_2 StaticText "Saved"\n'
                '    uid=1_3 button "Close" focusable focused'])
            check("and so does a native modal dialog, which hides the whole page, so it is the oldest element left",
                  '. Open over the page: uid=1_1 dialog, holding uid=1_3 button "Close"\n' in report, report)
            began = clock.now
            imports = 'uid=1_0 RootWebArea "Deck"\n  uid=1_1 button "Import" disableable%s\n  uid=1_2 button "Cancel"'
            fake, report = run([{"tool": "click", "name": "Import"}], [imports % " disabled"])
            check("a name that fits a disabled control fails once the page is still, saying so, and never clicks it",
                  "--- 1 click FAILED" in report and not [call for call in fake.calls if call[0] == "click"]
                  and 'name "Import" is uid=1_1 button "Import", which is disabled: do first what enables it' in report
                  and steps.NAME_STILL <= clock.now - began < steps.NAME_STILL + 1, report)
            fake, report = run([{"tool": "click", "name": "Import"}], [imports % " disabled", imports % ""])
            check("but one the page enables while it changes is clicked",
                  ("click", {"uid": "1_1", "pageId": 7}) in fake.calls and "--- 1 click ok" in report, report)
            saves = 'uid=1_0 RootWebArea "Form"\n  uid=1_1 button "Save" disableable%s\n  uid=1_2 link "Save as copy"'
            fake, report = run([{"tool": "click", "name": "Save"}], [saves % " disabled", saves % ""])
            check("as is a disabled best fit beside an enabled weaker one, which does not end the wait",
                  [call for call in fake.calls if call[0] == "click"] == [("click", {"uid": "1_1", "pageId": 7})],
                  report)
            began = clock.now
            fake, report = run([{"tool": "click", "name": "Import"}],
                               [(imports % " disabled") + '\n  uid=1_3 link "Help on Import"'])
            check("and on a still page a disabled best fit fails once NAME_STILL passes, though a weaker fit is "
                  "enabled",
                  "which is disabled" in report and not [call for call in fake.calls if call[0] == "click"]
                  and clock.now - began < steps.NAME_STILL + 1, report)
            base = 'uid=1_0 RootWebArea "Deck"\n  uid=1_1 button "Insert"'
            fake, report = run([{"tool": "click", "name": "Upload"}],
                               [base, base, base + '\n  uid=2_0 dialog "Insert image"\n    uid=2_1 button "Upload"'])
            check("a dialog that opens after a pause shorter than NAME_STILL, the page unchanged till then, is waited "
                  "for",
                  ("click", {"uid": "2_1", "pageId": 7}) in fake.calls, report)
            title = 'uid=1_0 RootWebArea "Deck"\n  uid=1_1 textbox "Rename" value="Untitled presentation"'
            fake, report = run([{"tool": "click", "name": "Untitled presentation"}], [title])
            check("a name no control's name carries fits a text box whose value it is, and the line says so",
                  ("click", {"uid": "1_1", "pageId": 7}) in fake.calls
                  and 'name "Untitled presentation" fits the value of uid=1_1 textbox "Rename" '
                      'value="Untitled presentation"\nSuccessfully clicked' in report, report)
            fake, report = run([{"tool": "click", "name": "Untitled presentation"}],
                               [title + '\n  uid=1_2 link "Untitled presentation - Google Slides"'])
            check("though a control whose name only begins with it wins over a value that is it",
                  ("click", {"uid": "1_2", "pageId": 7}) in fake.calls, repr(fake.calls))
            fake, report = run([{"tool": "click", "name": "presentation"}], [title])
            check("and a value that carries a name only further in, as an editor's long value does, is no fit",
                  "--- 1 click FAILED" in report and 'no control\'s name carries' in report, report)
            fake, report = run([{"tool": "click", "name": "Untitled"}],
                               [title + '\n  uid=1_2 searchbox "Find" value="Untitled"'])
            check("value fits are ranked as names are, the one that is the name's words first",
                  ("click", {"uid": "1_2", "pageId": 7}) in fake.calls, repr(fake.calls))
            fake, report = run([{"tool": "click", "name": "Untitled"}],
                               [title + '\n  uid=1_2 searchbox "Find" value="Untitled presentation"'])
            check("and two that fit equally well fail as a tie, listing their values",
                  "--- 1 click FAILED" in report and '2 controls fit name "Untitled" equally well: uid=1_1 textbox '
                  '"Rename" value="Untitled presentation", uid=1_2 searchbox "Find" value="Untitled presentation". '
                  "Give its uid, or more of its value's words" in report, report)
            fake, report = run([{"tool": "fill", "uid": "1_9", "value": "a"}, {"tool": "fill", "name": "Width", "value": "9"},
                                {"tool": "fill", "uid": "1_8", "value": "b"}], [MENU], answers=3)
            check("a fill by name joins no run of fills: it reads its own element once its uid is found, and fills that uid",
                  fake.calls == [("evaluate_script", fake.calls[0][1]), ("fill", {"uid": "1_9", "value": "a", "pageId": 7}),
                                 ("take_snapshot", {"pageId": 7}), ("evaluate_script", fake.calls[3][1]),
                                 ("fill", {"uid": "2_9", "value": "9", "pageId": 7}), ("evaluate_script", fake.calls[5][1]),
                                 ("fill", {"uid": "1_8", "value": "b", "pageId": 7})]
                  and [fake.calls[at][1]["args"] for at in (0, 3, 5)] == [["1_9"], ["2_9"], ["1_8"]], repr(fake.calls))
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


class Waits:
    """Stands in for records.recorder.Recorder: each settle answers with the next (verdict, url) given, and keeps the
    recording it waited on."""

    def __init__(self, *answers):
        self.answers, self.settled = list(answers), []

    def open(self, began):
        return recording.Recording(began)

    def settle(self, made, acted, cancelled=None):
        self.settled.append(made)
        return self.answers.pop(0)

    def ended(self, made, at):
        pass


def wait_offline():
    """The wait after each action step, against a stand-in recorder: which steps wait, the report's line for what the
    wait saw, the navigation it saw, and an includeSnapshot's snapshot taken after it."""
    workdir = tempfile.mkdtemp(prefix="browser-wait-")
    try:
        called = recorded(workdir)
        clicked = ([{"type": "text", "text": "Successfully clicked on the element"}], False)
        shot = ([{"type": "text", "text": '## Latest page snapshot\nuid=2_0 RootWebArea "Next"'}], False)
        busy = settle.Settled("quiet", 1.0, "new tab", tab=True)
        waits, fake = Waits((busy, "https://shop.example/next")), FakeDevtools([clicked, shot, shot])
        report = text_of(steps.run(fake, 7, [{"tool": "click", "uid": "1_1", "includeSnapshot": True},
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
        report = text_of(steps.run(FakeDevtools([clicked] * 4), 7, [{"tool": "click", "uid": "1_%d" % at}
                                                                    for at in range(4)], called, recorder=waits)["content"])
        check("a wait cut short at its cap, a dialog, and a wait never run each have a line, a quiet page none",
              "\n--- browserd stopped waiting 5s after this step, with the page still busy (2 requests open)\n" in report
              and "\n--- after this step: a dialog opened; answer it with a handle_dialog step\n" in report
              and report.count("\n--- after this step") == 1 and report.endswith(
                  "\n--- browserd could not wait for the page to settle after this step (the recorder lost the tab: "
                  "gone)"), report)

        fake = FakeDevtools([clicked])
        report = text_of(steps.run(fake, 7, [{"tool": "click", "uid": "1_1", "includeSnapshot": True}], called,
                                   recorder=Waits((settle.Settled("dialog", 1.0, "dialog"), None)))["content"])
        check("no snapshot is taken after a wait a dialog ended, as chrome-devtools-mcp would refuse it",
              [tool for tool, _ in fake.calls] == ["click"] and "--- 1 click ok" in report
              and "a dialog opened" in report, report)
        unclicked = ([{"type": "text", "text": "Error: Element uid 1_1 not found"}], True)
        report = text_of(steps.run(FakeDevtools([unclicked]), 7, [{"tool": "click", "uid": "1_1"}], called,
                                   recorder=Waits((settle.Settled("cap", 1.0, "2 requests open"), None)))["content"])
        check("a failed step has no line from its wait", "click FAILED" in report and "stopped waiting" not in report,
              report)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def limits_offline():
    """What a queue refuses or stops for: its run cancelled, a fill that would do harm, a chrome-devtools-mcp timeout too
    long."""
    workdir = tempfile.mkdtemp(prefix="browser-limits-")
    try:
        called = recorded(workdir)

        class Cancelled:
            """A run that queue_cancel cancels while its first step runs."""

            def __init__(self):
                self.cancelled, self.begun, self.stopped = threading.Event(), [], False

            def begin(self, number, report, images):
                self.begun.append(number)
                self.cancelled.set()

            def returned(self, number):
                pass

        progress = Cancelled()
        fake = FakeDevtools([([{"type": "text", "text": "Successfully clicked on the element"}], False)] * 3)
        report = text_of(steps.run(fake, 7, [{"tool": "click", "uid": "1_1"}, {"tool": "click", "uid": "1_2"},
                                             {"tool": "click", "uid": "1_3"}], called, progress=progress)["content"])
        check("a queue whose run is cancelled begins no further step, and says so first, naming the steps not run",
              report.startswith("--- stopped before step 2: queue_cancel stopped the run; not run: 2 click, 3 click")
              and progress.begun == [1] and [tool for tool, _ in fake.calls] == ["click", "take_snapshot"], report)

        progress = Cancelled()
        progress.stopped = True  # as queue_cancel sets it, then stops chrome-devtools-mcp under the step running
        exited = cdp.CdpError("chrome-devtools-mcp exited during tools/call; see /logs/devtools-t.log")
        fake = FakeDevtools([exited])
        report = text_of(steps.run(fake, 7, [{"tool": "evaluate_script", "function": "() => 1"},
                                             {"tool": "click", "uid": "1_1"}], called, progress=progress)["content"])
        check("a step queue_cancel stopped is reported as stopped, with what that means for the tab in place of its "
              "own text, and no page now to read",
              report.startswith("--- stopped at step 1 (evaluate_script stopped by queue_cancel); not run: 2 click")
              and "--- 1 evaluate_script stopped by queue_cancel " in report and steps.STOPPED_STEP in report
              and ".log" not in report and "the page now" not in report
              and [tool for tool, _ in fake.calls] == ["evaluate_script"], report)
        progress = Cancelled()
        progress.stopped = True
        report = text_of(steps.run(FakeDevtools([]), 7, [{"tool": "move_at", "x": 1, "y": 1}], called,
                                   progress=progress)["content"])
        check("but a pointer step, which never reaches chrome-devtools-mcp, keeps its own text",
              "--- 1 move_at stopped by queue_cancel " in report and "no input was sent" in report
              and steps.STOPPED_STEP not in report, report)

        class Call:
            number = 1

        def work(run):
            run.begin(1, [], [])
            run.returned(1)
            time.sleep(0.3)  # still reporting step 1, as the snapshot of the page after a stop is
            return {"content": [{"type": "text", "text": "--- 1 click ok"}]}

        stopped, saved_stop, runs.STOP_WAIT = [], runs.STOP_WAIT, 0.05
        try:
            run = runs.Run("s", "t", [{"tool": "click"}], Call(), work, lambda: None, lambda: stopped.append(1))
            run.start()
            time.sleep(0.05)
            run.cancel()
        finally:
            runs.STOP_WAIT = saved_stop
        check("queue_cancel leaves the tab's chrome-devtools-mcp running when the step running has returned, however "
              "long its report takes", not stopped)

        for label, found, value, words in (
                ("a disabled box", {"kind": "box", "disabled": True}, "x", "is disabled"),
                ("a read-only box", {"kind": "box", "readonly": True}, "x", "is read-only, and fill would empty it"),
                ("a checkbox given words", {"kind": "toggle"}, "yes", 'with "true" or "false"'),
                ("a select given text none of its options has", {"kind": "select", "options": ["Canada"]}, "Atlantis",
                 'no option of the select 1_4 is exactly "Atlantis"'),
                ("a part of a date field", {"kind": "datepart", "type": "date"}, "08",
                 "one part of the date field on the Date line above it (fill that line"),
                ("a part of a disabled date field, whose line the snapshot lacks",
                 {"kind": "datepart", "type": "date", "disabled": True}, "08", "is disabled"),
                ("a date Chrome would leave empty", {"kind": "date", "type": "date", "takes": False}, "08/01/1957",
                 'leaves empty given "08/01/1957"; it takes only a real one as YYYY-MM-DD, like 1957-08-01'),
                ("a time Chrome would leave empty", {"kind": "date", "type": "time", "takes": False}, "2:30 PM",
                 "HH:MM on a 24-hour clock"),
                ("a disabled date field", {"kind": "date", "type": "date", "disabled": True, "takes": True},
                 "1957-08-01", "is disabled")):
            said = checked._unfillable(found, "1_4", value)
            check("fill refuses %s" % label, said is not None and words in said, repr(said))
        check("fill takes a select's option exactly as labelled, a checkbox's true, and a plain box",
              checked._unfillable({"kind": "select", "options": ["United States"]}, "1_4", "United States") is None
              and checked._unfillable({"kind": "toggle"}, "1_4", "true") is None
              and checked._unfillable({"kind": "box"}, "1_4", "x") is None)
        check("fill takes a date or time field given a value Chrome takes",
              all(checked._unfillable({"kind": "date", "type": kind, "takes": True}, "1_4", "x") is None
                  for kind in checked.DATE_VALUES))
        check("fill refuses a select's option with spacing its label lacks, which chrome-devtools-mcp would not match",
              checked._unfillable({"kind": "select", "options": ["United States"]}, "1_4", " United  States ") is not None)
        said = refusal(lambda: steps.check([{"tool": "navigate_page", "url": "https://example.com/", "timeout": 60000}],
                                           SCHEMAS), steps.StepError)
        check("a chrome-devtools-mcp timeout over checked.WAIT_MOST is refused",
              "timeout must be milliseconds, up to %d" % checked.WAIT_MOST in said, said)

        class Waited(FakeDevtools):
            def call(self, tool, arguments, wait=None):
                self.waited = wait
                return super().call(tool, arguments, wait)

        fake = Waited([([{"type": "text", "text": "Found"}], False)])
        steps.run(fake, 7, [{"tool": "navigate_page", "url": "https://example.com/", "timeout": 40000}], called)
        check("a chrome-devtools-mcp step keeps its own timeout, and is waited on up to STEP_MOST",
              fake.calls[0][1]["timeout"] == 40000 and fake.waited == steps.STEP_MOST, repr(fake.calls[0]))
        fake = FakeDevtools([([{"type": "text", "text": "Successfully navigated"}], False)] * 2)
        steps.run(fake, 7, [{"tool": "navigate_page", "url": "https://example.com/"},
                            {"tool": "navigate_page", "type": "reload", "timeout": 5000}], called)
        check("a navigate_page that names no timeout is given NAVIGATE_TIMEOUT, and one that names its own keeps it",
              [arguments.get("timeout") for tool, arguments in fake.calls if tool == "navigate_page"]
              == [steps.NAVIGATE_TIMEOUT, 5000], repr(fake.calls))
        long_json = "Script ran on page and returned:\n```json\n" + "x" * (steps.REPLY_MOST + 10) + "\n```"
        report = text_of(steps.run(FakeDevtools([([{"type": "text", "text": long_json}], False)]), 3,
                                   [{"tool": "evaluate_script"}], recorded(workdir))["content"])
        check("a long one-line script result is cut mid-line, not dropped", report.count("x") >= steps.REPLY_MOST - 100,
              repr(len(report)))
        saved_answerer = dialogs.Answerer
        dialogs.Answerer = lambda target, handle, connect: saved_answerer(target, handle, lambda: FakeDialogs(opens=1))
        try:
            fake = FakeDevtools([([{"type": "text", "text": "Error: Element uid 1_1 not found"}], True)])
            report = text_of(steps.run(fake, 7, [{"tool": "click", "uid": "1_1"}, {"tool": "handle_dialog", "action": "accept"},
                                                 {"tool": "handle_dialog", "action": "dismiss"}], called, target="T1")["content"])
        finally:
            dialogs.Answerer = saved_answerer
        check("a dialog answered for a step that then failed is still reported",
              "was accepted as it opened, though its handle_dialog step did not run" in report, report)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
