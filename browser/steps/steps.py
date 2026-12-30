"""A queue's run: its steps sent to the tab in turn, up to the first that fails, and the report of what they did."""

import json
import re
import time

from ..chrome import cdp
from . import checked, dialogs, names, pointer, screenshot, view
from ..protocol import mcp
from ..records import settle
from ..tabs.worker import returned

RESTARTED = ("note: this tab's chrome-devtools-mcp had stopped and was started again, so element uids from before "
             "are gone; take a new snapshot")
# In place of the step's own text, which says chrome-devtools-mcp exited and names its log.
STOPPED_STEP = ("the tab's chrome-devtools-mcp was stopped with it; the next queue starts it again, and element uids "
                "from before are gone")
# In place of chrome-devtools-mcp's "No page found" and, after a reconnect, its note to call list_pages, which a queue
# refuses. ../queue_tools.py's _run_steps stops the process when a report holds it.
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
# page in Chrome, up to its next section, no use inside one tab's queue.
OPEN_DIALOG = "# Open dialog"
DIALOG_BEFORE = "A dialog is open ("
PAGES = re.compile(r"^## Pages\n(?:(?!#).*\n)*", re.M)
# These run with a dialog open, so their failure beside one says nothing of who opened it.
UNBLOCKED = {"handle_dialog", "list_console_messages", "get_console_message"}
# These answer a dialog themselves, so no dialogs.Answerer races them.
OWN_DIALOGS = {"evaluate_script", "navigate_page", "handle_dialog"}
READS = {"take_snapshot", "take_screenshot", "expect", "performance_analyze_insight"}
READ_PREFIXES = ("list_", "get_")
# chrome-devtools-mcp's note on which page it now selects, whose numbers mean nothing in a queue.
SELECTION_NOTE = re.compile(r"^Note: the previously selected page .*\n?", re.M)
# chrome-devtools-mcp's line, its url in two: scheme, host and path, then the query and all after it.
NAVIGATED = re.compile(r"^Page navigated to ([^\s?#]*)(\?[^\s#]\S*)?\S*\.$", re.M)


def run(devtools, worker, steps, call, progress, restarted):
    return _Queue(devtools, worker, steps, call, progress, restarted).run()


