"""The queue's live checks, on the throwaway Chrome, in blocks that run at once, each on scratch pages of its own."""

import base64
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import threading
import time
import urllib.parse
import zlib
from unittest import mock

from browser import server
from browser.chrome import cdp, downloads
from browser.config import paths
from browser.records import record
from browser.steps import checked, names, plan, pointer, screenshot
from browser.steps.runs import Runs
from browser.tabs.devtools import Devtools
from browser.tabs.tabs import Tabs
from browser.tabs.worker import Workers, returned
from browser.queue_tools import session_tools
import popups
from harness import (EVENT_WAIT, call, cannot_run, check, logged, parallel, remove_strays, rpc, serving, text_of, timing,
                     uid)


# Seconds. On Windows Chrome draws a background tab about once a second, and a screenshot or a click waits for its next
# frame (measured: a capture's median 0.2s, its longest 2.0s; on a Mac they come at once).
FRAME_WAIT = 0.0 if sys.platform == "darwin" else 2.5


FORM = ("<title>queue scratch</title><label for=n>Name</label><input id=n><label for=e>Email</label><input id=e "
        "type=email><label for=born>Born</label><input id=born type=date><button disabled>Never</button>"
        "<a download=%s href='data:text/plain,hello'>Download</a><a target=_blank "
        "href='data:application/octet-stream,hello popup'>Popup download</a><iframe src=\"data:text/html,%s\"></iframe>")


POINTER = ("<title>pointer</title><body style='margin:0;height:3000px'><div id=pad style='position:absolute;left:0;"
           "top:0;width:200px;height:200px'></div><button style='position:absolute;left:240px;top:40px;width:120px;"
           "height:40px' onclick='clicks.push(\"b\")'>Buy</button><div style='position:absolute;left:380px;top:40px;"
           "width:100px;height:40px' ondblclick='clicks.push(\"dbl\")'>Double</div><button style='position:absolute;"
           "left:500px;top:40px;width:80px;height:40px' onclick='alert(\"hi\")'>Warn</button><canvas id=c width=40 "
           "height=40 style='position:absolute;left:300px;top:700px'></canvas><script>window.seen = []; "
           "for (const kind of ['mousedown', 'mousemove', 'mouseup']) pad.addEventListener(kind, (e) => e.isTrusted "
           "&& seen.push([kind, e.clientX, e.clientY, e.buttons])); window.clicks = []; window.cover = () => { "
           "const m = document.createElement('div'); m.id = 'modal'; m.textContent = 'Publish now'; m.style.cssText = "
           "'position:fixed;left:0;top:0;width:100%;height:100%;background:rgba(0,0,0,.6)'; m.onclick = () => "
           "clicks.push('modal'); document.body.appendChild(m) }; const g = c.getContext('2d'); g.fillStyle = '#f00'; "
           "g.fillRect(0, 0, 40, 40); window.hits = []; c.addEventListener('click', (e) => hits.push([e.isTrusted, "
           "e.offsetX, e.offsetY]))</script></body>")


