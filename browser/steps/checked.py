"""The queue's checked steps, pick, expect, type and paste: they read the page, not a tool's "Successfully" (all but a
paste without a uid); fill_refused, which judges each element by a read of it before a fill; read_fills, which reads a
run of fills' elements in one call; and snapshots, one after another, which expect reads for text and a step given
name searches.

tools.STEPS_HELP says when to use which.
"""

import json
import re
import time

from .. import system
from ..chrome import cdp
from ..tabs.worker import returned
from ..protocol.ws import WebSocketError

PICK_WAIT = 8.0
POLL = 0.4
# Seconds expect waits for its condition unless given a timeout, its gone for its text to show, and a pick for its
# field's new value: on real sites, 99.6% of click, typing and key steps had no late effect after the step's own wait
# ended, or one that landed within 5 s of that end (../../experiments/findings/wait-design1.md).
SETTLE = 5.0
WAIT_MOST = 45000  # ms, the longest a step may wait (expect's or a chrome-devtools-mcp tool's timeout, pick's wait)
# Why text the page shows can fail to match: expect reads it from snapshots, line by line.
SPLIT = ("text that runs across elements (a word in bold, or a view's uid=5_1..25 run of words) sits on separate "
         "snapshot lines and never matches")
# How take_snapshot fails when a node or frame it is reading leaves the page midway, as when the page swaps its content.
SWAPPED = re.compile(r"Node with given id does not belong to the document|Cannot find context with specified id")
SHOWN_OPTIONS = 12
# How each date or time input type takes its value, in words for fill's refusal; FILL_JS asks Chrome's own parser
# whether it takes one.
DATE_VALUES = {"date": "YYYY-MM-DD, like 1957-08-01", "time": "HH:MM on a 24-hour clock, like 14:30",
               "datetime-local": "YYYY-MM-DDTHH:MM, like 1957-08-01T14:30", "month": "YYYY-MM, like 1957-08",
               "week": "YYYY-Www, like 1957-W31"}
DATE_ROLE = {"date": "Date", "time": "InputTime", "datetime-local": "DateTime", "month": "DateTime",
             "week": "DateTime"}  # the role of each type's snapshot line
# An option line ends with value="<its name>" (chrome-devtools-mcp sets it), which is what bounds a name that
# holds quotes; a line without one falls back to the first quote followed by an attribute-like word.
OPTION = re.compile(r'uid=(\S+) option "(.*)" .*value="\2"(?: \[selected in the DevTools Elements panel\])?$')
OPTION_LOOSE = re.compile(r'uid=(\S+) option "(.*?)"(?= [a-zA-Z-]+(?:=| |$)|$)')
# Every attribute a snapshot line can carry: puppeteer's accessibility properties, and chrome-devtools-mcp's
# -able forms of four of them.
ATTRIBUTES = ("atomic|autocomplete|busy|checked|description|details|disableable|disabled|errormessage|expandable|"
              "expanded|focusable|focused|haspopup|invalid|keyshortcuts|level|live|modal|multiline|multiselectable|"
              "orientation|pressed|readonly|relevant|required|roledescription|selectable|selected|url|value|valuemax|"
              "valuemin|valuetext")
# Parts of a snapshot reply that are not page text: its header, each line's uid and role, urls, and every attribute
# but description, value and valuetext (level="1", haspopup="menu", required), each only in the run of attributes
# that ends a node's line, so a name or value holding "required details" keeps its words.
NOT_TEXT = re.compile(r'^## Latest page snapshot$|^ *uid=\S+ \S+| url="[^"]*"| (?!description=|value=|valuetext=)'
                      r'(?:%s)(?:="[^"\n]*")?(?=(?: (?:%s)(?:="[^"\n]*")?)*'
                      r'(?: \[selected in the DevTools Elements panel\])?(?:\n(?= *uid=|\n|## )|\n?\Z))'
                      % (ATTRIBUTES, ATTRIBUTES), re.M)

# The field's own value, or for a widget that shows its choice beside its text box (react-select), the text
# of the outermost wrapper, up to four levels up, that holds no other field, less any option list and label.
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
# bar pinned to the window's bottom edge gives the bar the click, and its list opens under the bar too. pick centers the
# field first.
CENTER_JS = "(el) => { el.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'}); }"

CLEAR_JS = r"""(el) => {
  const input = el.matches('input, textarea') ? el : el.querySelector('input, textarea');
  if (!input) return 0;
  input.focus();
  input.select();
  return input.value.length;
}"""


