"""state.db, browserd's own records in one SQLite file: the profiles, the sessions, their tabs, which tabs need the
user's input, and how many calls each tab has had."""

import sqlite3
import threading
from typing import NamedTuple

from ..chrome.profiles import Profile

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    name TEXT PRIMARY KEY COLLATE NOCASE,
    folder TEXT NOT NULL UNIQUE COLLATE NOCASE,
    port INTEGER NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    profile TEXT NOT NULL COLLATE NOCASE,
    label TEXT NOT NULL,
    started REAL NOT NULL,
    last_call REAL NOT NULL,
    closed REAL
);
CREATE TABLE IF NOT EXISTS tabs (
    id TEXT PRIMARY KEY,
    profile TEXT NOT NULL COLLATE NOCASE,
    target TEXT NOT NULL,
    session TEXT,
    made REAL NOT NULL,
    closed REAL
);
CREATE TABLE IF NOT EXISTS needs_input (
    tab TEXT PRIMARY KEY,
    note TEXT NOT NULL,
    since REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS calls (
    tab TEXT PRIMARY KEY,
    made INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS tabs_by_target ON tabs (profile, target);
CREATE INDEX IF NOT EXISTS tabs_by_session ON tabs (session);
"""


class Session(NamedTuple):
    id: str
    profile: str
    label: str
    started: float
    last_call: float
    closed: float | None


class Tab(NamedTuple):
    id: str
    profile: str
    target: str
    session: str | None
    made: float
    closed: float | None


class State:
    def __init__(self, path):
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._lock = threading.Lock()
        with self._lock:
            self._db.executescript(SCHEMA)

    def _run(self, sql, *args):
        with self._lock:
            return self._db.execute(sql, args).fetchall()

    def _all(self, kind, sql, *args):
        return [kind(*row) for row in self._run(sql, *args)]

    def _one(self, kind, sql, *args):
        return next(iter(self._all(kind, sql, *args)), None)

    def profiles(self):
        return self._all(Profile, "SELECT name, folder, port FROM profiles ORDER BY name")

    def profile(self, name):
        return self._one(Profile, "SELECT name, folder, port FROM profiles WHERE name = ?", name)

    def add_profile(self, profile):
        self._run("INSERT INTO profiles (name, folder, port) VALUES (?, ?, ?)", *profile)

    def remove_profile(self, name):
        self._run("DELETE FROM profiles WHERE name = ?", name)

    def add_session(self, session):
        self._run("INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?)", *session)

    def session(self, session_id):
        return self._one(Session, "SELECT * FROM sessions WHERE id = ?", session_id)

    def open_sessions(self, profile=None):
        return self._all(Session, "SELECT * FROM sessions WHERE closed IS NULL AND profile = coalesce(?, profile) "
                                  "ORDER BY started", profile)

    def closed_sessions(self, profile, most):
        return self._all(Session, "SELECT * FROM sessions WHERE profile = ? AND closed IS NOT NULL "
                                  "ORDER BY closed DESC LIMIT ?", profile, most)

    def close_session(self, session_id, when):
        self._run("UPDATE sessions SET closed = ? WHERE id = ? AND closed IS NULL", when, session_id)

    def touch(self, session_id, when):
        self._run("UPDATE sessions SET last_call = ? WHERE id = ?", when, session_id)

    def add_tab(self, tab):
        self._run("INSERT INTO tabs VALUES (?, ?, ?, ?, ?, ?)", *tab)

    def tab(self, tab_id):
        return self._one(Tab, "SELECT * FROM tabs WHERE id = ?", tab_id)

    def tab_for_target(self, profile, target):
        return self._one(Tab, "SELECT * FROM tabs WHERE profile = ? AND target = ? ORDER BY made DESC LIMIT 1", profile,
                         target)

    def open_tabs(self, profile):
        return self._all(Tab, "SELECT * FROM tabs WHERE profile = ? AND closed IS NULL", profile)

    def session_tabs(self, session_id):
        return self._all(Tab, "SELECT * FROM tabs WHERE session = ? AND closed IS NULL ORDER BY made", session_id)

    def give_tab(self, tab_id, session_id):
        self._run("UPDATE tabs SET session = ? WHERE id = ?", session_id, tab_id)

    def close_tab(self, tab_id, when):
        with self._lock:
            self._db.execute("UPDATE tabs SET closed = ? WHERE id = ? AND closed IS NULL", (when, tab_id))
            self._db.execute("DELETE FROM needs_input WHERE tab = ?", (tab_id,))

    def close_all(self, when):
        with self._lock:
            self._db.execute("UPDATE sessions SET closed = ? WHERE closed IS NULL", (when,))
            self._db.execute("UPDATE tabs SET closed = ? WHERE closed IS NULL", (when,))
            self._db.execute("DELETE FROM needs_input")

    def mark_needs_input(self, tab_id, note, when):
        # From tabs, so a tab closed meanwhile gets no mark; one marked already keeps its since.
        self._run("INSERT INTO needs_input SELECT ?, ?, ? FROM tabs WHERE id = ? AND closed IS NULL "
                  "ON CONFLICT (tab) DO UPDATE SET note = excluded.note", tab_id, note, when, tab_id)

    def clear_needs_input(self, tab_id):
        self._run("DELETE FROM needs_input WHERE tab = ?", tab_id)

    def needs_input(self):
        return {tab: (note, since) for tab, note, since in self._run("SELECT tab, note, since FROM needs_input")}

    def next_call(self, tab_id):
        with self._lock:
            self._db.execute("INSERT INTO calls VALUES (?, 1) ON CONFLICT (tab) DO UPDATE SET made = made + 1",
                             (tab_id,))
            return self._db.execute("SELECT made FROM calls WHERE tab = ?", (tab_id,)).fetchone()[0]

    def close(self):
        with self._lock:
            self._db.close()
