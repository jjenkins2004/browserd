"""The tools agents call: session_start, the tab tools, the queue, queue_wait and queue_cancel, profile_new and
profile_delete. server.py serves them; README.md, "Core Abstractions & Shared Pieces", has the path a call takes.
"""

import copy
import os
import sqlite3
import time

from . import system
from .chrome import cdp, profiles
from .config import paths, ports
from .dashboard import page
from .protocol import mcp
from .records import record
from .steps import steps
from .steps.runs import ANSWER_WAIT, STOP_WAIT, Run
from .tabs import devtools, sessions
from .records.state import Session
from .tabs.tabs import NOT_AN_ID, NOT_YOURS, is_id
from .protocol.ws import WebSocketError

NOTE_MOST = 200  # characters in a tab_needs_input note: a sentence


def _page_url():
    return "http://%s:%d/" % (ports.HOST, page.PORT)


def _refusing(run):
    """A tool body whose CdpError or ProfileError reaches the agent as a readable refusal."""
    def wrapped(arguments):
        try:
            return run(arguments)
        except (cdp.CdpError, profiles.ProfileError) as exc:
            raise mcp.ToolError(str(exc))
    return wrapped


def _text(arguments, key):
    value = arguments.get(key)
    if not isinstance(value, str) or not value:
        raise mcp.ToolError("%s is required, as a string" % key)
    return value


def _line(tab, info):
    return "%s  %s  %s" % (tab, (info.get("title") or "")[:60], info.get("url", ""))


def _closed(state, tab):
    """Whether a tab is closed, or was never given out."""
    row = state.tab(tab)
    return row is None or row.closed is not None


def _in_session(state, run):
    """A tool body run(session, arguments) for the open session its session argument names. It moves the session's
    last call to now as the call starts and as it ends, so a session at work never counts as paused."""
    def wrapped(arguments):
        given = arguments.get("session")
        if not isinstance(given, str) or not given:
            raise mcp.ToolError("session is required: call session_start first, with the profile your instructions "
                                "name, and pass the id it gives. A tool list with no session_start is older than this "
                                "server, and is listed again from your next turn")
        if not sessions.is_id(given):
            raise mcp.ToolError(sessions.NOT_AN_ID % given)
        session = state.session(given)
        if session is None:
            raise mcp.ToolError("no session has the id %r; session_start gives one" % given)
        if session.closed is not None:
            raise mcp.ToolError("session %s is closed; call session_start for a new one" % given)
        state.touch(given, time.time())
        try:
            return run(session, arguments)
        finally:
            state.touch(given, time.time())
    return wrapped


def _logged(home, name, run):
    """A tool body run(session, arguments) whose every call is a call line of the session's log (record.called)."""
    def wrapped(session, arguments):
        # A copy, as sent: steps.load rewrites tab_open's steps in place.
        began, given, outcome = time.monotonic(), copy.deepcopy(arguments), {}
        try:
            result = run(session, arguments)
            outcome["answer"] = result if isinstance(result, str) else result["content"][0]["text"]
            return result
        except Exception as exc:
            outcome["error"] = str(exc)
            raise
        finally:
            record.called(record.paths(home, session)[0], name, given, time.monotonic() - began, **outcome)
    return wrapped


SESSION_HELP = """Start a browserd session: call it once, before any other browserd tool, with the profile your
instructions name (if they name none, ask the user which) and a label of a few words saying what you are doing,
like "apply acme backend". It returns the session id every other browserd tool takes as session.

A profile is one Chrome with its own logins. A session drives only its own tabs: those it opened, those their pages
opened (a popup, a target=_blank link), and any tab the user hands it. Every agent starts its own session, a subagent
included; pass yours on only to an agent that carries on your task in your tabs.

A session closes only when the user closes it on the browserd page or browserd stops, its tabs with it; no tool closes
one or the browser. If your task says to close the browser, close every tab of your session in one tab_close
(tab_list lists them); otherwise leave them open. After %d minutes without a call or a queue running, a session is
paused and its element uids are gone; any call with its id resumes it. A closed session's id is refused: start a new one and open its tabs
again."""


