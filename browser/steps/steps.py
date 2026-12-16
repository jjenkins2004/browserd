"""The queue: a list of steps run top to bottom on one tab, stopping at the first that fails, and the view each
reply's snapshot is cut to.

README.md, "Agent Gotchas & Invariants", has the rules for writing a step; _view's docstring says what a view keeps.
"""

import json
import os
import re
import time
import urllib.parse

from .. import system
from ..chrome import cdp
from . import checked, dialogs, hit, pointer, screenshot
from ..records import settle
from ..tabs.devtools import ROOTS_SPELLED, may_touch
from ..tabs.worker import returned

# Left out: the page tools, since the tab tools own tabs; and lighthouse_audit and take_heapsnapshot, which profile a
# page a queue only reads and drives.
PAGE_TOOLS = {"new_page", "close_page", "select_page", "list_pages"}
LEFT_OUT = PAGE_TOOLS | {"lighthouse_audit", "take_heapsnapshot"}
RESTARTED = ("note: this tab's chrome-devtools-mcp had stopped and was started again, so element uids from before "
             "are gone; take a new snapshot")
# What a step queue_cancel stopped reports in place of its own text, which says chrome-devtools-mcp exited and names
# its log.
STOPPED_STEP = ("the tab's chrome-devtools-mcp was stopped with it; the next queue starts it again, and element uids "
                "from before are gone")
# What a step reports in place of chrome-devtools-mcp's "No page found" and, after a reconnect, its note to call
# list_pages, a tool a queue refuses. queue_steps stops the process when a report holds it.
LOST_PAGE = ("chrome-devtools-mcp lost track of this tab, as it does when it reconnects to Chrome or the tab closes: "
             "the next queue starts a new chrome-devtools-mcp for the tab (element uids from before are gone), or says "
             "the tab is closed")
NO_PAGE = re.compile(r"^Error: No page found$", re.M)  # chrome-devtools-mcp's own error line, not a page's text
UNDRAWN_WAIT = 3  # seconds NOT_INTERACTIVE_JS waits for a drawn frame
# How chrome-devtools-mcp's click, fill and hover fail, whatever kept the element from being ready; _not_interactive
# says what.
NOT_INTERACTIVE = re.compile(r"Failed to interact with the element with uid (\S+)\. The element did not become "
                             r"interactive")
# What Puppeteer's locator waits for before it acts: no disabled attribute on a native form control, a size and a
# visibility that shows, some of it inside the window once scrolled into view, and the same box two frames running;
# and for a fill, an element its fill takes. chrome-devtools-mcp gives a StaticText uid as the element holding it. A
# label that shows, of an element that does not, is scrolled into view and its middle given, for the pointer steps,
# unless it is in a frame, whose coordinates are not the viewport's. Both waits need a frame drawn, so a tab Chrome
# does not draw answers undrawn after UNDRAWN_WAIT.
NOT_INTERACTIVE_JS = """(el) => Promise.race([(async () => {
  const scroll = (node) => node.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
  const byLabel = (kind) => {
    const label = (el.labels && el.labels[0]) || el.closest('label');
    const shows = label && label.getBoundingClientRect();
    if (!shows || !shows.width || !shows.height || window !== window.top) return {kind};
    scroll(label);
    const at = label.getBoundingClientRect();
    return {kind, at: [Math.round(at.x + at.width / 2), Math.round(at.y + at.height / 2)],
            words: label.innerText.trim().split(/\\s+/).slice(0, 6).join(' ')};
  };
  const native = ['BUTTON', 'INPUT', 'SELECT', 'TEXTAREA', 'OPTION', 'OPTGROUP'].includes(el.nodeName);
  if (native && el.hasAttribute('disabled')) return {kind: 'disabled'};
  const box = el.getBoundingClientRect();
  if (!box.width || !box.height || ['hidden', 'collapse'].includes(getComputedStyle(el).visibility)) {
    return byLabel('hidden');
  }
  scroll(el);
  const ratio = await new Promise((done) => {
    const watch = new IntersectionObserver((seen) => { watch.disconnect(); done(seen[0].intersectionRatio); });
    watch.observe(el);
  });
  if (!ratio) return byLabel('clipped');
  const frame = () => new Promise((done) => requestAnimationFrame(done));
  await frame();
  const before = el.getBoundingClientRect();
  await frame();
  const after = el.getBoundingClientRect();
  const fills = ['INPUT', 'SELECT', 'TEXTAREA'].includes(el.nodeName) || el.isContentEditable
    || ['checkbox', 'radio', 'switch'].includes(el.getAttribute('role'));
  return {kind: ['x', 'y', 'width', 'height'].some((side) => before[side] !== after[side]) ? 'moving' : 'ready', fills};
})(), new Promise((done) => setTimeout(() => done({kind: 'undrawn'}), %d))])""" % (UNDRAWN_WAIT * 1000)
# ms a navigate_page that names no timeout gets, longer than a selected page's own (worker.py's select_page): a
# navigation that runs out its timeout still reports ok, on a page half loaded.
NAVIGATE_TIMEOUT = 30000
# Seconds a chrome-devtools-mcp step may run before its process is stopped. A script fails sooner, at puppeteer's own
# protocolTimeout (180s by default), so this is for a step chrome-devtools-mcp never answers.
STEP_MOST = 600.0
DOWNLOAD_WAIT = 5.0  # seconds a step waits for a download it began to end; README.md, "Agent Gotchas & Invariants"
REPLY_MOST = 40000  # characters of one step's reply a report holds; the whole reply is saved when longer
STOPPED = "--- stopped "  # how a stopped queue's report begins
SHOT_SCALE = 0.5  # the screenshot a refused press's stop ends with; _after_stop says why
WORD_RUN_LEAST = 3  # one-word lines a run needs before a view joins it; two neighbours are often two labels
# Seconds a step given name, not uid, waits for a control that name fits well to show (_named): the step before it
# may have just opened the menu or dialog it is in.
NAME_WAIT = 5.0
# Seconds the page must stay unchanged before that wait ends early: a dialog a server's answer opens, or a button a
# page enables after a debounce, shows after a pause with nothing changing before it.
NAME_STILL = 1.0
NAMES_SHOWN = 8  # elements a name's failure lists
POPUP_CONTROLS = 4  # controls of each open popup a name's failure lists
# chrome-devtools-mcp's reply sections: a dialog a step left open, its refusal when one was open before the step,
# and the list of every page in Chrome, which names other tabs and is no use inside one tab's queue.
OPEN_DIALOG = "# Open dialog"
DIALOG_BEFORE = "A dialog is open ("
PAGES = "## Pages"
# Tools chrome-devtools-mcp runs with a dialog open, so their failure beside one says nothing of who opened it.
UNBLOCKED = {"handle_dialog", "list_console_messages", "get_console_message"}
# Tools that answer a dialog themselves (dialogAction, handleBeforeUnload, handle_dialog), so no dialogs.Answerer
# races them.
OWN_DIALOGS = {"evaluate_script", "navigate_page", "handle_dialog"}
# Steps that only read the page, as do those named list_ and get_ (READ_PREFIXES): every other step is an action, which
# is recorded, its recording ending the one before, and waits for the page to settle from it before the next step.
READS = {"take_snapshot", "take_screenshot", "wait", "wait_for", "expect", "performance_analyze_insight"}
READ_PREFIXES = ("list_", "get_")
# chrome-devtools-mcp's note on which page it now selects, whose numbers mean nothing in a queue.
SELECTION_NOTE = re.compile(r"^Note: the previously selected page .*\n?", re.M)
NAVIGATED = re.compile(r"^Page navigated to (\S+)\.$", re.M)  # chrome-devtools-mcp's line for a step that navigated
# How a chrome-devtools-mcp schema's types are held once its JSON is read.
TYPES = {"string": str, "number": (int, float), "integer": int, "boolean": bool, "array": list, "object": dict}

