"""The queue's tools: queue, queue_wait and queue_cancel, their descriptions, and the queue's body. session_tools puts them
with tools.py's session and tab tools, for server.py to serve.
"""

import os
import time

from . import system, tools
from .chrome import cdp
from .config import paths
from .protocol import mcp
from .records import record
from .steps import plan, runs, steps
from .steps.runs import ANSWER_WAIT, STOP_WAIT, Run
from .tabs import devtools
from .tabs.tabs import NOT_AN_ID, NOT_YOURS, is_id

# Claude Code cuts a tool's description at about 2,000 characters, so STEPS_HELP holds what would not fit here;
# README.md, "Agent Gotchas & Invariants", names the lines that must stay.
QUEUE_HELP = """Run steps on one tab, top to bottom, stopping at the first that fails.

Give your session id, the tab id and steps, a list of {"tool": <name>, ...its arguments}, or file, a JSON file holding
that list. Never pass pageId: the tab chooses the page. The steps argument's description lists every tool a step may
name, with its arguments, and when to use which: chrome-devtools-mcp's tools and browserd's own, which run only as
steps, here or in tab_open's steps, and are never tools to call by themselves.

Element uids, like 1_13, come from a snapshot and stay valid on this tab until the page navigates, the element goes
away or the session is paused. Every snapshot in a report is a view: one line per element that carries words or is a
control, in page order with its uid, indented under what holds it, so a table's cells come row by row; a native select
is one line, like combobox "Country" = "United States" (249 options). A view's header names the file the whole snapshot
is saved in. take_snapshot also takes under, a uid, for only that element and what sits under it (a native select's
options); find, a regex, for only the lines it matches; and full: true, for its lines as chrome-devtools-mcp wrote
them.

The report has one section per step, "--- <n> <tool> ok|FAILED|stopped by queue_cancel <seconds>s". A failure stops
the queue: the report says so first, names the steps not run, and ends with the page now. A step's reply over %d
characters is cut and saved whole in your session's outputs folder, %s, with every screenshot. A viewport
screenshot also comes back to you as an image. A step's file paths (filePath, filePaths) must be absolute and inside
%s. A queue still running after %gs answers with a run id for queue_wait.
"""

STEPS_HELP = """The steps, in order: each {"tool": <name>, ...its arguments}, all checked before any runs. ? marks an optional
argument.

A step that loads a new page (navigate_page, a link or submit click) makes every uid new: end the queue with
take_snapshot, and use its uids in the next queue.

Waiting is built in. Every step but those that only read (take_snapshot, take_screenshot, expect) returns once the page
has finished what the step set off, for up to 5s: the response to each request it makes (a reply that streams in may
still be coming), the page it goes to, a tab it opens. So what you read next shows its result: add nothing to wait for
it. To check a step did what you meant, expect what it should have done, or read take_snapshot. Give expect a timeout
only for work you have seen still going: the step's line says browserd stopped waiting at 5s, or what you read shows the
page at work, like a "Parsing..." message; then expect gone with that text, or the value or text the work will give,
with a timeout. Never wait with a setTimeout in evaluate_script.

Which to use. fill for a text box, for a native select (an option's exact text, which take_snapshot under the select's
uid lists), and for a date or time field, on its own line, in its own form: a Date line as 1957-08-01, an InputTime line
as 14:30, a DateTime line as 1957-08-01T14:30 (a month's as 1957-08, a week's as 1957-W31). press_key acts where the
focus is, so press_key Enter after a one-line text box's fill submits that box; press_key End or PageDown scrolls the
page when the focus is not in a text box. type_text presses Tab for each tab in its text, moving to the next field or
cell, and may add to text already there: use it only on empty ones. A line break in its text presses Enter. type_text
for a sheet's rows, tab-separated, one per line: click the cell they start at first. type_text instead of fill for text
of 100 characters or more: click the box, and select what it holds (__KEY__+A) first. pick for a dropdown you type into
(react-select, an autocomplete). An editor may change text as it is typed (Slides curls quotes, a code editor closes
brackets): read it back; never set an editor's text with evaluate_script. expect after a step whose result matters (pick
reads the page back itself). navigate_page goes to an address, back, or loads the page afresh, and leaves a page even
when the page asks to confirm leaving (unsaved changes); give it handleBeforeUnload "dismiss" to stay. evaluate_script
when it is more efficient, like reading a whole list or table at once; to click, fill or type, only as a last resort,
once the steps for it have failed.

Names: click, fill and upload_file take name instead of uid, a few words of the element's name as a view or the
screenshot shows it (name: "Table", name: "Width"). The step acts on a control whose name carries them, or else a text
box whose value is or begins with them, preferring one in a menu or dialog open over the page, waiting up to 5s, or
until the page has been still 1s, for one whose name is or begins with them, so it can follow the step that opens it
in one queue: a menu, then its item; a dialog, then its fields. A name that is those words fits best, then one that
begins with them; when none fits, or several fit equally well (a combobox gives way to the text box inside it), the
step fails, listing what it found with their uids. Its line gives the uid it acted on.

Pixels: a take_screenshot of the viewport comes back as an image, one pixel per CSS pixel unless its line gives a
factor to multiply by. click_at clicks a point in it: with count 2, a double click; with hold, a press kept down that
many seconds; with to_x and to_y, a drag from the point to that one. move_at only moves the pointer to a point (a
hover). click_at needs on, a few words of what it presses as the screenshot shows them (on: "Insert", on: "Bold"): it
is not pressed, and the queue stops, when what is there does not carry them, as when a popup opened over it; on: ""
presses what has no words, like a canvas, a map or a drag's handle. Its line names what it pressed on. Use them for
what has no uid, like a slide, a map or a canvas, and end the queue with take_screenshot to see what they did.
take_screenshot with scale 0.5 costs a quarter of the tokens: use it to see what is where, and no scale to read small
text or aim at anything under about 16 CSS pixels.

Dialogs (alert, confirm and prompt; never a modal or banner the page draws itself): put a handle_dialog step right after
the step that opens one (a click, a key press), and it answers the dialog the moment it opens, or up to 5s after that
step for a late one; evaluate_script answers one that opens while its script runs with dialogAction (default accept), so
put no handle_dialog step after it; one that opens later is left open for a handle_dialog step in the next queue. When a
step opens a dialog and no handle_dialog step follows it, that step takes about 5s, counts as done, and leaves the
dialog open, blocking the page: answer it with a handle_dialog step in the next queue.

Views: names and values show as the page has them, quotes and all, but a url over 300 characters, the page's own
aside, is cut to its scheme, host and path (full: true and the saved snapshot keep it whole); a spinbutton's value= is
its aria-valuenow, which some pages never update, while expect reads the field's real value. A native select may show
its first option though no one chose it; fill it anyway. Three or more one-word text lines whose uids count up, as a
canvas app like Slides draws its words or a table its one-word cells, are one line, uid=5_1..25 StaticText "<words>"
for uids 5_1 to 5_25: the words keep their uids in order, and a step given 5_1..25 acts on 5_1. A view over 10,000
characters, one taken with full: true included, is cut at a line, and its note gives the take_snapshot call that reads
on and the headings below the cut: take_snapshot's after, a uid, gives the lines after that element: give it a
heading's uid to read on from that heading.

"""


