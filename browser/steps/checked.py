"""The checked steps, pick and expect, which read the page itself, not a tool's "Successfully"; and what judges a fill
before it runs. ../queue_tools.py's STEPS_HELP says when to use which."""

import json
import re
import time

from ..chrome import cdp
from . import view
from ..tabs.worker import returned

PICK_WAIT = 8.0
POLL = 0.4
# Seconds: on real sites, 99.6% of click, typing and key steps had no late effect after the step's own wait ended, or
# one that landed within 5 s of that end.
SETTLE = 5.0
WAIT_MOST = 45000  # ms
SPLIT = ("text that runs across elements (a word in bold, or a view's uid=5_1..25 run of words) sits on separate "
         "snapshot lines and never matches")
# How take_snapshot fails when a node or frame it is reading leaves the page midway.
SWAPPED = re.compile(r"Node with given id does not belong to the document|Cannot find context with specified id")
SHOWN_OPTIONS = 12
DATE_VALUES = {"date": "YYYY-MM-DD, like 1957-08-01", "time": "HH:MM on a 24-hour clock, like 14:30",
               "datetime-local": "YYYY-MM-DDTHH:MM, like 1957-08-01T14:30", "month": "YYYY-MM, like 1957-08",
               "week": "YYYY-Www, like 1957-W31"}
DATE_ROLE = {"date": "Date", "time": "InputTime", "datetime-local": "DateTime", "month": "DateTime",
             "week": "DateTime"}  # the role on each type's snapshot line
# An option line ends with value="<its name>" (chrome-devtools-mcp sets it), which is what bounds a name that
# holds quotes; a line without one falls back to the first quote followed by an attribute-like word.
OPTION = re.compile(r'uid=(\S+) option "(.*)" .*value="\2"(?: \[selected in the DevTools Elements panel\])?$')
OPTION_LOOSE = re.compile(r'uid=(\S+) option "(.*?)"(?= [a-zA-Z-]+(?:=| |$)|$)')
# Parts of a snapshot reply that are not page text: its header, each line's uid and role, urls, and every attribute but
# description, value and valuetext, each only in the run of attributes that ends a node's line, so a name or value
# holding "required details" keeps its words.
NOT_TEXT = re.compile(r'^## Latest page snapshot$|^ *uid=\S+ \S+| url="[^"]*"| (?!description=|value=|valuetext=)'
                      r'(?:%s)(?:="[^"\n]*")?(?=(?: (?:%s)(?:="[^"\n]*")?)*'
                      r'(?: \[selected in the DevTools Elements panel\])?(?:\n(?= *uid=|\n|## )|\n?\Z))'
                      % (view.ATTRIBUTES, view.ATTRIBUTES), re.M)

# A widget that shows its choice beside its text box (react-select) is read by its outermost wrapper, up to four levels
# up, that holds no other field.
READ_JS = r"""(el) => {
  const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const type = (el.type || '').toLowerCase();
  if (type === 'checkbox' || type === 'radio') return {kind: 'checked', value: String(el.checked)};
  for (const attr of ['aria-pressed', 'aria-checked']) {
    if (el.hasAttribute(attr)) return {kind: attr, value: el.getAttribute(attr)};
  }
  if (el.tagName === 'SELECT') return {kind: 'select', value: clean(el.selectedOptions[0] && el.selectedOptions[0].text)};
  if (el.isContentEditable) return {kind: 'text', value: clean(el.innerText)};
  const input = el.matches('input, textarea') ? el : el.querySelector('input, textarea');
  const combo = el.matches('[role=combobox]') || !!(input && input.matches('[role=combobox]'));
  if (input && (input.value || !combo)) return {kind: 'value', value: input.value};
  if (!combo) return {kind: 'text', value: clean(el.innerText)};
  let box = el;
  for (let up = 0; up < 4 && box.parentElement; up++) {
    const parent = box.parentElement;
    const fields = parent.querySelectorAll('input:not([type=hidden]), select, textarea, [role=combobox]');
    if ([...fields].some(f => f !== el && f !== input && !el.contains(f))) break;
    box = parent;
  }
  const copy = box.cloneNode(true);
  copy.querySelectorAll('[role=listbox], [role=option], input, textarea, label').forEach(n => n.remove());
  // Each element's own whole text, so a value matches one piece of what is shown, not any substring of it.
  const parts = [copy, ...copy.querySelectorAll('*')].map(n => clean(n.textContent)).filter(Boolean);
  return {kind: 'shown', value: clean(copy.textContent), parts};
}"""