SNAPSHOT = "## Latest page snapshot"  # the header chrome-devtools-mcp puts over a snapshot in its reply
VIEW_OPTIONS = ("under", "full", "find", "after")  # take_snapshot's own options, never sent on to chrome-devtools-mcp
# Characters a view shows before it is cut: 145 of 537 views were longer in two benchmark runs, and each later request
# of a conversation carries every view again (../../experiments/findings/benchmark.md, "The view cap (`hay1`)").
VIEW_MOST = 10000
# Characters of a url a view shows whole. In 8 runs, 178 of 250 urls in views were longer (Google Hotels' result links,
# Google ads' /aclk links), 8.6% of the tool text agents read, yet no agent used a url over 300 characters: the urls
# agents took from a view were 83 to 100 characters.
URL_MOST = 300
HEADINGS_MOST = 40  # headings below a cut that its note names
LINE_UID = re.compile(r"^\s*uid=([^\s.]+)")  # a view line's uid, a word run's first
HEADING = re.compile(r"^\s*uid=\S+ heading ")
FIND_LEFT_OUT = re.compile(r"^\s*\(\d+ lines? left out by find\)$")  # a line _matching puts between two matches
OWN_OPTIONS = {"take_snapshot": VIEW_OPTIONS, "take_screenshot": ("scale",)}  # each tool's options the queue takes itself
UID_NUMBER = re.compile(r"(\d+)_(\d+)")  # a uid: its snapshot's number, then its own
UID_RANGE = re.compile(r"(\d+_\d+)\.\.\d+")  # a view's run of words, uid=5_1..25; a step given it acts on the first
WAIT_FOR_MISSED = ("\n(wait_for finds page text holding one of its strings, or an element whose accessible name is "
                   "exactly one of them: a button with no text of its own needs all of its name, as a view shows it)")
WAIT_FOR_TIMEOUT = re.compile(r"Timed out after waiting|ms exceeded")
# A snapshot line: two spaces of indent a level, uid, role, then an optional quoted name and the attributes.
NODE = re.compile(r"( *)uid=(\S+) (\S+)(.*)")
# Every attribute a snapshot line can carry: puppeteer's accessibility properties, and chrome-devtools-mcp's
# -able forms of four of them.
ATTRIBUTES = ("atomic|autocomplete|busy|checked|description|details|disableable|disabled|errormessage|expandable|"
              "expanded|focusable|focused|haspopup|invalid|keyshortcuts|level|live|modal|multiline|multiselectable|"
              "orientation|pressed|readonly|relevant|required|roledescription|selectable|selected|url|value|valuemax|"
              "valuemin|valuetext")
# A name or value can hold quotes and line breaks, so it ends at the first quote followed by an attribute's name.
NAME = re.compile(r' "(.*?)"(?= (?:%s)(?:=| |$)|$)' % ATTRIBUTES, re.S)
ATTRIBUTE = re.compile(r' (%s)(?:="(.*?)")?(?= (?:%s)(?:=| |$)|$)' % (ATTRIBUTES, ATTRIBUTES), re.S)
# A native select's value, its last attribute, read to the line's end.
VALUE = re.compile(r' value="(.*)"(?: \[selected in the DevTools Elements panel\])?$', re.S)
# The sections chrome-devtools-mcp can put after a snapshot; a value's own "## " line is none of them.
AFTER_SNAPSHOT = {"## Heap Snapshot Data", "## Extensions", "## Third-party developer tools", "## WebMCP tools",
                  "## Network requests", "## Console messages"}
WORDS = re.compile(r' (?:description|url|value|valuetext)="[^"]')
# Kept for their uid even when they carry no words, since they are what a step acts on.
CONTROLS = {"button", "checkbox", "ColorWell", "combobox", "Date", "DateTime", "InputTime", "link", "listbox",
            "menuitem", "menuitemcheckbox", "menuitemradio", "option", "radio", "searchbox", "slider", "spinbutton",
            "switch", "tab", "textbox", "treeitem"}
# Roles of a layer opened over the page, whose controls a step's name means before the page's (_named): Slides draws
# an open menu as menu, and its Background dialog and Google Hotels' filters as dialog. Not listbox: Slides draws its
# toolbar's Font and Border weight dropdowns, and its image picker's grids, as listboxes that show after the page's
# first snapshot yet are part of the page.
POPUPS = {"menu", "dialog", "alertdialog"}
SELECT_LEFT_OFF = {"disableable", "expandable", "focusable", "haspopup"}  # left off a collapsed select; they tell nothing
DATE_ROLES = {"Date", "DateTime", "InputTime"}  # a date, datetime-local, month, week or time input: one line in a view
# Names agents give keys that chrome-devtools-mcp refuses, each meaning one key on any keyboard, and its name for it.
KEY_NAMES = {"Up": "ArrowUp", "Down": "ArrowDown", "Left": "ArrowLeft", "Right": "ArrowRight", "Esc": "Escape",
             "Del": "Delete", "Return": "Enter", "PgUp": "PageUp", "PgDn": "PageDown", "Ctrl": "Control",
             "Cmd": "Meta", "Command": "Meta", "Option": "Alt"}


class StepError(Exception):
    """A queue refused before any step ran."""


def chrome_tools(devtools):
    """The chrome-devtools-mcp tools a queue may use, as {name: tool}, read from the process itself."""
    listed = devtools.request("tools/list", {}).get("tools", [])
    return {tool["name"]: tool for tool in listed if tool["name"] not in LEFT_OUT}


def _shape(spec):
    """An argument's type as an agent needs it: the allowed values, or what a list holds."""
    items = spec.get("items", {})
    if "enum" in spec:
        return "|".join(spec["enum"])
    if "properties" in items:
        return "[{%s}]" % ", ".join(items["properties"])
    if "type" in items:
        return "%s[]" % items["type"]
    return spec.get("type", "any")


def describe(tools):
    """One line per tool for the steps argument's description: name(arguments), then its first sentence.

    The queue's own checked and pointer steps come first.
    """
    lines = [checked.describe(), pointer.describe()]
    for name, tool in sorted(tools.items()):
        schema = tool.get("inputSchema", {})
        required = set(schema.get("required", []))
        arguments = ", ".join(
            "%s%s: %s" % ("uid or name" if key == "uid" and _named_tool(schema) else key,
                          "" if key in required else "?", _shape(spec))
            for key, spec in schema.get("properties", {}).items() if key in _takes(name, schema)
        ) + {"take_snapshot": ", under?: string, full?: boolean, find?: string, after?: string",
             "take_screenshot": ", scale?: number"}.get(name, "")
        summary = (tool.get("description") or "").strip().split("\n")[0].split(". ")[0].rstrip(".")
        lines.append("  %s(%s) - %s" % (name, arguments, summary))
    return "\n".join(lines)


def load(arguments, base):
    """The steps of a queue call, from `steps` or from the JSON file at `file`, checked for shape.

    Args:
        arguments (dict): the queue call's arguments.
        base (str): the folder a relative file path is read from.
    """
    steps, path = arguments.get("steps"), arguments.get("file")
    if (steps is None) == (path is None):
        raise StepError("give exactly one of steps (a list) or file (a path to a JSON list)")
    if path is not None:
        if not isinstance(path, str) or not path:
            raise StepError("file must be a path")
        if "\0" in path or system.remote_path(path):
            raise StepError("could not read steps from %s: a file on another machine is never opened" % path)
        path = os.path.join(base, path)  # an absolute path is kept as it is
        try:
            # utf-8-sig: Windows PowerShell writes a byte order mark before UTF-8.
            with open(path, encoding="utf-8-sig") as handle:
                steps = json.load(handle)
        except (OSError, ValueError) as exc:
            raise StepError("could not read steps from %s: %s" % (path, exc))
    if not isinstance(steps, list):
        raise StepError("the steps must be a list of {\"tool\": ...} objects, not %s" % type(steps).__name__)
    if not steps:
        raise StepError("the steps list is empty")
    for number, step in enumerate(steps, 1):
        if not isinstance(step, dict) or not isinstance(step.get("tool"), str) or not step["tool"]:
            raise StepError("step %d is not an object with a tool name" % number)
        if "pageId" in step:
            raise StepError("step %d gives a pageId; the tab argument chooses the page" % number)
        _bare_uids(step)
        if step.get("uid") == "" and "name" in step:
            del step["uid"]  # an empty uid beside name, as an agent sent, means none
        _key_names(step)
        _command_key(step)
    return steps


