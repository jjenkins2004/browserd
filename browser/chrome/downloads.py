"""Each profile's downloads: saved in a folder of its own, and heard so the step that began one can say where it went
(chrome-devtools-mcp's reply never names it)."""

import collections
import os
import threading
import time

from ..protocol import mcp
from . import cdp, listener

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
        self._ended, self._set, self._lock = threading.Event(), threading.Event(), threading.Lock()
        self._told = self._leaving = False
        self._heard = collections.OrderedDict()

    def ready(self, wait=READY_WAIT):
        return self._set.wait(wait)

    def alive(self):
        return self.is_alive() and not self._leaving  # as run ends, _leaving is set before is_alive turns False

    def run(self):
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
        guid = params.get("guid")
        with self._lock:
            if method == "Browser.downloadWillBegin":
                self._heard[guid] = {"frame": params.get("frameId"), "name": params.get("suggestedFilename", ""),
                                     "state": "inProgress", "path": None}
                if len(self._heard) > KEPT:
                    self._heard.popitem(last=False)
            elif method == "Browser.downloadProgress" and guid in self._heard:
                download = self._heard[guid]
                download["state"] = params.get("state", download["state"])
                download["path"] = params.get("filePath") or download["path"]

    def download(self, guid):
        with self._lock:
            return dict(self._heard[guid]) if guid in self._heard else None

    def begun_in(self, frames):
        with self._lock:
            return [guid for guid, download in self._heard.items() if download["frame"] in frames]

    def stop(self):
        self._ended.set()


class Watcher(listener.Listener):
    READY_WAIT = READY_WAIT

    def __init__(self, target, connect, folder=lambda: None):
        super().__init__(target, connect)
        self._folder = folder
        self._lock = threading.Lock()
        self._popups = set()
        self._heard = {}

    def listen(self, browser, session):
        browser.call("Target.setDiscoverTargets", discover=True)
        self.ready.set()
        while not self.stopping.is_set():
            event = browser.next_event(POLL)
            if event is not None:
                self._hear(event, session)

    def _hear(self, event, session):
        method, params = event.get("method"), event.get("params", {})
        guid = params.get("guid")
        with self._lock:
            if method == "Target.targetCreated":
                info = params.get("targetInfo", {})
                if info.get("openerId") in self._popups | {self.target}:
                    self._popups.add(info["targetId"])
            elif event.get("sessionId") != session:
                return
            elif method == "Page.downloadWillBegin":
                self._begun(guid, params.get("suggestedFilename", ""))
            elif method == "Page.downloadProgress" and guid in self._heard:
                # Never names where it went, which only the Folder hears.
                download = self._heard[guid]
                download["said"] = params.get("state", download["said"])
                if download["said"] != "inProgress" and download["ended"] is None:
                    download["ended"] = time.monotonic()

    def _begun(self, guid, name):
        self._heard.setdefault(guid, {"name": name, "said": "inProgress", "ended": None, "taken": None})

    def _look(self, guid, download, folder):
        heard = folder.download(guid) if folder is not None else None
        if heard is None:
            # The Folder can hear a moment after the tab, so an ended download waits BEHIND for it. One it never hears
            # of began while its connection was down, or was let go, and has no path to give.
            ended = download["ended"]
            waits = folder is not None and ended is not None and time.monotonic() - ended < BEHIND
            heard = {"state": "inProgress" if waits else download["said"], "path": None}
        elif heard["state"] == "completed" and heard["path"] is None:
            # Chrome need not name the file; the Folder's own copy of the name, when it is there, is where it went.
            guess = os.path.join(folder.folder, heard["name"])
            heard["path"] = guess if os.path.isfile(guess) else None
        download["state"], download["path"] = heard["state"], heard["path"]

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
                for guid, download in self._heard.items():
                    self._look(guid, download, folder)
                known = self._heard.values()
                waiting = any(each["taken"] is None and each["state"] == "inProgress" for each in known)
                if not waiting or time.monotonic() >= deadline:
                    # One taken in progress is taken again when it ends.
                    new = [each for each in known if each["taken"] != each["state"]]
                    for each in new:
                        each["taken"] = each["state"]
                    return [{"name": each["name"], "state": each["state"], "path": each["path"]} for each in new]
            time.sleep(0.1)
