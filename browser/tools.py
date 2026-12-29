"""The tools agents call, but the queue's: session_start, the tab tools, profile_new and profile_delete; and the wrappers
queue_tools.py shares.
"""

import copy
import os
import sqlite3
import time

from .chrome import cdp, profiles
from .config import paths, ports
from .dashboard import page
from .protocol import mcp
from .records import record
from .tabs import sessions
from .records.state import Session
from .tabs.tabs import NOT_AN_ID, NOT_YOURS, is_id
from .protocol.ws import WebSocketError

NOTE_MOST = 200  # characters


def _page_url():
    return "http://%s:%d/" % (ports.HOST, page.PORT)


def refusing(run):
    def wrapped(arguments):
        try:
            return run(arguments)
        except (cdp.CdpError, profiles.ProfileError) as exc:
            raise mcp.ToolError(str(exc))
    return wrapped


def text(arguments, key):
    value = arguments.get(key)
    if not isinstance(value, str) or not value:
        raise mcp.ToolError("%s is required, as a string" % key)
    return value


def _line(tab, info):
    return "%s  %s  %s" % (tab, (info.get("title") or "")[:60], info.get("url", ""))


# queue_tools.py uses it too, but without its underscore tab_close's own closed would hide it.
def _closed(state, tab):
    row = state.tab(tab)
    return row is None or row.closed is not None


def in_session(state, run):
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
            state.touch(given, time.time())  # again, so a session whose call ran long does not count as paused
    return wrapped


def _logged(home, name, run):
    def wrapped(session, arguments):
        # A copy, as sent: plan.load rewrites tab_open's steps in place.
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
    def session_start(arguments):
        name, label = text(arguments, "profile"), arguments.get("label")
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
                "session's first tab." % (session.id, profile.name, session.id))
        # Not through _logged: a refused session_start has no session, so only the server's log has it.
        record.called(record.paths(home, session)[0], "session_start", arguments, time.time() - now, answer=said)
        return said

    def tab_open(session, arguments):
        began = time.monotonic()
        tab, info = tabs.open(session, text(arguments, "url"))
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
        wanted = arguments.get("tabs")
        if not isinstance(wanted, list) or not wanted or not all(isinstance(tab, str) and tab for tab in wanted):
            raise mcp.ToolError("tabs must be a list of one or more tab ids, like [\"k3f9\", \"m2x7\"]")
        closed, refused = [], []
        for tab in dict.fromkeys(wanted):
            try:
                tabs.close(session, tab)
            except (cdp.CdpError, WebSocketError, OSError) as exc:
                refused.append("%s: %s" % (tab, exc))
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
        tab, note, resolved = text(arguments, "tab"), arguments.get("note"), arguments.get("resolved")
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
    if queue is not None:
        opening["steps"] = {"type": "array", "items": {"type": "object"},
                            "description": "steps to run on the new tab as tab_open returns it, loaded or still "
                                           "loading, as queue's steps argument takes them, like "
                                           "[{\"tool\": \"take_snapshot\"}] to read it in this call; the reply is "
                                           "its tab id, title and URL, then the queue's report"}
    return [
        {"name": "session_start", "run": refusing(session_start),
         "description": SESSION_HELP % (sessions.PAUSE_AFTER // 60),
         "inputSchema": {"type": "object", "required": ["profile", "label"], "additionalProperties": False,
                         "properties": {
                             "profile": {"type": "string", "description": "the profile your instructions name"},
                             "label": {"type": "string",
                                       "description": "a few words saying what this session is for"}}}},
        {"name": "tab_open", "run": refusing(in_session(state, _logged(home, "tab_open", tab_open))),
         "description": "Open a URL in a new background tab of your session's profile's Chrome, starting that Chrome "
                        "first if it is not running; wait for the tab to load (up to about 30s), and return its tab "
                        "id, title and URL; a page still loading is returned as it is. The user's focus does not move."
                        + (" Given steps, it then runs them on the new tab in this same call, as queue would."
                           if queue else ""),
         "inputSchema": {"type": "object", "required": ["session", "url"], "additionalProperties": False,
                         "properties": opening}},
        {"name": "tab_list", "run": refusing(in_session(state, _logged(home, "tab_list", tab_list))),
         "description": "Every open tab of your session as: tab id, title, URL. A tab one of its pages opened (a "
                        "popup, a target=_blank link) is your session's too, and gets its id here.",
         "inputSchema": {"type": "object", "required": ["session"], "additionalProperties": False,
                         "properties": {"session": session_argument}}},
        {"name": "tab_close", "run": refusing(in_session(state, _logged(home, "tab_close", tab_close))),
         "description": "Close tabs of your session by their tab ids, every one you name in this one call: to close "
                        "several, list them all in one tab_close, never one call per tab.",
         "inputSchema": {"type": "object", "required": ["session", "tabs"], "additionalProperties": False,
                         "properties": {"session": session_argument,
                                        "tabs": {"type": "array", "items": {"type": "string"}, "minItems": 1,
                                                 "description": "tab ids from tab_open or tab_list, like "
                                                                "[\"k3f9\", \"m2x7\"]"}}}},
        {"name": "tab_needs_input",
         "run": refusing(in_session(state, _logged(home, "tab_needs_input", tab_needs_input))),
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
    def profile_new(arguments):
        name = text(arguments, "name")
        folder = next((found for found in profiles.free_folders(state.profiles())
                       if found.lower() == (profiles.PREFIX + name).lower()), None)
        made = profiles.make(state, name, folder, reserved)
        mcp.log("profile_new made the profile %s, %s on port %d" % (made.name, made.folder, made.port))
        return "made the profile %s, %s %s; session_start with profile %s starts a session on it" % (
            made.name, "taking over the logins in" if folder else "in the new folder", made.folder, made.name)

    def profile_delete(arguments):
        gone = profiles.delete(state, chromes, tabs, workers, text(arguments, "name"), close_sessions=False)
        kept = os.path.isdir(gone.folder)
        mcp.log("profile_delete deleted the profile %s, %s its folder %s" % (gone.name, "keeping" if kept else "removing",
                                                                            gone.folder))
        return "deleted the profile %s and quit its Chrome; %s" % (
            gone.name, "its folder, %s, is kept with its logins" % gone.folder if kept else "its folder was empty and is removed")

    return [
        {"name": "profile_new", "run": refusing(profile_new),
         "description": "Make a new browserd profile, a Chrome with its own logins, only when the user asks for "
                        "one. A Chrome-<name> folder no profile uses is taken over with its logins; else a new, empty "
                        "one is made. Takes no session.",
         "inputSchema": {"type": "object", "required": ["name"], "additionalProperties": False,
                         "properties": {"name": {"type": "string", "description": profiles.NAME_RULE}}}},
        {"name": "profile_delete", "run": refusing(profile_delete),
         "description": "Delete a browserd profile, only when the user asks: quit its Chrome and remove the "
                        "profile, keeping its logins. Takes no session, and is refused while the profile has any open "
                        "session, yours included.",
         "inputSchema": {"type": "object", "required": ["name"], "additionalProperties": False,
                         "properties": {"name": {"type": "string"}}}},
    ]
