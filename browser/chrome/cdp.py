"""A profile's Chrome: the proof of which process it is (`require`; README.md says what it checks and why), and one
websocket to it (`Browser`). A profile here is anything with a name, folder, port and endpoint."""

import http.client
import json
import os
import pathlib
import time
import urllib.request

from .. import system
from ..protocol.mcp import ToolError
from ..protocol.ws import Timeout, WebSocket, WebSocketError

CHROME = system.CHROME
PROFILE = "Default"  # the one Chrome profile in every profile's folder
# Without it a background tab drops every key press and click: README.md, "Agent Gotchas & Invariants".
INPUT_FLAG = "--allow-pre-commit-input"
# Every address asked here is 127.0.0.1, which a proxy the OS is set to use must never see.
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))

CALL_WAIT = 20.0  # seconds
LOCAL_STATE_TRIES = 5


class CdpError(ToolError):
    pass


class Late(CdpError):
    pass


class NotRunning(CdpError):
    pass


FAILED = (CdpError, WebSocketError, OSError)  # Chrome refused a command, or the connection to it dropped


def attach(browser, target, wait=None):
    return browser.call("Target.attachToTarget", wait=wait, targetId=target, flatten=True)["sessionId"]


def asked(ask, *args):
    try:
        return ask(*args)
    except system.Unanswered as exc:  # a process list that could not be read is never taken for an empty one
        raise CdpError(str(exc))


def _get(profile, path):
    try:
        with LOCAL.open(profile.endpoint + path, timeout=5) as response:
            return json.loads(response.read())
    except (http.client.HTTPException, OSError, ValueError) as exc:
        raise CdpError("the %s Chrome holds port %d, but DevTools did not answer %s (%s)"
                       % (profile.name, profile.port, path, exc))


def command(pid):
    return asked(system.command, pid)


def _shown(pid):
    try:
        return command(pid)[:200] or "(it has exited)"
    except CdpError as exc:
        return "(%s)" % exc


def listener(port):
    pids = asked(system.listeners, port)
    if len(pids) > 1:
        raise CdpError("port %d is held by more than one process (pids %s), so which one answers cannot be told. "
                       "Quit all but the profile's Chrome" % (port, ", ".join(map(str, pids))))
    return pids[0] if pids else None


def owner(folder):
    return asked(system.chrome_owner, folder)


def port_of(pid):
    port = asked(system.switches, pid).get("remote-debugging-port", "")
    return int(port) if port.isdigit() else None


def _local_state(path):
    # Chrome saves Local State by replacing the file, which on Windows leaves it gone or locked for a moment.
    for _ in range(LOCAL_STATE_TRIES - 1):
        try:
            return pathlib.Path(path).read_text(encoding="utf-8")
        except OSError:
            time.sleep(0.05)
    return pathlib.Path(path).read_text(encoding="utf-8")


def check_folder(folder):
    path = os.path.join(folder, "Local State")
    try:
        # A new folder's Chrome lists no Chrome profile until its first tab loads one.
        names = sorted(json.loads(_local_state(path)).get("profile", {}).get("info_cache", {}))
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        raise CdpError("cannot read which Chrome profiles the Chrome folder holds from %s (%s)" % (path, exc))
    if set(names) - {PROFILE}:
        raise CdpError("the Chrome folder %s holds the Chrome profiles %s, and only %r is ever driven, so a tab on any "
                       "other would act as the wrong account" % (folder, ", ".join(names), PROFILE))