def red_box(png, rows_most):
    # Read by hand, as the standard library has no image decoder.
    at, packed, width, height, channels = 8, b"", 0, 0, 4
    while at < len(png):
        length, kind = struct.unpack(">I4s", png[at:at + 8])
        body = png[at + 8:at + 8 + length]
        if kind == b"IHDR":
            width, height, _, color = struct.unpack(">IIBB", body[:10])
            channels = {2: 3, 6: 4}[color]
        elif kind == b"IDAT":
            packed += body
        at += 12 + length
    raw, stride, previous, found = zlib.decompress(packed), width * channels, bytearray(width * channels), None
    for y in range(min(height, rows_most)):
        # Undo each row's PNG filter (none, sub, up, average, Paeth) against the row before it.
        kind, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            left, up = line[i - channels] if i >= channels else 0, previous[i]
            corner = previous[i - channels] if i >= channels else 0
            guess = {0: 0, 1: left, 2: up, 3: (left + up) // 2}.get(kind)
            if guess is None:
                p = left + up - corner
                guess = left if abs(p - left) <= abs(p - up) and abs(p - left) <= abs(p - corner) else \
                    up if abs(p - up) <= abs(p - corner) else corner
            line[i] = (line[i] + guess) & 255
        for x in range(width):
            red, green, blue = line[x * channels:x * channels + 3]
            if red > 200 and green < 100 and blue < 100:  # near it, as the Mac's colour profile shifts #f00
                found = [x, y, x, y] if found is None else [min(found[0], x), found[1], max(found[2], x), y]
        previous = line
    return found, (width, height)


WIDGETS = r"""<title>checked scratch</title>
<div class=field><label id=lab>Clearance</label>
  <div class=control><div id=shown></div><input id=cb role=combobox aria-labelledby=lab aria-expanded=false></div>
  <div id=list role=listbox hidden></div></div>
<label><input type=checkbox id=agree> I agree</label>
<button id=yes aria-pressed=false>Yes</button>
<label for=auth>Auth</label><select id=auth><option>Select</option><option>US Citizen</option></select>
<label for=nm>Name</label><input id=nm>
<div class=field><label id=elab>Ethnicity</label>
  <div class=control><div>White (Not Hispanic or Latino)</div><input id=eth role=combobox aria-labelledby=elab></div></div>
<label for=langs>Languages known</label><select id=langs multiple><option>Python</option><option>Go</option></select>
<label for=letter>Cover letter</label><textarea id=letter>Old letter</textarea>
<label for=locked>Locked</label><input id=locked readonly value=fixed>
<label for=off>Off</label><input id=off disabled value=off>
<div id=bio contenteditable role=textbox aria-multiline=true aria-label=Bio></div>
<button>Warn me</button>
<p id=parsing></p><label for=city>City</label><input id=city>
<script>
// The dropdown ignores scripted events, as react-select does: only trusted input filters or picks. Like React, it keeps
// an option's element while the option stays listed, so a uid read while the rest is typed still names it.
cb.addEventListener('input', (e) => {
  if (!e.isTrusted) return;
  setTimeout(() => {  // late, like a real search
    const listed = ['Never held a clearance', 'Currently hold a "Secret" clearance', 'Level "3" or above']
      .filter(t => cb.value && t.toLowerCase().includes(cb.value.toLowerCase()));
    for (const o of [...list.children]) if (!listed.includes(o.textContent)) o.remove();
    for (const text of listed.filter(t => ![...list.children].some(o => o.textContent === t))) {
      const o = document.createElement('div');
      o.setAttribute('role', 'option');
      o.textContent = text;
      o.addEventListener('click', (ev) => { if (ev.isTrusted) { shown.textContent = text; cb.value = ''; list.hidden = true; } });
      list.appendChild(o);
    }
    list.hidden = false;
  }, 100);
});
// Like a resume parser: a status that changes for 1s, then goes, and a field filled once it has.
function parseResume() {
  city.value = '';
  parsing.textContent = 'Parsing your resume';
  let ticks = 0;
  const timer = setInterval(() => { parsing.textContent = 'Parsing your resume' + '.'.repeat(++ticks % 4); }, 200);
  setTimeout(() => { clearInterval(timer); parsing.textContent = ''; city.value = 'Los Angeles'; }, 1000);
}
</script>"""


# Both sized to nothing, so chrome-devtools-mcp's click acts on neither.
UNREADY = ("<title>unready</title><label style='display:inline-block;padding:8px'><input type=radio id=r "
           "style='appearance:none;position:absolute;width:0;height:0;margin:0'>Yes, I am</label><div "
           "style='width:0;height:0;overflow:hidden'><span>Tucked away</span></div>")


PINNED = r"""<title>pinned bar</title>
<div id=above></div>
<label id=lab>Country</label><input id=cb role=combobox aria-labelledby=lab>
<div id=list role=listbox hidden></div><div id=shown></div>
<div style="height: 2000px"></div>
<div id=bar style="position: fixed; bottom: 0; left: 0; right: 0; height: 80px; background: #ddd">Save and continue</div>
<script>
above.style.height = (innerHeight - 40) + 'px';
bar.dataset.clicks = 0;
bar.addEventListener('click', () => { bar.dataset.clicks = +bar.dataset.clicks + 1; });
cb.addEventListener('input', (e) => {
  if (!e.isTrusted) return;
  list.replaceChildren(...['Canada', 'United States'].filter(t => cb.value && t.includes(cb.value)).map((text) => {
    const o = document.createElement('div');
    o.setAttribute('role', 'option');
    o.textContent = text;
    o.addEventListener('click', (ev) => { if (ev.isTrusted) { shown.textContent = text; cb.value = ''; list.hidden = true; } });
    return o;
  }));
  list.hidden = false;
});
</script>"""


KINDS_JS = """(...els) => {
  nm.value = 'Joshua Jenkins'; bio.textContent = 'A bio'; agree.checked = true; yes.setAttribute('aria-pressed', 'true');
  auth.value = 'US Citizen'; langs.options[1].selected = true;
  return els.map((el) => ({read: (%s)(el), fill: (%s)(el, 'x')}));
}""" % (checked.READ_JS, checked.FILL_JS)


def checked_live(served, open_tab):
    httpd, session, tab = served.httpd, served.session, open_tab(WIDGETS)
    snapshot, _ = call(httpd, "queue", session=session, tab=tab, steps=[{"tool": "take_snapshot"}])
    field = lambda role, label: uid(snapshot, role, label) or uid(snapshot, role, " " + label)
    check("a native select is one line in a view", 'combobox "Auth" = "Select" (2 options)' in snapshot, snapshot)

    kinds = [("textbox", "Name"), ("textbox", "Cover letter"), ("textbox", "Bio"), ("checkbox", "I agree"),
             ("button", "Yes"), ("combobox", "Auth"), ("listbox", "Languages known"), ("combobox", "Ethnicity"),
             ("textbox", "Locked"), ("textbox", "Off"), ("button", "Warn me")]
    text, _ = call(httpd, "queue", session=session, tab=tab, steps=[
        {"tool": "evaluate_script", "function": KINDS_JS, "args": [field(*kind) for kind in kinds]}])
    found = returned(text) if isinstance(returned(text), list) else []
    check("READ_JS reads each kind of element as expect does, its state set by script: a box's value, an editor's "
          "text, a checkbox's tick, a pressed button, a select's option, what a dropdown shows beside its box in whole "
          "pieces, and a plain button's text",
          [[element["read"]["kind"], element["read"]["value"]] for element in found] == [
              ["value", "Joshua Jenkins"], ["value", "Old letter"], ["text", "A bio"], ["checked", "true"],
              ["aria-pressed", "true"], ["select", "US Citizen"], ["select", "Go"],
              ["shown", "White (Not Hispanic or Latino)"], ["value", "fixed"], ["value", "off"], ["text", "Warn me"]]
          and set(found[7]["read"]["parts"]) == {"White (Not Hispanic or Latino)"}, text)
    check("FILL_JS reads a text input, a textarea and a contenteditable as boxes, read-only or disabled as they are, a "
          "checkbox as a toggle, a select by its options, and a multiple select, a combobox input and a button as "
          "others",
          [" ".join([element["fill"]["kind"]] + [flag for flag in ("readonly", "disabled") if element["fill"].get(flag)])
           for element in found] == ["box", "box", "box", "toggle", "other", "select", "other", "other",
                                     "box readonly", "box disabled", "other"]
          and found[5]["fill"]["options"] == ["Select", "US Citizen"], text)
    clearance = field("combobox", "Clearance")
    text, is_error = call(httpd, "queue", session=session, tab=tab, steps=[
        {"tool": "pick", "uid": clearance, "text": 'Currently hold a "Secret" clearance'},
        {"tool": "expect", "uid": clearance, "value": 'Currently hold a "Secret" clearance'}])
    check("pick chooses an option by exact text in a widget that takes only real input, and expect reads it back",
          not is_error and "--- 1 pick ok" in text and "--- 2 expect ok" in text, text)

    pinned = open_tab(PINNED)
    seen, _ = call(httpd, "queue", session=session, tab=pinned, steps=[{"tool": "take_snapshot"}])
    picked, _ = call(httpd, "queue", session=session, tab=pinned, steps=[
        {"tool": "pick", "uid": uid(seen, "combobox", "Country"), "text": "United States"}])
    after, _ = call(httpd, "queue", session=session, tab=pinned, steps=[
        {"tool": "evaluate_script", "function": "() => [bar.dataset.clicks, shown.textContent]"}])
    check("pick chooses an option in a dropdown whose top sits just above the window's bottom edge, under a pinned "
          "bar, which takes none of its clicks",
          "--- 1 pick ok" in picked and returned(after) == ["0", "United States"], picked + after)

    text, is_error = call(httpd, "queue", session=session, tab=tab, steps=[
        {"tool": "fill", "uid": field("textbox", "Name"), "value": "Grace Hopper"},
        {"tool": "fill", "uid": field("textbox", "Cover letter"), "value": "A new letter"},
        {"tool": "evaluate_script", "function": "() => [nm.value, letter.value]"}])
    check("fills in a row, judged by one read, fill each box",
          not is_error and returned(text.split("--- 3")[-1]) == ["Grace Hopper", "A new letter"], text)
    text, is_error = call(httpd, "queue", session=session, tab=tab, steps=[
        {"tool": "evaluate_script", "function": "() => { parseResume() }"},
        {"tool": "expect", "gone": "Parsing your resume", "timeout": 10},
        {"tool": "expect", "uid": field("textbox", "City"), "value": "Los Angeles"}])
    check("expect for text to go waits out a parser, and the field it fills is then filled", not is_error, text)


# A block of its own, as an unanswered confirm holds its click 5s, while the other blocks run.
CONFIRM = ("<title>confirm scratch</title><button onclick=\"document.getElementById('warned').textContent = "
           "confirm('Sure?') ? 'confirmed' : 'cancelled'\">Warn me</button><p id=warned></p>")


def confirm_live(served, open_tab):
    queue, tab = served.queue, open_tab(CONFIRM)
    snapshot, _ = queue(tab, {"tool": "take_snapshot"})
    warn = {"tool": "click", "uid": uid(snapshot, "button", "Warn me")}
    warned = {"tool": "evaluate_script", "function": "() => document.getElementById('warned').textContent"}
    text, is_error = queue(tab, warn, {"tool": "handle_dialog", "action": "accept"}, warned)
    took = re.search(r"^--- 1 click ok ([\d.]+)s$", text, re.M)
    check("a confirm a handle_dialog step waits on is answered as it opens",
          not is_error and took is not None and 'the confirm "Sure?" was accepted as it opened' in text
          and returned(text.split("--- 3")[-1]) == "confirmed" and "## Pages" not in text, text)
    timing("so its click takes no 5s", took is None or float(took.group(1)) < 3 + FRAME_WAIT, text)
    text, is_error = queue(tab, warn)
    answered, _ = queue(tab, {"tool": "handle_dialog", "action": "accept"}, warned)
    check("a confirm no handle_dialog step waits on counts its click done, and the next queue answers it",
          not is_error and "counts as done" in text and "--- 1 handle_dialog ok" in answered
          and returned(answered.split("--- 2")[-1]) == "confirmed", text + answered)


# As in Google Slides: a menu that opens 300ms after its click, a toolbar button that fits the name "Table" better than the
# menu's item does, a button disabled for now, and a title box whose value, not its name, is the title.
MENU = """<title>names scratch</title><button onclick="setTimeout(show, 300)">Open menu</button><p id=out></p>
<div role=toolbar><button onclick="out.textContent = 'clicked the toolbar'">Table</button></div>
<button disabled>Import</button>
<input aria-label=Rename value="Untitled presentation">
<script>function show() {
  const menu = document.createElement('div'); menu.setAttribute('role', 'menu');
  for (const name of ['Table b >', 'Image i >']) {
    const item = document.createElement('div'); item.setAttribute('role', 'menuitem'); item.tabIndex = 0;
    item.textContent = name; item.onclick = () => { out.textContent = 'clicked ' + name; }; menu.append(item);
  }
  const label = document.createElement('label'); label.textContent = 'Width '; label.append(document.createElement('input'));
  menu.append(label); document.body.append(menu);
}</script>"""


def names_live(served, open_tab):
    queue, tab = served.queue, open_tab(MENU)
    text, is_error = queue(tab, {"tool": "click", "name": "Open menu"}, {"tool": "fill", "name": "Width", "value": "9"},
                           {"tool": "click", "name": "Table"},
                           {"tool": "evaluate_script",
                            "function": "() => out.textContent + ' ' "
                                        "+ document.querySelector('[role=menu] input').value"})
    check("a click by name, then a fill and a click by name on what it opened, run in one queue, the click on the "
          "open menu's item rather than the toolbar's button",
          not is_error and re.search(r'^name "Table" is uid=\S+ menuitem "Table b >"$', text, re.M)
          and returned(text.split("--- 4")[-1]) == "clicked Table b > 9", text)
    text, is_error = queue(tab, {"tool": "fill", "name": "Untitled presentation", "value": "Capex deck"},
                           {"tool": "evaluate_script",
                            "function": "() => document.querySelector('[aria-label=Rename]').value"})
    check("a fill by name finds a text box whose value, not its name, the name is, and fills it",
          not is_error and re.search(r'^name "Untitled presentation" fits the value of uid=\S+ textbox "Rename" '
                                     r'value="Untitled presentation"$', text, re.M)
          and returned(text.split("--- 2")[-1]) == "Capex deck", text)
    text, is_error = queue(tab, {"tool": "click", "name": "Import"}, {"tool": "take_snapshot"})
    took = re.search(r"^--- 1 click FAILED ([\d.]+)s$", text, re.M)
    check("a click by name on a disabled button fails, saying it is disabled, well before NAME_WAIT",
          is_error and took is not None and float(took.group(1)) < names.NAME_WAIT - 1
          and re.search(r'^name "Import" is uid=\S+ button "Import", which is disabled', text, re.M)
          and "not run: 2 take_snapshot" in text, text)


ROW = "<title>keys scratch</title>" + "".join("<input aria-label='Cell %s1'>" % column for column in "ABCD")


def keys_live(served, open_tab):
    queue, tab = served.queue, open_tab(ROW)
    values = {"tool": "evaluate_script", "function": "() => [...document.querySelectorAll('input')].map(i => i.value)"
                                                     ".concat(document.activeElement.getAttribute('aria-label'))"}
    text, is_error = queue(tab, {"tool": "click", "name": "Cell A1"}, {"tool": "type_text", "text": "Q1\t100\t\t300"},
                           values)
    check("a type_text whose text holds tabs fills a row of boxes in one step, each tab moving to the next",
          not is_error and "--- 2 type_text ok" in text and returned(text.split("--- 3")[-1]) == [
              "Q1", "100", "", "300", "Cell D1"], text)
    text, is_error = queue(tab, {"tool": "press_key", "key": "Shift+Left"}, {"tool": "press_key", "key": "Del"},
                           values)
    check("press_key takes Shift+Left and Del for Shift+ArrowLeft and Delete",
          not is_error and returned(text.split("--- 3")[-1]) == ["Q1", "100", "", "30", "Cell D1"], text)
    text, is_error = queue(tab, {"tool": "press_key", "key": "Meta+A"}, {"tool": "type_text", "text": "7"}, values)
    check("Meta+A selects what a box holds, so typing after it replaces that",
          not is_error and returned(text.split("--- 3")[-1]) == ["Q1", "100", "", "7", "Cell D1"], text)


@mock.patch.object(downloads, "POLL", EVENT_WAIT)
@mock.patch.object(paths, "RUN", paths.RUN)  # only so it is put back
def queue_live(profile, state):
    if cannot_run("queue"):
        return
    workdir = tempfile.mkdtemp(prefix="browser-queue-")
    devtools = Devtools(os.path.join(workdir, "tools.log"))
    try:
        allowed = plan.chrome_tools(devtools)
    finally:
        devtools.close()
    check("chrome-devtools-mcp lists the form tools a queue needs",
          {"take_snapshot", "fill", "click", "type_text", "press_key", "upload_file", "evaluate_script"} <= set(allowed))
    # As the server has it, so the download checks show chrome-devtools-mcp leaves them in the profile's folder.
    folder = live_folder(profile, os.path.join(workdir, "downloads"))
    tabs, workers = Tabs(state, cdp.Browser), Workers(workdir, downloads_of=lambda profile: folder)
    root = paths.RUN = os.path.join(workdir, "records")
    httpd = serving(session_tools(state, tabs, workers, allowed, Runs()), server.NAME)
    try:
        served = Queuing(profile, state, httpd, tabs, workers, folder, root)
        parallel(*(served.block(run) for run in (forms_live, pointer_live, checked_live, confirm_live, names_live,
                                                 keys_live)))

        lines = logged(root, served.mine)
        asked = [(line["tab"], line["call"]) for line in lines if line["event"] == "asked"]
        answered = {(line["tab"], line["call"]) for line in lines if line["event"] == "answered"}
        check("every call is recorded in the session's log, numbered on its tab, asked and answered",
              len(asked) > 20 and len(set(asked)) == len(asked) and set(asked) == answered
              and {tab for tab, _ in asked} >= set(served.every), repr(asked[-10:]))
    finally:
        workers.stop_all()
        folder.stop()
        folder.join(5)
        remove_strays("browserd-check-")
        httpd.shutdown()
        httpd.server_close()
        shutil.rmtree(workdir, ignore_errors=True)


class Queuing:
    def __init__(self, profile, state, httpd, tabs, workers, folder, root):
        self.profile, self.httpd, self.tabs, self.workers, self.folder = profile, httpd, tabs, workers, folder
        self.session = call(httpd, "session_start", profile=profile.name, label="queue live")[0].split()[1].rstrip(",")
        self.mine = state.session(self.session)
        self.outputs = record.paths(root, self.mine)[1]
        self.every = []

    def queue(self, tab, *given):
        return call(self.httpd, "queue", session=self.session, tab=tab, steps=list(given))

    def content(self, tab, *given):
        _, answer = rpc(self.httpd, "tools/call", {"name": "queue", "arguments": {
            "session": self.session, "tab": tab, "steps": list(given)}})
        return (answer or {}).get("result", {}).get("content", [])

    def block(self, run):
        def scratch():
            opened = []

            def open_tab(html):
                text, _ = call(self.httpd, "tab_open", session=self.session,
                               url="data:text/html," + urllib.parse.quote(html))
                opened.append(text.split()[0])
                self.every.append(opened[-1])
                return opened[-1]

            try:
                run(self, open_tab)
            finally:
                for tab in opened:
                    call(self.httpd, "tab_close", session=self.session, tabs=[tab])

        scratch.__name__ = run.__name__
        return scratch


def forms_live(served, open_tab):
    queue, tabs, mine, outputs, profile = served.queue, served.tabs, served.mine, served.outputs, served.profile
    name = "browserd-check-%d.txt" % os.getpid()
    same = FORM % (name, urllib.parse.quote("<label for=x>Inside</label><input id=x>"))
    a, b = open_tab(same), open_tab(same)  # the same URL, so pairing has to tell them apart
    reports = {}

    def first(tab, who):
        snapshot = queue(tab, {"tool": "take_snapshot"})
        fields = lambda label: uid(snapshot[0], "textbox", label)
        reports[who] = snapshot, queue(tab, {"tool": "fill", "uid": fields("Name"), "value": "Agent " + who},
                                       {"tool": "click", "uid": fields("Email")},
                                       {"tool": "type_text", "text": who.lower() + "@example.com"})

    pair = [threading.Thread(target=first, args=(tab, who)) for tab, who in ((a, "A"), (b, "B"))]
    for thread in pair:
        thread.start()
    for thread in pair:
        thread.join()
    (snap_a, error_a), filled_a = reports["A"]
    (snap_b, _), filled_b = reports["B"]
    check("a queue's first step reaches its tab through a new chrome-devtools-mcp", not error_a and "textbox \"Name\"" in snap_a, snap_a)
    saved = re.search(r"\(view; saved whole to (\S+)\)$", snap_a, re.M)
    check("its snapshot is a view, the whole one saved in the session's outputs folder",
          saved is not None and os.path.dirname(saved.group(1)) == outputs
          and "RootWebArea" in open(saved.group(1), encoding="utf-8").read(), snap_a)
    check("two queues on two tabs at once both succeed", not filled_a[1] and not filled_b[1], repr((filled_a, filled_b)))
    read = "JSON.stringify([document.getElementById('n').value, document.getElementById('e').value])"
    for tab, who in ((a, "A"), (b, "B")):
        # Read over the server's own connection, not through the pairing this checks.
        browser = cdp.Browser(profile)
        try:
            attached = browser.call("Target.attachToTarget", targetId=tabs.target(mine, tab), flatten=True)["sessionId"]
            held = json.loads(browser.call("Runtime.evaluate", session=attached, expression=read)["result"]["value"])
        finally:
            browser.close()
        check("tab %s holds only its own queue's values, typed keys included" % who,
              held == ["Agent " + who, who.lower() + "@example.com"], repr(held))

    def selected_by_itself(tab):
        paired = served.workers.get(tab, tabs.target(mine, tab), profile)
        listed = re.search(r"^(\d+): ", paired._devtools.text("list_pages", {}), re.M) if paired._devtools else None
        return listed is None or int(listed.group(1)) == paired.page_id

    # A process sets its 5s on a page only once it selects it, and selects on its own the first page it lists, in Chrome's
    # order. Both list in that order, so at most one of a and b is that page: the click goes to one that is not.
    slow = next((tab for tab in (b, a) if not selected_by_itself(tab)), b)
    form = a if slow == b else b
    snapshots = {a: snap_a, b: snap_b}
    snap, clicked = snapshots[form], {}

    def click_never():
        began = time.monotonic()
        clicked["text"] = queue(slow, {"tool": "click", "uid": uid(snapshots[slow], "button", "Never")})
        clicked["took"] = time.monotonic() - began

    never = threading.Thread(target=click_never)
    never.start()

    # Now, while the caret blinks in the box typed in: a full-page capture waits for a frame, and of a tab the headless
    # Chrome is not drawing, past any timeout.
    content = served.content(form, {"tool": "take_screenshot", "fullPage": True})
    text = text_of(content)
    saved = re.search(r"Saved screenshot to (.+)\.$", text, re.M)
    where = saved.group(1) if saved else ""
    check("a take_screenshot is saved in the session's outputs folder",
          os.path.realpath(os.path.dirname(where)) == os.path.realpath(outputs) and os.path.getsize(where) > 0, text)
    check("and not sent back as an image", all(item.get("type") == "text" for item in content), repr([i.get("type") for i in content]))

    with popups.allowing():
        text, is_error = queue(form, {"tool": "click", "uid": uid(snap, "link", "Download")},
                               {"tool": "click", "uid": uid(snap, "link", "Popup download")})
    own, _, popped = text.partition("\n--- 2 click")
    went = re.search(r"^--- downloaded %s to (.+)$" % re.escape(name), own, re.M)
    check("a step that downloads a file says where it went, in the step's own report: the profile's downloads "
          "folder, though chrome-devtools-mcp drives the tab",
          not is_error and went is not None and os.path.dirname(went.group(1)) == served.folder.folder
          and open(went.group(1), encoding="utf-8").read() == "hello", text)
    went = re.search(r"^--- downloaded .+ to (.+)$", popped, re.M)
    check("and so does one begun in a popup the step opened",
          not is_error and went is not None and os.path.dirname(went.group(1)) == served.folder.folder
          and open(went.group(1), encoding="utf-8").read() == "hello popup", text)

    inside = uid(snap, "textbox", "Inside")
    check("a field inside a cross-origin frame shows in the snapshot", bool(inside), snap)
    text, is_error = queue(form, {"tool": "fill", "uid": inside, "value": "reached"},
                           {"tool": "evaluate_script", "function": "() => document.querySelector('iframe') !== null"})
    check("and fills", not is_error and "--- 1 fill ok" in text, text)

    born = uid(snap, "Date", "Born")
    check("a date field is one line in a view, with no Month, Day or Year part to fill",
          bool(born) and "spinbutton" not in snap, snap)
    full, _ = queue(form, {"tool": "take_snapshot", "full": True})
    began = time.monotonic()
    text, is_error = queue(form, {"tool": "fill", "uid": uid(full, "spinbutton", "Month"), "value": "08"})
    check("fill on a date's Month part is refused at once, naming the field to fill",
          is_error and time.monotonic() - began < 3 and "the Date line above it" in text, text[:300])
    text, is_error = queue(form, {"tool": "fill", "uid": born, "value": "1957-02-29"})
    check("fill on a date given a day that does not exist, as 1957-02-29, is refused, since Chrome would leave it "
          "empty", is_error and 'leaves empty given "1957-02-29"' in text, text[:300])
    text, is_error = queue(form, {"tool": "fill", "uid": born, "value": "1957-08-01"},
                           {"tool": "expect", "uid": born, "value": "1957-08-01"})
    check("fill on the date field itself, as 1957-08-01, takes", not is_error, text)

    never.join()
    (text, is_error), took = clicked.get("text", ("", False)), clicked.get("took", 0.0)
    check("a click on a disabled button fails after chrome-devtools-mcp's 5s, not Puppeteer's 30s, on a tab whose "
          "page its chrome-devtools-mcp did not select on its own",
          is_error and took < 15 and "did not become interactive" in text and not selected_by_itself(slow),
          "%.1fs: %s" % (took, text[:120]))


def pointer_live(served, open_tab):
    queue, pad = served.queue, open_tab(POINTER)
    text, is_error = queue(pad, {"tool": "click_at", "x": 50, "y": 60, "on": "", "to_x": 150, "to_y": 160},
                           {"tool": "evaluate_script", "function": "() => seen"})
    check("a click_at with to_x and to_y is a drag: a press at one point, a move holding the button, and a let-go at "
          "the other",
          not is_error and returned(text) == [["mousemove", 50, 60, 0], ["mousedown", 50, 60, 1],
                                              ["mousemove", 150, 160, 1], ["mouseup", 150, 160, 0]], text)
    took = re.search(r"^--- 1 click_at ok ([\d.]+)s$", text, re.M)
    timing("and takes under 2s, and a frame's wait on Windows",
           took is not None and float(took.group(1)) < 2 + FRAME_WAIT, text)
    text, is_error = queue(pad, {"tool": "evaluate_script", "function": """() => {
        for (const kind of ['mousedown', 'mouseup']) pad.addEventListener(kind, (e) => { window[kind] = e.timeStamp }) }"""},
                           {"tool": "click_at", "x": 50, "y": 60, "on": "", "hold": 1},
                           {"tool": "evaluate_script", "function": "() => mouseup - mousedown"})
    held = returned(text.split("--- 3")[-1])
    check("a click_at with hold 1 keeps the button down for a second", not is_error and held >= 1000, text)

    # No other block may take a pointer step or a viewport screenshot, as these cut waits are the module's.
    waits, wait = (pointer.DIALOG_WAIT, screenshot.ANSWER_WAIT), 2.0
    pointer.DIALOG_WAIT = screenshot.ANSWER_WAIT = wait
    try:
        began = time.monotonic()
        text, is_error = queue(pad, {"tool": "click_at", "x": 540, "y": 70, "on": "Warn"})
        took = time.monotonic() - began
        check("a click that opens an alert nothing waits on counts as done after pointer.DIALOG_WAIT, naming it",
              not is_error and 'the alert "hi" it opened blocks the page' in text
              and wait - 1 < took < wait + 5 + FRAME_WAIT, "%.1fs: %s" % (took, text))
        check("and the press says it landed on the button, by the name its view gives it",
              'pressed the left button at 540,70 on button "Warn"' in text, text)
        for step in ({"tool": "move_at", "x": 540, "y": 70}, {"tool": "take_screenshot"}):
            began = time.monotonic()
            text, is_error = queue(pad, step)
            took = time.monotonic() - began
            check("with it open, a %s fails after its wait, saying to answer it first" % step["tool"],
                  is_error and "as when a dialog is open on it" in text and took < wait + 5,
                  "%.1fs: %s" % (took, text[:300]))
    finally:
        pointer.DIALOG_WAIT, screenshot.ANSWER_WAIT = waits
    text, is_error = queue(pad, {"tool": "handle_dialog", "action": "accept"})
    check("and a handle_dialog step in the next queue answers it", not is_error, text)
    began = time.monotonic()
    text, is_error = queue(pad, {"tool": "click_at", "x": 540, "y": 70, "on": "Warn"},
                           {"tool": "handle_dialog", "action": "accept"})
    took = time.monotonic() - began
    check("a click whose alert a handle_dialog step right after waits on is answered as it opens",
          not is_error and "was accepted as it opened" in text, text)
    timing("within 3s", took < 3, "%.1fs: %s" % (took, text))

    clicks = {"tool": "evaluate_script", "function": "() => clicks"}
    text, is_error = queue(pad, {"tool": "evaluate_script", "function": "() => cover()"},
                           {"tool": "click_at", "x": 300, "y": 60, "on": "Buy"}, clicks)
    check("a press on a button under a layer raised since is not pressed, saying what is there, and its queue stops",
          is_error and 'Not pressed: at 300,60 is text "Publish now", not "Buy"' in text
          and "not run: 3 evaluate_script" in text, text)
    text, is_error = queue(pad, {"tool": "click_at", "x": 300, "y": 60, "on": ""}, clicks,
                           {"tool": "evaluate_script", "function": "() => modal.remove()"})
    check("and with on \"\" it is pressed there, on the layer",
          not is_error and returned(text) == ["modal"] and 'on text "Publish now"' in text, text)
    text, is_error = queue(pad, {"tool": "click_at", "x": 430, "y": 60, "on": "Double", "count": 2}, clicks)
    check("a click_at with count 2 is a double click", not is_error and "dbl" in returned(text), text)

    content = served.content(pad, {"tool": "evaluate_script", "function": "() => { scrollTo(0, 500); return [Math.round(visualViewport.width), Math.round(visualViewport.height)] }"},
                             {"tool": "take_screenshot", "format": "png"})
    size = returned(text_of(content))
    images = [item for item in content if item.get("type") == "image"]
    box, shape = red_box(base64.b64decode(images[0]["data"]), 300) if images else (None, None)
    check("a viewport screenshot comes back as an image of the visible viewport (no scrollbar), one pixel per CSS pixel, the scroll offset included",
          images and images[0]["mimeType"] == "image/png" and shape == tuple(size or ()) and box == [300, 200, 339, 239],
          "%r %r %r" % (size, shape, box))
    text, is_error = queue(pad, {"tool": "click_at", "x": 310, "y": 225, "on": ""},
                           {"tool": "evaluate_script", "function": "() => hits"})
    check("a click_at at a point read off that screenshot clicks there, with trusted input",
          not is_error and returned(text) == [[True, 10, 25]], text)
    check("and the press says it landed on a canvas", "at 310,225 on canvas, which has no words" in text, text)

    queue(pad, {"tool": "evaluate_script", "function": """() => { document.body.insertAdjacentHTML('beforeend',
        "<div style='position:fixed;left:20px;top:300px'><button style='width:60px;height:30px'>Bold</button>" +
        "<button style='width:40px;height:30px'></button><button style='width:60px;height:30px'>Italic</button>" +
        "</div><div role=menu style='position:fixed;left:20px;top:350px;width:160px;padding:20px'><div " +
        "role=menuitem>Table</div><div role=menuitem>Image</div></div><div aria-hidden=true style='position:fixed;" +
        "left:240px;top:300px'><button aria-label=Segment><img tabindex=-1 style='width:40px;height:30px;" +
        "display:block'></button></div>"); return true }"""})
    for x, y, on, said in ((105, 315, "Bold", 'is button, which has no words, not "Bold"'),
                           (30, 360, "Table", 'is menu, which has no words, not "Table"')):
        text, is_error = queue(pad, {"tool": "click_at", "x": x, "y": y, "on": on})
        check("a press the tree gives no words is not sent on its neighbours': %s" % said, is_error and said in text,
              text)
    # Beside the toolbar, not under the menu: a headless Chrome's viewport can be under 480px tall.
    text, is_error = queue(pad, {"tool": "click_at", "x": 260, "y": 315, "on": "Segment"})
    check("but a wordless image in a labelled button the tree leaves out is named by that label",
          not is_error and 'on text "Segment"' in text, text)

    unready = open_tab(UNREADY)
    seen, _ = queue(unready, {"tool": "take_snapshot"})
    text, _ = queue(unready, {"tool": "click", "uid": uid(seen, "radio", "Yes, I am")})
    press = re.search(r"so press it with (\{.*\})$", text, re.M)
    check("a click on a radio its label draws, which chrome-devtools-mcp never finds ready, says it is hidden and "
          "gives the click_at that presses the label", "did not become interactive" in text and press is not None
          and "uid %s is hidden" % uid(seen, "radio", "Yes, I am") in text, text)
    text, is_error = queue(unready, *[json.loads(press.group(1))] if press else [],
                           {"tool": "evaluate_script", "function": "() => r.checked"})
    check("and that step, run as given, checks the radio", not is_error and returned(text) is True, text)
    text, _ = queue(unready, {"tool": "click", "uid": uid(seen, "StaticText", "Tucked away")})
    check("a click on text a box sized to nothing hides says it shows nowhere", "shows nowhere, even scrolled into "
          "view" in text, text)


def live_folder(profile, root):
    folder = downloads.Folder(profile.name, os.path.join(root, profile.name), lambda: cdp.Browser(profile),
                              lambda: cdp.owner(profile.folder) is not None)
    folder.start()
    folder.ready(10)
    return folder


LIVE = (queue_live,)