# type's and paste's focus and select-all, on the text box at or inside the uid, or the uid's own element when it is
# contenteditable. It returns {focused: the box's type, or "editable"} or {refused: why}. getRootNode() reaches a box
# inside a shadow root.
SELECT_JS = r"""(el) => {
  const box = el.matches('input, textarea') ? el : el.isContentEditable ? null : el.querySelector('input, textarea');
  if (box) {
    if (box.matches('[role=combobox]')) return {refused: 'combobox'};
    if (!['text', 'search', 'email', 'url', 'tel', 'password', 'number', 'textarea'].includes(box.type)) {
      return {refused: box.type};
    }
    if (box.disabled) return {refused: 'disabled'};
    if (box.readOnly) return {refused: 'readonly'};
    box.focus();
    box.select();
    return box.getRootNode().activeElement === box ? {focused: box.type} : {refused: 'focus'};
  }
  if (!el.isContentEditable) return {refused: 'none'};
  el.focus();
  const range = el.ownerDocument.createRange();
  range.selectNodeContents(el);
  const selection = el.ownerDocument.getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
  return el.contains(el.getRootNode().activeElement) ? {focused: 'editable'} : {refused: 'focus'};
}"""
# Where a paste without a uid lands: the element with focus, followed into same-origin frames (Google Docs and Slides
# type into one) and shadow roots. It returns {focused: what it is} or {refused: the tag that has focus instead}.
FOCUS_JS = r"""() => {
  let el = document.activeElement;
  for (;;) {
    if (el && el.shadowRoot && el.shadowRoot.activeElement) { el = el.shadowRoot.activeElement; continue; }
    let inner = null;
    try { inner = el && el.tagName === 'IFRAME' ? el.contentDocument : null; } catch (e) {}
    if (inner && inner.activeElement) { el = inner.activeElement; continue; }
    break;
  }
  if (!el) return {refused: 'nothing'};
  if (el.tagName === 'IFRAME') return {focused: 'a frame from another site'};
  if (el.isContentEditable) return {focused: 'editable'};
  const text = el.matches('textarea')
    || (el.matches('input') && ['text', 'search', 'email', 'url', 'tel', 'password', 'number'].includes(el.type));
  return text && !el.disabled && !el.readOnly ? {focused: el.type} : {refused: el.tagName.toLowerCase()};
}"""
# The paste key's modifier: Meta (Command) on a Mac, Control on Windows.
PASTE_KEY, PASTE_BIT, PASTE_PROPERTY = system.COMMAND_KEY, system.COMMAND_BIT, system.COMMAND_PROPERTY
# paste's text, handed to the page in place of the clipboard by listeners in every same-origin frame. They give the
# paste event the text as its clipboardData; insert the text themselves when no page script cancelled or stopped the
# paste; cancel Chrome's own insert of the real clipboard, which follows a paste an editor stopped without cancelling
# (Slides does); and block any paste after the first. A page script that reads the paste before them can still read
# the real clipboard. It returns why the text cannot reach the focus, or null after setting window.__browserdPaste:
#     seen, pressed  the pastes and paste key presses that arrived
#     ready()        whether the focus is still where the listeners are
#     undo()         takes the listeners off
HAND_JS = r"""(text, modifier) => {
  const frames = ['IFRAME', 'FRAME', 'OBJECT', 'EMBED', 'FENCEDFRAME'];
  const focused = () => {  // the window the focus is in, or null when that is a frame from another site
    let w = window, el = document.activeElement;
    for (;;) {
      if (el && el.shadowRoot && el.shadowRoot.activeElement) { el = el.shadowRoot.activeElement; continue; }
      if (!el || !frames.includes(el.tagName)) return w;
      try { w = el.contentWindow; el = w.document.activeElement; } catch (e) { return null; }
    }
  };
  if (!focused()) return 'the focus is in a frame from another site';
  if (window.__browserdPaste) window.__browserdPaste.undo();
  const state = {seen: 0, pressed: 0, undos: []}, handed = new Set();
  const hand = (w) => {
    handed.add(w);
    const swap = (e) => {
      if (state.seen++) { e.preventDefault(); e.stopImmediatePropagation(); return; }
      const data = new w.DataTransfer();
      data.setData('text/plain', text);
      Object.defineProperty(e, 'clipboardData', {value: data});
    };
    const unhandled = (e) => {
      if (!e.defaultPrevented) { e.preventDefault(); w.document.execCommand('insertText', false, text); }
    };
    const real = (e) => {
      if (e.inputType === 'insertFromPaste') { e.preventDefault(); e.stopImmediatePropagation(); }
    };
    const key = (e) => { if (e[modifier] && e.code === 'KeyV') state.pressed++; };
    const listeners = [['paste', swap, true], ['paste', unhandled, false], ['beforeinput', real, true],
                       ['keydown', key, true]];
    listeners.forEach(([type, listener, capture]) => w.addEventListener(type, listener, capture));
    state.undos.push(() => listeners.forEach(([type, listener, capture]) =>
      w.removeEventListener(type, listener, capture)));
    for (let i = 0; i < w.frames.length; i++) {
      let same = false;
      try { same = !!w.frames[i].document; } catch (e) {}
      if (same) hand(w.frames[i]);
    }
  };
  hand(window);
  state.ready = () => handed.has(focused());
  state.undo = () => { state.undos.forEach((undo) => undo()); delete window.__browserdPaste; };
  window.__browserdPaste = state;
  return null;
}"""
# What fill_refused reads first (its docstring says why). A dropdown's option labels are its options' accessible
# names, which chrome-devtools-mcp matches exactly; a <select multiple> matches by value.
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
# Why type or paste put nothing in, by what SELECT_JS refused; any other input type is not text-like.
TYPE_REFUSED = {
    "combobox": "is a dropdown you type into, which takes pick",
    "disabled": "is a disabled text box",
    "readonly": "is a read-only text box",
    "focus": "did not take focus (it may be hidden)",
    "none": "holds no text box and is not contenteditable",
}


