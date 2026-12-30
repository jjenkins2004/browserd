"""What a queue may hold: its steps loaded, described for agents, and checked, all before any runs."""

import json
import os
import re

from .. import system
from . import checked, pointer, screenshot, view
from ..protocol.mcp import ToolError
from ..tabs.devtools import ROOTS_SPELLED, may_touch

PROFILES = "it profiles the page, and a queue only reads and drives one"
LEFT_OUT = {**dict.fromkeys(("new_page", "close_page", "select_page", "list_pages"),
                            "tab_open, tab_list and tab_close manage tabs, and the tab argument chooses the page"),
            "hover": "move_at moves the pointer over what is at a point",
            "drag": "click_at with to_x and to_y drags from one point to another",
            "fill_form": "a fill step for each field does the same",
            "lighthouse_audit": PROFILES, "take_heapsnapshot": PROFILES,
            "wait_for": "expect with text checks that text is on the page, and with a timeout waits for work you have "
                        "seen still going"}
# waitForStableDom does nothing with chrome-devtools-mcp's own wait turned off (../tabs/patch_devtools.mjs).
NOT_TAKEN = {"pageId", "waitForStableDom"}
TYPES = {"string": str, "number": (int, float), "integer": int, "boolean": bool, "array": list}
OWN = {tool: module for module in (checked, pointer) for tool in module.STEPS}
OWN_OPTIONS = {"take_snapshot": view.VIEW_OPTIONS, "take_screenshot": {"scale": "number"}}
UID_RANGE = re.compile(r"\A(\d+_\d+)\.\.\d+\Z")
# Names agents give keys that chrome-devtools-mcp refuses.
KEY_NAMES = {"Up": "ArrowUp", "Down": "ArrowDown", "Left": "ArrowLeft", "Right": "ArrowRight", "Esc": "Escape",
             "Del": "Delete", "Return": "Enter", "PgUp": "PageUp", "PgDn": "PageDown", "Ctrl": "Control",
             "Cmd": "Meta", "Command": "Meta", "Option": "Alt"}


def chrome_tools(devtools):
    listed = devtools.request("tools/list", {}).get("tools", [])
    return {tool["name"]: tool for tool in listed if tool["name"] not in LEFT_OUT}


def _shape(spec):
    if "enum" in spec:
        return "|".join(spec["enum"])
    items = spec.get("items", {})
    return "%s[]" % items["type"] if "type" in items else spec.get("type", "any")


def _properties(name, schema):
    return {key: spec for key, spec in schema.get("properties", {}).items()
            if key not in NOT_TAKEN and (name, key) != ("take_snapshot", "filePath")}


def describe(tools):
    lines = [checked.HELP, pointer.HELP]
    for name, tool in sorted(tools.items()):
        schema = tool.get("inputSchema", {})
        required = schema.get("required", [])
        takes = ["%s%s: %s" % ("uid or name" if key == "uid" and key in required else key,
                               "" if key in required else "?", _shape(spec))
                 for key, spec in _properties(name, schema).items()]
        takes += ["%s?: %s" % option for option in OWN_OPTIONS.get(name, {}).items()]
        summary = (tool.get("description") or "").strip().split("\n")[0].split(". ")[0].rstrip(".")
        lines.append("  %s(%s) - %s" % (name, ", ".join(takes), summary))
    return "\n".join(lines)


def load(arguments, base):
    steps, path = arguments.get("steps"), arguments.get("file")
    if (steps is None) == (path is None):
        raise ToolError("give exactly one of steps (a list) or file (a path to a JSON list)")
    if path is not None:
        if not isinstance(path, str) or not path:
            raise ToolError("file must be a path")
        if "\0" in path or system.remote_path(path):
            raise ToolError("could not read steps from %s: a file on another machine is never opened" % path)
        path = os.path.join(base, path)  # an absolute path is kept as it is
        try:
            # utf-8-sig: Windows PowerShell writes a byte order mark before UTF-8.
            with open(path, encoding="utf-8-sig") as handle:
                steps = json.load(handle)
        except (OSError, ValueError) as exc:
            raise ToolError("could not read steps from %s: %s" % (path, exc))
    if not isinstance(steps, list):
        raise ToolError("the steps must be a list of {\"tool\": ...} objects, not %s" % type(steps).__name__)
    if not steps:
        raise ToolError("the steps list is empty")
    for number, step in enumerate(steps, 1):
        if not isinstance(step, dict) or not isinstance(step.get("tool"), str) or not step["tool"]:
            raise ToolError("step %d is not an object with a tool name" % number)
        if "pageId" in step:
            raise ToolError("step %d gives a pageId; the tab argument chooses the page" % number)
        _bare_uids(step)
        if step.get("uid") == "" and "name" in step:
            del step["uid"]  # an empty uid beside name, as an agent sent, means none
        _key_names(step)
    return steps


def _bare(value):
    return UID_RANGE.sub(r"\1", value.removeprefix("uid=")) if isinstance(value, str) else value


def _bare_uids(step):
    # Agents copy a uid whole from a view line: uid=5_1, or a run of words' uid=5_1..25, which means its first.
    for key in ("uid", "under", "after"):
        if key in step:
            step[key] = _bare(step[key])
    if isinstance(step.get("args"), list):
        step["args"] = [_bare(value) for value in step["args"]]


