"""What a run did on its pages and left there, such as in a form it stopped before submitting: what is typed into a
field reaches no site, so only the run's browser calls show it."""
import dataclasses
import json
import re
import typing
from pathlib import PureWindowsPath

import transcripts
from suites.everyday import evidence

# The line a queue's report gives each step, before what the step said: "--- 2 fill ok 0.3s".
_STEP = re.compile(r"^--- (\d+) \w+ (ok|FAILED|stopped by queue_cancel) .*\n?", re.M)
# The rest of such a report comes from queue_wait or queue_cancel.
_RUNNING = re.compile(r"^--- still running: run (\S+):", re.M)
# The element that a step given a name acted on: its uid, role and name.
_NAMED = re.compile(r'^name ".*" (?:is|fits the value of) uid=(\S+) (\S+)(?: "(.*?)")?', re.M)
_KEPT = re.compile(r'^expected ".*", but the field holds (".*") \(read as ', re.M)  # what a failed step left there
_PRESSED = re.compile(r"^pressed the .*", re.M)  # what a step at a point says of each press it sent
_SELECT_ALL = re.compile(r"(Meta|Cmd|Command)\+a", re.I)  # browserd takes the other two names for Meta
_SNAPSHOT = "## Latest page snapshot"
_LINE = re.compile(r"\n(?=\s*(?:uid=|\(\d+ lines? left out|--- ))")  # an element's text may hold line breaks of its own
# An element's name and value are as the page has them, quotes included; a native select's value follows its name.
_ELEMENT = re.compile(r'uid=(?P<uid>\S+) (?P<role>\S+)(?: "(?P<name>.*?)")?(?: = "(?P<chosen>.*?)")?'
                      r'(?P<flags>(?: (?!value)[a-z]+(?:="[^"\n]*")?)*)(?: value="(?P<value>.*?)")?'
                      r'(?: value(?:max|min|text)="[^"\n]*")*(?: \(\d+ options?\))?', re.S)
_TICKED = ("radio", "checkbox", "switch")
_TYPED = ("textbox", "searchbox", "combobox", "spinbutton")


@dataclasses.dataclass(eq=False)
class Element:
    """A field, a button or a line of text of a page. on: whether it is ticked, pressed or selected. flags: the names of
    the attributes its snapshot line gives, such as "disabled"; no later step updates them."""
    role: str
    name: str
    value: str
    on: bool
    flags: list[str]


