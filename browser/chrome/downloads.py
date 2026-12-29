"""Each profile's downloads: saved in a folder of its own, and heard so the step that began one can say where it went
(chrome-devtools-mcp's reply never names it)."""

import collections
import os
import threading
import time

from ..protocol import mcp
from . import cdp
from ..protocol.ws import WebSocketError

POLL = 0.5
READY_WAIT = 2.0  # seconds
RETRY = 0.5  # seconds
KEPT = 500
AGAIN = 30.0  # seconds
BEHIND = 2.0  # seconds


class Folder(threading.Thread):
    def __init__(self, name, folder, connect, running, stopping=lambda: False):
        super().__init__(daemon=True)
        self.name, self.folder = name, folder
        self._connect, self._running, self._stopping = connect, running, stopping
        self._ended = threading.Event()
        self._set = threading.Event()
        self._browser = None
        self._told = False
        self._leaving = False
        self._lock = threading.Lock()
        self._heard = collections.OrderedDict()

    def ready(self, wait=READY_WAIT):
        return self._set.wait(wait)

    def alive(self):
        return self.is_alive() and not self._leaving  # as run ends, _leaving is set before is_alive turns False

    def run(self):
        self._told = False
        try:
            while not self._ended.is_set() and not self._stopping():
                try:
                    self._keep()
                except Exception as exc:  # whatever it was, a Chrome still running gets the folder set again
                    if self._stopping() or not self._still_running():
                        break
                    if not self._told:
                        mcp.log("the %s Chrome's downloads: could not keep them in %s (%s); trying again every %gs"
                                % (self.name, self.folder, exc, RETRY))
                        self._told = True
                    self._ended.wait(RETRY)
                    continue
                if not self._still_running():
                    break
        finally:
            self._leaving = True
            self._set.clear()

    def _keep(self):
        browser = self._browser = self._connect()  # the checks close it, as a dropped connection
        try:
            os.makedirs(self.folder, exist_ok=True)
            # Lasts only while this connection stays open, and only this connection then hears where each file went:
            # README.md, "Agent Gotchas & Invariants".
            browser.call("Browser.setDownloadBehavior", behavior="allow", downloadPath=self.folder, eventsEnabled=True)
            self._set.set()
            if self._told:
                mcp.log("the %s Chrome's downloads: kept in %s again" % (self.name, self.folder))
                self._told = False
            set_at = time.monotonic()
            while not self._ended.is_set() and not self._stopping():
                event = browser.next_event(POLL)
                if event is not None:
                    self._hear(event)
                elif time.monotonic() - set_at > AGAIN:
                    # Another program on the Chrome's port (a script's connectOverCDP) may have set its own; this
                    # takes the folder back, and changes nothing when it had not.
                    browser.call("Browser.setDownloadBehavior", behavior="allow", downloadPath=self.folder,
                                 eventsEnabled=True)
                    set_at = time.monotonic()
        finally:
            self._set.clear()
            browser.close()

    def _still_running(self):
        try:
            return self._running()
        except (cdp.CdpError, OSError):
            return True  # not known to have quit, so tried again

    def _hear(self, event):
        method, params = event.get("method"), event.get("params", {})
        with self._lock:
            if method == "Browser.downloadWillBegin":
                self._heard[params.get("guid")] = {"frame": params.get("frameId"), "name": params.get("suggestedFilename", ""),
                                                   "state": "inProgress", "path": None}
                while len(self._heard) > KEPT:
                    self._heard.popitem(last=False)
            elif method == "Browser.downloadProgress":
                download = self._heard.get(params.get("guid"))
                if download is not None:
                    download["state"] = params.get("state", download["state"])
                    download["path"] = params.get("filePath") or download["path"]

    def download(self, guid):
        with self._lock:
            found = self._heard.get(guid)
            return dict(found) if found else None

    def begun_in(self, frames):
        with self._lock:
            return [guid for guid, download in self._heard.items() if download["frame"] in frames]

    def stop(self):
        self._ended.set()


