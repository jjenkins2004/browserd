"""The browser MCP server's process: serves the tools, from tools.py and queue_tools.py, and the browserd page.
cli/service.py runs it in the background (browserd start); README.md covers the lifecycle.
"""

import contextlib
import os
import pathlib
import sqlite3
import sys
import threading
import time

from . import queue_tools, system, tools
from .chrome import cdp
from .config import paths, ports
from .dashboard import page
from .protocol import mcp
from .steps import plan, runs
from .tabs import devtools, sessions, worker
from .chrome.chromes import Chromes
from .records.state import State
from .tabs.tabs import Tabs

HOST = ports.HOST
PORT = ports.MCP
URL = "http://%s:%d%s" % (HOST, PORT, mcp.PATH)
NAME = "browserd"
ROOT = paths.ROOT
RUN = paths.RUN
PID_FILE = os.path.join(RUN, "server.pid")
LOG_FILE = os.path.join(paths.LOGS, "server.log")
DEVTOOLS_LOGS = os.path.join(paths.LOGS, "devtools")
STATE_FILE = os.path.join(RUN, "state.db")
PAUSE_POLL = 60.0  # seconds


def _allowed_tools():
    os.makedirs(DEVTOOLS_LOGS, exist_ok=True)
    # No Chrome's address: listing the tools needs none.
    with contextlib.closing(devtools.Devtools(os.path.join(DEVTOOLS_LOGS, "tools.log"))) as process:
        return plan.chrome_tools(process)


def _pause_idle(state, workers, stopping):
    while not stopping.wait(PAUSE_POLL):
        now = time.time()
        for session in state.open_sessions():
            if sessions.paused(session, now):
                still = lambda: sessions.paused(state.session(session.id), time.time())  # a call may resume it
                stopped = workers.pause([tab.id for tab in state.session_tabs(session.id)], still)
                if stopped:
                    mcp.log("session %s is paused, so %d chrome-devtools-mcp process(es) stopped"
                            % (session.id, stopped))


def serve():
    os.makedirs(DEVTOOLS_LOGS, exist_ok=True)
    state, chromes = State(STATE_FILE), Chromes(os.path.join(RUN, "downloads"))
    tabs = Tabs(state, cdp.Browser, chromes.ensure)
    workers = worker.Workers(DEVTOOLS_LOGS, downloads_of=chromes.downloads)
    reserved = (PORT, page.PORT)
    served = queue_tools.session_tools(state, tabs, workers, _allowed_tools(), runs.Runs())
    served += tools.profile_tools(state, chromes, tabs, workers, reserved)
    # A port another program holds fails the start here, before the pid file is written.
    server = mcp.Server(HOST, PORT, served, NAME)
    page_server = page.Page(HOST, page.PORT, state, reserved, chromes, tabs, workers)
    stopping, requests = threading.Event(), set()

    def on_request(kind):
        requests.add(kind)
        # Only a restart, from browserd restart, keeps every Chrome and session; a stop at any point quits them.
        mcp.log("%s, as asked to %s" % ("restarting" if requests == {"restart"} else "stopping", kind))
        # shutdown waits for serve_forever to return, which may run on the thread that asked, so it needs another.
        threading.Thread(target=server.shutdown, daemon=True).start()

    # Listened for before serving, so a browserd stop at any point from here still stops the server and every Chrome, a
    # start under way included.
    system.listen_for_stop(RUN, on_request)
    os.makedirs(RUN, exist_ok=True)
    pathlib.Path(PID_FILE).write_text(str(os.getpid()))
    chromes.adopt(state.profiles())
    threading.Thread(target=page_server.serve_forever, daemon=True).start()
    threading.Thread(target=_pause_idle, args=(state, workers, stopping), daemon=True).start()
    mcp.log("serving %s, and the page at http://%s:%d/ (pid %d)" % (URL, HOST, page.PORT, os.getpid()))
    try:
        server.serve_forever()
    finally:
        stopping.set()
        page_server.shutdown()
        workers.stop_all()
        if requests != {"restart"}:
            chromes.quit_all(state.profiles())
            state.close_all(time.time())
        server.server_close()
        page_server.server_close()
        state.close()
        with contextlib.suppress(OSError):
            if pathlib.Path(PID_FILE).read_text().strip() == str(os.getpid()):
                os.remove(PID_FILE)
        mcp.log("stopped")


if __name__ == "__main__":
    # The log holds page titles, URLs and what was typed, which the OS's own code page may not have.
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    if system.python_problem():
        mcp.log("could not start: %s" % system.python_problem())
        raise SystemExit(1)
    try:
        serve()
    except (cdp.CdpError, OSError, sqlite3.Error, system.Unanswered) as exc:
        mcp.log("could not start: %s" % exc)
        raise SystemExit(1)
