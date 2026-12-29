"""Each profile's Chrome: started on its first use, kept off the user's focus, its downloads saved in a folder of its
own, and quit from the browserd page or when the server stops."""

import os
import threading
import time

from .. import system
from ..config import paths
from ..protocol import mcp
from . import cdp, downloads, launch, opens
from ..protocol.ws import WebSocketError

QUIT_WAIT = 15.0  # seconds
LOOK_AGAIN = 5.0  # seconds


def quit_chrome(profile):
    try:
        browser = cdp.Browser(profile)
        try:
            browser.call("Browser.close")
        except (cdp.CdpError, WebSocketError, OSError):
            pass  # Chrome can drop the connection before it answers
        finally:
            browser.close()
    except (cdp.CdpError, WebSocketError, OSError) as exc:
        mcp.log("could not ask the %s Chrome to quit: %s" % (profile.name, exc))
        return
    deadline = time.time() + QUIT_WAIT
    while time.time() < deadline and cdp.owner(profile.folder) is not None:
        time.sleep(0.25)
    mcp.log("the %s Chrome %s" % (profile.name, "has quit" if cdp.owner(profile.folder) is None else "is still running"))


def _put_back(profile):
    try:
        for line in opens.watch(cdp.Browser(profile)):
            mcp.log("the %s Chrome: %s" % (profile.name, line))
    except (cdp.CdpError, WebSocketError, OSError) as exc:
        mcp.log("stopped putting back the tabs pages open in the %s Chrome: %s" % (profile.name, exc))


class Chromes:
    def __init__(self, downloads_root=None):
        # Make one Chromes only: its start locks, opens.watch threads and downloads.Folders hold only within one.
        self._lock = threading.Lock()
        self._starting = {}
        self._keepers = {}
        self._folders = {}
        self._looked = {}
        self._downloads_root = downloads_root
        self._stopping = False

    def _start_lock(self, folder):
        with self._lock:
            return self._starting.setdefault(folder, threading.Lock())

    def ensure(self, profile):
        made = None
        with self._start_lock(profile.folder):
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
            self._keep_watching(profile)
            made = self._keep_downloads(profile)
        if made is not None:
            # Waited on, so a tab handed out after this saves in the folder; outside the start lock, so no other
            # tab_open waits behind it.
            self._settle(made)

    def adopt(self, profiles):
        made = []
        for profile in profiles:
            try:
                if cdp.owner(profile.folder) is not None:
                    self._keep_watching(profile)
                    # Set again: Chrome's download behaviour went with the last server's connection.
                    made.append(self._keep_downloads(profile))
            except cdp.CdpError as exc:
                mcp.log("could not check whether the %s Chrome is running: %s" % (profile.name, exc))
        for folder in made:  # every Folder started first, so they are waited on together
            if folder is not None:
                self._settle(folder)

    def downloads(self, profile):
        with self._lock:
            folder = self._folders.get(profile.folder)
            if folder is not None and folder.alive():
                return folder
            if self._downloads_root is None or time.monotonic() - self._looked.get(profile.folder, -LOOK_AGAIN) < LOOK_AGAIN:
                return None
            self._looked[profile.folder] = time.monotonic()  # asking the OS whether that Chrome runs is not cheap
        try:
            if cdp.owner(profile.folder) is None:
                return None
        except cdp.CdpError:
            return None
        # A Chrome adopt could not check has no Folder yet, and a tab carried over from an earlier server may be driven
        # by queues alone, which never ask ensure for one.
        self._keep_downloads(profile)
        return self.downloads(profile)

    def window(self, profile):
        self.ensure(profile)
        browser = cdp.Browser(profile)
        try:
            targets = browser.call("Target.getTargets")["targetInfos"]
            page = next((target for target in targets if target.get("type") == "page"), None)
            target = page["targetId"] if page else opens.window(browser, opens.PLACEHOLDER)
            # Not picked: the first page Chrome lists can be an agent's newest background tab.
            if not opens.show(browser, target, pick=False):
                raise cdp.CdpError("%s did not bring the %s Chrome to the front" % (system.NAME, profile.name))
        finally:
            browser.close()

    def quit_all(self, profiles):
        self._stopping = True
        for profile in profiles:
            try:
                self.quit(profile)
            except cdp.CdpError as exc:
                mcp.log("could not quit the %s Chrome: %s" % (profile.name, exc))

    def quit(self, profile):
        with self._start_lock(profile.folder):  # so a start of it under way finishes first
            if cdp.owner(profile.folder) is not None:
                quit_chrome(profile)
                if cdp.owner(profile.folder) is not None:
                    raise cdp.CdpError("the %s Chrome is still running; see server.log in %s"
                                       % (profile.name, paths.LOGS))

    def _keep_watching(self, profile):
        with self._lock:
            keeper = self._keepers.get(profile.folder)
            if keeper is not None and keeper.is_alive():
                return
            # A keeper whose Chrome quit has ended; the Chrome started again gets a new one.
            keeper = self._keepers[profile.folder] = threading.Thread(target=_put_back, args=(profile,), daemon=True)
            keeper.start()

    def _keep_downloads(self, profile):
        if self._downloads_root is None:
            return None
        with self._lock:
            folder = self._folders.get(profile.folder)
            if folder is not None and folder.alive():
                return None
            folder = self._folders[profile.folder] = downloads.Folder(
                profile.name, os.path.join(self._downloads_root, profile.name), lambda: cdp.Browser(profile),
                lambda: cdp.owner(profile.folder) is not None, lambda: self._stopping)
            folder.start()
            return folder

    def _settle(self, folder):
        if not folder.ready():
            mcp.log("the %s Chrome's downloads are not yet set to go to %s; its Folder keeps trying"
                    % (folder.name, folder.folder))

    def _stop_started(self, profile):
        try:
            pid = cdp.owner(profile.folder)
        except cdp.CdpError as exc:
            mcp.log("could not check for a %s Chrome to stop: %s" % (profile.name, exc))
            return
        if pid is not None:
            mcp.log("stopping the %s Chrome this start launched (pid %d)" % (profile.name, pid))
            system.kill_chrome(pid)