class CheckFailed(Exception):
    """A checked step that could not do, or could not confirm, what it was asked."""


def _script(devtools, page_id, function, uid):
    """Run a function on one element, never answering a dialog or waiting for the DOM to settle."""
    return devtools.text("evaluate_script", {"pageId": page_id, "function": function, "args": [uid],
                                             "dialogAction": "", "waitForStableDom": False})


def _read(devtools, page_id, uid):
    answer = _script(devtools, page_id, READ_JS, uid)
    value = returned(answer)
    if not isinstance(value, dict):
        raise CheckFailed("could not read element %s: %s" % (uid, answer.strip()[:200]))
    return value


def _options(snapshot):
    """(uid, text) for every option in an option list the snapshot shows, leaving out a native select's own options."""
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
    """Whether a field read back holds value: all of it, or for a shown choice, one element's whole text."""
    return read.get("value") == value or (read.get("kind") == "shown" and value in read.get("parts", []))


def problem(step):
    """Why a checked step cannot run as written, or None. The queue asks this of each one before any step runs."""
    tool = step["tool"]
    extra = set(step) - KEYS[tool]
    if extra:
        return "%s does not take %s" % (tool, ", ".join(sorted(extra)))
    if tool == "expect":
        return _expect_problem(step)
    for key in ("text",) if tool == "paste" else ("uid", "text"):
        if not isinstance(step.get(key), str) or not step[key]:
            return "%s needs %s, as a non-empty string" % (tool, key)
    if tool == "paste" and "uid" in step and (not isinstance(step["uid"], str) or not step["uid"]):
        return "paste's uid must be a non-empty string, or left out to paste where the focus is"
    if tool == "pick":
        if "search" in step and (not isinstance(step["search"], str) or not step["search"]):
            return "pick's search must be a non-empty string"
        wait = step.get("wait", PICK_WAIT)
        if isinstance(wait, bool) or not isinstance(wait, (int, float)) or not 0 < wait <= WAIT_MOST / 1000:
            return "pick's wait must be a number of seconds above 0, up to %g" % (WAIT_MOST / 1000)
    return None


def _expect_problem(step):
    """Why an expect step cannot run as written, or None: it needs exactly one condition, each part well formed."""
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
    """Choose an option by its exact text in a dropdown you type into, and confirm it took.

    Centers the field in the window, clicks it, clears it, types, waits for a new option whose text is exactly text,
    clicks it, and reads the field back. Works for react-select and for autocomplete inputs like Ashby's location.

    Args:
        devtools (Devtools): the tab's process.
        page_id (int): the tab's page id in it.
        step (dict): {"tool": "pick", "uid": field uid, "text": exact option text, "search"?: typed instead of text,
            "wait"?: seconds}.
    """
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
    """The uid of the new option whose text is exactly text, once typing has listed it, and the texts of the new
    options listed then."""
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
                                                    "a dropdown to pick in, so fill or type it"))
        time.sleep(POLL)