class Watcher(threading.Thread):
    def __init__(self, target, connect, folder=lambda: None):
        super().__init__(daemon=True)
        self._target, self._connect, self._folder = target, connect, folder
        self._stopping = threading.Event()
        self._ready = threading.Event()
        self._lock = threading.Lock()
        self._popups = set()
        self._heard = []

    def start_listening(self):
        self.start()
        self._ready.wait(READY_WAIT)

    def run(self):
        try:
            browser = self._connect()
            try:
                session = browser.call("Target.attachToTarget", targetId=self._target, flatten=True)["sessionId"]
                browser.call("Page.enable", session)
                browser.call("Target.setDiscoverTargets", discover=True)
                self._ready.set()
                while not self._stopping.is_set():
                    event = browser.next_event(POLL)
                    if event is not None:
                        self._hear(event, session)
            finally:
                browser.close()
        except (cdp.CdpError, WebSocketError, OSError):
            pass  # a tab closed or unreachable starts no download a step could report
        finally:
            self._ready.set()

    def _hear(self, event, session):
        method, params = event.get("method"), event.get("params", {})
        with self._lock:
            if method == "Target.targetCreated":
                info = params.get("targetInfo", {})
                if info.get("openerId") in self._popups | {self._target}:
                    self._popups.add(info["targetId"])
            elif event.get("sessionId") != session:
                return
            elif method == "Page.downloadWillBegin":
                self._begun(params.get("guid"), params.get("suggestedFilename", ""))
            elif method == "Page.downloadProgress":  # never names where it went, which only the Folder hears
                for download in self._heard:
                    if download["guid"] == params.get("guid"):
                        download["state"] = params.get("state", download["state"])
                        if download["state"] != "inProgress" and download["ended"] is None:
                            download["ended"] = time.monotonic()

    def _begun(self, guid, name):
        if all(download["guid"] != guid for download in self._heard):
            self._heard.append({"guid": guid, "name": name, "state": "inProgress", "path": None, "taken": None,
                                "ended": None})

    def _now(self, download, folder):
        heard = folder.download(download["guid"]) if folder is not None else None
        if heard is not None:
            path = heard["path"]
            if heard["state"] == "completed" and path is None:
                # Chrome need not name the file; the Folder's own copy of the name, when it is there, is where it went.
                guess = os.path.join(folder.folder, heard["name"])
                path = guess if heard["name"] and os.path.isfile(guess) else None
            return heard["state"], path
        # The Folder can hear a moment after the tab, so an ended download waits BEHIND for it. One it never hears of
        # began while its connection was down, or was let go, and has no path to give.
        if folder is not None and download["ended"] is not None and time.monotonic() - download["ended"] < BEHIND:
            return "inProgress", None
        return download["state"], download["path"]

    def take(self, wait):
        deadline = time.monotonic() + wait
        # Asked every take, since a Chrome started again has a new one, but once, since finding it can ask the OS.
        folder = self._folder()
        while True:
            with self._lock:
                if folder is not None:
                    # A popup's downloads begin in its own frame, which only the Folder hears.
                    for guid in folder.begun_in(self._popups):
                        heard = folder.download(guid)
                        if heard is not None:  # None once the Folder has let it go, as KEPT newer ones began
                            self._begun(guid, heard["name"])
                now = [(download, self._now(download, folder)) for download in self._heard]
                begun = [state for download, (state, _) in now if download["taken"] is None]
                if all(state != "inProgress" for state in begun) or time.monotonic() >= deadline:
                    taken = []
                    for download, (state, path) in now:
                        if download["taken"] != state:  # one taken in progress is taken again when it ends
                            download["taken"] = state
                            taken.append({"name": download["name"], "state": state, "path": path})
                    return taken
            time.sleep(0.1)

    def stop(self):
        self._stopping.set()