def _bare(value):
    if not isinstance(value, str):
        return value
    value = value[len("uid="):] if value.startswith("uid=") else value
    run = UID_RANGE.fullmatch(value)
    return run.group(1) if run else value


def _bare_uids(step):
    """Strip "uid=", and a run's "..<last>", from a uid copied whole from a view line, wherever a step names one."""
    for key in ("uid", "under", "after", "from_uid", "to_uid"):
        if key in step:
            step[key] = _bare(step[key])
    if isinstance(step.get("args"), list):
        step["args"] = [_bare(value) for value in step["args"]]
    for element in step.get("elements", []) if isinstance(step.get("elements"), list) else []:
        if isinstance(element, dict) and "uid" in element:
            element["uid"] = _bare(element["uid"])


def _key_names(step):
    """Give press_key's key and type_text's submitKey chrome-devtools-mcp's names for KEY_NAMES' keys: Shift+Down is
    Shift+ArrowDown."""
    argument = {"press_key": "key", "type_text": "submitKey"}.get(step["tool"])
    key = step.get(argument) if argument else None
    if isinstance(key, str):
        step[argument] = "+".join(KEY_NAMES.get(part, part) for part in key.split("+"))


def _command_key(step):
    """Hold a press_key shortcut with this OS's command key: Meta+A, written as on a Mac, is Control+A on Windows, where
    Meta is the Windows key."""
    key = step.get("key")
    if step["tool"] == "press_key" and isinstance(key, str) and system.COMMAND_KEY != "Meta" and "+" in key:
        step["key"] = "+".join(system.COMMAND_KEY if part == "Meta" else part for part in key.split("+"))


def check(steps, allowed):
    """Refuse the whole queue, before any step runs, when any step could only fail or do what it was not meant to.

    The tools left out and unknown are refused here; checked.problem, pointer.problem and _arguments_problem say what
    else each kind of step refuses or rewrites, and ../tabs/README.md which file paths.

    Args:
        steps (list[dict]): from load.
        allowed (dict): the chrome-devtools-mcp tools a step may name, with their schemas, from chrome_tools.
    """
    for number, step in enumerate(steps, 1):
        tool = step["tool"]
        if tool in checked.STEPS:
            wrong = checked.problem(step)
        elif tool in pointer.STEPS:
            wrong = pointer.problem(step)
        elif tool in LEFT_OUT:
            wrong = "%s is left out of a queue: %s" % (tool, (
                "tab_open, tab_list and tab_close manage tabs, and the tab argument chooses the page"
                if tool in PAGE_TOOLS else "it profiles the page, and a queue only reads and drives one"))
        elif tool not in allowed:
            wrong = "%r is not a tool a queue can run; it runs %s (the steps argument's description gives their " \
                    "arguments; if it lacks one, your next turn has the new list, and if that still lacks it, ask " \
                    "the user to reconnect browserd with /mcp)" \
                    % (tool, ", ".join(list(checked.STEPS) + list(pointer.STEPS) + sorted(allowed)))
        else:
            wrong = _arguments_problem(step, allowed[tool])
        if wrong:
            raise StepError("step %d: %s" % (number, wrong))


def _fits(value, spec):
    """Whether value has the type, and is one of the values, an argument's schema asks for."""
    kind = TYPES.get(spec.get("type", ""))
    if spec.get("type") == "integer" and isinstance(value, float) and value.is_integer():
        return True
    if kind is not None and (not isinstance(value, kind) or (isinstance(value, bool) and spec["type"] != "boolean")):
        return False
    if "enum" in spec and value not in spec["enum"]:
        return False
    if isinstance(value, dict) and "properties" in spec:
        fields = spec["properties"]
        return set(spec.get("required", [])) <= set(value) and all(
            _fits(item, fields.get(key, {})) for key, item in value.items())
    if isinstance(value, list) and len(value) < spec.get("minItems", 0):
        return False
    return not isinstance(value, list) or all(_fits(item, spec.get("items", {})) for item in value)


def _takes(name, schema):
    """The arguments a step naming this tool may give: its schema's, less pageId and take_snapshot's filePath."""
    return [key for key in schema.get("properties", {})
            if key != "pageId" and not (name == "take_snapshot" and key == "filePath")]


def _named_tool(schema):
    """Whether a step naming this tool may give name instead of uid: its tool needs a uid, as click, fill, hover and
    upload_file do."""
    return "uid" in schema.get("required", [])


def _arguments_problem(step, tool):
    """Why a chrome-devtools-mcp step's arguments would fail, or None: checked against the tool's own schema, and
    its file paths against the folders its file tools may use."""
    name = step["tool"]
    if name == "take_snapshot":
        for key in ("under", "after"):
            if key in step and (not isinstance(step[key], str) or not step[key]):
                return "take_snapshot's %s must be a uid" % key
        if not isinstance(step.get("full", False), bool):
            return "take_snapshot's full must be true or false"
        if "filePath" in step:
            return ("take_snapshot takes no filePath: the whole snapshot is always saved in your session's outputs "
                    "folder")
        if "find" in step:
            if not isinstance(step["find"], str) or not step["find"]:
                return "take_snapshot's find must be a regex"
            try:
                re.compile(step["find"])
            except re.error as exc:
                return "take_snapshot's find is not a regex: %s" % exc
    if name == "take_screenshot" and "scale" in step:
        scale = step["scale"]
        if not screenshot.taken(step):
            return "take_screenshot's scale is for a screenshot of the viewport, not of an element (uid) or the whole " \
                   "page (fullPage)"
        if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not 0 < scale <= 1:
            return "take_screenshot's scale must be a number above 0, up to 1, like 0.5"
    schema = tool.get("inputSchema", {})
    properties = {key: spec for key, spec in schema.get("properties", {}).items() if key != "pageId"}
    named = _named_tool(schema)
    own = OWN_OPTIONS.get(name, ()) + (("name",) if named else ())
    if named and "name" in step:
        if "uid" in step:
            return "%s takes uid or name, not both" % name
        if not isinstance(step["name"], str) or not step["name"].strip():
            return "%s's name must be words of its element's name, like \"Format options\"" % name
    given = {key: value for key, value in step.items() if key != "tool" and key not in own}
    unknown = sorted(set(given) - set(properties))
    if unknown:
        takes = _takes(name, schema) + list(own)
        return "%s does not take %s; it takes %s" % (name, ", ".join(unknown), ", ".join(takes) or "nothing")
    missing = [key for key in schema.get("required", [])
               if key in properties and key not in given and not (key == "uid" and "name" in step and named)]
    if missing:
        return "%s needs %s" % (name, ", ".join("uid or name" if key == "uid" and named else key for key in missing))
    if isinstance(given.get("timeout"), (int, float)) and given["timeout"] > checked.WAIT_MOST:
        return "%s's timeout must be milliseconds, up to %d" % (name, checked.WAIT_MOST)
    for key, value in list(given.items()):
        if isinstance(value, str) and properties[key].get("type") == "array" \
                and properties[key].get("items", {}).get("type") == "string":
            step[key] = given[key] = value = [value]  # one string for a list of strings (wait_for's text), not refused
        if not _fits(value, properties[key]):
            return "%s's %s must be %s, not %s" % (name, key, _shape(properties[key]), json.dumps(value)[:80])
    for path in [given["filePath"]] if "filePath" in given else given.get("filePaths", []):
        # The server's own folder is browserd's, so a relative or ~ path would land there, not where it reads.
        if "\0" in path or not os.path.isabs(path) or not may_touch(path):
            return "%s cannot use %s: file paths must be absolute, without ~, and inside %s" % (name, path, ROOTS_SPELLED)
    return None


def _placed(step, save):
    """The step, given a filePath from save when it is a take_screenshot that gives none, so its image is saved in the
    session's outputs folder. A screenshot of an element or the whole page is chrome-devtools-mcp's, which then attaches
    no image: the step's reply names the file.

    Args:
        step (dict): checked by load and check.
        save (callable): save(extension) gives the path of a new file, like record.Call.save.
    """
    if step["tool"] != "take_screenshot" or "filePath" in step:
        return step
    kind = step.get("format", screenshot.FORMAT if screenshot.taken(step) else "png")
    return dict(step, filePath=save({"jpeg": ".jpeg", "webp": ".webp"}.get(kind, ".png")))