def _took(devtools, page_id, uid, text, search, option, offered, before):
    """What the field shows once the picked option took, read for up to SETTLE seconds."""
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
    """Empty a field's text box with trusted input: select its text in script, then a real Backspace."""
    left = returned(_script(devtools, page_id, CLEAR_JS, uid))
    if left:
        devtools.text("press_key", {"pageId": page_id, "key": "Backspace"})


def expect(devtools, page_id, step):
    """Confirm one thing holds, looking again for up to its timeout (SETTLE seconds by default): an element holds a
    value, read the way it shows it; text is on the page; or gone, once seen, is off it.

    A checkbox or radio reads "true" or "false"; aria-pressed and aria-checked read as written; a select reads its
    chosen option's text; a text box its value; a dropdown that shows its choice beside its text box, the text of
    one element there; any other element, the value of the first input or textarea inside it, or else its whole text.
    text and gone are read from snapshots, one after another, not a script, so they see every frame and no hidden
    text.

    Args:
        devtools (Devtools): the tab's process.
        page_id (int): the tab's page id in it.
        step (dict): {"tool": "expect", "uid": element uid, "value": what it should hold | "text": text | "gone": text,
            "timeout"?: seconds}.
    """
    seconds = step.get("timeout", SETTLE)
    if "value" in step:
        return _until_holds(devtools, page_id, step["uid"], step["value"], seconds)
    if "text" in step:
        return _shown(devtools, page_id, step["text"], seconds)
    return _gone(devtools, page_id, step["gone"], seconds)


def _until_holds(devtools, page_id, uid, value, seconds):
    """What the element holds once it holds value, read again for up to `seconds`; expect's check of a value."""
    deadline = time.monotonic() + seconds
    while True:
        read = _read(devtools, page_id, uid)
        if _holds(read, value):
            return "the field holds %s" % json.dumps(read.get("value"))
        if time.monotonic() > deadline:
            raise CheckFailed("expected %s, but the field holds %s (read as %s)"
                              % (json.dumps(value), json.dumps(read.get("value") or ""), read.get("kind")))
        time.sleep(POLL)


def type_(devtools, page_id, step):
    """Type text over a field's text with real keys, and confirm the field holds text, exactly or with only its
    spacing and punctuation changed. It exists because type_text takes no uid, typing wherever the focus is, and fill
    sets a value of 100 characters or more by script, which React ignores.

    Args:
        devtools (Devtools): the tab's process.
        page_id (int): the tab's page id in it.
        step (dict): {"tool": "type", "uid": field uid, "text": what the field should hold}.
    """
    focused = _selected(devtools, page_id, step["uid"], "typed")
    if focused not in ("textarea", "editable") and re.search(r"[\r\n]", step["text"]):
        # type_text presses Enter for a line break, which in a one-line box submits its form.
        raise CheckFailed("element %s is a one-line text box, where a line break would press Enter, so nothing was "
                          "typed" % step["uid"])
    try:
        devtools.text("type_text", {"pageId": page_id, "text": step["text"]})
    except cdp.CdpError as exc:
        raise CheckFailed("%s; the field may hold part of the text" % exc)
    held = _holds_text(devtools, page_id, step["uid"], step["text"], focused)
    return "typed %d characters; %s" % (len(step["text"]), held)


def _selected(devtools, page_id, uid, done):
    """Focus the text box at or inside uid and select its text, or refuse; what it focused, as SELECT_JS names it.

    done (str): what would have been done to the box, for the refusal: "typed" or "pasted".
    """
    selected = returned(_script(devtools, page_id, SELECT_JS, uid))
    if not isinstance(selected, dict) or "focused" not in selected:
        refused = str(selected.get("refused")) if isinstance(selected, dict) else "none"
        why = TYPE_REFUSED.get(refused, "is a %s input, not a text box (click, fill or upload_file it)" % refused)
        raise CheckFailed("element %s %s, so nothing was %s" % (uid, why, done))
    return selected["focused"]