# chrome-devtools-mcp's click scrolls an element into view only when none of it is inside the window, so a field under a
# bar pinned to the window's bottom edge would give the bar the click, and open its list under the bar too.
CENTER_JS = "(el) => { el.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'}); }"

CLEAR_JS = r"""(el) => {
  const input = el.matches('input, textarea') ? el : el.querySelector('input, textarea');
  if (!input) return 0;
  input.focus();
  input.select();
  return input.value.length;
}"""

# A dropdown's option labels are its options' accessible names, which chrome-devtools-mcp matches exactly; a
# <select multiple> matches by value.
FILL_JS = r"""(el, value) => {
  const dates = ['date', 'time', 'datetime-local', 'month', 'week'];
  const host = el.getRootNode().host;  // a date or time input's parts sit in its own shadow root
  if (host && host.tagName === 'INPUT' && dates.includes(host.type)) {
    return {kind: 'datepart', type: host.type, disabled: host.matches(':disabled')};
  }
  if (el.tagName === 'INPUT' && dates.includes(el.type)) {
    const copy = document.createElement('input');  // Chrome's own parser: a value it will not take leaves it empty
    copy.type = el.type;
    copy.value = value;
    return {kind: 'date', type: el.type, disabled: el.disabled, readonly: el.readOnly, takes: !value || copy.value !== ''};
  }
  if (el.tagName === 'SELECT' && !el.multiple && el.size <= 1) {
    return {kind: 'select', disabled: el.disabled, options: [...el.options].map(o => o.label)};
  }
  const toggle = ['checkbox', 'radio'].includes((el.type || '').toLowerCase())
    || ['checkbox', 'radio', 'switch'].includes(el.getAttribute('role'));
  // A box takes typed text: puppeteer's own typeable inputs, a textarea or contenteditable, and no dropdown's role.
  const typed = ['text', 'url', 'tel', 'search', 'password', 'number', 'email'];
  const box = !['combobox', 'listbox'].includes(el.getAttribute('role'))
    && (el.tagName === 'TEXTAREA' || el.isContentEditable || (el.tagName === 'INPUT' && typed.includes(el.type)));
  return {kind: toggle ? 'toggle' : box ? 'box' : 'other', disabled: !!el.disabled, readonly: !toggle && !!el.readOnly};
}"""


class CheckFailed(Exception):
    pass


def _script(devtools, page_id, function, uid):
    # An empty dialogAction answers no dialog.
    return devtools.text("evaluate_script", {"pageId": page_id, "function": function, "args": [uid],
                                             "dialogAction": "", "waitForStableDom": False})


def _read(devtools, page_id, uid):
    answer = _script(devtools, page_id, READ_JS, uid)
    value = returned(answer)
    if not isinstance(value, dict):
        raise CheckFailed("could not read element %s: %s" % (uid, answer.strip()[:200]))
    return value


def _options(snapshot):
    found, parents = [], []
    for line in snapshot.splitlines():
        depth = len(line) - len(line.lstrip(" "))
        while parents and parents[-1][0] >= depth:
            parents.pop()
        node = OPTION.match(line.strip()) or OPTION_LOOSE.match(line.strip())
        owner = next((role for _, role in reversed(parents) if role in ("listbox", "combobox")), None)
        if node and owner == "listbox":  # a native select's options sit under its combobox instead
            found.append((node.group(1), node.group(2)))
        role = line.strip().split(" ")[1] if line.strip().startswith("uid=") and " " in line.strip() else ""
        parents.append((depth, role))
    return found


def _listed(devtools, page_id):
    return _options(devtools.text("take_snapshot", {"pageId": page_id, "verbose": True}))


def _holds(read, value):
    return read.get("value") == value or (read.get("kind") == "shown" and value in read.get("parts", []))


def problem(step):
    tool = step["tool"]
    extra = set(step) - KEYS[tool]
    if extra:
        return "%s does not take %s" % (tool, ", ".join(sorted(extra)))
    if tool == "expect":
        return _expect_problem(step)
    for key in ("uid", "text"):
        if not isinstance(step.get(key), str) or not step[key]:
            return "pick needs %s, as a non-empty string" % key
    if "search" in step and (not isinstance(step["search"], str) or not step["search"]):
        return "pick's search must be a non-empty string"
    wait = step.get("wait", PICK_WAIT)
    if isinstance(wait, bool) or not isinstance(wait, (int, float)) or not 0 < wait <= WAIT_MOST / 1000:
        return "pick's wait must be a number of seconds above 0, up to %g" % (WAIT_MOST / 1000)
    return None