class _Queue:
    def __init__(self, devtools, worker, steps, call, progress, restarted):
        self.devtools, self.worker, self.steps, self.call, self.progress = devtools, worker, steps, call, progress
        self.watcher, self.recorder = worker.watcher, worker.recorder  # queue_cancel takes them from the worker
        self.report, self.images = [RESTARTED] if restarted else [], []
        self.fills = checked.Fills(devtools, worker.page_id, steps)
        self.answerer = self.navigated = None

    def run(self):
        with screenshot.drawing(self.worker.target_id, self.worker.connect):
            try:
                for number, step in enumerate(self.steps, 1):
                    if self.progress.cancelled.is_set():
                        self._stop(number - 1, "before step %d: queue_cancel stopped the run" % number,
                                   page_now=not self.progress.stopped)  # under a step that returned all the same
                        break
                    # From here the report may only grow, but for the line a stop puts first: runs.Run gives an agent
                    # the text past this.
                    self.progress.begin(number, self.report, self.images)
                    if not self._passes(number, _placed(step, self.call.save)):
                        break
            finally:
                # Its step failed or the queue stopped, but it may have answered a dialog all the same.
                if self.answerer and (answered := self.answerer.answered(0)):
                    self.report.append("--- %s, though its handle_dialog step did not run" % answered)
        return {"content": mcp.said("\n".join(self.report)) + self.images}

    def _passes(self, number, step):
        tool, clock, began, ended = step["tool"], time.monotonic(), time.time(), None
        acts = tool not in READS and not tool.startswith(READ_PREFIXES)
        recording = self.recorder.open(began) if self.recorder and acts else None
        try:
            following = self.steps[number:number + 1]
            if following and following[0]["tool"] == "handle_dialog" and tool not in OWN_DIALOGS:
                self.answerer = dialogs.Answerer(self.worker.target_id, following[0], self.worker.connect)
                self.answerer.start_listening()
            content, failed, settled, went_to = self._act(number, step, recording)
            self.progress.returned(number)
            got = self.watcher.take(DOWNLOAD_WAIT) if self.watcher else []
            if tool == "handle_dialog":
                self.answerer = None
            took = time.monotonic() - clock
            text, failed = self._read(step, _text(content), failed, went_to)
            stopped = failed and self.progress.stopped
            if stopped and tool not in pointer.STEPS and not screenshot.taken(step):
                text = STOPPED_STEP  # pointer and viewport-screenshot steps never reach chrome-devtools-mcp
            outcome = "stopped by queue_cancel" if stopped else "FAILED" if failed else "ok"
            waited = _waited(settled, OPEN_DIALOG in text) if settled and not failed else []
            reply = [_capped(text, self.call.save), *waited, *map(_downloaded, got)]
            self.report += ["--- %d %s %s %.1fs" % (number, tool, outcome, took), *reply]
            self.call.step(number, step, began, took, outcome, "\n".join(reply), recording)
            ended = began + took
        finally:
            if recording:
                self.recorder.ended(recording, ended or time.time())  # now, when its step raised
        self.images += _images(content)
        if failed:
            # A stopped step's chrome-devtools-mcp is gone, and one that lost the page finds none, so neither can take a
            # snapshot of the page now.
            self._stop(number, "at step %d (%s %s)" % (number, tool, outcome),
                       page_now=not stopped and text != LOST_PAGE)
            if text.startswith(pointer.REFUSED):
                shot, _ = self._send(_placed({"tool": "take_screenshot", "scale": SHOT_SCALE}, self.call.save))
                self.report.append(_text(shot))
                self.images += _images(shot)
        return not failed

    def _act(self, number, step, recording):
        # The snapshot includeSnapshot asks for is taken after the wait, below.
        sent = {key: value for key, value in step.items() if key != "includeSnapshot"} if recording else step
        content, failed = self._send(sent, self.fills.read(number) if step["tool"] == "fill" else None)
        if not recording:
            return content, failed, None, None
        settled, went_to = self.recorder.settle(recording, time.time(), self.progress.cancelled)
        # chrome-devtools-mcp refuses a snapshot while a dialog is open.
        if step.get("includeSnapshot") and not failed and settled.by != "dialog":
            shot, failed = self._send({"tool": "take_snapshot"})
            content = content + shot
        return content, failed, settled, went_to

    def _send(self, step, read=None):
        found = []
        try:
            if "name" in step:
                said, uid = names.named(self.devtools, self.worker.page_id, step["name"], names.NAME_WAIT)
                found = mcp.said(said)
                if uid is None:
                    return found, True
                step = dict({key: value for key, value in step.items() if key != "name"}, uid=uid)
            content, failed = self._dispatch(step, read)
        except cdp.CdpError as exc:
            content, failed = mcp.said(str(exc)), True
        return found + content, failed

    def _dispatch(self, step, read):
        tool, page_id, target, connect = step["tool"], self.worker.page_id, self.worker.target_id, self.worker.connect
        if tool in checked.STEPS:
            said, failed = checked.run(self.devtools, page_id, step)
            return mcp.said(said), failed
        if tool in pointer.STEPS:
            return pointer.run(step, target, connect)
        if screenshot.taken(step):
            return screenshot.viewport(step, target, connect)
        if tool == "handle_dialog" and self.answerer and (answered := self.answerer.answered(dialogs.LATE)):
            return mcp.said(answered), False
        if tool == "fill" and (refused := checked.fill_refused(self.devtools, page_id, step, read)):
            return mcp.said(refused), True
        arguments = {key: value for key, value in step.items() if key != "tool" and key not in view.VIEW_OPTIONS}
        arguments["pageId"] = page_id
        if tool == "type_text" and "\t" in step["text"]:
            return self._tabbed(arguments)
        if tool == "navigate_page":
            arguments.setdefault("timeout", NAVIGATE_TIMEOUT)
        return self.devtools.call(tool, arguments, STEP_MOST)

    def _tabbed(self, arguments):
        # chrome-devtools-mcp presses a key only for a character puppeteer's keyboard layout names, "\n" but not "\t",
        # which it inserts as text, moving no focus. As a part's submitKey, Tab follows that part's keys at once.
        *parts, last = arguments["text"].split("\t")
        said = []
        for typed in [*({"text": part, "submitKey": "Tab"} for part in parts), {"text": last}]:
            try:
                content, failed = self.devtools.call("type_text", dict(arguments, **typed))
            except cdp.CdpError as exc:
                content, failed = mcp.said(str(exc)), True
            said.append(_text(content))
            if failed:
                said.append("(typed the first %d of the text's %d parts between tabs, each followed by Tab; the next "
                            "failed)" % (len(said) - 1, len(parts) + 1))
                return mcp.said("\n".join(said)), True
        return mcp.said("\n".join(said)), False

    def _read(self, step, text, failed, went_to):
        # The list always comes before a snapshot, so a value's own "## Pages" line inside one is left alone.
        head = "".join(line + "\n" for line in view.split(text)[0])
        text = PAGES.sub("", head, count=1) + text[len(head):]
        text = SELECTION_NOTE.sub("", text.removesuffix("\n"))
        head, snapshot, rest = text.partition(view.SNAPSHOT)
        if went_to and not NAVIGATED.search(head):
            # chrome-devtools-mcp names a navigation only when the url had changed by the time its step returned.
            text = "\n".join(filter(None, [head.rstrip("\n"), "Page navigated to %s." % went_to, snapshot + rest]))
            head, snapshot, rest = text.partition(view.SNAPSHOT)
        if step["tool"] == "navigate_page":
            self.navigated = None
        text = NAVIGATED.sub(self._navigation, head) + snapshot + rest
        opened = OPEN_DIALOG in text and DIALOG_BEFORE not in text
        if failed and opened and step["tool"] not in checked.STEPS and step["tool"] not in UNBLOCKED:
            # The action opened a dialog, which blocks the page, so the action itself ran out its 5s timeout. A checked
            # step still fails: its read-back never ran.
            failed = False
            text += ("\n(a dialog opened during this step and blocked the page, so the step counts as done; answer it "
                     "with a handle_dialog step, and put one right after such a step to skip this 5s)")
        if failed and NO_PAGE.search(text):
            text = LOST_PAGE
        if failed and (unready := NOT_INTERACTIVE.search(text)):
            text += "\n" + self._not_interactive(step, unready.group(1))
        asked = {key: step[key] for key in view.VIEW_OPTIONS if key in step}
        text, missing = view.view(text, self.call.save, **asked)
        return text, failed or missing

    def _navigation(self, line):
        before, self.navigated = self.navigated, line.group(1)
        # A url with no query stays whole: a fragment alone would read as keeping the query before it.
        if not line.group(2) or line.group(1) != before:
            return line.group(0)
        return "Page navigated to %s (scheme, host and path as before)." % line.group(2)

    def _not_interactive(self, step, uid):
        try:
            answer = checked.script(self.devtools, self.worker.page_id, NOT_INTERACTIVE_JS, uid)
        except cdp.CdpError as exc:
            answer = str(exc)
        found = returned(answer)
        if not isinstance(found, dict):
            return "(browserd could not look at uid %s to say why: %s)" % (uid, answer.strip()[:200])
        kind = found["kind"]
        if kind == "disabled":
            return "uid %s is disabled: do first what enables it" % uid
        if kind == "moving":
            return ("uid %s kept moving on the page, and chrome-devtools-mcp acts only on an element that holds still: "
                    "let it stop, then run the step again" % uid)
        if kind == "undrawn":
            return ("Chrome drew no frame of this tab in %ds, so browserd could not look at uid %s, and "
                    "chrome-devtools-mcp, which waits on frames too, could not act on it: run the step again"
                    % (UNDRAWN_WAIT, uid))
        if kind == "ready" and step["tool"] == "fill" and not found["fills"]:
            return ("uid %s is not a text box, select, checkbox or radio, so chrome-devtools-mcp's fill cannot fill "
                    "it; click it to open it, or use pick for a dropdown you type into" % uid)
        if kind == "ready":
            return "uid %s shows, is enabled and holds still now, so run the step again" % uid
        said = "uid %s %s, and chrome-devtools-mcp acts only on an element that shows" % (uid, {
            "hidden": "is hidden (it has no size, or its style hides it)",
            "clipped": "shows nowhere, even scrolled into view (a box around it hides it, or it sits off the page)"
        }[kind])
        if "at" not in found:
            return said + ": press what the page shows in its place, with click_at on a screenshot"
        x, y = found["at"]
        said += "; its label is now at %d,%d in the viewport (CSS pixels)" % (x, y)
        if step["tool"] == "click" and not step.get("dblClick"):
            return "%s, so press it with %s" % (said, json.dumps(
                {"tool": "click_at", "x": x, "y": y, "on": found["words"]}, ensure_ascii=False))
        return said

    def _stop(self, done, why, page_now):
        left = ["%d %s" % (number, step["tool"]) for number, step in enumerate(self.steps[done:], done + 1)]
        left = ", ".join(left) or "nothing, this was the last step"
        self.report.insert(0, "%s%s; not run: %s" % (STOPPED, why, left))
        if page_now:
            self.report.append(self._after_stop())

    def _after_stop(self):
        try:
            text = self.devtools.text("take_snapshot", {"pageId": self.worker.page_id})
        except cdp.CdpError as exc:
            return "--- the page now: no snapshot (%s)" % (LOST_PAGE if NO_PAGE.search(str(exc)) else exc)
        # Not a view: against one of up to 9,000 characters this line saved $0.03 to $0.06 a stop. _passes' screenshot
        # after a refused press saved $0.05, sparing the agent a look (modelled at 189k tokens of context and 60 turns
        # left).
        path = self.call.save(".txt")
        view.view(text, lambda extension: path)  # only for the file it saves
        return "--- the page now is saved whole to %s; a take_snapshot or take_screenshot step shows it" % path