def _holds_text(devtools, page_id, uid, text, focused):
    """What a text box holds once text went in, read as expect reads: exactly text, or with only its spacing and
    punctuation changed; otherwise CheckFailed, saying when the box kept only the start of it."""
    # A contenteditable element reads back as its text with each run of spaces and line breaks made one space.
    value = " ".join(text.split()) if focused == "editable" else text
    deadline = time.monotonic() + SETTLE
    while True:
        read = _read(devtools, page_id, uid)
        shown = read.get("value") or ""
        if _holds(read, value):
            return "the field holds %s" % json.dumps(shown)
        if shown and re.sub(r"[^\w.]", "", shown) == re.sub(r"[^\w.]", "", value):  # a dropped decimal point fails
            # A masked field, like a phone number, adds its own spacing and punctuation; every letter and digit is in.
            return "the field shows them as %s, only its spacing and punctuation changed" % json.dumps(shown)
        if time.monotonic() > deadline:
            failed = "expected %s, but the field holds %s (read as %s)" % (json.dumps(value), json.dumps(shown),
                                                                          read.get("kind"))
            if shown and value.startswith(shown):
                failed += "; the field keeps only its first %d characters" % len(shown)
            raise CheckFailed(failed)
        time.sleep(POLL)


def paste(devtools, page_id, step, target, connect):
    """Put text in with a real paste, the command key and V, which an editor takes as it is: no quotes curled, brackets
    closed or lines indented, as typing gets. Three other ways were measured to fail: Input.insertText gets closed
    brackets and curled quotes as typing does, a synthetic paste event puts nothing in a box with no paste handler, and
    dropping the text puts nothing in CodeMirror or Quill. With a uid, it reads the field back as type does; without
    one, nothing reads it back.

    Args:
        devtools (Devtools): the tab's process.
        page_id (int): the tab's page id in it.
        step (dict): {"tool": "paste", "text": what to paste, "uid"?: a text box's uid}.
        target (str | None): the tab's target id, which the key press is sent to.
        connect (callable): opens a proven connection to the tab's Chrome, a cdp.Browser.
    """
    if target is None:
        raise CheckFailed("paste needs the tab's target id to press its key, and this queue was not given one")
    focused = _selected(devtools, page_id, step["uid"], "pasted") if "uid" in step else None
    if "uid" not in step:
        where = returned(devtools.text("evaluate_script", {"pageId": page_id, "function": FOCUS_JS, "dialogAction": "",
                                                           "waitForStableDom": False}))
        if not isinstance(where, dict) or "focused" not in where:
            raise CheckFailed("nothing that takes text has the focus (%s has it), so nothing was pasted; click the "
                              "field or editor first, or give paste its uid"
                              % (where.get("refused") if isinstance(where, dict) else "no element"))
    try:
        _press_paste(target, step["text"], connect)
    except (WebSocketError, OSError) as exc:
        raise CheckFailed("could not press the paste key: %s" % exc)
    if "uid" not in step:
        return ("pasted %d characters where the focus is; nothing reads them back, so check them in a snapshot or "
                "screenshot" % len(step["text"]))
    held = _holds_text(devtools, page_id, step["uid"], step["text"], focused)
    return "pasted %d characters; %s" % (len(step["text"]), held)


def _press_paste(target, text, connect):
    """Hand the tab's page the text in place of the clipboard (HAND_JS), press the paste key once, check the page saw
    the paste, and take the text back. The key press carries Chrome's own paste command, since on a Mac a key press
    alone pastes nothing. It is pressed once, never again: cdp.INPUT_FLAG keeps Chrome from dropping it, so a press the
    page did not take fails the step."""
    browser = connect()
    try:
        session = browser.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]

        def evaluate(expression, failed):
            answer = browser.call("Runtime.evaluate", session, expression=expression, returnByValue=True)
            if "exceptionDetails" in answer:
                details = answer["exceptionDetails"]
                raise CheckFailed("%s: %s" % (failed, details.get("exception", {}).get("description")
                                              or details.get("text", "a script error")))
            return answer.get("result", {}).get("value")

        pasted = False
        try:
            # Inside the try, so listeners a late or failed install left on the page still come off.
            refused = evaluate("(%s)(%s, %s)" % (HAND_JS, json.dumps(text), json.dumps(PASTE_PROPERTY)),
                               "the page could not be handed the text, so nothing was pasted")
            if refused:
                raise CheckFailed("%s, which paste cannot hand the text to, so nothing was pasted; click a field "
                                  "outside that frame, or type there instead" % refused)
            if not evaluate("window.__browserdPaste.ready()", "the page changed before the paste key was pressed, so "
                            "nothing was pasted"):
                raise CheckFailed("the focus moved where the text was not handed, so the paste key was not pressed")
            key = {"key": "v", "code": "KeyV", "windowsVirtualKeyCode": 86, "modifiers": PASTE_BIT}
            browser.call("Input.dispatchKeyEvent", session, type="rawKeyDown", commands=["paste"], **key)
            browser.call("Input.dispatchKeyEvent", session, type="keyUp", **key)
            # A press the page takes has run its listeners by now.
            seen, pressed = evaluate("[window.__browserdPaste.seen, window.__browserdPaste.pressed]",
                                     "the paste key was pressed, but whether the page took it could not be read; "
                                     "check the field before pasting again")
            if seen:
                pasted = True
                return
            if pressed:
                raise CheckFailed("the page took the paste key, but a script of its own had the paste before the text "
                                  "handed to it, so the field may hold the clipboard; check it")
            raise CheckFailed("the page took no paste key press, so nothing was pasted")
        finally:
            try:
                evaluate("window.__browserdPaste && window.__browserdPaste.undo()", "the script failed")
            except (cdp.CdpError, CheckFailed, WebSocketError, OSError) as exc:
                raise CheckFailed("%s, but paste's listeners could not be taken off the page (%s); reload the tab "
                                  "before pasting there by hand"
                                  % ("the text was pasted" if pasted else "the paste failed", exc))
    finally:
        browser.close()