def _expect_problem(step):
    if sum(key in step for key in ("value", "text", "gone")) != 1:
        return "expect takes exactly one of value (with uid), text or gone"
    if ("uid" in step) != ("value" in step):
        return "expect's uid and value go together: the element's uid, and what it should hold"
    for key in ("uid", "value", "text", "gone"):
        if key in step and (not isinstance(step[key], str) or not step[key]):
            return "expect's %s must be a non-empty string" % key
    timeout, most = step.get("timeout", SETTLE), WAIT_MOST / 1000
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not timeout > 0:
        return "expect's timeout must be a number of seconds above 0, up to %g" % most
    if timeout > most:
        as_ms = "; for %g ms give %g" % (timeout, timeout / 1000) if 1000 <= timeout <= WAIT_MOST else ""
        return "expect's timeout is seconds, most %g%s" % (most, as_ms)
    return None


def pick(devtools, page_id, step):
    uid, text = step["uid"], step["text"]
    search = step.get("search", text)
    before = _read(devtools, page_id, uid)
    if before.get("kind") == "select":
        # Typing into a native select jumps its choice to whatever option the letters start.
        raise CheckFailed("element %s is a native select, so nothing was typed; fill it with an option's exact text "
                          "(take_snapshot under its uid lists them)" % uid)
    # Options already on the page belong to something else, like a <select multiple> holding the same words.
    elsewhere = {option_uid for option_uid, _ in _listed(devtools, page_id)}
    _script(devtools, page_id, CENTER_JS, uid)
    devtools.text("click", {"pageId": page_id, "uid": uid})
    _clear(devtools, page_id, uid)
    devtools.text("type_text", {"pageId": page_id, "text": search})
    try:
        option, offered = _option(devtools, page_id, text, search, elsewhere, step.get("wait", PICK_WAIT))
        devtools.text("click", {"pageId": page_id, "uid": option})
        took = _took(devtools, page_id, uid, text, search, option, offered, before)
        return "picked %s; %s" % (json.dumps(text), took)
    except (CheckFailed, cdp.CdpError) as exc:
        # Typed text left in the box would read back as an answer that was never chosen.
        try:
            _clear(devtools, page_id, uid)
            devtools.text("press_key", {"pageId": page_id, "key": "Escape"})
        except cdp.CdpError:
            pass
        raise CheckFailed("%s; the text box was emptied" % exc)


def _option(devtools, page_id, text, search, elsewhere, wait):
    deadline = time.monotonic() + wait
    while True:
        options = [option for option in _listed(devtools, page_id) if option[0] not in elsewhere]
        hit = [option_uid for option_uid, option_text in options if option_text == text]
        if hit:
            return hit[0], {option_text for _, option_text in options}
        if time.monotonic() > deadline:
            shown = ", ".join(json.dumps(option_text) for _, option_text in options[:SHOWN_OPTIONS]) or "no options"
            raise CheckFailed("no option is exactly %s after %gs; typing %s showed %s%s"
                              % (json.dumps(text), wait, json.dumps(search), shown,
                                 "" if options else "; if a shorter search lists nothing either, the field is not "
                                                    "a dropdown to pick in, so fill it"))
        time.sleep(POLL)