class Pages:
    """The pages a run had open, as its latest snapshot or step of each element left them. A page that a click loads
    does not by itself clear the one before it from the tab: a navigate_page step or a whole snapshot does.

    calls: its calls, in order.
    clicked: the elements its clicks landed on, in order, as they were before the click. A click by uid on an element
        that no snapshot showed is left out.
    picked: the options its pick steps chose, in order.
    uploaded: the names of the files it uploaded, in order.
    """

    def __init__(self, calls: list[evidence.Call], selects_all: bool):
        self.clicked: list[Element] = []
        self.picked: list[str] = []
        self.uploaded: list[str] = []
        self._elements: dict[tuple[str, str], Element] = {}  # by tab and uid, those of the latest snapshot last
        self._focus: tuple[str, str] | None = None  # the key of the element that typing goes to
        # What selected its text, so that typing replaces it: "Tab", "Meta+A" on some builds, or "" when nothing did.
        self._selected_by = ""
        self.calls = calls
        self._selects_all = selects_all
        for tab, step, ok, said in _steps(calls):
            # A click_at that fails as it lets go has pressed all the same.
            if ok or step["tool"] == "click_at" and _PRESSED.search(said):
                self._act(tab, step, said)
            elif (kept := _KEPT.search(said)) and (element := self._at(tab, step, said)):
                element.value = "" if "the text box was emptied" in said else json.loads(kept[1])
            if _SNAPSHOT in said:
                self._see(tab, said)

    def named(self, name: str, *roles: str) -> list[Element]:
        """The elements of these roles whose name matches the regex name (searched, case aside), the latest last."""
        return [each for each in self._elements.values()
                if each.role in roles and re.search(name, each.name, re.I)]

    def held(self, label: str) -> str:
        """What the field with this label holds: its text, its file's name, a slider's number, or what follows label in
        the name of its ticked option ("Yes" of "Visa? Yes"); "" for nothing, for a ticked box named by the label alone,
        and for a slider that a key, a press or a script may have moved since it was last shown or filled. An element
        is the field's when its name starts with label, case included; of several, the last counts."""
        label = " ".join(label.split())
        held = ""
        for each in self._elements.values():
            if each.role in _TICKED and each.name.startswith(label):
                held = each.name.removeprefix(label).strip() if each.on else held
            elif each.role in (*_TYPED, "slider") and each.name.startswith(label):
                held = each.value.strip()
            elif each.role == "button" and each.name.startswith(label):  # it opens a menu, or takes a file
                held = each.value or each.name.removeprefix(label).strip()
        return "" if held == "No file chosen" else held

    def radios(self, tab: str | None = None) -> list[list[Element]]:
        """The radios of a tab, the one whose radios were seen last if not given, in the page's order: those with no
        other element between them, a question's options, together."""
        if tab is None:
            tab = next((on for (on, _), each in reversed(self._elements.items()) if each.role == "radio"), None)
        radios = {_place(uid): each for (on, uid), each in self._elements.items() if on == tab and each.role == "radio"}
        groups = []
        for page, number in sorted(radios):
            if (page, number - 1) not in radios:
                groups.append([])
            groups[-1].append(radios[page, number])
        return groups

    def chose(self, name: str) -> list[str]:
        """What the run clicked, on whichever browser server, whose name starts with the regex name, case aside: the
        names of the elements, then the parts of its scripts that look for such a name and click. It shows the choices
        that no request does, such as those of a cookie banner. A click at a point of a screenshot names nothing: it
        is left out."""
        names, clicked, scripts = {}, [each.name for each in self.clicked], []
        # Playwright's reply to a click gives the script it ran, which names the element. "Don't allow", however a
        # script writes it, is no "allow", nor is a name that a script goes on from to click a refusal.
        script = re.compile(r"\b(?:don\W.{0,9}?|not )\b(?:%s)"
                            r"|((?:\b|\\b)(?:%s)(?:(?!\b(?:dismiss|reject|decline|don\b)).)*\.click\()"
                            % (name, name), re.I)
        for call in self.calls:
            if "click" in "%s %s" % (call.tool, call.input.get("action")):
                clicked += [names.get(str(value), "") for value in call.input.values()]
            # An element's line in a reply of chrome-devtools-mcp, and in one of Claude in Chrome.
            names.update(re.findall(r'uid=(\S+) \S+ "([^"\n]*)"', call.reply))
            names.update((ref, label) for label, ref in re.findall(r'"([^"\n]*)"[^"\n]*\[(ref_\d+)\]', call.reply))
            scripts += filter(None, script.findall("%s\n%s" % (call.input, call.reply)))
        return [each for each in clicked if re.match(name, each, re.I)] + scripts

    def _see(self, tab, said):
        header, _, body = said.partition(_SNAPSHOT)[2].partition("\n")
        seen = {}
        for line in _LINE.split(body):
            found = _ELEMENT.fullmatch(line.strip())
            if found:
                flags = re.sub(r'="[^"]*"', "", found["flags"]).split()
                seen[tab, _uid(found["uid"])] = Element(
                    found["role"], " ".join((found["name"] or "").split()), found["chosen"] or found["value"] or "",
                    not {"checked", "pressed", "selected"}.isdisjoint(flags), flags)
        roles = {each.role for each in seen.values()}
        # A dialog such as a cookie notice hides the page under it, fields and all, and does not clear them.
        covered = any(each.role == "dialog" and "modal" in each.flags for each in seen.values()) \
            and roles.isdisjoint(_TYPED)
        if header.startswith((" (view;", " (full;")) and "\n--- cut: " not in body and not covered:
            self._drop(tab)
        for key in seen:
            self._elements.pop(key, None)  # so that update puts it last
        self._elements.update(seen)

    def _drop(self, tab):
        self._elements = {key: each for key, each in self._elements.items() if key[0] != tab}

    def _at(self, tab, step, said):
        """The element a step acted on, None for one that no snapshot or report showed."""
        named = _NAMED.search(said)
        key = tab, named[1] if named else _uid(step.get("uid"))
        if named and key not in self._elements:
            self._elements[key] = Element(named[2], named[3] or "", "", False, [])
        return self._elements.get(key)

    def _act(self, tab, step, said):
        tool = step["tool"]
        if tool == "navigate_page":
            self._drop(tab)
        if tool == "fill_form":
            for each in step["elements"]:
                self._set(tab, self._elements.get((tab, _uid(each["uid"]))), each["value"])
            return
        element = self._at(tab, step, said)
        if (tool in ("press_key", "evaluate_script", *transcripts.PRESSES)
                or tool == "click" and element and element.role == "slider"):
            for slider in self.named("", "slider"):
                slider.value = ""
        if tool == "pick":
            self.picked.append(step["text"])
        if tool == "type_text" or tool == "paste" and not {"uid", "name"} & set(step):
            self._type(step["text"].split("\t") if tool == "type_text" else [step["text"]])
        if "Tab" in (step.get("key"), step.get("submitKey")):
            self._tab()
        if tool == "press_key" and self._focus and self._focus[0] == tab:
            focused = self._elements.get(self._focus)  # None once its page is gone
            field = focused if focused and focused.role in _TYPED else None
            if re.fullmatch(r"(Arrow)?(Left|Right)", step["key"]):
                self._selected_by = ""
            elif self._selects_all and _SELECT_ALL.fullmatch(step["key"]):
                self._selected_by = "Meta+A"
            elif step["key"] in ("Backspace", "Delete", "Del") and self._selected_by == "Meta+A":
                self._selected_by = ""
                if field:
                    field.value = ""
            elif field and len(step["key"]) == 1 and step["key"].isprintable():
                self._type([step["key"]])
        if tool == "upload_file":
            paths = step["filePaths"]
            self.uploaded += [PureWindowsPath(path).name for path in ([paths] if isinstance(paths, str) else paths)]
            self._set(tab, element, self.uploaded[-1])
        elif tool in ("fill", "type", "paste", "pick", "expect", "wait"):
            self._set(tab, element, step.get("value") or step.get("text") or "")
            if element and tool not in ("expect", "wait"):  # the others leave the focus in their field
                self._focus = next(key for key, each in self._elements.items() if each is element)
                self._selected_by = ""
        elif tool == "click" and element:
            self.clicked.append(dataclasses.replace(element))
            self._click(tab, element)
        elif tool in transcripts.PRESSES:
            for press in _PRESSED.findall(said):
                element = self._landed(tab, press)
                self.clicked.append(dataclasses.replace(element))
                self._click(tab, element)

    def _type(self, parts):
        """Type parts where the focus is, with a Tab between them."""
        for at, part in enumerate(parts):
            if at:
                self._tab()
            element = self._elements.get(self._focus) if self._focus else None
            if element and part:
                element.value = ("" if self._selected_by else element.value) + part
                self._selected_by = ""

    def _tab(self):
        """Move the focus to the text field after it on its page, whose text a Tab selects."""
        if self._focus:
            tab, uid = self._focus
            after = sorted((_place(each), each) for (on, each), element in self._elements.items()
                           if on == tab and element.role in _TYPED and _place(each) > _place(uid))
            self._focus = (tab, after[0][1]) if after else None
            self._selected_by = "Tab"

    def _set(self, tab, element, value):
        if element and element.role in _TICKED:
            if element.role == "radio" and value == "true":
                self._untick(tab, element)
            element.on = value == "true"
        elif element:
            element.value = value

    def _untick(self, tab, radio):
        """Untick the options of radio's question, which holds one answer."""
        for each in next((group for group in self.radios(tab) if radio in group), []):
            each.on = False

    def _click(self, tab, element):
        """Move the focus to element, and tick or untick the box that a click on it, a tick box or the text beside one,
        changes. A click on an option of a list gives the list's field the option's name, and leaves the focus there."""
        field = self._elements.get(self._focus) if self._focus else None
        if element.role == "option" and field and field.role == "combobox":
            field.value = element.name
            return
        self._focus = next((key for key, each in self._elements.items() if each is element), None)
        self._selected_by = ""
        box = element if element.role in _TICKED else self._beside(element)
        if box and box.role == "radio":
            self._untick(tab, box)
        if box:
            box.on = box.role == "radio" or not box.on

    def _beside(self, text):
        """The tick box of the same name nearest to text on its page, None when there is none."""
        if not self._focus:
            return None
        tab, uid = self._focus
        page, number = _place(uid)
        boxes = {each: _place(at) for (on, at), each in self._elements.items()
                 if on == tab and each.role in _TICKED and each.name == text.name}
        return min(boxes, key=lambda each: (boxes[each][0] != page, abs(boxes[each][1] - number)), default=None)

    def _landed(self, tab, press):
        """What a press at a point landed on, by the words of its _PRESSED line, such as `radio "Male"`."""
        landed = transcripts.LANDED.search(press)
        role, _, name = (landed.group(1) if landed else "").partition(" ")
        name = name.strip('"')
        alike = [each for (on, _), each in self._elements.items()
                 if on == tab and each.name == name and role in (each.role, "text")]
        return alike[-1] if alike else Element(role, name, "", False, [])


