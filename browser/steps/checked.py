"""The checked steps, pick and expect, which read the page itself, not a tool's "Successfully"; and what judges a fill
before it runs. ../queue_tools.py's STEPS_HELP says when to use which."""

import contextlib
import itertools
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
STEPS = {"pick": {"tool", "uid", "text", "search", "wait"},
         "expect": {"tool", "uid", "value", "text", "gone", "timeout"}}
HELP = ("  pick(uid: string, text: string, search?: string, wait?: number) - Choose the option whose text is exactly "
        "text in a dropdown you type into (react-select, an autocomplete) and confirm the field took it; search is "
        "typed instead when the full text lists nothing (like just the city), wait is seconds (default %g)\n"
        "  expect(uid?: string, value?: string, text?: string, gone?: string, timeout?: number) - Wait for one thing "
        "to hold and return as soon as it does, or fail if it takes too long: the element at uid holds value (a text "
        "box's text; \"true\"/\"false\" for a checkbox, radio, or aria-pressed/aria-checked element; option text for a "
        "select; the choice a dropdown shows; any other element's whole text, or if it holds an input, that input's "
        "value), text is on the page, or gone, once on the page, is off it (text read from snapshots). timeout, in "
        "seconds, waits longer: only for work you have seen still going" % PICK_WAIT)
SPLIT = ("text that runs across elements (a word in bold, or a view's uid=5_1..25 run of words) sits on separate "
         "snapshot lines and never matches")
# How take_snapshot fails when a node or frame it is reading leaves the page midway.
SWAPPED = re.compile(r"Node with given id does not belong to the document|Cannot find context with specified id")
SHOWN_OPTIONS = 12
# Each date type's role on its snapshot line, and the form its value takes.
DATES = {"date": ("Date", "YYYY-MM-DD, like 1957-08-01"), "time": ("InputTime", "HH:MM on a 24-hour clock, like 14:30"),
         "datetime-local": ("DateTime", "YYYY-MM-DDTHH:MM, like 1957-08-01T14:30"),
         "month": ("DateTime", "YYYY-MM, like 1957-08"), "week": ("DateTime", "YYYY-Www, like 1957-W31")}
# An option line ends with value="<its name>" (chrome-devtools-mcp sets it), which is what bounds a name that
# holds quotes; a line without one falls back to the first quote followed by an attribute-like word.
OPTION = re.compile(r'uid=(\S+) option "(.*)" .*value="\2"(?: \[selected in the DevTools Elements panel\])?$')
OPTION_LOOSE = re.compile(r'uid=(\S+) option "(.*?)"(?= [a-zA-Z-]+(?:=| |$)|$)')
OPTIONS_HOLDER = re.compile(r"uid=[^ ]* (listbox|combobox)(?: |$)")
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


def script(devtools, page_id, function, *uids):
    # An empty dialogAction answers no dialog.
    return devtools.text("evaluate_script", {"pageId": page_id, "function": function, "args": list(uids),
                                             "dialogAction": "", "waitForStableDom": False})


def _read(devtools, page_id, uid):
    answer = script(devtools, page_id, READ_JS, uid)
    read = returned(answer)
    if not isinstance(read, dict):
        raise cdp.CdpError("could not read element %s: %s" % (uid, answer.strip()[:200]))
    shown = read.get("value") or ""
    return read.get("kind"), shown, [shown, *read.get("parts", [])]


def _options(snapshot):
    found, holders = [], []
    for line in snapshot.splitlines():
        text, depth = line.strip(), len(line) - len(line.lstrip(" "))
        holders = [holder for holder in holders if holder[0] < depth]
        option = OPTION.match(text) or OPTION_LOOSE.match(text)
        if option and holders and holders[-1][1] == "listbox":  # a native select's sit under its combobox instead
            found.append(option.groups())
        holder = OPTIONS_HOLDER.match(text)
        if holder:
            holders.append((depth, holder.group(1)))
    return found


def _listed(devtools, page_id):
    return _options(devtools.text("take_snapshot", {"pageId": page_id, "verbose": True}))


def _polls(seconds):
    deadline = time.monotonic() + seconds
    while True:
        yield
        if time.monotonic() > deadline:
            return
        time.sleep(POLL)


def problem(step):
    return _pick_problem(step) if step["tool"] == "pick" else _expect_problem(step)


def _pick_problem(step):
    wait, most = step.get("wait", PICK_WAIT), WAIT_MOST / 1000
    wrong = _text_problem(step, ("uid", "text"), ("search",))
    if wrong:
        return wrong
    if type(wait) not in (int, float) or not 0 < wait <= most:
        return "pick's wait must be a number of seconds above 0, up to %g" % most
    return None