def _tree(lines):
    """A snapshot's nodes, nested by indent, and any lines before the first node."""
    top = {"depth": -1, "children": []}
    stack, loose, last = [top], [], None
    for line in lines:
        found = NODE.fullmatch(line)
        if not found:
            if last is None:
                loose.append(line)  # a note chrome-devtools-mcp puts first
            else:
                last["line"] += "\n" + line  # a name or value holding a line break
                last["rest"] += "\n" + line
            continue
        node = {"depth": len(found.group(1)), "uid": found.group(2), "role": found.group(3), "rest": found.group(4),
                "line": line.lstrip(" "), "children": []}
        while stack[-1]["depth"] >= node["depth"]:
            stack.pop()
        stack[-1]["children"].append(node)
        stack.append(node)
        last = node
    return top["children"], loose


def _find(nodes, uid):
    for node in nodes:
        found = node if node["uid"] == uid else _find(node["children"], uid)
        if found:
            return found
    return None


def _below(node):
    for child in node["children"]:
        yield child
        yield from _below(child)


def _own_options(node):
    """How many options a native select holds: 0 unless every control under it is an option.

    A custom widget with options under its combobox also holds a search box or remove buttons, and stays whole.
    """
    controls = [below["role"] for below in _below(node) if below["role"] in CONTROLS]
    return len(controls) if controls and set(controls) == {"option"} else 0


def _carries_words(node):
    """Whether a line has a name that is more than spaces and line breaks, or a description, url or value."""
    name = NAME.match(node["rest"])
    return bool(name.group(1).strip() if name else node["rest"].startswith(' "')) or bool(WORDS.search(node["rest"]))


def _collapsed(node, options):
    """A native select as one line: combobox "<name>" = "<value>" <attributes> (<n> options)."""
    name = NAME.match(node["rest"])
    rest = node["rest"][name.end():] if name else node["rest"]
    value = VALUE.search(rest)
    parts = ["uid=%s combobox" % node["uid"]] + (['"%s"' % name.group(1)] if name else [])
    attributes = [found.group(0).strip() for found in ATTRIBUTE.finditer(rest[:value.start()] if value else rest)
                  if found.group(1) not in SELECT_LEFT_OFF]
    return " ".join(parts + (['= "%s"' % value.group(1)] if value else []) + attributes + ["(%d options)" % options])


def _plain_text(node):
    """The one word a StaticText line names, with nothing else on it and nothing under it, or None."""
    if node["role"] != "StaticText" or node["children"]:
        return None
    name = NAME.match(node["rest"])
    return name.group(1) if name and name.end() == len(node["rest"]) and re.fullmatch(r"\S+", name.group(1)) else None


def _word_run(nodes, at):
    """The one-word StaticText siblings from nodes[at] whose uids count up by one, as a canvas app draws its words."""
    run = [nodes[at]]
    while _plain_text(run[-1]) is not None and at + len(run) < len(nodes):
        uid, following = UID_NUMBER.fullmatch(run[-1]["uid"]), nodes[at + len(run)]
        if not uid or following["uid"] != "%s_%d" % (uid.group(1), int(uid.group(2)) + 1) \
                or _plain_text(following) is None:
            break
        run.append(following)
    return run if len(run) >= WORD_RUN_LEAST else [nodes[at]]


def _view(nodes, depth, under, out):
    """Append the lines that carry words, and every control, indented one level per kept line they sit under.

    A native select or a date or time input collapses to one line, unless the view is under its uid; a run of words
    always does.
    """
    at = 0
    while at < len(nodes):
        node, run = nodes[at], _word_run(nodes, at)
        at += len(run)
        if len(run) > 1:
            words = " ".join(_plain_text(word) or "" for word in run)
            out.append('%suid=%s..%s StaticText "%s"' % ("  " * depth, node["uid"], run[-1]["uid"].split("_")[1], words))
            continue
        options = _own_options(node) if node["role"] == "combobox" and node["uid"] != under else 0
        if node["role"] == "InlineTextBox":
            continue  # a verbose snapshot's copy of the text line above it, under a uid it shares with others
        if options:
            out.append("  " * depth + _collapsed(node, options))
        elif node["role"] in DATE_ROLES and node["uid"] != under:
            # Its parts and picker button left out: fill cannot take a part (20 of 50 FormFactory runs filled a Month
            # part, and every such fill failed).
            out.append("  " * depth + node["line"])
        elif node["role"] in CONTROLS or _carries_words(node):
            out.append("  " * depth + node["line"])
            _view(node["children"], depth + 1, under, out)
        else:
            _view(node["children"], depth, under, out)
    return out


def _full(nodes, out):
    """Append the nodes' lines as chrome-devtools-mcp wrote them, indent included."""
    for node in nodes:
        out.append(" " * node["depth"] + node["line"])
        _full(node["children"], out)
    return out


def view(text, save, under=None, full=False, find=None, after=None):
    """A tool's reply with its snapshot, when it has one, cut to a view or kept full, and the whole snapshot saved.
    The lines kept, a view's or full's, go through _cut; a view's go through _short_url first, after find has matched
    them whole, but for the page's own root, whose url stays whole.

    Args:
        text (str): the reply's text.
        save (callable): save(extension) gives the path of a new file, like record.Call.save; called only for a reply
            with a snapshot, which is saved whole there.
        under (str | None): a uid; only that element and what sits under it is kept.
        full (bool): give the snapshot's lines as they are instead of as a view.
        find (str | None): a regex; only the lines it matches, ignoring case, are kept, as _matching gives them.
        after (str | None): a uid; only the lines after that element, in the snapshot's order, are kept.

    Returns (text, missing): missing is True when under or after names no element in the snapshot.
    """
    lines = text.split("\n")
    span = _snapshot_span(lines)
    if span is None:
        return text, False
    start, end = span
    before, whole, tail = lines[:start - 1], lines[start:end], lines[end:]
    path = _saved("\n".join(whole), save)
    nodes, loose = _tree(whole)
    root = nodes[0]["uid"] if nodes else None
    scope = ""
    if under is not None:
        found = _find(nodes, under)
        if found is None:
            shown = ["%s (view under %s; saved whole to %s)" % (SNAPSHOT, under, path),
                     "no element has uid=%s in this snapshot" % under]
            return "\n".join(before + shown + tail), True
        nodes, loose, scope = [found], [], " under %s" % under
    kept = loose + (_full(nodes, []) if full else _view(nodes, 0, under, []))
    if find is not None:
        matched = sum(1 for line in kept if re.search(find, line, re.I))
        scope += ", lines matching %s: %d of %d" % (json.dumps(find), matched, len(kept))
    kind = "full" if full else "view"
    if after is not None:
        later = _after(kept, after, whole)
        if later is None:
            shown = ["%s (%s%s, after %s; saved whole to %s)" % (SNAPSHOT, kind, scope, after, path),
                     "no element has uid=%s in this snapshot" % after]
            return "\n".join(before + shown + tail), True
        kept, scope = later, scope + ", after %s" % after
    if find is not None:
        # Here, not before after: _after keeps only lines with a uid, and would drop the lines _matching adds.
        kept = _matching(kept, find)
    if not full:
        kept = [line if _line_uid(line) == root else _short_url(line) for line in kept]
    asked = {key: value for key, value in (("under", under), ("full", full), ("find", find)) if value}
    shown = ["%s (%s%s; saved whole to %s)" % (SNAPSHOT, kind, scope, path)] + _cut(kept, asked)
    return "\n".join(before + shown + tail), False


def _snapshot_span(lines):
    """(start, end) of the snapshot in a reply's lines: from the line after SNAPSHOT up to the next section
    chrome-devtools-mcp puts after it, less the blank lines before that section; None when the reply has none."""
    if SNAPSHOT not in lines:
        return None
    start = lines.index(SNAPSHOT) + 1
    end = next((at for at in range(start, len(lines)) if lines[at] in AFTER_SNAPSHOT), len(lines))
    while end > start and not lines[end - 1]:
        end -= 1  # the blank lines before the next section stay where they are
    return start, end