def require(profile):
    name, port = profile.name, profile.port
    pid, running = listener(port), owner(profile.folder)
    if pid is None and running is None:
        # Checked before the folder, which a new profile's Chrome has not yet filled.
        raise NotRunning("the %s Chrome is not running: nothing is listening on port %d. tab_open or the page's Open "
                         "Chrome starts it" % (name, port))
    if pid is None:
        raise CdpError("the %s Chrome is running (pid %d) without DevTools on port %d. If it was started seconds ago, "
                       "wait and try again; otherwise Chrome only reads the port at startup, so quit it with %s, and "
                       "the next tab_open or Open Chrome starts it with its port"
                       % (name, running, port, system.quit_hint(running)))
    if pid != running:
        raise CdpError("port %d is held by pid %d, which is not the %s Chrome (%s):\n  %s\nQuit that; the next "
                       "tab_open or Open Chrome starts the %s Chrome"
                       % (port, pid, name, "that is pid %d" % running if running else "it is not running",
                          _shown(pid), name))
    if INPUT_FLAG[2:] not in asked(system.switches, running):
        raise CdpError("the %s Chrome running now (pid %d) was started without %s, so a tab that loads in the "
                       "background drops every key press and click. Quit it with %s; the next tab_open or Open Chrome "
                       "starts it with the flag" % (name, running, INPUT_FLAG, system.quit_hint(running)))
    try:
        check_folder(profile.folder)
    except CdpError as exc:
        raise CdpError("%s. Stop and tell the user" % exc)
    info = _get(profile, "/json/version")
    if not isinstance(info, dict) or "webSocketDebuggerUrl" not in info:
        raise CdpError("the %s Chrome holds port %d, but what answers there is not DevTools" % (name, port))
    return info


class Browser:
    def __init__(self, profile):
        self.profile = profile
        self._ws = WebSocket(require(profile)["webSocketDebuggerUrl"], CALL_WAIT)
        self._last = 0
        self._events = []
        # The OS may not show every process's port (lsof sees only this user's, and Windows lets a process bind the port
        # on another address beside Chrome's), so the browser that answered says which process it is.
        processes = self.call("SystemInfo.getProcessInfo")["processInfo"]
        answered = [process["id"] for process in processes if process.get("type") == "browser"]
        if answered != [owner(profile.folder)]:
            self.close()
            pids = ", ".join(map(str, answered)) or "unknown"
            raise CdpError("what answered on port %d is pid %s, not the %s Chrome's. Quit it; the next tab_open or "
                           "Open Chrome starts the %s Chrome" % (profile.port, pids, profile.name, profile.name))
        self.pid = answered[0]

    def _send(self, command):
        self._last += 1
        self._ws.send(json.dumps({"id": self._last, **command}))

    def _read(self, wait):
        self._ws.settimeout(wait)
        try:
            return json.loads(self._ws.recv())
        except Timeout:
            return None

    def call(self, method, session=None, wait=None, nudge=None, **params):
        command = {"method": method, "params": params}
        if session:
            command["sessionId"] = session
        first = self._last + 1
        deadline = time.monotonic() + (wait or CALL_WAIT)
        self._send(command)
        while True:
            left = deadline - time.monotonic()
            message = self._read(max(0.01, min(left, nudge or left)))
            if message is None:
                if time.monotonic() >= deadline:
                    raise Late("%s did not answer in time" % method)
                if nudge:
                    # Page.captureScreenshot of a tab Chrome is not drawing, as a background tab on Windows, can wait
                    # for a frame that never comes until another capture asks for one.
                    self._send(command)
            elif message.get("id") is None:
                self._events.append(message)
            elif message["id"] >= first:  # one before it is a late answer to a command already given up or answered
                if "error" in message:
                    raise CdpError("%s: %s" % (method, message["error"].get("message", message["error"])))
                return message.get("result", {})

    def wait_for(self, event, session=None, timeout=20.0):
        deadline, at = time.time() + timeout, 0
        while True:
            if at == len(self._events):
                message = self._read(max(0.5, deadline - time.time())) if time.time() < deadline else None
                if message is None:
                    raise CdpError("%s never arrived" % event)
                self._events.append(message)
            if self._events[at].get("method") == event and session in (None, self._events[at].get("sessionId")):
                return self._events.pop(at).get("params", {})
            at += 1

    def next_event(self, timeout):
        if self._events:
            return self._events.pop(0)
        return self._read(timeout) if timeout else None

    def put_back(self, events):
        self._events[:0] = events

    def close(self):
        self._ws.close()