def tab_tools(state, tabs, workers, queue=None, home=paths.RUN):
    """The session_start, tab_open, tab_list, tab_close and tab_needs_input tools; each call to them in a session is a
    line of its log.

    Args:
        state (State): the profiles, sessions and tabs.
        tabs (Tabs): holds the tab ids the tools hand out and accept.
        workers (Workers): each tab's Worker, dropped when its tab is closed.
        queue (callable | None): the queue's body, from queue_steps, which runs tab_open's steps on the new tab;
            without it, tab_open lists no steps argument and ignores one given.
        home (str): the records folder, which holds the logs; the checks pass one of their own.
    """
    def session_start(arguments):
        name, label = _text(arguments, "profile"), arguments.get("label")
        problem = sessions.label_problem(label)
        if problem:
            raise mcp.ToolError(problem)
        profile = state.profile(name)
        if profile is None:
            known = [p.name for p in state.profiles()]
            raise mcp.ToolError("there is no profile named %r; %s" % (name, "the profiles are %s" % ", ".join(known)
                                if known else "there are none yet: the user makes them on the browserd page, %s, or asks you to "
                                "with profile_new"
                                % _page_url()))
        now = time.time()
        while True:
            session = Session(sessions.new_id(), profile.name, label.strip(), now, now, None)
            try:
                state.add_session(session)
                break
            except sqlite3.IntegrityError:
                continue  # that id was taken; ids are never reused
        mcp.log("session %s started on %s: %s" % (session.id, profile.name, session.label))
        said = ("session %s, on the %s profile. Pass session %s to every other browserd tool; tab_open opens this "
                "session's first tab. Its outputs folder is %s."
                % (session.id, profile.name, session.id, record.paths(home, session)[1]))
        # The session's first line; a refused session_start has no session, so only the server's log has it.
        record.called(record.paths(home, session)[0], "session_start", arguments, time.time() - now, answer=said)
        return said

    def tab_open(session, arguments):
        began = time.monotonic()
        tab, info = tabs.open(session, _text(arguments, "url"))
        line = _line(tab, info)
        if queue is None or arguments.get("steps") is None:
            return line
        try:
            result = queue(session, {"session": session.id, "tab": tab, "steps": arguments["steps"]}, began)
        except (mcp.ToolError, cdp.CdpError, OSError) as exc:
            return {"content": [{"type": "text", "text": "%s\nthe tab is open, but its steps failed: %s"
                                 % (line, exc)}], "isError": True}
        first = result["content"][0]
        return dict(result, content=[dict(first, text=line + "\n" + first["text"])] + result["content"][1:])

    def tab_list(session, arguments):
        found, outside = tabs.list(session)
        workers.drop_closed(lambda tab: _closed(state, tab))
        lines = [_line(tab, info) for tab, info in found] or ["session %s has no open tabs" % session.id]
        if outside:
            lines.append("(%d tab(s) in another browser context, like Incognito, are not listed and cannot be driven)"
                         % outside)
        return "\n".join(lines)

    def tab_close(session, arguments):
        # A list, closed in one call: one call per tab was 21 to 27% of agents' calls in two benchmark runs
        # (../experiments/findings/benchmark.md, "What was fixed").
        wanted = arguments.get("tabs")
        if not isinstance(wanted, list) or not wanted or not all(isinstance(tab, str) and tab for tab in wanted):
            raise mcp.ToolError("tabs must be a list of one or more tab ids, like [\"k3f9\", \"m2x7\"]")
        closed, refused = [], []
        for tab in dict.fromkeys(wanted):  # a tab named twice is closed once
            try:
                tabs.close(session, tab)
            except (cdp.CdpError, WebSocketError, OSError) as exc:
                refused.append("%s: %s" % (tab, exc))  # the rest are still closed
                if _closed(state, tab):
                    workers.drop(tab)
                continue
            workers.drop(tab)
            closed.append(tab)
        said = "closed %s" % ", ".join(closed) if closed else "closed none"
        if refused:  # a ToolError, so the log records what was refused and what was given
            raise mcp.ToolError("\n".join([said] + ["could not close %s" % why for why in refused]))
        return said

    def tab_needs_input(session, arguments):
        tab, note, resolved = _text(arguments, "tab"), arguments.get("note"), arguments.get("resolved")
        if resolved is True and note is None:
            if not is_id(tab):
                raise mcp.ToolError(NOT_AN_ID % tab)
            row = state.tab(tab)
            if row is None or row.session != session.id:
                raise mcp.ToolError(NOT_YOURS % tab)
            state.clear_needs_input(tab)
            mcp.log("session %s cleared tab %s's mark of needing input" % (session.id, tab))
            return "tab %s no longer needs the user's input" % tab
        if resolved not in (None, False) or not isinstance(note, str) or not note.strip():
            raise mcp.ToolError("give note, what the user must do in the tab, to mark it; or resolved: true alone, "
                                "to clear its mark")
        note = note.strip()
        if len(note) > NOTE_MOST:
            raise mcp.ToolError("a note is at most %d characters: a sentence" % NOTE_MOST)
        tabs.target(session, tab)  # the session's, and open
        state.mark_needs_input(tab, note, time.time())
        mcp.log("session %s marked tab %s as needing input: %r" % (session.id, tab, note))
        return ("tab %s is marked as needing the user's input; once you are told it is done, call tab_needs_input "
                "with resolved: true" % tab)

    session_argument = {"type": "string", "description": "your session id, from session_start"}
    opening: dict = {"session": session_argument, "url": {"type": "string"}}
    # Agents read a new tab right after opening it: 7 of 11 calls of a step's name as a tool came right after a tab_open
    # (../experiments/findings/benchmark.md, "What was fixed").
    if queue is not None:
        opening["steps"] = {"type": "array", "items": {"type": "object"},
                            "description": "steps to run on the new tab as tab_open returns it, loaded or still "
                                           "loading, as queue's steps argument takes them, like "
                                           "[{\"tool\": \"take_snapshot\"}] to read it in this call; the reply is "
                                           "its tab id, title and URL, then the queue's report"}
    return [
        {"name": "session_start", "run": _refusing(session_start),
         "description": SESSION_HELP % (sessions.PAUSE_AFTER // 60),
         "inputSchema": {"type": "object", "required": ["profile", "label"], "additionalProperties": False,
                         "properties": {
                             "profile": {"type": "string", "description": "the profile your instructions name"},
                             "label": {"type": "string",
                                       "description": "a few words saying what this session is for"}}}},
        {"name": "tab_open", "run": _refusing(_in_session(state, _logged(home, "tab_open", tab_open))),
         "description": "Open a URL in a new background tab of your session's profile's Chrome, starting that Chrome "
                        "first if it is not running; wait for the tab to load (up to about 30s), and return its tab "
                        "id, title and URL; a page still loading is returned as it is. The user's focus does not move."
                        + (" Given steps, it then runs them on the new tab in this same call, as queue would."
                           if queue else ""),
         "inputSchema": {"type": "object", "required": ["session", "url"], "additionalProperties": False,
                         "properties": opening}},
        {"name": "tab_list", "run": _refusing(_in_session(state, _logged(home, "tab_list", tab_list))),
         "description": "Every open tab of your session as: tab id, title, URL. A tab one of its pages opened (a "
                        "popup, a target=_blank link) is your session's too, and gets its id here.",
         "inputSchema": {"type": "object", "required": ["session"], "additionalProperties": False,
                         "properties": {"session": session_argument}}},
        {"name": "tab_close", "run": _refusing(_in_session(state, _logged(home, "tab_close", tab_close))),
         "description": "Close tabs of your session by their tab ids, every one you name in this one call: to close "
                        "several, list them all in one tab_close, never one call per tab.",
         "inputSchema": {"type": "object", "required": ["session", "tabs"], "additionalProperties": False,
                         "properties": {"session": session_argument,
                                        "tabs": {"type": "array", "items": {"type": "string"}, "minItems": 1,
                                                 "description": "tab ids from tab_open or tab_list, like "
                                                                "[\"k3f9\", \"m2x7\"]"}}}},
        {"name": "tab_needs_input",
         "run": _refusing(_in_session(state, _logged(home, "tab_needs_input", tab_needs_input))),
         "description": "Mark a tab of your session as needing the user's input, with a note saying what they must "
                        "do in it (sign in, solve a captcha, check a form); the browserd page shows it to them. It "
                        "does not wait for them. Once you are told it is done, call it with resolved: true "
                        "to clear the mark; closing the tab clears it too.",
         "inputSchema": {"type": "object", "required": ["session", "tab"], "additionalProperties": False,
                         "properties": {"session": session_argument,
                                        "tab": {"type": "string", "description": "a tab id from tab_open or tab_list"},
                                        "note": {"type": "string",
                                                 "description": "what the user must do in the tab, in a sentence"},
                                        "resolved": {"type": "boolean",
                                                     "description": "true, without note, clears the mark"}}}},
    ]


def profile_tools(state, chromes, tabs, workers, reserved):
    """The profile_new and profile_delete tools.

    Args:
        state (State): the profiles, sessions and tabs.
        chromes (Chromes): quits a deleted profile's Chrome.
        tabs (Tabs): given to profiles.delete, which closes no session for these tools.
        workers (Workers): each tab's Worker, dropped when a deleted profile's tab opened by hand is closed.
        reserved (tuple[int, ...]): the ports the server itself holds, which no profile's Chrome may take.
    """
    def profile_new(arguments):
        name = _text(arguments, "name")
        # Chrome-<name> kept by profile_delete or the page's Delete profile comes back with its logins.
        folder = next((found for found in profiles.free_folders(state.profiles())
                       if found.lower() == (profiles.PREFIX + name).lower()), None)
        made = profiles.make(state, name, folder, reserved)
        mcp.log("profile_new made the profile %s, %s on port %d" % (made.name, made.folder, made.port))
        return "made the profile %s, %s %s; session_start with profile %s starts a session on it" % (
            made.name, "taking over the logins in" if folder else "in the new folder", made.folder, made.name)

    def profile_delete(arguments):
        gone = profiles.delete(state, chromes, tabs, workers, _text(arguments, "name"), close_sessions=False)
        kept = os.path.isdir(gone.folder)
        mcp.log("profile_delete deleted the profile %s, %s its folder %s" % (gone.name, "keeping" if kept else "removing",
                                                                            gone.folder))
        return "deleted the profile %s and quit its Chrome; %s" % (
            gone.name, "its folder, %s, is kept with its logins" % gone.folder if kept else "its folder was empty and is removed")

    return [
        {"name": "profile_new", "run": _refusing(profile_new),
         "description": "Make a new browserd profile, a Chrome with its own logins, only when the user asks for "
                        "one. A Chrome-<name> folder no profile uses is taken over with its logins; else a new, empty "
                        "one is made. Takes no session.",
         "inputSchema": {"type": "object", "required": ["name"], "additionalProperties": False,
                         "properties": {"name": {"type": "string", "description": profiles.NAME_RULE}}}},
        {"name": "profile_delete", "run": _refusing(profile_delete),
         "description": "Delete a browserd profile, only when the user asks: quit its Chrome and remove the "
                        "profile, keeping its logins. Takes no session, and is refused while the profile has any open "
                        "session, yours included.",
         "inputSchema": {"type": "object", "required": ["name"], "additionalProperties": False,
                         "properties": {"name": {"type": "string"}}}},
    ]


# QUEUE_HELP stays under Claude Code's cut on a tool's description, so STEPS_HELP holds the rest; README.md,
# "Agent Gotchas & Invariants".
QUEUE_HELP = """Run steps on one tab, top to bottom, stopping at the first that fails.

Give your session id, the tab id and steps, a list of {"tool": <name>, ...its arguments}, or file, a JSON file holding
that list. Never pass pageId: the tab chooses the page. The steps argument's description lists every tool a step may
name, with its arguments, and when to use which: chrome-devtools-mcp's tools and browserd's own, which run only as
steps, here or in tab_open's steps, and are never tools to call by themselves.

Element uids, like 1_13, come from a snapshot and stay valid on this tab until the page navigates, the element goes
away or the session is paused. Every snapshot in a report is a view: one line per element that has its own words or is
a control, in page order with its uid, indented under what holds it, so a table's cells come row by row; a native select
is one line, like combobox "Country" = "United States" (249 options). A view's header names the whole page's file.
take_snapshot also takes under, a uid, for only that element and what sits under it (a native select's options); find, a
regex, for only the lines it matches; and full: true, for its lines as chrome-devtools-mcp wrote them.

The report has one section per step, "--- <n> <tool> ok|FAILED|stopped by queue_cancel <seconds>s". A failure stops
the queue: the report says so first, names the steps not run, and ends with the page now. A step's reply over %d
characters is cut and saved whole in your session's outputs folder, %s, with every screenshot and whole-page file. A
viewport screenshot also comes back to you as an image. A step's file paths (filePath, filePaths) must be absolute and
inside %s. A queue still running after %gs answers with a run id for queue_wait.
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

take_snapshot is the default way to look, with find for only what you need. take_screenshot only for what text can't
show (a map, a canvas, layout, colour) or missed. Never both in one call.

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

Pixels: a take_screenshot of the viewport comes back as an image, half size unless scale says otherwise, and its line
gives the factor to multiply a point in it by. click_at clicks a point: with count 2, a double click; with hold, a press
kept down that many seconds; with to_x and to_y, a drag from the point to that one. move_at only moves the pointer to a
point (a hover). click_at needs on, a few words of what it presses as the screenshot shows them (on: "Insert", on:
"Bold"): it is not pressed, and the queue stops, when what is there does not carry them, as when a popup opened over it;
on: "" presses what has no words, like a canvas, a map or a drag's handle. Its line names what it pressed on. Use them
for what has no uid, like a slide, a map or a canvas, and end the queue with take_screenshot to see what they did.
Ordinary text, prices and buttons read well at half size. scale 1 is full size, for almost four times the tokens: only
for tiny or faint print that no page text gives, or an aim where a pixel or two matters (a slider, a sheet's column
edge).

Dialogs (alert, confirm and prompt; never a modal or banner the page draws itself): put a handle_dialog step right after
the step that opens one (a click, a key press), and it answers the dialog the moment it opens, or up to 5s after that
step for a late one; evaluate_script answers one that opens while its script runs with dialogAction (default accept), so
put no handle_dialog step after it; one that opens later is left open for a handle_dialog step in the next queue. When a
step opens a dialog and no handle_dialog step follows it, that step takes about 5s, counts as done, and leaves the
dialog open, blocking the page: answer it with a handle_dialog step in the next queue.

Views: 1_92 "words" is plain text; a link, button, heading or box always says what it is. Text, headings and pictures
that only repeat the link or button they sit in are left out, as are a heading and a picture that repeat a long name
right beside them. url="/jobs" is on the page's own site: put the site before it to open it. url="#main" is a place or
view on this page, url=1_49 the same address as line 1_49, and a link with no url has none; a picture's url shows only
with full: true. find reads each line's longer form, uid=1_92 StaticText "words" with its whole url; "…12" is 12 lines
it did not match. expandable without expanded: a click opens a menu or section. Names and values show as the page has
them, quotes and all, but a url over 300 characters, the page's own aside, is cut after its path, to end in ?… or #…
(full: true and the whole page's file keep it whole); a spinbutton's value= is its aria-valuenow, which some pages never
update, while expect reads the field's real value. A native select may show its first option though no one chose it;
fill it anyway. Three or more one-word text lines whose uids count up, as a canvas app like Slides draws its words or a
table its one-word cells, are one line, 5_1..25 "<words>" for uids 5_1 to 5_25: the words keep their uids in order, and
a step given 5_1..25 acts on 5_1. A long view, one taken with full: true included, is cut at a line, and its note gives
the take_snapshot call that reads on and the headings below the cut: take_snapshot's after, a uid, gives the lines after
that element: give it a heading's uid to read on from that heading.

"""


def _worker(state, tabs, workers, session, tab):
    """The Worker for a session's tab, once the tab is proven open in its profile's Chrome."""
    try:
        target = tabs.target(session, tab)
    except cdp.CdpError:
        # Only a tab found closed loses its process; a passing failure leaves its process and uids alone.
        if _closed(state, tab):
            workers.drop(tab)
        raise
    return workers.get(tab, target, tabs.profile(session), state.tab(tab).made)


def _recorded(call, run):
    """run()'s result, once what came back, or the error raised, is written to the call's record."""
    try:
        result = run()
    except Exception as exc:
        call.answered("error: %s" % exc)
        raise
    call.answered(result if isinstance(result, str) else result["content"][0]["text"])
    return result


def queue_steps(state, tabs, workers, allowed, runs, home=paths.RUN):
    """The queue's body, queue(session, arguments, began=None): run a list of steps on a session's tab through that
    tab's own process, as a runs.Run, and record the call in the session's log. It answers once the run ends or
    runs.ANSWER_WAIT after began (time.monotonic() when the call began, if before this: tab_open's steps count the time
    it took to open the tab), whichever is first.

    Args:
        state (State): the sessions and tabs.
        tabs (Tabs): resolves the tab id, and refuses a closed tab.
        workers (Workers): each tab's Worker, made on the tab's first use.
        allowed (dict): the chrome-devtools-mcp tools a step may name, from steps.chrome_tools.
        runs (Runs): every run an answer said was still running, which queue_wait and queue_cancel reach.
        home (str): the records folder, which holds the logs and outputs; the checks pass one of their own.
    """
    def queue(session, arguments, began=None):
        began = began or time.monotonic()
        try:
            tab = _text(arguments, "tab")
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
                planned = steps.load(arguments, call.outputs)
                if "file" in arguments:
                    call.loaded(planned)  # the file's steps, which the agent may rewrite
                steps.check(planned, allowed)
            except steps.StepError as exc:
                raise mcp.ToolError(str(exc))
            worker = _worker(state, tabs, workers, session, tab)

            def work(progress):
                with worker.lock:
                    devtools, page_id, restarted = worker.ensure()
                    result = steps.run(devtools, page_id, planned, call, restarted, worker.target_id,
                                       worker.connect, worker.watcher, progress, worker.recorder)
                    report = result["content"][0]["text"]
                    if report.startswith(steps.STOPPED):
                        # The result is not an error, so the server's line for the call says ok; this one says it
                        # stopped.
                        mcp.log("queue on tab %s stopped %s" % (tab, report.splitlines()[0][len(steps.STOPPED):]))
                        if steps.LOST_PAGE in report:
                            # It renumbered its pages after reconnecting; the next queue pairs a new process and notes
                            # the restart.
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
    """The queue_wait and queue_cancel tools, on the runs a queue answered were still running; each call is recorded in
    the session's log as a call on its run's tab, or, refused for its run, as a call line.

    Args:
        state (State): the sessions.
        runs (Runs): the runs, by id.
        home (str): the records folder, which holds the logs; the checks pass one of their own.
    """
    def reached(session, arguments, tool, began):
        try:
            given = _text(arguments, "run")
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
        {"name": "queue_wait", "run": _refusing(_in_session(state, queue_wait)),
         "description": "Wait up to %gs for a run: the steps of a queue (or tab_open's steps) still running when it "
                        "answered. Answers once they end, with the rest of their report; else with what they did since "
                        "the last answer and the step running. Call it again to wait on." % ANSWER_WAIT,
         "inputSchema": asked},
        {"name": "queue_cancel", "run": _refusing(_in_session(state, queue_cancel)),
         "description": "Stop a run: no further step of it begins, and a step still running after %gs is stopped with "
                        "its tab's chrome-devtools-mcp, so that tab's element uids are gone; a script stopped that way "
                        "may go on in the page until it navigates. Answers with the rest of the run's report."
                        % STOP_WAIT,
         "inputSchema": asked},
    ]


def queue_tool(state, tabs, workers, allowed, runs, home=paths.RUN):
    """The queue tool: the queue's body, from queue_steps, served as an MCP tool; it takes queue_steps' Args."""
    return {
        "name": "queue", "run": _refusing(_in_session(state, queue_steps(state, tabs, workers, allowed, runs, home))),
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
                                         + steps.describe(allowed)},
                "file": {"type": "string",
                         "description": "path to a JSON file holding the steps, relative to your session's outputs "
                                        "folder or absolute"},
            },
        },
    }


def session_tools(state, tabs, workers, allowed, runs, home=paths.RUN):
    """Every tool but profile_tools': the session and tab tools, the queue and run_tools; it takes queue_steps' Args."""
    queue = queue_steps(state, tabs, workers, allowed, runs, home)
    return (tab_tools(state, tabs, workers, queue, home) + [queue_tool(state, tabs, workers, allowed, runs, home)]
            + run_tools(state, runs, home))