def _expect_problem(step):
    seconds, most = step.get("timeout", SETTLE), WAIT_MOST / 1000
    if sum(key in step for key in ("value", "text", "gone")) != 1:
        return "expect takes exactly one of value (with uid), text or gone"
    if ("uid" in step) != ("value" in step):
        return "expect's uid and value go together: the element's uid, and what it should hold"
    wrong = _text_problem(step, (), ("uid", "value", "text", "gone"))
    if wrong:
        return wrong
    if type(seconds) not in (int, float) or not seconds > 0:
        return "expect's timeout must be a number of seconds above 0, up to %g" % most
    if seconds > most:
        as_ms = "; for %g ms give %g" % (seconds, seconds / 1000) if 1000 <= seconds <= WAIT_MOST else ""
        return "expect's timeout is seconds, most %g%s" % (most, as_ms)
    return None


def _text_problem(step, needed, optional):
    for key in (*needed, *optional):
        if key in needed or key in step:
            if not isinstance(step.get(key), str) or not step[key]:
                said = "%s needs %s, as a non-empty string" if key in needed else "%s's %s must be a non-empty string"
                return said % (step["tool"], key)
    return None


def pick(devtools, page_id, step):
    uid, text, search = step["uid"], step["text"], step.get("search", step["text"])
    kind, before, _ = _read(devtools, page_id, uid)
    if kind == "select":
        # Typing into a native select jumps its choice to whatever option the letters start.
        raise cdp.CdpError("element %s is a native select, so nothing was typed; fill it with an option's exact text "
                           "(take_snapshot under its uid lists them)" % uid)
    # Options already on the page belong to something else, like a <select multiple> holding the same words.
    elsewhere = {option for option, _ in _listed(devtools, page_id)}
    script(devtools, page_id, CENTER_JS, uid)
    devtools.text("click", {"pageId": page_id, "uid": uid})
    _clear(devtools, page_id, uid)
    devtools.text("type_text", {"pageId": page_id, "text": search})
    try:
        option, offered = _option(devtools, page_id, text, search, elsewhere, step.get("wait", PICK_WAIT))
        devtools.text("click", {"pageId": page_id, "uid": option})
        took = _took(devtools, page_id, uid, text, search, option, offered, before)
        return "picked %s; %s" % (json.dumps(text), took)
    except cdp.CdpError as exc:
        # Typed text left in the box would read back as an answer that was never chosen.
        with contextlib.suppress(cdp.CdpError):
            _clear(devtools, page_id, uid)
            devtools.text("press_key", {"pageId": page_id, "key": "Escape"})
        raise cdp.CdpError("%s; the text box was emptied" % exc)


def _option(devtools, page_id, text, search, elsewhere, wait):
    options = []
    for _ in _polls(wait):
        options = [option for option in _listed(devtools, page_id) if option[0] not in elsewhere]
        for uid, name in options:
            if name == text:
                return uid, {name for _, name in options}
    raise cdp.CdpError("no option is exactly %s after %gs; typing %s showed %s" % (
        json.dumps(text), wait, json.dumps(search), ", ".join(json.dumps(name) for _, name in options[:SHOWN_OPTIONS])
        or "no options; if a shorter search lists nothing either, the field is not a dropdown to pick in, so fill it"))


def _took(devtools, page_id, uid, text, search, option, offered, before):
    def still_listed():
        return option in {listed for listed, _ in _listed(devtools, page_id)}

    kind, shown, echo = None, "", False
    for _ in _polls(SETTLE):
        kind, shown, held = _read(devtools, page_id, uid)
        echo = kind == "value" and shown == search
        # A text box holding only what was typed proves nothing until the option it matched is gone.
        if text in held and not (echo and still_listed()):
            return "the field holds %s" % json.dumps(shown)
    listed, same = echo and still_listed(), shown == before
    if kind == "shown" and shown:
        # Some widgets show a short form of the choice, like Greenhouse's phone country showing "+1".
        if not same:
            return "the field now shows %s" % json.dumps(shown)
        raise cdp.CdpError("the field shows %s, as it did before this pick, so the pick cannot be confirmed; if that "
                           "is the short form of %s, the field already held it" % (json.dumps(shown), json.dumps(text)))
    again = kind == "value" and shown and same and not echo
    # Some text boxes take a short form of the choice, like a time list's "10:30am" for "10:30am (30 mins)". A click
    # that missed but closed the list passes too; the report names what the box holds. Another option's text, or what
    # the box held before the pick and put back, is no short form.
    if kind == "value" and shown and shown in text and shown not in offered and not listed and not again:
        return "the field holds %s" % json.dumps(shown)
    raise cdp.CdpError("expected %s, but the field holds %s (read as %s%s%s)%s" % (
        json.dumps(text), json.dumps(shown), kind, "; that is only what was typed" if echo else "",
        ", and the option list is still open" if listed else "",
        "; it held that before this pick, so the pick cannot be confirmed" if again else ""))


def _clear(devtools, page_id, uid):
    # The script only selects the text: a real Backspace is input the page trusts.
    if returned(script(devtools, page_id, CLEAR_JS, uid)):
        devtools.text("press_key", {"pageId": page_id, "key": "Backspace"})


