"""Checks what a queue's plan may hold: how its steps are loaded, checked and described, before any runs."""

import json
import os
import re

from browser import system
from browser.protocol import mcp
from browser.steps import checked, plan
from browser.tabs import devtools
from checks.steps import folder
from harness import check, refusal


SCHEMAS = {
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


def plan_loads():
    with folder() as workdir:
        def load(**arguments):
            return refusal(lambda: plan.load(arguments, workdir), mcp.ToolError)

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
        check("a step whose tool name is empty is refused", "not an object with a tool name" in load(steps=[{"tool": ""}]))
        check("a step that gives pageId is refused", "pageId" in load(steps=[{"tool": "click", "pageId": 3}]))
        bare = plan.load({"steps": [{"tool": "click", "uid": "uid=1_2"}, {"tool": "take_snapshot", "under": "uid=1_3"},
                                     {"tool": "evaluate_script", "function": "(el) => 1", "args": ["uid=1_4"]}]}, workdir)
        check("a uid copied with its uid= from a view line is taken without it, wherever a step names one",
              [bare[0]["uid"], bare[1]["under"], bare[2]["args"]] == ["1_2", "1_3", ["1_4"]], repr(bare))
        keyed = plan.load({"steps": [{"tool": "press_key", "key": key} for key in (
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
        check("steps load from an absolute file path, whatever folder is given", plan.load({"file": path}, "/elsewhere") == [{"tool": "take_snapshot"}])
        check("a relative file path is read from the folder given", plan.load({"file": "good.json"}, workdir) == [{"tool": "take_snapshot"}])
        step = {"tool": "click", "uid": "uid=5_1..3"}
        plan._bare_uids(step)
        check("a uid copied from a run's line acts on the run's first word", step["uid"] == "5_1", step["uid"])


def plan_refuses_arguments():
    with folder() as workdir:
        inside = os.path.join(workdir, "resume.pdf")
        # not "/etc" itself, which Windows does not count as absolute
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
            said = refusal(lambda: plan.check([{"tool": "take_snapshot"}, step], SCHEMAS), mcp.ToolError)
            check("a step with %s is refused before any step runs, by number" % label, "step 2: " in said and words in said, said)
        lone = {"tool": "upload_file", "uid": "1_1", "filePaths": inside}
        plan.check([lone], SCHEMAS)
        check("one string where a tool asks for a list of strings is made that list", lone["filePaths"] == [inside], repr(lone))
        check("steps that fit their tools' schemas pass, file paths inside the folders file tools may use included",
              not refusal(lambda: plan.check([{"tool": "click", "uid": "1_1", "includeSnapshot": True},
                                               {"tool": "take_screenshot", "format": "jpeg", "filePath": inside},
                                               {"tool": "upload_file", "uid": "1_1", "filePaths": [inside]},
                                               {"tool": "take_snapshot", "under": "1_1", "full": True, "verbose": True},
                                               {"tool": "navigate_page", "url": "https://example.com/",
                                                "timeout": 5000.0}], SCHEMAS),
                          mcp.ToolError))
        said = refusal(lambda: plan.check([{"tool": "navigate_page", "url": "https://example.com/", "timeout": 60000}],
                                           SCHEMAS), mcp.ToolError)
        check("a chrome-devtools-mcp timeout over checked.WAIT_MOST is refused",
              "timeout must be milliseconds, up to %d" % checked.WAIT_MOST in said, said)


def plan_refuses_tools():
    said = refusal(lambda: plan.check([{"tool": "click"}, {"tool": "new_page"}], {"click": {}}), mcp.ToolError)
    check("a step naming a tool the queue leaves out is refused, by number, saying why", "step 2" in said and "left out" in said, said)
    said = refusal(lambda: plan.check([{"tool": "click"}, {"tool": "frobnicate"}], {"click": {}}), mcp.ToolError)
    check("a step naming a tool that does not exist is refused, by number, naming the tools a queue runs",
          "step 2" in said and "not a tool" in said and "it runs pick, expect, click_at, move_at, click" in said, said)
    check("the tab-managing tools are left out of a queue",
          plan.LEFT_OUT.keys() >= {"new_page", "close_page", "select_page", "list_pages"})
    said = refusal(lambda: plan.check([{"tool": "pick", "uid": "1_1", "text": "x", "txt": "x"}], {}), mcp.ToolError)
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
        said = refusal(lambda: plan.check([{"tool": "take_snapshot"}, step], {"take_snapshot": {}}), mcp.ToolError)
        check("%s is refused before any step runs, by number" % label, "step 2" in said and words in said, said)
    check("pick and expect need no chrome-devtools-mcp tool of that name",
          not refusal(lambda: plan.check([{"tool": "pick", "uid": "1_1", "text": "x"}, {"tool": "expect", "uid": "1_1", "value": "y"}], {}),
                      mcp.ToolError))
    for label, step, words in (("an under that is not a string", {"tool": "take_snapshot", "under": 3}, "under"),
                               ("a full that is not true or false", {"tool": "take_snapshot", "full": "yes"}, "full"),
                               ("a find that is not a regex", {"tool": "take_snapshot", "find": "(x"}, "find")):
        said = refusal(lambda: plan.check([step], {"take_snapshot": {}}), mcp.ToolError)
        check("%s is refused before any step runs" % label, "step 1" in said and words in said, said)


def plan_takes_names():
    schemas = dict(SCHEMAS, fill={"inputSchema": {"required": ["pageId", "uid", "value"], "properties": {
        "pageId": {"type": "number"}, "uid": {"type": "string"}, "value": {"type": "string"}}}})
    check("a click, fill or upload_file may give name instead of uid",
          not refusal(lambda: plan.check([{"tool": "click", "name": "Table"}, {"tool": "fill", "name": "Width", "value": "9"},
                                           {"tool": "upload_file", "name": "Upload", "filePaths": [__file__]}], schemas),
                      mcp.ToolError))
    for label, step, words in (
            ("both uid and name", {"tool": "click", "uid": "1_1", "name": "Table"}, "takes uid or name, not both"),
            ("an empty name", {"tool": "click", "name": " "}, "click's name must be words"),
            ("a name on a tool that needs no uid", {"tool": "take_screenshot", "name": "Logo"}, "does not take name"),
            ("an unknown key on a tool that takes name", {"tool": "click", "uid": "1_1", "bogus": 1},
             "it takes uid, includeSnapshot, name")):
        said = refusal(lambda: plan.check([step], schemas), mcp.ToolError)
        check("a step with %s is refused before any step runs" % label, words in said, said)
    loaded = plan.load({"steps": [{"tool": "click", "uid": "", "name": "Font size"}]}, "")
    check("an empty uid beside name counts as none, so the step is not refused for giving both",
          loaded == [{"tool": "click", "name": "Font size"}]
          and not refusal(lambda: plan.check(loaded, schemas), mcp.ToolError), repr(loaded))


def plan_describes():
    described = plan.describe({"fill": {"description": "Type text into an input. More detail.", "inputSchema": {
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
    said = refusal(lambda: plan.check([{"tool": "evaluate_script", "function": "() => 1", "waitForStableDom": True}],
                                       SCHEMAS), mcp.ToolError)
    check("evaluate_script's waitForStableDom is refused, and left out of its description",
          "does not take waitForStableDom" in said
          and "waitForStableDom" not in plan.describe({"evaluate_script": SCHEMAS["evaluate_script"]}), said)


GROUPS = (plan_loads, plan_refuses_arguments, plan_refuses_tools, plan_takes_names, plan_describes)