def _worker(state, tabs, workers, session, tab):
    try:
        target = tabs.target(session, tab)
    except cdp.CdpError:
        # Only a tab found closed loses its process; a passing failure leaves its process and uids alone.
        if tools._closed(state, tab):
            workers.drop(tab)
        raise
    return workers.get(tab, target, tabs.profile(session), state.tab(tab).made)


def _recorded(call, run):
    try:
        result = run()
    except Exception as exc:
        call.answered("error: %s" % exc)
        raise
    call.answered(result if isinstance(result, str) else result["content"][0]["text"])
    return result


def queue_steps(state, tabs, workers, allowed, runs, home=paths.RUN):
    def queue(session, arguments, began=None):
        began = began or time.monotonic()  # tab_open gives its own start: opening the tab counts toward ANSWER_WAIT
        try:
            tab = tools.text(arguments, "tab")
            if not is_id(tab):
                raise mcp.ToolError(NOT_AN_ID % tab)
            row = state.tab(tab)
            if row is None or row.session != session.id:
                raise mcp.ToolError(NOT_YOURS % tab)
        except mcp.ToolError as exc:
            # No tab of this session to number the call on, so it is a call line, never a call on another session's tab.
            record.called(record.paths(home, session)[0], "queue", arguments, time.monotonic() - began, error=str(exc))
            raise
        call = record.Call(*record.paths(home, session), tab, state.next_call(tab), "queue")
        call.asked(arguments)  # as sent, so a queue refused for its other arguments or its steps is recorded too

        def run():
            unknown = set(arguments) - {"session", "tab", "steps", "file"}
            if unknown:
                raise mcp.ToolError("queue takes session and tab, and steps or file; not %s. A tool list that shows "
                                    "other arguments is older than this server, and is listed again from your next "
                                    "turn; if it still shows them, ask the user to reconnect browserd with /mcp"
                                    % ", ".join(sorted(unknown)))
            try:
                planned = plan.load(arguments, call.outputs)
                if "file" in arguments:
                    call.loaded(planned)  # the file's steps, which the agent may rewrite
                plan.check(planned, allowed)
            except plan.StepError as exc:
                raise mcp.ToolError(str(exc))
            worker = _worker(state, tabs, workers, session, tab)

            def work(progress):
                with worker.lock:
                    devtools, page_id, restarted = worker.ensure()
                    result = steps.run(devtools, page_id, planned, call, restarted, worker.target_id,
                                       worker.connect, worker.watcher, progress, worker.recorder)
                    report = result["content"][0]["text"]
                    if report.startswith(steps.STOPPED):
                        # The result is not an error, so the server's line for the call says ok; this one says it stopped.
                        mcp.log("queue on tab %s stopped %s" % (tab, report.splitlines()[0][len(steps.STOPPED):]))
                        if steps.LOST_PAGE in report:
                            # It renumbered its pages after reconnecting; the next queue pairs a new process and notes the
                            # restart.
                            devtools.close()
                    return result

            started = Run(session.id, tab, planned, call, work, lambda: state.touch(session.id, time.time()),
                          worker.pause)
            going = runs.start(started)
            if going:
                raise mcp.ToolError("tab %s is still running %s: queue_wait with run %s waits for it, and "
                                    "queue_cancel stops it" % (tab, going, going))
            return runs.answer(started, began)

        return _recorded(call, run)

    return queue