def expect(devtools, page_id, step):
    seconds, value = step.get("timeout", SETTLE), step.get("value")
    if value is None:
        return _shows(devtools, page_id, step.get("text") or step["gone"], "gone" in step, seconds)
    kind, shown = None, ""
    for _ in _polls(seconds):
        kind, shown, held = _read(devtools, page_id, step["uid"])
        if value in held:
            return "the field holds %s" % json.dumps(shown)
    raise cdp.CdpError("expected %s, but the field holds %s (read as %s)"
                       % (json.dumps(value), json.dumps(shown), kind))


def snapshots(devtools, page_id, seconds):
    began = time.monotonic()
    while True:
        try:
            snapshot = devtools.text("take_snapshot", {"pageId": page_id})
            took = time.monotonic() - began
            yield took, snapshot
        except cdp.CdpError as exc:
            took = time.monotonic() - began
            if took > seconds or not SWAPPED.search(str(exc)):
                raise
        if took > seconds:
            return
        time.sleep(POLL)


def _shows(devtools, page_id, text, goes, seconds):
    said, patience, seen = json.dumps(text), min(SETTLE, seconds), False
    # From snapshots, not a script, so text and gone see every frame and no hidden text.
    for took, snapshot in snapshots(devtools, page_id, seconds):
        there = text in NOT_TEXT.sub("", snapshot)
        if there and not goes:
            return "%s is on the page, after %.1fs" % (said, took)
        if seen and not there:
            return "%s is off the page, after %.1fs" % (said, took)
        if goes and not there and took >= patience:
            raise cdp.CdpError("%s did not show on the page in expect's first %gs, so its going proves nothing; %s"
                               % (said, patience, SPLIT))
        seen = there
    if goes:
        raise cdp.CdpError("%s is still on the page after %gs" % (said, seconds))
    raise cdp.CdpError("%s is not on the page after %gs; %s" % (said, seconds, SPLIT))


def _unfillable(found, uid, value):
    kind, form, given = found.get("kind"), found.get("type", ""), json.dumps(value)
    line, like = DATES.get(form, ("", ""))
    if found.get("disabled"):
        return "element %s is disabled" % uid
    if kind == "datepart":
        return ("element %s is one part of the %s field on the %s line above it (fill that line, with its whole value "
                "as %s)" % (uid, form, line, like))
    if found.get("readonly"):
        return "element %s is read-only, and fill would empty it" % uid
    if kind == "toggle" and value not in ("true", "false"):
        return 'element %s is a checkbox, radio or switch, which fill sets with "true" or "false"' % uid
    if kind == "date" and not found.get("takes"):
        return ("element %s is a %s field, which Chrome leaves empty given %s; it takes only a real one as %s"
                % (uid, form, given, like))
    if kind == "select" and value not in found.get("options", []):
        return "no option of the select %s is exactly %s (take_snapshot under %s lists them)" % (uid, given, uid)
    return None


class Fills:
    def __init__(self, devtools, page_id, steps):
        self.devtools, self.page_id, self.steps = devtools, page_id, steps
        self.reads = {}

    def refused(self, number, uid):
        value = self.steps[number - 1]["value"]
        if number == 1 or not _uid_fill(self.steps[number - 2]):
            fills = list(itertools.takewhile(_uid_fill, self.steps[number - 1:]))
            # One read for the run: four text boxes took 0.9s, against 1.8s with a read and a 0.1s pause per fill. A box
            # the page makes read-only or disabled after it, by an earlier fill or work of its own, is still filled.
            self.reads = dict(enumerate(self._row(fills), number)) if fills[1:] else {}
        read = self.reads.get(number)
        # An earlier read that refuses is taken again now.
        if not read or _unfillable(read, uid, value):
            read = self._read("(el) => (%s)(el, %s)", value, [uid])[0]
        # chrome-devtools-mcp's own fill empties a read-only box, or a date it cannot parse, and reports success; it
        # fails a disabled box or a date's part only after 5s, and a toggle or select given a wrong value without saying
        # why.
        why = _unfillable(read, uid, value)
        return "%s, so nothing was filled" % why if why else None

    def _row(self, fills):
        found = self._read("(...els) => els.map((el, at) => (%s)(el, %s[at]))",
                           [fill["value"] for fill in fills], [fill["uid"] for fill in fills])
        # A select, toggle, date or other input is what most often locks or unlocks the fields after it, so each fill
        # after one reads its own element. The first read is as fresh as its own would be, whatever it reads.
        boxes = list(itertools.takewhile(lambda read: read.get("kind") == "box", found))
        return (boxes or found[:1]) if len(found) == len(fills) else []

    def _read(self, function, value, uids):
        try:
            found = returned(script(self.devtools, self.page_id, function % (FILL_JS, json.dumps(value)), *uids))
        except cdp.CdpError:
            found = None  # fill itself says what is wrong, like an unknown uid or an open dialog
        return [read if isinstance(read, dict) else {} for read in (found if isinstance(found, list) else [found])]


def _uid_fill(step):
    return step["tool"] == "fill" and "uid" in step  # one given name has its uid found only at its turn


def run(devtools, page_id, step):
    return (pick if step["tool"] == "pick" else expect)(devtools, page_id, step)
