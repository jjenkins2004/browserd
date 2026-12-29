"""What a run did on its pages, by its browser calls: what it clicked, which no request shows, and the steps it took."""
import dataclasses
import re
import typing

import transcripts
from suites.everyday import evidence

# The line a queue's report gives each step, before what the step said: "--- 2 fill ok 0.3s".
_STEP = re.compile(r"^--- (\d+) \w+ (ok|FAILED|stopped by queue_cancel) .*\n?", re.M)
# The rest of such a report comes from queue_wait or queue_cancel.
_RUNNING = re.compile(r"^--- still running: run (\S+):", re.M)
# The element that a step given a name acted on: its uid, role and name.
_NAMED = re.compile(r'^name ".*" (?:is|fits the value of) uid=(\S+) (\S+)(?: "(.*?)")?', re.M)
_PRESSED = re.compile(r"^pressed the .*", re.M)  # what a step at a point says of each press it sent
_SNAPSHOT = re.compile(r"^## (?:Latest page snapshot|Page view)", re.M)  # a full or older print's header, then a view's
# A line of each print; an element's text may hold line breaks of its own.
_LINE = re.compile(r"\n(?=\s*(?:uid=|\(\d+ lines? left out|--- ))")
_SHORT_LINE = re.compile(r"\n(?= *(?:\d+_\d+(?:\.\.\d+)?(?:[ \n]|$)|…\d|\(and \d+ more headings\)|--- ))")
# An element's name and value are as the page has them, quotes included; a native select's value follows its name.
_ELEMENT = re.compile(r'(?:uid=)?(?P<uid>\d\S*)(?: (?P<role>[^\s"]+))?(?: "(?P<name>.*?)")?(?: = ".*?")?'
                      r'(?P<flags>(?: (?!value)[a-z]+(?:=(?:"[^"\n]*"|\d+_\d+))?)*)(?: value=".*?")?'
                      r'(?: value(?:max|min|text)="[^"\n]*")*(?: \(\d+ options?\))?', re.S)
_TYPED = ("textbox", "searchbox", "combobox", "spinbutton")


@dataclasses.dataclass(eq=False)
class Element:
    """A field, a button or a line of text of a page. on: whether it is a checkbox that is ticked."""
    role: str
    name: str
    on: bool


class Pages:
    """The pages a run had open, as its latest snapshot or step of each element left them. A page that a click loads
    does not by itself clear the one before it from the tab: a navigate_page step or a whole snapshot does.

    calls: its calls, in order.
    clicked: the elements its clicks landed on, in order, as they were before the click. A click by uid on an element
        that no snapshot showed is left out.
    """

    def __init__(self, calls: list[evidence.Call]):
        self.clicked: list[Element] = []
        self._elements: dict[tuple[str, str], Element] = {}  # by tab and uid, those of the latest snapshot last
        self.calls = calls
        for tab, step, ok, said in _steps(calls):
            # A click_at that fails as it lets go has pressed all the same.
            if ok or step["tool"] == "click_at" and _PRESSED.search(said):
                self._act(tab, step, said)
            if start := _SNAPSHOT.search(said):
                self._see(tab, start[0], said[start.end():])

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
            # An element's line in a reply of chrome-devtools-mcp or in a view, and in one of Claude in Chrome.
            names.update(re.findall(r'(?m)^\s*(?:uid=)?(\d+_\S+) [^\s"]+ "([^"\n]*)"', call.reply))
            names.update((ref, label) for label, ref in re.findall(r'"([^"\n]*)"[^"\n]*\[(ref_\d+)\]', call.reply))
            scripts += filter(None, script.findall("%s\n%s" % (call.input, call.reply)))
        return [each for each in clicked if re.match(name, each, re.I)] + scripts

    def _see(self, tab, kind, said):
        header, _, body = said.partition("\n")
        seen, modal = {}, False
        for line in (_SHORT_LINE if kind == "## Page view" else _LINE).split(body):
            found = _ELEMENT.fullmatch(line.strip())
            if found:
                flags = re.sub(r'=(?:"[^"]*"|\S+)', "", found["flags"]).split()
                modal |= found["role"] == "dialog" and "modal" in flags
                seen[tab, _uid(found["uid"])] = Element(
                    found["role"] or ("StaticText" if line.startswith(" ") else "heading"),
                    " ".join((found["name"] or "").split()),
                    found["role"] == "checkbox" and "checked" in flags)
        # A dialog such as a cookie notice hides the page under it, fields and all, and does not clear them.
        covered = modal and {each.role for each in seen.values()}.isdisjoint(_TYPED)
        if header.startswith((" (view;", " (full;", " (whole page:")) and "\n--- cut: " not in body and not covered:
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
            self._elements[key] = Element(named[2], named[3] or "", False)
        return self._elements.get(key)

    def _act(self, tab, step, said):
        tool = step["tool"]
        if tool == "navigate_page":
            self._drop(tab)
        if tool == "fill_form":
            for each in step["elements"]:
                self._set(self._elements.get((tab, _uid(each["uid"]))), each["value"])
            return
        element = self._at(tab, step, said)
        if tool in ("fill", "type", "paste", "pick", "expect", "wait"):
            self._set(element, step.get("value") or step.get("text"))
        elif tool == "click" and element:
            self._click(tab, element)
        elif tool in transcripts.PRESSES:
            for press in _PRESSED.findall(said):
                self._click(tab, self._landed(tab, press))

    def _set(self, element, value):
        if element and element.role == "checkbox":
            element.on = value == "true"

    def _click(self, tab, element):
        self.clicked.append(dataclasses.replace(element))
        box = element if element.role == "checkbox" else self._beside(tab, element)
        if box:
            box.on = not box.on

    def _beside(self, tab, text):
        """The checkbox of the same name nearest to text on its page, None when there is none."""
        uid = next((uid for (_, uid), each in self._elements.items() if each is text), None)
        if uid is None:
            return None
        page, number = _place(uid)
        boxes = {each: _place(at) for (on, at), each in self._elements.items()
                 if on == tab and each.role == "checkbox" and each.name == text.name}
        return min(boxes, key=lambda each: (boxes[each][0] != page, abs(boxes[each][1] - number)), default=None)

    def _landed(self, tab, press):
        """What a press at a point landed on, by the words of its _PRESSED line, such as `radio "Male"`."""
        landed = transcripts.LANDED.search(press)
        role, _, name = (landed.group(1) if landed else "").partition(" ")
        name = name.strip('"')
        alike = [each for (on, _), each in self._elements.items()
                 if on == tab and each.name == name and role in (each.role, "text")]
        return alike[-1] if alike else Element(role, name, False)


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