def _matching(lines, find):
    """The lines find matches, ignoring case, with a line between two of them saying how many it left out there: two
    lines shown one after the other read as neighbours (on an MCP-Universe task a find for "ROLE" showed <ROLE>, a
    block's first line and </ROLE>, its second line left out, and the agent answered with the first alone)."""
    out, left_out = [], 0
    for line in lines:
        if not re.search(find, line, re.I):
            left_out += 1
            continue
        if out and left_out:
            indent = line[:len(line) - len(line.lstrip())]
            out.append("%s(%d line%s left out by find)" % (indent, left_out, "" if left_out == 1 else "s"))
        out.append(line)
        left_out = 0
    return out


def _short_url(line):
    """A view line with its url, when over URL_MOST characters, cut after its scheme, host and path (which hold a
    document's id) and the ? or # that begins its query or fragment, then "…". A url with neither stays whole."""
    node = NODE.match(line)
    if node is None:
        return line
    name = NAME.match(line, node.start(4))
    url = next((found for found in ATTRIBUTE.finditer(line, name.end() if name else node.start(4))
                if found.group(1) == "url"), None)
    if url is None or len(url.group(2) or "") <= URL_MOST:
        return line
    cut = re.search(r"[?#]", url.group(2))
    return line if cut is None else line[:url.start(2) + cut.end()] + "…" + line[url.end(2):]


def _line_uid(line):
    found = LINE_UID.match(line)
    return found.group(1) if found else None


def _after(lines, uid, whole):
    """The lines after the element uid names, in the snapshot's own order, or None when the snapshot has no such
    element; one the view leaves out or folds into a run of words will do. By place, not number: chrome-devtools-mcp
    keeps an element's uid from the snapshot that first saw it, so a snapshot taken after the page changed mixes
    1_x and 2_x uids."""
    order = {}
    for at, found in enumerate(map(_line_uid, whole)):
        if found:
            order.setdefault(found, at)
    if uid not in order:
        return None
    return [line for line in lines if order.get(_line_uid(line), -1) > order[uid]]


def _cut(lines, asked):
    """lines, or those within VIEW_MOST characters and a note giving the take_snapshot call that reads on, asked's
    options kept, and the headings below the cut, whose uids read on as after (under a heading gives the heading alone).
    The first line, a page's RootWebArea with its url, always shows and is not counted."""
    if sum(len(line) + 1 for line in lines[1:]) <= VIEW_MOST:
        return lines
    size, shown = 0, 1
    while shown < len(lines) and size + len(lines[shown]) + 1 <= VIEW_MOST:
        size += len(lines[shown]) + 1
        shown += 1
    rest = lines[shown:]
    last = next((uid for uid in map(_line_uid, reversed(lines[:shown])) if uid), None)
    headings = [line.strip() for line in rest if HEADING.match(line)]
    ways = "from a heading below with its uid as after, or search with find: a regex"
    ways = "Read on with take_snapshot %s, or %s" % (json.dumps(dict(asked, after=last)), ways) if last else "Read " + ways
    below = sum(1 for line in rest if not FIND_LEFT_OUT.match(line))  # the page's lines, not _matching's
    note = ["--- cut: %d more lines below. %s%s" % (below, ways, "; headings below:" if headings else ".")]
    note += headings[:HEADINGS_MOST]
    if len(headings) > HEADINGS_MOST:
        note.append("(and %d more headings)" % (len(headings) - HEADINGS_MOST))
    if sum(len(line) + 1 for line in rest) <= sum(len(line) + 1 for line in note):
        return lines  # the note would be as long as what it leaves out
    return lines[:shown] + note


def _without_pages(text):
    """text less chrome-devtools-mcp's list of every page, which runs from its header to the next section.

    The list always comes before a snapshot, so a value's own "## Pages" line inside one is left alone.
    """
    lines = text.split("\n")
    head = lines[:lines.index(SNAPSHOT)] if SNAPSHOT in lines else lines
    if PAGES not in head:
        return text
    start = head.index(PAGES)
    end = next((at for at in range(start + 1, len(lines)) if lines[at].startswith("#")), len(lines))
    return "\n".join(lines[:start] + lines[end:])


def _short_navigations(text, last):
    """(text, the url the queue's last navigation line named, this reply's included): each "Page navigated to <url>."
    line before any snapshot, once the queue's navigation line before it named the same scheme, host and path, cut to
    its query and fragment, like a slide's ?slide=...#slide=... as an editor moves between slides. A url with no
    query stays whole, since a fragment alone would read as keeping the query before it.

    Args:
        text (str): a step's reply.
        last (str | None): the url the queue's last navigation line named, before this step.
    """
    head, snapshot, rest = text.partition(SNAPSHOT)

    def cut(line):
        nonlocal last
        before, last = last, line.group(1)
        was, now = urllib.parse.urlsplit(before or ""), urllib.parse.urlsplit(last)
        if before is None or not now.query or (was.scheme, was.netloc, was.path) != (now.scheme, now.netloc, now.path):
            return line.group(0)
        changed = last[len(urllib.parse.urlunsplit((now.scheme, now.netloc, now.path, "", ""))):]
        return "Page navigated to %s (scheme, host and path as before)." % changed

    return NAVIGATED.sub(cut, head) + snapshot + rest, last


def _saved(text, save):
    """The path of a new .txt file from save holding text and a final newline. A lone surrogate, as a page's text cut
    inside an emoji holds, goes in as its escape: it can't be UTF-8."""
    path = save(".txt")
    with open(path, "w", encoding="utf-8", errors="backslashreplace", newline="\n") as handle:
        handle.write(text + "\n")
    return path