def _key_names(step):
    argument = {"press_key": "key", "type_text": "submitKey"}.get(step["tool"])
    key = step.get(argument)
    if isinstance(key, str):
        parts = [KEY_NAMES.get(part, part) for part in key.split("+")]
        if parts[1:] and argument == "key":
            # Agents write Meta+A as on a Mac; on Windows, where Meta is the Windows key, it means Control+A.
            parts = [system.COMMAND_KEY if part == "Meta" else part for part in parts]
        step[argument] = "+".join(parts)


def check(steps, allowed):
    for number, step in enumerate(steps, 1):
        tool = step["tool"]
        if tool in OWN:
            extra = ", ".join(sorted(set(step) - OWN[tool].STEPS[tool]))
            wrong = "%s does not take %s" % (tool, extra) if extra else OWN[tool].problem(step)
        elif tool in LEFT_OUT:
            wrong = "%s is left out of a queue: %s" % (tool, LEFT_OUT[tool])
        elif tool not in allowed:
            wrong = "%r is not a tool a queue can run; it runs %s (the steps argument's description gives their " \
                    "arguments; if it lacks one, your next turn has the new list, and if that still lacks it, ask " \
                    "the user to reconnect browserd with /mcp)" % (tool, ", ".join([*OWN, *sorted(allowed)]))
        else:
            wrong = _options_problem(step) or _arguments_problem(step, allowed[tool].get("inputSchema", {}))
        if wrong:
            raise ToolError("step %d: %s" % (number, wrong))


def _fits(value, spec):
    kind = spec.get("type")
    if kind == "integer" and isinstance(value, float) and value.is_integer():
        return True
    if kind in TYPES and (not isinstance(value, TYPES[kind]) or isinstance(value, bool) and kind != "boolean"):
        return False
    if "enum" in spec and value not in spec["enum"]:
        return False
    return not isinstance(value, list) or len(value) >= spec.get("minItems", 0) and all(
        _fits(item, spec.get("items", {})) for item in value)


def _options_problem(step):
    if step["tool"] == "take_snapshot":
        for key in ("under", "after"):
            if key in step and (not isinstance(step[key], str) or not step[key]):
                return "take_snapshot's %s must be a uid" % key
        if not isinstance(step.get("full", False), bool):
            return "take_snapshot's full must be true or false"
        if "filePath" in step:
            return ("take_snapshot takes no filePath: the whole snapshot is always saved in your session's outputs "
                    "folder")
        find = step.get("find", ".")
        if not isinstance(find, str) or not find:
            return "take_snapshot's find must be a regex"
        try:
            re.compile(find)
        except re.error as exc:
            return "take_snapshot's find is not a regex: %s" % exc
    if step["tool"] == "take_screenshot" and "scale" in step:
        if not screenshot.taken(step):
            return ("take_screenshot's scale is for a screenshot of the viewport, not of an element (uid) or the "
                    "whole page (fullPage)")
        if not _fits(step["scale"], {"type": "number"}) or not 0 < step["scale"] <= 1:
            return "take_screenshot's scale must be a number above 0, up to 1, like 0.5"
    return None


def _arguments_problem(step, schema):
    name, properties, required = step["tool"], _properties(step["tool"], schema), schema.get("required", [])
    own = [*OWN_OPTIONS.get(name, ()), *(["name"] if "uid" in required else [])]
    if "name" in own and "name" in step:
        if "uid" in step:
            return "%s takes uid or name, not both" % name
        if not isinstance(step["name"], str) or not step["name"].strip():
            return "%s's name must be words of its element's name, like \"Format options\"" % name
        required = [key for key in required if key != "uid"]
    given = {key: value for key, value in step.items() if key != "tool" and key not in own}
    unknown = sorted(set(given) - set(properties))
    if unknown:
        takes = ", ".join([*properties, *own]) or "nothing"
        return "%s does not take %s; it takes %s" % (name, ", ".join(unknown), takes)
    missing = ["uid or name" if key == "uid" else key for key in required if key in properties and key not in given]
    if missing:
        return "%s needs %s" % (name, ", ".join(missing))
    if isinstance(given.get("timeout"), (int, float)) and given["timeout"] > checked.WAIT_MOST:
        return "%s's timeout must be milliseconds, up to %d" % (name, checked.WAIT_MOST)
    for key, value in given.items():
        shape = _shape(properties[key])
        if shape == "string[]" and isinstance(value, str):
            step[key] = given[key] = value = [value]  # one string for a list of strings (filePaths), not refused
        if not _fits(value, properties[key]):
            return "%s's %s must be %s, not %s" % (name, key, shape, json.dumps(value)[:80])
    for path in [given["filePath"]] if "filePath" in given else given.get("filePaths", []):
        # The server's own folder is browserd's, so a relative or ~ path would land there, not where it reads.
        if "\0" in path or not os.path.isabs(path) or not may_touch(path):
            return "%s cannot use %s: file paths must be absolute, without ~, and inside %s" % (
                name, path, ROOTS_SPELLED)
    return None