def run_tools(state, runs, home=paths.RUN):
    def reached(session, arguments, tool, began):
        try:
            given = tools.text(arguments, "run")
            run = runs.get(given)
            if run is None or run.session != session.id:
                raise mcp.ToolError("your session has no run %s: a queue gives a run's id when its steps are still "
                                    "running after %gs, and browserd forgets its runs when it restarts"
                                    % (given, ANSWER_WAIT))
        except mcp.ToolError as exc:
            record.called(record.paths(home, session)[0], tool, arguments, time.monotonic() - began, error=str(exc))
            raise
        return run

    def queue_wait(session, arguments):
        began = time.monotonic()
        run = reached(session, arguments, "queue_wait", began)
        call = record.Call(run.call.log, run.call.outputs, run.tab, state.next_call(run.tab), "queue_wait")
        call.asked(arguments)
        return _recorded(call, lambda: runs.answer(run, began))

    def queue_cancel(session, arguments):
        began = time.monotonic()
        run = reached(session, arguments, "queue_cancel", began)
        call = record.Call(run.call.log, run.call.outputs, run.tab, state.next_call(run.tab), "queue_cancel")
        call.asked(arguments)

        def cancel():
            run.cancel()
            return runs.answer(run, began)

        return _recorded(call, cancel)

    asked = {"type": "object", "required": ["session", "run"], "additionalProperties": False,
             "properties": {"session": {"type": "string", "description": "your session id, from session_start"},
                            "run": {"type": "string", "description": "the run's id, like k3f9-007, from the queue "
                                                                     "or tab_open that answered it was still running"}}}
    return [
        {"name": "queue_wait", "run": tools.refusing(tools.in_session(state, queue_wait)),
         "description": "Wait up to %gs for a run: the steps of a queue (or tab_open's steps) still running when it "
                        "answered. Answers once they end, with the rest of their report; else with what they did since "
                        "the last answer and the step running. Call it again to wait on." % ANSWER_WAIT,
         "inputSchema": asked},
        {"name": "queue_cancel", "run": tools.refusing(tools.in_session(state, queue_cancel)),
         "description": "Stop a run: no further step of it begins, and a step still running after %gs is stopped with "
                        "its tab's chrome-devtools-mcp, so that tab's element uids are gone; a script stopped that way "
                        "may go on in the page until it navigates. Answers with the rest of the run's report."
                        % STOP_WAIT,
         "inputSchema": asked},
    ]


def queue_tool(state, tabs, workers, allowed, runs, home=paths.RUN):
    return {
        "name": "queue",
        "run": tools.refusing(tools.in_session(state, queue_steps(state, tabs, workers, allowed, runs, home))),
        "description": QUEUE_HELP % (steps.REPLY_MOST,
                                     os.path.join(home, "outputs", "<profile>", "<session>-<label>", ""),
                                     devtools.ROOTS_TEXT, ANSWER_WAIT),
        "inputSchema": {
            "type": "object", "required": ["session", "tab"], "additionalProperties": False,
            "properties": {
                "session": {"type": "string", "description": "your session id, from session_start"},
                "tab": {"type": "string", "description": "a tab id from tab_open or tab_list"},
                "steps": {"type": "array", "items": {"type": "object"},
                          "description": STEPS_HELP.replace("__KEY__", system.COMMAND_KEY)
                                         + plan.describe(allowed)},
                "file": {"type": "string",
                         "description": "path to a JSON file holding the steps, relative to your session's outputs "
                                        "folder or absolute"},
            },
        },
    }


def session_tools(state, tabs, workers, allowed, runs, home=paths.RUN):
    queue = queue_steps(state, tabs, workers, allowed, runs, home)
    return (tools.tab_tools(state, tabs, workers, queue, home) + [queue_tool(state, tabs, workers, allowed, runs, home)]
            + run_tools(state, runs, home))
