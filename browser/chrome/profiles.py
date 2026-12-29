"""Profiles: each one Chrome, with a folder and a debugging port of its own; what a new profile is given, and what
deleting one does."""

import os
import re
import socket
import sqlite3
import threading
import time
from typing import NamedTuple

from .. import system
from ..protocol import mcp
from . import cdp

GOOGLE = system.CHROME_DATA
# Every profile's folder is beside Chrome's own, GOOGLE/Chrome, where Chrome refuses a debugging port.
PREFIX = "Chrome-"
FIRST_PORT, LAST_PORT = 9223, 9299
NAME = re.compile(r"[A-Za-z][A-Za-z0-9-]{0,23}")
NAME_RULE = "a profile's name is a letter, then up to 23 letters, digits or dashes"
# A profile's name is a folder of the records' logs/ and outputs/, and Windows keeps these names for devices, whatever
# their case.
DEVICES = re.compile(r"(con|prn|aux|nul|com[1-9]|lpt[1-9])", re.IGNORECASE)

_making = threading.Lock()  # two makes at once would pick the same port


class Profile(NamedTuple):
    name: str
    folder: str
    port: int

    @property
    def endpoint(self):
        return "http://127.0.0.1:%d" % self.port


class ProfileError(Exception):
    pass


def free_folders(profiles):
    taken = {profile.folder.lower() for profile in profiles}
    try:
        names = sorted(os.listdir(GOOGLE))
    except OSError:
        return []
    return [name for name in names if name.startswith(PREFIX) and os.path.isdir(os.path.join(GOOGLE, name))
            and os.path.join(GOOGLE, name).lower() not in taken]


def _free(port):
    # A bind on 127.0.0.1 alone misses a program holding the port on another address, which cdp.require then refuses.
    try:
        if system.listeners(port):
            return False
    except system.Unanswered:
        pass  # the bind below still finds a port held on 127.0.0.1
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def _port(profiles, reserved, running):
    taken = {profile.port for profile in profiles} | set(reserved)
    if running is not None and running not in taken:
        return running
    for port in range(FIRST_PORT, LAST_PORT + 1):
        if port not in taken and _free(port):
            return port
    raise ProfileError("no port from %d to %d is free for another profile's Chrome" % (FIRST_PORT, LAST_PORT))


def make(state, name, folder=None, reserved=()):
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise ProfileError(NAME_RULE)
    if DEVICES.fullmatch(name):
        raise ProfileError("%s names a device on Windows, so it cannot name a profile's folders" % name)
    with _making:
        profiles = state.profiles()
        if any(profile.name.lower() == name.lower() for profile in profiles):
            raise ProfileError("there is a profile named %s already" % name)
        running = None
        if folder is None:
            path = os.path.join(GOOGLE, PREFIX + name)
            if os.path.lexists(path):
                offered = PREFIX + name in free_folders(profiles)
                raise ProfileError("%s is there already%s" % (path, "; choose it as a folder to take over instead" if offered else ""))
        else:
            if folder not in free_folders(profiles):
                raise ProfileError("%r is not a %s<name> folder in %s that no profile uses" % (folder, PREFIX, GOOGLE))
            path = os.path.join(GOOGLE, folder)
            try:
                cdp.check_folder(path)
                pid = cdp.owner(path)
                running = cdp.port_of(pid) if pid else None
            except cdp.CdpError as exc:
                raise ProfileError(str(exc))
        # The port is picked before the folder is made, so running out of ports leaves no empty folder.
        profile = Profile(name, path, _port(profiles, reserved, running))
        if folder is None:
            try:
                os.makedirs(path)
            except OSError as exc:
                raise ProfileError("could not make %s: %s" % (path, exc))
        try:
            state.add_profile(profile)
        except sqlite3.Error as exc:
            if folder is None:
                os.rmdir(path)  # left behind, it would refuse this name both as there already and as no Chrome folder
            raise ProfileError("could not keep the profile %s: %s" % (name, exc))
    return profile


def delete(state, chromes, tabs, workers, name, *, close_sessions):
    profile = state.profile(name) if isinstance(name, str) else None
    if profile is None:
        raise ProfileError("there is no profile named %r" % name)
    # Removed before its sessions are listed, so no session_start or tab_open finds it meanwhile; put back if refused.
    state.remove_profile(profile.name)
    try:
        here = [session for session in state.open_sessions() if session.profile.lower() == profile.name.lower()]
        if here and not close_sessions:
            raise ProfileError("the %s profile has open sessions (%s); only the user closes a session, on the browserd "
                               "page" % (profile.name, ", ".join(session.id for session in here)))
        # Before its tabs are closed, so a queue running on one fails at once rather than holding that tab's Worker.
        chromes.quit(profile)
    except (cdp.CdpError, ProfileError):
        state.add_profile(profile)
        raise
    try:
        # Empty only if its Chrome never ran: no logins to keep, and left there, make could neither make it new (it is
        # there) nor take it over (no Local State).
        os.rmdir(profile.folder)
    except OSError:
        pass  # kept, logins and all
    for session in state.open_sessions():  # again: a session_start that found the profile before it went may add one
        if session.profile.lower() == profile.name.lower():
            for tab in tabs.close_session(session):  # the profile is gone, so each tab is only marked closed
                workers.drop(tab)
            mcp.log("closed session %s (%s), its profile %s deleted" % (session.id, session.label, profile.name))
    for row in state.open_tabs(profile.name):  # the tabs opened by hand
        state.close_tab(row.id, time.time())
        workers.drop(row.id)
    return profile