def _took(devtools, page_id, uid, text, search, option, offered, before):
    deadline = time.monotonic() + SETTLE

    def still_listed():
        return option in {u for u, _ in _listed(devtools, page_id)}

    while True:
        read = _read(devtools, page_id, uid)
        shown = read.get("value") or ""
        echo = read.get("kind") == "value" and shown == search
        # A text box holding only what was typed proves nothing until the option it matched is gone.
        if _holds(read, text) and not (echo and still_listed()):
            return "the field holds %s" % json.dumps(shown)
        if time.monotonic() > deadline:
            break
        time.sleep(POLL)
    listed = echo and still_listed()
    # Some text boxes take a short form of the choice, like a time list's "10:30am" for "10:30am (30 mins)". A click
    # that missed but closed the list passes too; the report names what the box holds. Another option's text, or what
    # the box held before the pick and put back, is no short form.
    short = shown in text and shown not in offered and (echo or shown != before.get("value"))
    if read.get("kind") == "value" and shown and short and not listed:
        return "the field holds %s" % json.dumps(shown)
    if read.get("kind") == "shown" and shown:
        # Some widgets show a short form of the choice, like Greenhouse's phone country showing "+1".
        if shown != before.get("value"):
            return "the field now shows %s" % json.dumps(shown)
        raise CheckFailed("the field shows %s, as it did before this pick, so the pick cannot be confirmed; if that "
                          "is the short form of %s, the field already held it" % (json.dumps(shown), json.dumps(text)))
    again = read.get("kind") == "value" and shown and shown == before.get("value") and not echo
    raise CheckFailed("expected %s, but the field holds %s (read as %s%s%s)%s" % (
        json.dumps(text), json.dumps(shown), read.get("kind"), "; that is only what was typed" if echo else "",
        ", and the option list is still open" if listed else "",
        "; it held that before this pick, so the pick cannot be confirmed" if again else ""))


def _clear(devtools, page_id, uid):
    # The script only selects the text: a real Backspace is input the page trusts.
    left = returned(_script(devtools, page_id, CLEAR_JS, uid))
    if left:
        devtools.text("press_key", {"pageId": page_id, "key": "Backspace"})


def expect(devtools, page_id, step):
    seconds = step.get("timeout", SETTLE)
    if "value" in step:
        return _until_holds(devtools, page_id, step["uid"], step["value"], seconds)
    # From snapshots, not a script, so text and gone see every frame and no hidden text.
    if "text" in step:
        return _shown(devtools, page_id, step["text"], seconds)
    return _gone(devtools, page_id, step["gone"], seconds)


def _until_holds(devtools, page_id, uid, value, seconds):
    deadline = time.monotonic() + seconds
    while True:
        read = _read(devtools, page_id, uid)
        if _holds(read, value):
            return "the field holds %s" % json.dumps(read.get("value"))
        if time.monotonic() > deadline:
            raise CheckFailed("expected %s, but the field holds %s (read as %s)"
                              % (json.dumps(value), json.dumps(read.get("value") or ""), read.get("kind")))
        time.sleep(POLL)


def fill_refused(devtools, page_id, step, read=None):
    # An earlier read that refuses is taken again now.
    if read is not None and not _unfillable(read, step["uid"], step["value"]):
        return None
    try:
        found = returned(_script(devtools, page_id, "(el) => (%s)(el, %s)" % (FILL_JS, json.dumps(step["value"])),
                                 step["uid"]))
    except cdp.CdpError:
        return None  # fill itself says what is wrong, like an unknown uid or an open dialog
    # chrome-devtools-mcp's own fill empties a read-only box, or a date it cannot parse, and reports success; it fails a
    # disabled box or a date's part only after 5s, and a toggle or select given a wrong value without saying why.
    why = _unfillable(found, step["uid"], step["value"])
    return "%s, so nothing was filled" % why if why else None


def _read_fills(devtools, page_id, steps):
    function = "(...els) => els.map((el, at) => (%s)(el, %s[at]))" % (FILL_JS, json.dumps([s["value"] for s in steps]))
    try:
        found = returned(devtools.text("evaluate_script", {"pageId": page_id, "function": function,
                                                           "args": [step["uid"] for step in steps],
                                                           "dialogAction": "", "waitForStableDom": False}))
    except cdp.CdpError:
        return None
    return found if isinstance(found, list) and len(found) == len(steps) else None


def _unfillable(found, uid, value):
    if not isinstance(found, dict):
        return None
    if found.get("disabled"):
        return "element %s is disabled" % uid
    if found.get("kind") == "datepart":
        return ("element %s is one part of the %s field on the %s line above it (fill that line, with its whole value "
                "as %s)" % (uid, found["type"], DATE_ROLE[found["type"]], DATE_VALUES[found["type"]]))
    if found.get("readonly"):
        return "element %s is read-only, and fill would empty it" % uid
    if found.get("kind") == "toggle" and value not in ("true", "false"):
        return 'element %s is a checkbox, radio or switch, which fill sets with "true" or "false"' % uid
    if found.get("kind") == "date" and not found.get("takes"):
        return "element %s is a %s field, which Chrome leaves empty given %s; it takes only a real one as %s" % (
            uid, found["type"], json.dumps(value), DATE_VALUES[found["type"]])
    if found.get("kind") == "select" and value not in found.get("options", []):
        return "no option of the select %s is exactly %s (take_snapshot under %s lists them)" % (
            uid, json.dumps(value), uid)
    return None