def steps(calls: list[evidence.Call]) -> typing.Iterator[tuple[str, dict, str]]:
    """(its tab, the step as sent, what it said) for each queue step of the run that ended ok, in order; none for a run
    on another browser server."""
    return ((tab, step, said) for tab, step, ok, said in _steps(calls) if ok)


def _steps(calls):
    """(its tab, the step as sent, whether it ended ok, what it said) for each queue step of the run that ran."""
    going = {}  # a run id -> the tab and the steps of a queue that outlasted its call
    for call in calls:
        if call.tool == "tab_open":
            tab, sent = call.reply.partition(" ")[0], call.input.get("steps") or []
        else:
            tab, sent = going.get(call.input.get("run"), (call.input.get("tab"), call.input.get("steps") or []))
        for queue in _RUNNING.findall(call.reply):
            going[queue] = tab, sent
        report = _STEP.split(call.reply)
        for number, outcome, said in zip(report[1::3], report[2::3], report[3::3]):
            if int(number) <= len(sent):
                yield tab, sent[int(number) - 1], outcome == "ok", said


def _uid(given):
    """A step's uid as a snapshot has it: browserd takes "uid=1_5" and the "1_5..9" of a run of words too."""
    return re.sub(r"^uid=|\.\.\d+$", "", str(given))


def _place(uid):
    """Where a uid's element stands: the snapshot that first showed it, and its number there."""
    page, _, number = uid.partition("_")
    return int(page), int(number)
