"""A throwaway Chrome on a new folder and a free port, headless unless headed: with throwaway.chrome() as profile, which
is None when Chrome is not installed."""

import contextlib
import json
import os
import shutil
import socket
import tempfile

from browser import system
from browser.chrome import cdp, chromes, launch
from browser.chrome.profiles import Profile


def asking(folder):
    os.makedirs(os.path.join(folder, cdp.PROFILE))
    with open(os.path.join(folder, cdp.PROFILE, "Preferences"), "w", encoding="utf-8") as handle:
        # On, so every live download shows downloads.Folder saves with no Save As window whatever the profile says.
        json.dump({"download": {"prompt_for_download": True}}, handle)
    with open(os.path.join(folder, "Local State"), "w", encoding="utf-8") as handle:
        handle.write("{}")  # launch reads it in a folder holding anything


@contextlib.contextmanager
def chrome(headed=False):
    if not os.path.exists(cdp.CHROME):
        yield None
        return
    # One spelling of the folder, long and resolved, as a profile's folder always is (../browser/system/README.md).
    folder = os.path.realpath(tempfile.mkdtemp(prefix="Chrome-Check-"))
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    profile = Profile("Check", folder, port)
    try:
        asking(folder)
        launch.launch(profile, flags=() if headed else ("--headless=new",))
        yield profile
    finally:
        pid = cdp.owner(folder)
        if pid is not None:
            chromes.quit_chrome(profile)
            if cdp.owner(folder) is not None:
                system.kill_chrome(pid)  # quit_chrome could not reach it, as when it never opened its port
        shutil.rmtree(folder, ignore_errors=True)