class Fills:
    def __init__(self, devtools, page_id, steps):
        self.devtools, self.page_id, self.steps = devtools, page_id, steps
        self.reads = {}

    def read(self, number):
        if "uid" not in self.steps[number - 1]:
            return None  # one given name: its uid is found only at its turn
        if number == 1 or not _uid_fill(self.steps[number - 2]):
            run = [number]
            while run[-1] < len(self.steps) and _uid_fill(self.steps[run[-1]]):
                run.append(run[-1] + 1)
            fills = [self.steps[at - 1] for at in run]
            # One read for the run: four text boxes took 0.9s, against 1.8s with a read and a 0.1s pause per fill. A box
            # the page makes read-only or disabled after it, by an earlier fill or work of its own, is still filled.
            found = _read_fills(self.devtools, self.page_id, fills) if run[1:] else None
            self.reads = {}
            for at, read in zip(run, found or []):
                if isinstance(read, dict) and (at == number or read.get("kind") == "box"):
                    self.reads[at] = read  # the run's first read is as fresh as its own would be, whatever it reads
                # A select, toggle, date or other input is what most often locks or unlocks the fields after it, so each
                # fill after one reads its own element.
                if not isinstance(read, dict) or read.get("kind") != "box":
                    break
        return self.reads.pop(number, None)


def _uid_fill(step):
    return step["tool"] == "fill" and "uid" in step


def snapshots(devtools, page_id, seconds):
    began = time.monotonic()
    while True:
        try:
            snapshot = devtools.text("take_snapshot", {"pageId": page_id})
        except cdp.CdpError as exc:
            if not SWAPPED.search(str(exc)) or time.monotonic() - began > seconds:
                raise
            time.sleep(POLL)
            continue
        took = time.monotonic() - began
        yield took, snapshot
        if took > seconds:
            return
        time.sleep(POLL)


def _shown(devtools, page_id, text, seconds):
    for took, snapshot in snapshots(devtools, page_id, seconds):
        if text in NOT_TEXT.sub("", snapshot):
            return "%s is on the page, after %.1fs" % (json.dumps(text), took)
    raise CheckFailed("%s is not on the page after %gs; %s" % (json.dumps(text), seconds, SPLIT))


def _gone(devtools, page_id, text, seconds):
    seen = False
    for took, snapshot in snapshots(devtools, page_id, seconds):
        if text in NOT_TEXT.sub("", snapshot):
            seen = True
        elif seen:
            return "%s is off the page, after %.1fs" % (json.dumps(text), took)
        elif took >= min(SETTLE, seconds):
            raise CheckFailed("%s did not show on the page in expect's first %gs, so its going proves nothing; %s"
                              % (json.dumps(text), min(SETTLE, seconds), SPLIT))
    raise CheckFailed("%s is still on the page after %gs" % (json.dumps(text), seconds))


STEPS = {"pick": pick, "expect": expect}
KEYS = {"pick": {"tool", "uid", "text", "search", "wait"},
        "expect": {"tool", "uid", "value", "text", "gone", "timeout"}}


def describe():
    return "\n".join([
        "  pick(uid: string, text: string, search?: string, wait?: number) - Choose the option whose text is "
        "exactly text in a dropdown you type into (react-select, an autocomplete) and confirm the field took it; "
        "search is typed instead when the full text lists nothing (like just the city), wait is seconds (default %g)"
        % PICK_WAIT,
        "  expect(uid?: string, value?: string, text?: string, gone?: string, timeout?: number) - Wait for one thing "
        "to hold and return as soon as it does, or fail if it takes too long: the element at uid holds value (a text "
        "box's text; \"true\"/\"false\" for a checkbox, radio, or aria-pressed/aria-checked element; option text for a "
        "select; the choice a dropdown shows; any other element's whole text, or if it holds an input, that input's "
        "value), text is on the page, or gone, once on "
        "the page, is off it (text read from snapshots). timeout, in seconds, waits longer: only for work you have "
        "seen still going",
    ])


def run(devtools, page_id, step):
    try:
        return STEPS[step["tool"]](devtools, page_id, step), False
    except (CheckFailed, cdp.CdpError) as exc:
        return str(exc), True
