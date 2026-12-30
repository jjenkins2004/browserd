"""Each profile's Chrome: started on its first use, kept off the user's focus, its downloads saved in a folder of its
own, and quit from the browserd page or when the server stops."""

import contextlib
import os
import threading
import time

from .. import system
from ..config import paths
from ..protocol import mcp
from . import cdp, downloads, launch, opens

QUIT_WAIT = 15.0  # seconds
LOOK_AGAIN = 5.0  # seconds


def quit_chrome(profile):
    try:
        # Chrome can drop the connection before it answers.
        with contextlib.closing(cdp.Browser(profile)) as browser, contextlib.suppress(*cdp.FAILED):
            browser.call("Browser.close")
    except cdp.FAILED as exc:
        mcp.log("could not ask the %s Chrome to quit: %s" % (profile.name, exc))
        return
    deadline = time.time() + QUIT_WAIT
    while time.time() < deadline and cdp.owner(profile.folder) is not None:
        time.sleep(0.25)
    now = "has quit" if cdp.owner(profile.folder) is None else "is still running"
    mcp.log("the %s Chrome %s" % (profile.name, now))


def _put_back(profile):
    try:
        for line in opens.watch(cdp.Browser(profile)):
            mcp.log("the %s Chrome: %s" % (profile.name, line))
    except cdp.FAILED as exc:
        mcp.log("stopped putting back the tabs pages open in the %s Chrome: %s" % (profile.name, exc))


class _Chrome:
    def __init__(self):
        self.starting = threading.Lock()
        self.put_back: threading.Thread | None = None
        self.downloads: downloads.Folder | None = None
        self.looked = -LOOK_AGAIN


class Chromes:
    def __init__(self, downloads_root=None):
        # Make one Chromes only: its start locks, opens.watch threads and downloads.Folders hold only within one.
        self._lock = threading.Lock()
        self._chromes = {}
        self._downloads_root = downloads_root
        self._stopping = False

    def _chrome(self, profile):
        return self._chromes.setdefault(profile.folder, _Chrome())

    def ensure(self, profile):
        with self._chrome(profile).starting:
            if self._stopping:
                raise cdp.CdpError("browserd is stopping, so the %s Chrome is not started" % profile.name)
            was_up = cdp.owner(profile.folder) is not None
            try:
                said = launch.launch(profile)
            except cdp.CdpError:
                if not was_up:
                    # Left running, it would be refused by the next start as running without its port.
                    self._stop_started(profile)
                raise
            if not was_up:
                mcp.log("the %s Chrome: %s" % (profile.name, said))
            made = self._start_threads(profile)
        # Waited on, so a tab handed out after this saves in the folder; outside the start lock, so no other tab_open
        # waits behind it.
        self._settle(made)

    def adopt(self, profiles):
        made = []
        for profile in profiles:
            try:
                if cdp.owner(profile.folder) is not None:
                    # Its downloads too: Chrome's download behaviour went with the last server's connection.
                    made.append(self._start_threads(profile))
            except cdp.CdpError as exc:
                mcp.log("could not check whether the %s Chrome is running: %s" % (profile.name, exc))
        for folder in made:  # every Folder started first, so they are waited on together
            self._settle(folder)

    def downloads(self, profile):
        chrome = self._chrome(profile)
        with self._lock:
            if chrome.downloads is not None and chrome.downloads.alive():
                return chrome.downloads
            if self._downloads_root is None or time.monotonic() - chrome.looked < LOOK_AGAIN:
                return None
            chrome.looked = time.monotonic()  # asking the OS whether that Chrome runs is not cheap
        try:
            if cdp.owner(profile.folder) is None:
                return None
        except cdp.CdpError:
            return None
        # A Chrome adopt could not check has no Folder yet, and a tab carried over from an earlier server may be
        # driven by queues alone, which never ask ensure for one.
        self._start_downloads(profile)
        return self.downloads(profile)

    def window(self, profile):
        self.ensure(profile)
        with contextlib.closing(cdp.Browser(profile)) as browser:
            targets = browser.call("Target.getTargets")["targetInfos"]
            page = next((target["targetId"] for target in targets if target.get("type") == "page"), None)
            # Not picked: the first page Chrome lists can be an agent's newest background tab.
            if not opens.show(browser, page or opens.window(browser, opens.PLACEHOLDER), pick=False):
                raise cdp.CdpError("%s did not bring the %s Chrome to the front" % (system.NAME, profile.name))

    def quit_all(self, profiles):
        self._stopping = True
        for profile in profiles:
            try:
                self.quit(profile)
            except cdp.CdpError as exc:
                mcp.log("could not quit the %s Chrome: %s" % (profile.name, exc))

    def quit(self, profile):
        with self._chrome(profile).starting:  # so a start of it under way finishes first
            if cdp.owner(profile.folder) is not None:
                quit_chrome(profile)
                if cdp.owner(profile.folder) is not None:
                    raise cdp.CdpError("the %s Chrome is still running; see server.log in %s"
                                       % (profile.name, paths.LOGS))

    def _start_threads(self, profile):
        chrome = self._chrome(profile)
        with self._lock:
            # A thread whose Chrome quit has ended; the Chrome started again gets a new one.
            if chrome.put_back is None or not chrome.put_back.is_alive():
                chrome.put_back = threading.Thread(target=_put_back, args=(profile,), daemon=True)
                chrome.put_back.start()
        return self._start_downloads(profile)

    def _start_downloads(self, profile):
        chrome = self._chrome(profile)
        with self._lock:
            if self._downloads_root is None or chrome.downloads is not None and chrome.downloads.alive():
                return None
            chrome.downloads = downloads.Folder(
                profile.name, os.path.join(self._downloads_root, profile.name), lambda: cdp.Browser(profile),
                lambda: cdp.owner(profile.folder) is not None, lambda: self._stopping)
            chrome.downloads.start()
            return chrome.downloads

    def _settle(self, folder):
        if folder is not None and not folder.ready():
            mcp.log("the %s Chrome's downloads are not yet set to go to %s; its Folder keeps trying"
                    % (folder.name, folder.folder))

    def _stop_started(self, profile):
        try:
            pid = cdp.owner(profile.folder)
            if pid is not None:
                mcp.log("stopping the %s Chrome this start launched (pid %d)" % (profile.name, pid))
                system.kill_chrome(pid)
        except cdp.CdpError as exc:
            mcp.log("could not check for a %s Chrome to stop: %s" % (profile.name, exc))
