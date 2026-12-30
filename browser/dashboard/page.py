"""The browserd page's server: the page itself, GET /state and a POST per action. README.md, "Agent Gotchas &
Invariants", says what each request must carry and why the page has a port of its own."""

import os
import pathlib
import secrets
import time

from ..chrome import cdp, profiles
from ..config import ports
from ..protocol import mcp, web
from ..tabs import sessions

PORT = ports.PAGE
UI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui")
PARTS = ("base", "header", "needs", "profile_tab", "profile", "session", "tab", "by_hand", "new_profile", "page")
TOKEN = "X-Browserd-Token"
CLOSED_SHOWN = 10
# unsafe-inline since the page is one inline script; frame-ancestors since a page framing it could steer a click.
POLICY = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; "
          "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")


class Page(web.Server):
    def __init__(self, host, port, state, reserved, chromes, tabs, workers):
        self.state, self.reserved, self.chromes = state, reserved, chromes
        self.tabs, self.workers = tabs, workers
        self.token = secrets.token_urlsafe(24)
        super().__init__(host, port, Handler)
        self.origins = {"http://" + name for name in self.hosts}

    def snapshot(self):
        known, now, needs = self.state.profiles(), time.time(), self.state.needs_input()
        return {"profiles": [self._shown(profile, now, needs) for profile in known],
                "folders": profiles.free_folders(known)}

    def _shown(self, profile, now, needs):
        pid = error = None
        try:
            pid = cdp.owner(profile.folder)
        except cdp.CdpError:
            pass  # the OS could not say; the page's next poll asks again
        try:
            listed, _ = self.tabs.listing(profile)
        except cdp.GONE as exc:
            listed, error = [], "could not list the %s Chrome's tabs: %s" % (profile.name, exc)
        here = [session for session in self.state.open_sessions() if session.profile.lower() == profile.name.lower()]
        by_hand, by_session = [], {session.id: [] for session in here}
        for row, info in listed:
            tab = {"id": row.id, "title": info.get("title") or "", "url": info.get("url", "")}
            if row.id in needs:
                tab["needs_input"] = dict(zip(("note", "since"), needs[row.id]))
            # A tab whose session closed as it opened (a tab_open or popup under way) is shown with those by hand, so it
            # can still be closed.
            by_session.get(row.session, by_hand).append(tab)
        return {
            "name": profile.name, "folder": profile.folder, "port": profile.port, "pid": pid, "error": error,
            "sessions": [{"id": session.id, "label": session.label, "last_call": session.last_call,
                          "state": "paused" if sessions.paused(session, now) else "active",
                          "tabs": by_session[session.id]} for session in here],
            "by_hand": by_hand,
            "closed": [{"id": session.id, "label": session.label, "closed": session.closed}
                       for session in self.state.closed_sessions(profile.name, CLOSED_SHOWN)],
        }

    def _session(self, body):
        given = body.get("session")
        session = self.state.session(given) if sessions.is_id(given) else None
        if session is None or session.closed is not None:
            raise cdp.CdpError("there is no open session %r" % given)
        return session

    def _profile(self, body):
        name = body.get("profile")
        profile = self.state.profile(name) if isinstance(name, str) else None
        if profile is None:
            raise profiles.ProfileError("there is no profile named %r" % name)
        return profile

    def _close(self, session):
        self.workers.drop(*self.tabs.close_session(session))
        mcp.log("the page closed session %s (%s)" % (session.id, session.label))
        return session.id

    def new_profile(self, body):
        made = profiles.make(self.state, body.get("name"), body.get("folder") or None, self.reserved)
        return ({"name": made.name, "folder": made.folder, "port": made.port},
                "made the profile %s, %s on port %d" % (made.name, made.folder, made.port))

    def open_chrome(self, body):
        profile = self._profile(body)
        self.chromes.window(profile)
        return {"opened": profile.name}, "brought the %s Chrome to the front" % profile.name

    def quit_chrome(self, body):
        profile = self._profile(body)
        tabs = [row.id for row in self.state.open_tabs(profile.name)]
        self.chromes.quit(profile)
        self.workers.drop(*tabs)
        return {"quit": profile.name}, "quit the %s Chrome" % profile.name

    def delete_profile(self, body):
        gone = profiles.delete(self.state, self.chromes, self.tabs, self.workers, body.get("profile"),
                               close_sessions=True)
        kept = "keeping" if os.path.isdir(gone.folder) else "removing"
        return {"deleted": gone.name}, "deleted the profile %s, %s its folder %s" % (gone.name, kept, gone.folder)

    def show_tab(self, body):
        tab = _tab(body)
        self.tabs.show(None, tab)
        return {"shown": tab}, None

    def close_tab(self, body):
        tab = _tab(body)
        self.tabs.close(None, tab)
        self.workers.drop(tab)
        return {"closed": [tab]}, "closed tab %s" % tab

    def close_session(self, body):
        return {"closed": [self._close(self._session(body))]}, None

    def close_paused(self, body):
        closed = []
        for listed in self.state.open_sessions():
            # Read again: closing the ones before takes seconds, and a call may have resumed this one.
            session = self.state.session(listed.id)
            if sessions.paused(session, time.time()):
                closed.append(self._close(session))
        return {"closed": closed}, None

    def hand_over(self, body):
        session, tab = self._session(body), _tab(body)
        self.tabs.hand_over(tab, session)
        return ({"handed": tab, "to": session.id},
                "handed tab %s to session %s (%s)" % (tab, session.id, session.label))


