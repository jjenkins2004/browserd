"""A queue's run: its steps sent to the tab in turn, up to the first that fails, and the report of what they did."""

import json
import re
import time
import urllib.parse

from ..chrome import cdp
from . import checked, dialogs, names, pointer, screenshot, view
from ..records import settle
from ..tabs.worker import returned

RESTARTED = ("note: this tab's chrome-devtools-mcp had stopped and was started again, so element uids from before "
             "are gone; take a new snapshot")
# In place of the step's own text, which says chrome-devtools-mcp exited and names its log.
STOPPED_STEP = ("the tab's chrome-devtools-mcp was stopped with it; the next queue starts it again, and element uids "
                "from before are gone")
# In place of chrome-devtools-mcp's "No page found" and, after a reconnect, its note to call list_pages, which a queue
# refuses. ../queue_tools.py's queue_steps stops the process when a report holds it.
LOST_PAGE = ("chrome-devtools-mcp lost track of this tab, as it does when it reconnects to Chrome or the tab closes: "
             "the next queue starts a new chrome-devtools-mcp for the tab (element uids from before are gone), or says "
             "the tab is closed")
NO_PAGE = re.compile(r"^Error: No page found$", re.M)  # chrome-devtools-mcp's own error line, not a page's text
UNDRAWN_WAIT = 3  # seconds
# How chrome-devtools-mcp's click and fill fail, whatever kept the element from being ready.
NOT_INTERACTIVE = re.compile(r"Failed to interact with the element with uid (\S+)\. The element did not become "
                             r"interactive")
# Checks what Puppeteer's locator waits for before it acts, down to the same box two frames running: a tab Chrome does
# not draw needs the timeout. A label in a frame gets no point, since its coordinates are not the viewport's. For a
# StaticText's uid, chrome-devtools-mcp gives the element holding it.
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
# ms, longer than a selected page's own (../tabs/worker.py): a navigation that runs out its timeout still reports ok, on
# a page half loaded.
NAVIGATE_TIMEOUT = 30000
STEP_MOST = 600.0  # seconds, past puppeteer's protocolTimeout (180s), which fails a script sooner
DOWNLOAD_WAIT = 5.0  # seconds
REPLY_MOST = 40000  # characters
STOPPED = "--- stopped "  # ../../bench/transcripts.py matches it too
SHOT_SCALE = 0.5
# chrome-devtools-mcp's: a dialog a step left open, its refusal when one was open before the step, and its list of every
# page in Chrome, no use inside one tab's queue.
OPEN_DIALOG = "# Open dialog"
DIALOG_BEFORE = "A dialog is open ("
PAGES = "## Pages"
# These run with a dialog open, so their failure beside one says nothing of who opened it.
UNBLOCKED = {"handle_dialog", "list_console_messages", "get_console_message"}
# These answer a dialog themselves, so no dialogs.Answerer races them.
OWN_DIALOGS = {"evaluate_script", "navigate_page", "handle_dialog"}
READS = {"take_snapshot", "take_screenshot", "expect", "performance_analyze_insight"}
READ_PREFIXES = ("list_", "get_")
# chrome-devtools-mcp's note on which page it now selects, whose numbers mean nothing in a queue.
SELECTION_NOTE = re.compile(r"^Note: the previously selected page .*\n?", re.M)
NAVIGATED = re.compile(r"^Page navigated to (\S+)\.$", re.M)  # chrome-devtools-mcp's line


def _placed(step, save):
    if step["tool"] != "take_screenshot" or "filePath" in step:
        return step
    # A screenshot of an element or the whole page is chrome-devtools-mcp's, which then attaches no image: its reply
    # names the file.
    kind = step.get("format", screenshot.FORMAT if screenshot.taken(step) else "png")
    return dict(step, filePath=save({"jpeg": ".jpeg", "webp": ".webp"}.get(kind, ".png")))