def fill_refused(devtools, page_id, step, read=None):
    """Why a fill or fill_form step must not run, from a read of each of its elements first; None when it may.

    chrome-devtools-mcp's own fill empties a read-only box and reports success, fails a disabled box or a date's part
    after 5s, fails a toggle or a select given a wrong value at once with a message that does not say why, and leaves a
    date it cannot parse empty, reporting success.

    Args:
        devtools (Devtools): the tab's process.
        page_id (int): the tab's page id in it.
        step (dict): a fill or fill_form step that the queue's check has passed.
        read (dict | None): the fill's element as read_fills read it earlier; a read that refuses is taken again, now.
    """
    if read is not None and not _unfillable(read, step["uid"], step["value"]):
        return None
    for element in step["elements"] if step["tool"] == "fill_form" else [step]:
        try:
            found = returned(_script(devtools, page_id, "(el) => (%s)(el, %s)" % (FILL_JS, json.dumps(element["value"])),
                                     element["uid"]))
        except cdp.CdpError:
            return None  # fill itself says what is wrong, like an unknown uid or an open dialog
        why = _unfillable(found, element["uid"], element["value"])
        if why:
            return "%s, so nothing was filled" % why
    return None


def read_fills(devtools, page_id, steps):
    """fill_refused's read of each fill step's element, all in one call, or None when that call fails.

    Args:
        devtools (Devtools): the tab's process.
        page_id (int): the tab's page id in it.
        steps (list[dict]): fill steps that the queue's check has passed.
    """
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


def snapshots(devtools, page_id, seconds):
    """(seconds since the start, snapshot text), one snapshot after another, until `seconds` have passed. A snapshot
    the page changed under midway (SWAPPED) is skipped: the next one reads the page after the change."""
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


STEPS = {"pick": pick, "expect": expect, "type": type_, "paste": paste}
KEYS = {"pick": {"tool", "uid", "text", "search", "wait"},
        "expect": {"tool", "uid", "value", "text", "gone", "timeout"},
        "type": {"tool", "uid", "text"}, "paste": {"tool", "text", "uid"}}


def describe():
    """The checked steps, in steps.describe's one-line-per-tool format."""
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
        "  type(uid: string, text: string) - Select the text box's text and type text over it with real keys, then fail "
        "unless the field holds text, exactly or with only its spacing and punctuation changed (a masked phone)",
        "  paste(text: string, uid?: string) - Paste text with " + PASTE_KEY + "+V, so an editor takes it as it is, with no quotes "
        "curled or brackets closed as typing gets (the page is handed the text; the clipboard is never written); "
        "with uid, over a text box's text, read back as type reads; without, where the focus is, read back by nothing",
    ])


def run(devtools, page_id, step, target=None, connect=None):
    """(report text, failed) for one checked step. A tool error inside it fails the step with that error.

    Args:
        devtools (Devtools): the tab's process.
        page_id (int): the tab's page id in it.
        step (dict): a checked step that problem has passed.
        target (str | None): the tab's target id, which a paste sends its key press to.
        connect (callable | None): opens a proven connection to the tab's Chrome, for a paste's key press.
    """
    try:
        extra = (target, connect) if step["tool"] == "paste" else ()  # only paste reaches the tab past chrome-devtools-mcp
        return STEPS[step["tool"]](devtools, page_id, step, *extra), False
    except (CheckFailed, cdp.CdpError) as exc:
        return str(exc), True