# /close-paused and /handover are served, though no button of ui/ posts either.
ACTIONS = {"/profiles": Page.new_profile, "/open": Page.open_chrome, "/quit-chrome": Page.quit_chrome,
           "/delete-profile": Page.delete_profile, "/show": Page.show_tab, "/close-tab": Page.close_tab,
           "/close-session": Page.close_session, "/close-paused": Page.close_paused, "/handover": Page.hand_over}


def _tab(body):
    return body["tab"] if isinstance(body.get("tab"), str) else ""  # refused as no tab id at all


def _read(name):
    return pathlib.Path(UI, name).read_text(encoding="utf-8")


def assemble(token):
    script = "\n".join(_read(part + ".js") for part in PARTS)
    html = _read("page.html").replace("__STYLE__", _read("page.css")).replace("__SCRIPT__", script)
    return html.replace("__TOKEN__", token).encode()


class Handler(web.Handler):
    max_body = 64 << 10
    answer_headers = {"Cache-Control": "no-store", "Content-Security-Policy": POLICY, "X-Frame-Options": "DENY"}

    def refusal(self):
        page, origin = self.server, self.headers.get("Origin")
        foreign = origin not in page.origins if origin is not None else self.command == "POST"
        if self.headers.get("Host") not in page.hosts or foreign:
            return 403, "only the browserd page itself may ask this"
        given = self.headers.get(TOKEN, "").encode()
        if (self.command, self.path) != ("GET", "/") and not secrets.compare_digest(given, page.token.encode()):
            return 403, "reload the page: this request's token is not the one this server gave"
        return None

    def do_GET(self):
        refused = self.refusal() if self.path in ("/", "/state") else (404, "no such page")
        if refused:
            return self.refuse(*refused)
        if self.path == "/state":
            return self.send(200, self.server.snapshot())
        return self.write(200, assemble(self.server.token), {"Content-Type": "text/html; charset=utf-8"})

    def act(self, body):
        if not isinstance(body, dict):
            return self.send(400, self.error("the body is not a JSON object"))
        if self.path not in ACTIONS:
            return self.send(404, self.error("no such action"))
        try:
            answer, done = ACTIONS[self.path](self.server, body)
            if done:
                mcp.log("the page " + done)
        except (profiles.ProfileError, *cdp.GONE) as exc:
            return self.send(400, self.error(str(exc)))
        return self.send(200, answer)