def _capped(text, save):
    """text, or its whole lines within REPLY_MOST characters once the whole of it is saved to a new file from save, as
    record.Call.save gives."""
    if len(text) <= REPLY_MOST:
        return text
    path = _saved(text, save)
    cut = text.rfind("\n", REPLY_MOST // 2, REPLY_MOST)  # a long one-line JSON result is cut mid-line, not dropped
    cut = cut if cut > 0 else REPLY_MOST
    return "%s\n--- (%d characters more; the whole reply is saved to %s)" % (text[:cut], len(text) - cut, path)


def _text(content):
    return "\n".join(item.get("text", "") for item in content if item.get("type") == "text").strip()


def run(devtools, page_id, steps, call, restarted=False, target=None, connect=None, watcher=None, progress=None,
        recorder=None):
    """Run the steps in order and return an MCP result: one text report, then any images the steps returned and,
    after a refused press, a screenshot of the page now.

    A queue stops at a failed step, or before a step once its run is cancelled. The report's first line then starts
    with STOPPED, so the agent cannot mistake a stopped queue for a finished one. The result is not an error;
    README.md, "Agent Gotchas & Invariants", says why.

    Args:
        devtools (Devtools): the tab's own process, already paired.
        page_id (int): the tab's page id in that process.
        steps (list[dict]): checked by load and check.
        call (record.Call): the queue's record: its save gives each file the steps save (a screenshot, a whole
            snapshot, a reply too long for the report), and its step is told of each step as it ends.
        restarted (bool): the tab's uids may be gone (Worker.ensure says when), so the report says so.
        target (str | None): the tab's target id, for keeping the tab drawn while the queue runs, answering a dialog
            the moment it opens, the pointer steps, a paste's key press and a screenshot of the viewport; None leaves
            every dialog to chrome-devtools-mcp and fails every pointer step, paste and screenshot of the viewport.
        connect (callable | None): opens a proven connection to the tab's Chrome; given with target.
        watcher (Watcher | None): the tab's downloads.Watcher, so each step's report says what it downloaded; None
            reports none.
        progress (runs.Run | None): the run these steps are, told the report so far as each step begins (begin), so
            another thread can read it, and when each step returns (returned). No step begins once its cancelled is
            set, and a step that fails once its stopped is set is reported as stopped by queue_cancel. The report
            returned begins with what begin was last given, but for a STOPPED line put first: runs.Run._end gives the
            agent only the text past it. None when no run holds them, as in the checks.
        recorder (Recorder | None): the tab's records.recorder.Recorder, which records what the page does after each
            step but those that only read it (READS), for its line, and waits after each such step until the page has
            settled from it (Recorder.settle); includeSnapshot's snapshot is taken after that wait. None writes each
            line with no record of the page, and no step waits.
    """
    report, images = [], []
    if restarted:
        report.append(RESTARTED)
    answerer, navigated, recording = None, None, None
    fills = _Fills(devtools, page_id, steps)
    # Keeps the tab drawn while its queue runs; README.md, "Agent Gotchas & Invariants", says why.
    with screenshot.drawing(target, connect):
        try:
            for number, step in enumerate(steps, 1):
                if progress is not None:
                    if progress.cancelled.is_set():
                        report.insert(0, _stopped(steps, number - 1, "before step %d: queue_cancel stopped the run"
                                                  % number))
                        if not progress.stopped:  # stopped under a step that then returned all the same
                            report.append(_after_stop(devtools, page_id, call.save))
                        break
                    progress.begin(number, report, images)
                step = _placed(step, call.save)
                clock, began = time.monotonic(), time.time()
                acts = step["tool"] not in READS and not step["tool"].startswith(READ_PREFIXES)
                recording = recorder.open(began) if recorder is not None and acts else None
                following = steps[number] if number < len(steps) else None
                if target and following and following["tool"] == "handle_dialog" and step["tool"] not in OWN_DIALOGS:
                    answerer = dialogs.Answerer(target, following, connect)
                    answerer.start_listening()
                # The snapshot includeSnapshot asks for is taken after the wait, below.
                sent = step if recording is None else {key: value for key, value in step.items()
                                                       if key != "includeSnapshot"}
                content, failed = _step(devtools, page_id, sent, answerer, target, connect,
                                        fills.read(number) if step["tool"] == "fill" else None)
                waited, navigated_to = None, None
                if recorder is not None and recording is not None:
                    waited, navigated_to = recorder.settle(recording, time.time(),
                                                           progress.cancelled if progress is not None else None)
                    # chrome-devtools-mcp refuses a snapshot while a dialog is open.
                    if step.get("includeSnapshot") and not failed and waited.by != "dialog":
                        shot, failed = _step(devtools, page_id, {"tool": "take_snapshot"}, None, None, None)
                        content = content + shot
                if progress is not None:
                    progress.returned(number)
                got = watcher.take(DOWNLOAD_WAIT) if watcher else []
                if step["tool"] == "handle_dialog":
                    answerer = None
                took = time.monotonic() - clock
                text = SELECTION_NOTE.sub("", _without_pages(_text(content)))
                head, snapshot, rest = text.partition(SNAPSHOT)
                if navigated_to and not NAVIGATED.search(head):
                    # chrome-devtools-mcp names a navigation only when the url had changed by the time its step
                    # returned.
                    parts = [head.rstrip("\n"), "Page navigated to %s." % navigated_to, snapshot + rest]
                    text = "\n".join(part for part in parts if part)
                text, navigated = _short_navigations(text, None if step["tool"] == "navigate_page" else navigated)
                dialog = OPEN_DIALOG in text and DIALOG_BEFORE not in text
                if failed and dialog and step["tool"] not in checked.STEPS and step["tool"] not in UNBLOCKED:
                    # The action opened a dialog, which blocks the page, so the action itself ran out its 5s timeout. A
                    # checked step still fails: its read-back never ran.
                    failed = False
                    text += ("\n(a dialog opened during this step and blocked the page, so the step counts as done; "
                             "answer it with a handle_dialog step, and put one right after such a step to skip this 5s)")
                if failed and step["tool"] == "wait_for" and WAIT_FOR_TIMEOUT.search(text):
                    text += WAIT_FOR_MISSED
                if failed and NO_PAGE.search(text):
                    text = LOST_PAGE
                unready = NOT_INTERACTIVE.search(text) if failed else None
                if unready:
                    text += "\n" + _not_interactive(devtools, page_id, step, unready.group(1))
                view_options = {key: step[key] for key in VIEW_OPTIONS
                                if key in step and step["tool"] == "take_snapshot"}
                text, missing = view(text, call.save, **view_options)
                failed = failed or missing
                stopped = failed and progress is not None and progress.stopped
                if stopped and step["tool"] not in pointer.STEPS and not screenshot.taken(step):
                    text = STOPPED_STEP  # pointer and viewport-screenshot steps never reach chrome-devtools-mcp
                outcome = "stopped by queue_cancel" if stopped else "FAILED" if failed else "ok"
                said = _waited(waited, OPEN_DIALOG in text) if waited and not failed else None
                reply = [_capped(text, call.save)] + ([said] if said else [])
                reply += [_downloaded(download) for download in got]
                report.append("--- %d %s %s %.1fs" % (number, step["tool"], outcome, took))
                report.extend(reply)
                call.step(number, step, began, took, outcome, "\n".join(reply), recording)
                if recorder is not None and recording is not None:
                    recorder.ended(recording, began + took)
                recording = None
                images.extend(item for item in content if item.get("type") == "image")
                if failed:
                    report.insert(0, _stopped(steps, number, "at step %d (%s %s)" % (number, step["tool"], outcome)))
                    # A stopped step's chrome-devtools-mcp is gone, and one that lost the page finds none, so neither
                    # can take a snapshot of the page now.
                    if not stopped and text != LOST_PAGE:
                        report.append(_after_stop(devtools, page_id, call.save))
                    if text.startswith(pointer.REFUSED):
                        shot, _ = screenshot.viewport({"tool": "take_screenshot", "filePath": call.save(".jpeg"),
                                                       "scale": SHOT_SCALE}, target, connect)
                        report.append(_text(shot))
                        images.extend(item for item in shot if item.get("type") == "image")
                    break
        finally:
            if recorder is not None and recording is not None:  # its step raised
                recorder.ended(recording, time.time())
            if answerer is not None:
                # Its step failed or the queue stopped, but it may have answered a dialog all the same.
                answered = answerer.answered(0)
                if answered is not None:
                    report.append("--- %s, though its handle_dialog step did not run" % answered)
    return {"content": [{"type": "text", "text": "\n".join(report)}] + images}


def _waited(settled, dialog_shown):
    """The report's line for what the wait after an action step (records.settle) saw that the agent needs, or None: a
    request it gave up on, a dialog the reply does not show already, a tab the page opened, a wait cut short at its
    cap or by the recorder's stop. A download has the watcher's own line (_downloaded)."""
    if settled.by == "end":
        return "--- browserd could not wait for the page to settle after this step (%s)" % settled.saw
    if settled.by == "cap":
        return "--- browserd stopped waiting %ds after this step, with the page still busy (%s)" % (
            settle.CAP // 1000, settled.saw)
    parts = []
    if settled.given:
        parts.append("the wait gave up on %d request%s with no response after %ds" % (
            settled.given, "" if settled.given == 1 else "s", settle.NO_RESPONSE // 1000))
    if settled.by == "dialog" and not dialog_shown:
        parts.append("a dialog opened; answer it with a handle_dialog step")
    if settled.tab:
        parts.append("the page opened a new tab")
    return "--- after this step: %s" % "; ".join(parts) if parts else None


def _downloaded(download):
    """The report's line for one download a step began, or one begun earlier that has since ended."""
    if download["state"] == "completed":
        if download["path"] is None:  # no Folder heard it: it began while its Folder was reconnecting, or with none
            return "--- downloaded %s, where Chrome's own download settings say" % download["name"]
        return "--- downloaded %s to %s" % (download["name"], download["path"])
    if download["state"] == "canceled":
        return "--- the download of %s was canceled or failed" % download["name"]
    return "--- %s is still downloading; a later step on this tab says where it went" % download["name"]


def _step(devtools, page_id, step, answerer, target, connect, read=None):
    """(content, failed) for one step: a checked step, a pointer step, a screenshot of the viewport, a dialog the
    answerer answered, a refused fill, a type_text with tabs (_tabbed), or the tool's own; a step given name runs on
    the uid _named finds, its line first. read is a fill's read taken earlier, by _Fills."""
    if "name" in step:
        try:
            said, uid = _named(devtools, page_id, step["name"], NAME_WAIT, step["tool"] != "hover")
        except cdp.CdpError as exc:
            return [{"type": "text", "text": str(exc)}], True
        if uid is None:
            return [{"type": "text", "text": said}], True
        found = dict({key: value for key, value in step.items() if key != "name"}, uid=uid)
        content, failed = _step(devtools, page_id, found, answerer, target, connect, read)
        return [{"type": "text", "text": said}] + content, failed
    if step["tool"] in checked.STEPS:
        text, failed = checked.run(devtools, page_id, step, target, connect)
        return [{"type": "text", "text": text}], failed
    if step["tool"] in pointer.STEPS:
        return pointer.run(step, target, connect)
    if screenshot.taken(step):
        return screenshot.viewport(step, target, connect)
    if step["tool"] == "handle_dialog" and answerer is not None:
        answered = answerer.answered(dialogs.LATE)
        if answered is not None:
            return [{"type": "text", "text": answered}], False
    if step["tool"] in ("fill", "fill_form"):
        refused = checked.fill_refused(devtools, page_id, step, read)
        if refused:
            return [{"type": "text", "text": refused}], True
    if step["tool"] == "type_text" and "\t" in step["text"]:
        return _tabbed(devtools, page_id, step)
    arguments = {key: value for key, value in step.items()
                 if key != "tool" and not (step["tool"] == "take_snapshot" and key in VIEW_OPTIONS)}
    arguments["pageId"] = page_id
    if step["tool"] == "navigate_page":
        arguments.setdefault("timeout", NAVIGATE_TIMEOUT)
    try:
        return devtools.call(step["tool"], arguments, STEP_MOST)
    except cdp.CdpError as exc:
        return [{"type": "text", "text": str(exc)}], True


def _tabbed(devtools, page_id, step):
    """(content, failed) for a type_text whose text holds tabs, each pressed as the Tab key: chrome-devtools-mcp
    presses a key only for a character puppeteer's keyboard layout names, "\\n" (Enter) but not "\\t", which it inserts
    as text, moving no focus. Each part between tabs is typed by a type_text of its own whose submitKey is Tab, so the
    Tab follows the part's keys at once; the last part gets the step's own submitKey."""
    parts, said = step["text"].split("\t"), []
    for at, part in enumerate(parts):
        arguments = dict({key: value for key, value in step.items() if key != "tool"}, pageId=page_id, text=part)
        if at < len(parts) - 1:
            arguments["submitKey"] = "Tab"
        try:
            content, failed = devtools.call("type_text", arguments)
        except cdp.CdpError as exc:
            content, failed = [{"type": "text", "text": str(exc)}], True
        said.append(_text(content))
        if failed:
            why = "the next failed"
            break
    else:
        return [{"type": "text", "text": "\n".join(said)}], False
    said.append("(typed the first %d of the text's %d parts between tabs, each followed by Tab; %s)"
                % (at, len(parts), why))
    return [{"type": "text", "text": "\n".join(said)}], True


def _named(devtools, page_id, name, wait, enabled):
    """(its line, uid) for the control (CONTROLS) whose name fits a step's name best, as hit.fit ranks them: the one
    whose name is those words, or else begins with them, or else carries them further in. When no control's name fits,
    a text box (hit.TEXT_BOXES) whose value is or begins with them will do; not one whose value carries them further in,
    as an editor's long value can. Only the controls inside an open popup (POPUPS) are ranked when any of them fits,
    since the step before most likely opened it; the page's otherwise. Of controls that fit equally well, a combobox
    gives way to a textbox or searchbox inside it, as Slides' combobox "Font size" does to its textbox "Font size".

    Snapshots are taken until the best fit, the controls ranked first, is usable and its name is or begins with them,
    so a control already on the page that carries them further in does not win over the one the step before is still
    opening; or until the page has stayed unchanged NAME_STILL seconds, since a page that has stopped changing is
    unlikely to show a better fit or enable the best; or until wait seconds pass. The last snapshot decides. Usable
    means a control whose name fits, not its value, and an enabled one when enabled says the step needs that, as every
    step but a hover does: chrome-devtools-mcp's click and fill wait 5s for a control to be enabled, then fail, while a
    hover may be for a disabled control's tooltip.

    (why not, None) when none fits, when several still fit equally well, so a step never acts on a guess, or when the
    one that fits is not usable; the first two name the popups open over the page (_popups_note), unless the controls
    ranked are in one."""
    took, snapshot, last, changed, least, fits, controls, by_value = 0.0, "", None, 0.0, None, [], [], False
    for took, snapshot in checked.snapshots(devtools, page_id, wait):
        fits, values = [], []
        for node, said, popup in _names(snapshot):
            rank = hit.fit(said, name)
            if rank is not None:
                fits.append((rank, node, said, popup))
            value = _attribute(node, "value") if node["role"] in hit.TEXT_BOXES else None
            rank = hit.fit(value, name) if value else None
            if rank is not None and rank < 2:
                values.append((rank, node, said, popup))
        controls = [(rank, node, said, popup) for rank, node, said, popup in fits if node["role"] in CONTROLS]
        by_value = not controls
        controls = controls or values
        controls = [(rank, node, said, popup) for rank, node, said, popup in controls if popup] or controls
        least = min((rank for rank, _, _, _ in controls), default=None)
        usable = any(rank == least and not by_value and not (enabled and _attribute(node, "disabled") is not None)
                     for rank, node, _, _ in controls)
        if snapshot != last:
            last, changed = snapshot, took
        if (usable and least is not None and least < 2) or took - changed >= NAME_STILL:
            break
    if not controls:
        others = "; lines that carry them but are not controls: %s" % ", ".join(
            _named_line(node, said) for _, node, said, _ in fits[:NAMES_SHOWN]) if fits else ""
        return ('no control\'s name carries the words of name "%s", after %.1fs%s. Give a uid, or take_snapshot to see '
                "the names" % (name, took, others)) + _popups_note(snapshot), None
    key = "value" if by_value else None
    best = [(node, said) for rank, node, said, _ in controls if rank == least]
    boxes = {node["uid"] for node, _ in best if node["role"] in ("textbox", "searchbox")}
    best = [(node, said) for node, said in best
            if not (node["role"] == "combobox" and any(below["uid"] in boxes for below in _below(node)))]
    if best[1:]:
        # A tie inside a popup needs no note on it: the step already means one of its controls.
        note = "" if any(popup for _, _, _, popup in controls) else _popups_note(snapshot)
        return ('%d controls fit name "%s" equally well: %s. Give its uid, or more of its %s\'s words'
                % (len(best), name, ", ".join(_named_line(node, said, key) for node, said in best[:NAMES_SHOWN]),
                   "value" if by_value else "name")) + note, None
    node, said = best[0]
    found = 'name "%s" %s %s' % (name, "fits the value of" if by_value else "is", _named_line(node, said, key))
    if enabled and _attribute(node, "disabled") is not None:
        return found + ", which is disabled: do first what enables it", None
    return found, node["uid"]


def _popups_note(snapshot):
    """A failed name's note on each popup open over the page (_names), so the agent learns what may be in its way: the
    popup's line with its description (an alert's message), and up to POPUP_CONTROLS of its named controls."""
    held = {}
    for node, said, popup in _names(snapshot):
        if popup is not None:
            controls = held.setdefault(popup["uid"], (popup, []))[1]
            if node["role"] in CONTROLS and said:
                controls.append(_named_line(node, said))
    if not held:
        return ""
    return ". Open over the page: %s" % "; ".join(
        _named_line(popup, _name(popup), "description") + (", holding " + ", ".join(controls[:POPUP_CONTROLS])
                                                          if controls else "")
        for popup, controls in held.values())


def _names(text):
    """(node, its name or "", the open popup it sits inside or None) for each element a snapshot in a tool's reply
    holds.

    A POPUPS element counts as an open popup when it is marked modal, or when it was first seen in a later snapshot
    than the oldest element directly under the page's root: one there since then, like the Guardian's navigation menus
    or Excalidraw's color pickers, is part of the page. Not the root's own number: chrome-devtools-mcp keeps an
    element's uid only while every snapshot sees it, so the page a modal dialog hid comes back under a new number, its
    menus with it, while the root keeps its own. A modal one counts however old: a native modal dialog hides the whole
    page, leaving itself the oldest element under the root."""
    lines = text.split("\n")
    span = _snapshot_span(lines)
    if span is None:
        return
    start, end = span
    for top in _tree(lines[start:end])[0]:
        page_seen = min((_first_seen(child) for child in top["children"]), default=_first_seen(top))
        yield from _named_nodes([top], page_seen, None)


def _named_nodes(nodes, page_seen, popup):
    for node in nodes:
        yield node, _name(node), popup
        opened = node["role"] in POPUPS and (_first_seen(node) > page_seen or _attribute(node, "modal") is not None)
        yield from _named_nodes(node["children"], page_seen, popup or (node if opened else None))


def _name(node):
    """An element's name, or "" when it has none but spaces and line breaks."""
    name = NAME.match(node["rest"])
    return name.group(1) if name and name.group(1).strip() else ""


def _attribute(node, key):
    """An attribute's value on an element's snapshot line, "" for one with none (disabled, modal), or None when the
    line lacks it."""
    name = NAME.match(node["rest"])
    rest = node["rest"][name.end():] if name else node["rest"]
    return next((found.group(2) or "" for found in ATTRIBUTE.finditer(rest) if found.group(1) == key), None)


def _first_seen(node):
    """The number of the snapshot that first saw an element, its uid's first part; 0 for a line that only looks like
    an element's, as a line in a name or value that holds a line break can."""
    found = UID_NUMBER.fullmatch(node["uid"])
    return int(found.group(1)) if found else 0


def _named_line(node, said, key=None):
    """An element as a view line names it, with the attribute key names when its line carries it; its name and that
    attribute's value cut to hit.SHOWN characters."""
    parts = ["uid=%s %s" % (node["uid"], node["role"])] + (['"%s"' % _shown(said)] if said else [])
    value = _attribute(node, key) if key else None
    if value:
        parts.append('%s="%s"' % (key, _shown(value)))
    return " ".join(parts)


def _shown(text):
    return text if len(text) <= hit.SHOWN else text[:hit.SHOWN - 1].rstrip() + "…"


class _Fills:
    """The reads a queue's runs of fill steps are judged by, each run's elements read in one call as its first step runs
    (four text boxes in a row took 0.9s, against 1.8s with a read and a 0.1s pause per fill;
    ../../experiments/findings/benchmark.md, "Fills read in one call (8b8695b, `fillrun-ff`)").

    The first step, and each after it that checked.FILL_JS reads as a box (a text-like input, a textarea or a
    contenteditable, with no combobox or listbox role) up to the first that is not one, is judged by that read; a
    select, toggle, date or other input is what most often locks or unlocks the fields after it, so after one each fill
    reads its own element. A read that refuses is taken again at the step's own turn. Not covered: a box the page makes
    read-only or disabled after the run's read, by a handler an earlier fill set off or by work of its own (a reply or a
    timer landing), is filled on the read from before; checked.fill_refused says what chrome-devtools-mcp's fill then
    does."""

    def __init__(self, devtools, page_id, steps):
        self.devtools, self.page_id, self.steps = devtools, page_id, steps
        self.reads = {}  # step number -> the read of its text box, taken with its run's first step

    def read(self, number):
        """The read of fill step `number`'s element taken with its run's first step, or None for its own read. A fill
        given name is in no run: its uid is found only at its turn."""
        if "uid" not in self.steps[number - 1]:
            return None
        if number == 1 or not _uid_fill(self.steps[number - 2]):
            run = [number]
            while run[-1] < len(self.steps) and _uid_fill(self.steps[run[-1]]):
                run.append(run[-1] + 1)
            fills = [self.steps[at - 1] for at in run]
            found = checked.read_fills(self.devtools, self.page_id, fills) if run[1:] else None
            self.reads = {}
            for at, read in zip(run, found or []):
                if isinstance(read, dict) and (at == number or read.get("kind") == "box"):
                    self.reads[at] = read  # the run's first read is as fresh as its own would be, whatever it reads
                if not isinstance(read, dict) or read.get("kind") != "box":
                    break
        return self.reads.pop(number, None)


def _uid_fill(step):
    return step["tool"] == "fill" and "uid" in step


def _stopped(steps, done, why):
    """The report's first line once a queue stops after step `done`: why, and the steps not run."""
    left = ["%d %s" % (later, steps[later - 1]["tool"]) for later in range(done + 1, len(steps) + 1)]
    return "%s%s; not run: %s" % (STOPPED, why, ", ".join(left) or "nothing, this was the last step")


def _not_interactive(devtools, page_id, step, uid):
    """Why the element behind uid was never ready for chrome-devtools-mcp to act on (NOT_INTERACTIVE_JS), and for a
    click or hover on one that does not show but whose label does, the pointer steps that press or hover the label."""
    try:
        answer = devtools.text("evaluate_script", {"pageId": page_id, "function": NOT_INTERACTIVE_JS, "args": [uid],
                                                   "dialogAction": "", "waitForStableDom": False})
    except cdp.CdpError as exc:
        answer = str(exc)
    found = returned(answer)
    if not isinstance(found, dict):
        return "(browserd could not look at uid %s to say why: %s)" % (uid, answer.strip()[:200])
    kind = found["kind"]
    if kind == "disabled":
        return "uid %s is disabled: do first what enables it" % uid
    if kind == "moving":
        return ("uid %s kept moving on the page, and chrome-devtools-mcp acts only on an element that holds still: let "
                "it stop with a wait step's still, then run the step again" % uid)
    if kind == "undrawn":
        return ("Chrome drew no frame of this tab in %ds, so browserd could not look at uid %s, and "
                "chrome-devtools-mcp, which waits on frames too, could not act on it: run the step again"
                % (UNDRAWN_WAIT, uid))
    if kind == "ready" and step["tool"] in ("fill", "fill_form") and not found["fills"]:
        return ("uid %s is not a text box, select, checkbox or radio, so chrome-devtools-mcp's fill cannot fill it; "
                "click it to open it, or use pick for a dropdown you type into" % uid)
    if kind == "ready":
        return "uid %s shows, is enabled and holds still now, so run the step again" % uid
    said = "uid %s %s, and chrome-devtools-mcp acts only on an element that shows" % (uid, {
        "hidden": "is hidden (it has no size, or its style hides it)",
        "clipped": "shows nowhere, even scrolled into view (a box around it hides it, or it sits off the page)"}[kind])
    if "at" not in found:
        return said + ": %s what the page shows in its place, with the pointer steps on a screenshot" % (
            "hover" if step["tool"] == "hover" else "press")
    x, y = found["at"]
    said += "; its label is now at %d,%d in the viewport (CSS pixels)" % (x, y)
    moved = {"tool": "move_at", "x": x, "y": y}
    if step["tool"] == "hover":
        return "%s, so hover it with %s" % (said, json.dumps(moved))
    if step["tool"] == "click" and not step.get("dblClick"):
        return "%s, so press it with %s" % (said, json.dumps(
            [moved, {"tool": "click_down", "on": found["words"]}, {"tool": "click_up"}], ensure_ascii=False))
    return said


def _after_stop(devtools, page_id, save):
    """The report's line once a queue stops: where the page now is saved whole, in a new file from save, not a view of
    it; run adds a screenshot at SHOT_SCALE after a refused press. Against a view of up to 9,000 characters, the line
    saved $0.03 to $0.06 a stop, and after a refused press the screenshot $0.05, sparing the agent a look (modelled at
    189k tokens of context and 60 turns left; ../../experiments/findings/page-now.md)."""
    try:
        text = devtools.text("take_snapshot", {"pageId": page_id})
    except cdp.CdpError as exc:
        return "--- the page now: no snapshot (%s)" % (LOST_PAGE if NO_PAGE.search(str(exc)) else exc)
    path = save(".txt")
    view(text, lambda extension: path)
    return "--- the page now is saved whole to %s; a take_snapshot or take_screenshot step shows it" % path