def _without_pages(text):
    lines = text.split("\n")
    # The list always comes before a snapshot, so a value's own "## Pages" line inside one is left alone.
    head = lines[:lines.index(view.SNAPSHOT)] if view.SNAPSHOT in lines else lines
    if PAGES not in head:
        return text
    start = head.index(PAGES)
    end = next((at for at in range(start + 1, len(lines)) if lines[at].startswith("#")), len(lines))
    return "\n".join(lines[:start] + lines[end:])


def _short_navigations(text, last):
    head, snapshot, rest = text.partition(view.SNAPSHOT)

    def cut(line):
        nonlocal last
        before, last = last, line.group(1)
        was, now = urllib.parse.urlsplit(before or ""), urllib.parse.urlsplit(last)
        # A url with no query stays whole: a fragment alone would read as keeping the query before it.
        if before is None or not now.query or (was.scheme, was.netloc, was.path) != (now.scheme, now.netloc, now.path):
            return line.group(0)
        changed = last[len(urllib.parse.urlunsplit((now.scheme, now.netloc, now.path, "", ""))):]
        return "Page navigated to %s (scheme, host and path as before)." % changed

    return NAVIGATED.sub(cut, head) + snapshot + rest, last


def _capped(text, save):
    if len(text) <= REPLY_MOST:
        return text
    path = view.saved(text, save)
    cut = text.rfind("\n", REPLY_MOST // 2, REPLY_MOST)  # a long one-line JSON result is cut mid-line, not dropped
    cut = cut if cut > 0 else REPLY_MOST
    return "%s\n--- (%d characters more; the whole reply is saved to %s)" % (text[:cut], len(text) - cut, path)


def _text(content):
    return "\n".join(item.get("text", "") for item in content if item.get("type") == "text").strip()


def run(devtools, page_id, steps, call, restarted=False, target=None, connect=None, watcher=None, progress=None,
        recorder=None):
    report, images = [], []
    if restarted:
        report.append(RESTARTED)
    answerer, navigated, recording = None, None, None
    fills = checked.Fills(devtools, page_id, steps)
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
                    # From here the report may only grow, but for the line a stop puts first: runs.Run gives an agent
                    # the text past this.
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
                head, snapshot, rest = text.partition(view.SNAPSHOT)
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
                if failed and NO_PAGE.search(text):
                    text = LOST_PAGE
                unready = NOT_INTERACTIVE.search(text) if failed else None
                if unready:
                    text += "\n" + _not_interactive(devtools, page_id, step, unready.group(1))
                view_options = {key: step[key] for key in view.VIEW_OPTIONS
                                if key in step and step["tool"] == "take_snapshot"}
                text, missing = view.view(text, call.save, **view_options)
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
    if settled.by == "end":
        return "--- browserd could not wait for the page to settle after this step (%s)" % settled.saw
    if settled.by == "cap":
        return "--- browserd stopped waiting %ds after this step, with the page still busy (%s)" % (
            settle.CAP // 1000, settled.saw)
    parts = []
    if settled.by == "dialog" and not dialog_shown:
        parts.append("a dialog opened; answer it with a handle_dialog step")
    if settled.tab:
        parts.append("the page opened a new tab")
    return "--- after this step: %s" % "; ".join(parts) if parts else None


def _downloaded(download):
    if download["state"] == "completed":
        if download["path"] is None:  # no Folder heard it: it began while its Folder was reconnecting, or with none
            return "--- downloaded %s, where Chrome's own download settings say" % download["name"]
        return "--- downloaded %s to %s" % (download["name"], download["path"])
    if download["state"] == "canceled":
        return "--- the download of %s was canceled or failed" % download["name"]
    return "--- %s is still downloading; a later step on this tab says where it went" % download["name"]


def _step(devtools, page_id, step, answerer, target, connect, read=None):
    if "name" in step:
        try:
            said, uid = names.named(devtools, page_id, step["name"], names.NAME_WAIT)
        except cdp.CdpError as exc:
            return [{"type": "text", "text": str(exc)}], True
        if uid is None:
            return [{"type": "text", "text": said}], True
        found = dict({key: value for key, value in step.items() if key != "name"}, uid=uid)
        content, failed = _step(devtools, page_id, found, answerer, target, connect, read)
        return [{"type": "text", "text": said}] + content, failed
    if step["tool"] in checked.STEPS:
        text, failed = checked.run(devtools, page_id, step)
        return [{"type": "text", "text": text}], failed
    if step["tool"] in pointer.STEPS:
        return pointer.run(step, target, connect)
    if screenshot.taken(step):
        return screenshot.viewport(step, target, connect)
    if step["tool"] == "handle_dialog" and answerer is not None:
        answered = answerer.answered(dialogs.LATE)
        if answered is not None:
            return [{"type": "text", "text": answered}], False
    if step["tool"] == "fill":
        refused = checked.fill_refused(devtools, page_id, step, read)
        if refused:
            return [{"type": "text", "text": refused}], True
    if step["tool"] == "type_text" and "\t" in step["text"]:
        return _tabbed(devtools, page_id, step)
    arguments = {key: value for key, value in step.items()
                 if key != "tool" and not (step["tool"] == "take_snapshot" and key in view.VIEW_OPTIONS)}
    arguments["pageId"] = page_id
    if step["tool"] == "navigate_page":
        arguments.setdefault("timeout", NAVIGATE_TIMEOUT)
    try:
        return devtools.call(step["tool"], arguments, STEP_MOST)
    except cdp.CdpError as exc:
        return [{"type": "text", "text": str(exc)}], True


def _tabbed(devtools, page_id, step):
    # chrome-devtools-mcp presses a key only for a character puppeteer's keyboard layout names, "\n" but not "\t",
    # which it inserts as text, moving no focus. As a part's submitKey, Tab follows that part's keys at once.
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


def _stopped(steps, done, why):
    left = ["%d %s" % (later, steps[later - 1]["tool"]) for later in range(done + 1, len(steps) + 1)]
    return "%s%s; not run: %s" % (STOPPED, why, ", ".join(left) or "nothing, this was the last step")


def _not_interactive(devtools, page_id, step, uid):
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
                "it stop, then run the step again" % uid)
    if kind == "undrawn":
        return ("Chrome drew no frame of this tab in %ds, so browserd could not look at uid %s, and "
                "chrome-devtools-mcp, which waits on frames too, could not act on it: run the step again"
                % (UNDRAWN_WAIT, uid))
    if kind == "ready" and step["tool"] == "fill" and not found["fills"]:
        return ("uid %s is not a text box, select, checkbox or radio, so chrome-devtools-mcp's fill cannot fill it; "
                "click it to open it, or use pick for a dropdown you type into" % uid)
    if kind == "ready":
        return "uid %s shows, is enabled and holds still now, so run the step again" % uid
    said = "uid %s %s, and chrome-devtools-mcp acts only on an element that shows" % (uid, {
        "hidden": "is hidden (it has no size, or its style hides it)",
        "clipped": "shows nowhere, even scrolled into view (a box around it hides it, or it sits off the page)"}[kind])
    if "at" not in found:
        return said + ": press what the page shows in its place, with click_at on a screenshot"
    x, y = found["at"]
    said += "; its label is now at %d,%d in the viewport (CSS pixels)" % (x, y)
    if step["tool"] == "click" and not step.get("dblClick"):
        return "%s, so press it with %s" % (said, json.dumps(
            {"tool": "click_at", "x": x, "y": y, "on": found["words"]}, ensure_ascii=False))
    return said


def _after_stop(devtools, page_id, save):
    try:
        text = devtools.text("take_snapshot", {"pageId": page_id})
    except cdp.CdpError as exc:
        return "--- the page now: no snapshot (%s)" % (LOST_PAGE if NO_PAGE.search(str(exc)) else exc)
    # Not a view: against one of up to 9,000 characters this line saved $0.03 to $0.06 a stop. run's screenshot after a
    # refused press saved $0.05, sparing the agent a look (modelled at 189k tokens of context and 60 turns left).
    path = save(".txt")
    view.view(text, lambda extension: path)  # only for the file it saves
    return "--- the page now is saved whole to %s; a take_snapshot or take_screenshot step shows it" % path