def _placed(step, save):
    if step["tool"] != "take_screenshot" or "filePath" in step:
        return step
    # A screenshot of an element or the whole page is chrome-devtools-mcp's, which then attaches no image: its reply
    # names the file.
    kind = step.get("format", screenshot.FORMAT if screenshot.taken(step) else "png")
    return dict(step, filePath=save({"jpeg": ".jpeg", "webp": ".webp"}.get(kind, ".png")))


def _capped(text, save):
    if len(text) <= REPLY_MOST:
        return text
    path = view.saved(text, save)
    cut = text.rfind("\n", REPLY_MOST // 2, REPLY_MOST)  # a long one-line JSON result is cut mid-line, not dropped
    cut = cut if cut > 0 else REPLY_MOST
    return "%s\n--- (%d characters more; the whole reply is saved to %s)" % (text[:cut], len(text) - cut, path)


def _text(content):
    return "\n".join(item.get("text", "") for item in content if item.get("type") == "text").strip()


def _images(content):
    return [item for item in content if item.get("type") == "image"]


def _waited(settled, dialog_shown):
    if settled.by == "end":
        return ["--- browserd could not wait for the page to settle after this step (%s)" % settled.saw]
    if settled.by == "cap":
        return ["--- browserd stopped waiting %ds after this step, with the page still busy (%s)"
                % (settle.CAP // 1000, settled.saw)]
    seen = []
    if settled.by == "dialog" and not dialog_shown:
        seen.append("a dialog opened; answer it with a handle_dialog step")
    if settled.tab:
        seen.append("the page opened a new tab")
    return ["--- after this step: %s" % "; ".join(seen)] if seen else []


def _downloaded(download):
    if download["state"] == "completed":
        if download["path"] is None:  # no Folder heard it: it began while its Folder was reconnecting, or with none
            return "--- downloaded %s, where Chrome's own download settings say" % download["name"]
        return "--- downloaded %s to %s" % (download["name"], download["path"])
    if download["state"] == "canceled":
        return "--- the download of %s was canceled or failed" % download["name"]
    return "--- %s is still downloading; a later step on this tab says where it went" % download["name"]
