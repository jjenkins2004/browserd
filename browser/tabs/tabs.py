"""Tab ids, and opening, listing, showing, closing and handing over tabs in a profile's Chrome."""

import contextlib
import sqlite3
import threading
import time

from .. import system
from ..chrome import cdp, opens
from ..records.record import LETTERS, new_id
from ..records.state import Tab

LOAD_WAIT = 10.0
NOT_AN_ID = "%r is not a tab id (four characters, like k3f9); tab_open and tab_list give tab ids"
NOT_YOURS = "no tab of this session has the id %r; tab_list gives this session's tabs"


def is_id(tab):
    return len(tab) == 4 and set(tab) <= set(LETTERS)


class Tabs:
    def __init__(self, state, connect, start=lambda profile: None):
        self._state, self._connect, self._start = state, connect, start
        self._lock = threading.Lock()  # one listing gives out ids at a time, so no page gets two

    def profile(self, owner, kind="session"):
        profile = self._state.profile(owner.profile)
        if profile is None:
            raise cdp.CdpError("%s %s's profile, %s, is gone" % (kind, owner.id, owner.profile))
        return profile

    def _pages(self, profile):
        asked = time.time()
        try:
            with contextlib.closing(self._connect(profile)) as browser:
                default = browser.call("Target.getBrowserContexts").get("defaultBrowserContextId")
                infos = browser.call("Target.getTargets")["targetInfos"]
        except cdp.NotRunning:
            return [], 0, asked  # it has no tabs, and only open starts it
        pages = [info for info in infos if info.get("type") == "page" and info.get("url") != opens.PLACEHOLDER
                 and not info.get("url", "").startswith(("devtools://", "chrome-extension://"))]
        # With no window open, Chrome unloaded its Chrome profile (../chrome/README.md), and so names none.
        if pages and not default:
            raise cdp.CdpError("the %s Chrome did not say which browser context is its Chrome profile" % profile.name)
        own = [info for info in pages if info.get("browserContextId") == default]
        return own, len(pages) - len(own), asked

    def _add(self, profile, target, session):  # call with the lock held
        while True:
            tab = Tab(new_id(4), profile.name, target, session, time.time(), None)
            try:
                self._state.add_tab(tab)
                return tab
            except sqlite3.IntegrityError:
                continue  # the id was taken once; ids are never reused, so neither are run ids

    def _sync(self, profile, own, asked):  # call with the lock held
        rows = {row.target: row for row in self._state.open_tabs(profile.name)}
        pages = {info["targetId"]: info for info in own}
        for row in list(rows.values()):
            # A tab made after Chrome was asked is missing from its answer, not closed.
            if row.target not in pages and row.made < asked:
                self._state.close_tab(row.id, time.time())
                del rows[row.target]
        for target in pages:
            if target not in rows:
                earlier = self._state.tab_for_target(profile.name, target)
                # A tab closed since Chrome was asked is going away, not new.
                if earlier is None or earlier.closed < asked:
                    rows[target] = self._add(profile, target, self._owner(profile, target, rows, pages))
        return [(rows[target], info) for target, info in pages.items() if target in rows]

    def _owner(self, profile, target, rows, pages):
        passed = set()
        while target in pages and target not in rows:
            if target in passed:
                return None  # a loop of openers
            passed.add(target)
            target = pages[target].get("openerId")
        opener = rows.get(target) or self._state.tab_for_target(profile.name, target)
        return opener.session if opener else None

    def listing(self, profile):
        own, outside, asked = self._pages(profile)
        with self._lock:
            return self._sync(profile, own, asked), outside

    def list(self, session):
        listed, outside = self.listing(self.profile(session))
        return [(row.id, info) for row, info in listed if row.session == session.id], outside

    def owned(self, session, tab):
        if not is_id(tab):
            raise cdp.CdpError(NOT_AN_ID % tab)
        row = self._state.tab(tab)
        # session None is the browserd page, which reaches every tab.
        if row is None or session is not None and row.session != session.id:
            raise cdp.CdpError((NOT_YOURS if session is not None else "no tab has the id %r") % tab)
        return row

    def _row(self, session, tab):
        row = self.owned(session, tab)
        if row.closed is not None:
            raise cdp.CdpError("tab %s is closed" % tab)
        return row

    def is_closed(self, tab):
        row = self._state.tab(tab)
        return row is None or row.closed is not None

    def target(self, session, tab):
        row = self._row(session, tab)
        own, _, _ = self._pages(self.profile(row, "tab"))
        if row.target not in {info["targetId"] for info in own}:
            self._state.close_tab(tab, time.time())
            raise cdp.CdpError("tab %s is closed" % tab)
        return row.target

    def show(self, session, tab):
        target = self.target(session, tab)
        with contextlib.closing(self._connect(self.profile(self._state.tab(tab), "tab"))) as browser:
            if not opens.show(browser, target):
                raise cdp.CdpError("tab %s is picked in the %s Chrome, but %s did not bring that Chrome to the front"
                                   % (tab, browser.profile.name, system.NAME))
            return browser.call("Target.getTargetInfo", targetId=target)["targetInfo"]

    def close(self, session, tab):
        target = self.target(session, tab)
        with contextlib.closing(self._connect(self.profile(self._state.tab(tab), "tab"))) as browser:
            browser.call("Target.closeTarget", targetId=target)
        self._state.close_tab(tab, time.time())

    def close_session(self, session):
        # Closed first, so any call of the session's made meanwhile is refused.
        self._state.close_session(session.id, time.time())
        tabs = [row.id for row in self._state.session_tabs(session.id)]
        for tab in tabs:
            with contextlib.suppress(*cdp.FAILED):  # the tab or its Chrome is gone, or the connection dropped
                self.close(None, tab)
            self._state.close_tab(tab, time.time())
        return tabs

    def hand_over(self, tab, session):
        with self._lock:
            row = self._row(None, tab)
            owner = self._state.session(row.session)
            if owner is not None and owner.closed is None:
                raise cdp.CdpError("tab %s is session %s's already; only a tab no open session owns is handed over"
                                   % (tab, row.session))
            if session.closed is not None or session.profile.lower() != row.profile.lower():
                raise cdp.CdpError("session %s is not an open session of the %s profile" % (session.id, row.profile))
            self._state.give_tab(tab, session.id)

    def open(self, session, url):
        profile = self.profile(session)
        self._start(profile)
        with contextlib.closing(self._connect(profile)) as browser:
            target = opens.tab(browser)
            with self._lock:
                # A listing between createTarget and here gave the page a tab of no session's; this session takes it.
                tab = self._state.tab_for_target(profile.name, target)
                if tab is not None and tab.closed is None:
                    self._state.give_tab(tab.id, session.id)
                else:
                    tab = self._add(profile, target, session.id)
            try:
                self._navigate(browser, target, url)
                return tab.id, browser.call("Target.getTargetInfo", targetId=target)["targetInfo"]
            except cdp.CdpError:
                with contextlib.suppress(cdp.CdpError):  # the error worth reporting is the one that got us here
                    browser.call("Target.closeTarget", targetId=target)
                self._state.close_tab(tab.id, time.time())
                raise

    def _navigate(self, browser, target, url):
        attached = cdp.attach(browser, target)
        # Listen before navigating: the load can finish before a later Page.enable would hear it.
        browser.call("Page.enable", session=attached)
        try:
            failed = browser.call("Page.navigate", session=attached, url=url).get("errorText")
        except cdp.Late:
            failed = None  # the site has not answered yet, but the tab is open
        except cdp.CdpError as exc:
            failed = str(exc).removeprefix("Page.navigate: ")  # a URL Chrome will not navigate to at all
        if failed:
            raise cdp.CdpError("could not open %s: %s" % (url, failed))
        # A page still loading is still open, and the agent can wait on what it needs.
        with contextlib.suppress(cdp.CdpError):
            browser.wait_for("Page.loadEventFired", session=attached, timeout=LOAD_WAIT)
