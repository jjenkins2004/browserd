"""Windows, through ctypes: Chrome's message window, the TCP table, process command lines, the foreground window, msvcrt
locks and named events. README.md says what each name is, and has the rules for folders, paths and Chrome's lockfile."""

import collections
import contextlib
import ctypes
import hashlib
import msvcrt
import ntpath
import os
import re
import signal
import socket
import struct
import subprocess
import sys
import sysconfig
import tempfile
import threading
import time
import uuid
import winreg
from ctypes import POINTER, byref, c_int, c_long, c_size_t, c_ssize_t, c_void_p, c_wchar_p
from ctypes.wintypes import (BOOL, DWORD, HANDLE, HLOCAL, HMODULE, HWND, LONG, LPARAM, LPCWSTR, LPWSTR, MSG, UINT,
                             ULONG, WPARAM)

from . import Unanswered

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_user32 = ctypes.WinDLL("user32", use_last_error=True)
_shell32 = ctypes.WinDLL("shell32", use_last_error=True)
_ntdll = ctypes.WinDLL("ntdll")
_iphlpapi = ctypes.WinDLL("iphlpapi")
_ole32 = ctypes.WinDLL("ole32")

_ON_WINDOW = ctypes.WINFUNCTYPE(BOOL, HWND, LPARAM)
_ON_EVENT = ctypes.WINFUNCTYPE(None, HANDLE, DWORD, HWND, LONG, LONG, DWORD, DWORD)

for _function, _returns, *_takes in (
    (_kernel32.OpenProcess, HANDLE, DWORD, BOOL, DWORD),
    (_kernel32.CloseHandle, BOOL, HANDLE),
    (_kernel32.GetExitCodeProcess, BOOL, HANDLE, POINTER(DWORD)),
    (_kernel32.TerminateProcess, BOOL, HANDLE, UINT),
    (_kernel32.QueryFullProcessImageNameW, BOOL, HANDLE, DWORD, LPWSTR, POINTER(DWORD)),
    (_ntdll.NtQueryInformationProcess, c_long, HANDLE, c_int, c_void_p, ULONG, POINTER(ULONG)),
    (_shell32.CommandLineToArgvW, POINTER(LPWSTR), LPCWSTR, POINTER(c_int)),
    (_kernel32.LocalFree, HLOCAL, HLOCAL),
    (_iphlpapi.GetExtendedTcpTable, DWORD, c_void_p, POINTER(DWORD), BOOL, ULONG, c_int, ULONG),
    (_user32.FindWindowExW, HWND, HWND, HWND, LPCWSTR, LPCWSTR),
    (_user32.GetWindowThreadProcessId, DWORD, HWND, POINTER(DWORD)),
    (_user32.GetForegroundWindow, HWND),
    (_user32.SetForegroundWindow, BOOL, HWND),
    (_user32.BringWindowToTop, BOOL, HWND),
    (_user32.ShowWindow, BOOL, HWND, c_int),
    (_user32.IsIconic, BOOL, HWND),
    (_user32.IsWindowVisible, BOOL, HWND),
    (_user32.GetWindow, HWND, HWND, UINT),
    (_user32.GetWindowTextLengthW, c_int, HWND),
    (_user32.AttachThreadInput, BOOL, DWORD, DWORD, BOOL),
    (_kernel32.GetCurrentThreadId, DWORD),
    (_user32.SwitchToThisWindow, None, HWND, BOOL),
    (_kernel32.GetConsoleMode, BOOL, HANDLE, POINTER(DWORD)),
    (_kernel32.SetConsoleMode, BOOL, HANDLE, DWORD),
    (_user32.SendMessageTimeoutW, c_ssize_t, HWND, UINT, WPARAM, LPCWSTR, UINT, UINT, POINTER(c_size_t)),
    (_user32.SetWinEventHook, HANDLE, DWORD, DWORD, HMODULE, _ON_EVENT, DWORD, DWORD, DWORD),
    (_user32.GetMessageW, BOOL, POINTER(MSG), HWND, UINT, UINT),
    (_user32.DispatchMessageW, c_ssize_t, POINTER(MSG)),
    (_user32.GetAncestor, HWND, HWND, UINT),
    (_user32.EnumWindows, BOOL, _ON_WINDOW, LPARAM),
    (_kernel32.CreateEventW, HANDLE, c_void_p, BOOL, BOOL, LPCWSTR),
    (_kernel32.OpenEventW, HANDLE, DWORD, BOOL, LPCWSTR),
    (_kernel32.SetEvent, BOOL, HANDLE),
    (_kernel32.ResetEvent, BOOL, HANDLE),
    (_kernel32.WaitForMultipleObjects, DWORD, DWORD, POINTER(HANDLE), BOOL, DWORD),
    (_shell32.SHGetKnownFolderPath, c_long, c_void_p, DWORD, HANDLE, POINTER(c_wchar_p)),
    (_ole32.CoTaskMemFree, None, c_void_p),
):
    _function.restype, _function.argtypes = _returns, _takes

_QUERY_LIMITED = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION, enough to read an image and a command line
_COMMAND_LINE = 60  # ProcessCommandLineInformation, Windows 8.1 and later
_TCP_LISTENERS = 3  # TCP_TABLE_OWNER_PID_LISTENER
_HWND_BROADCAST = HWND(0xFFFF)
_WM_SETTINGCHANGE, _SMTO_ABORTIFHUNG = 0x001A, 0x0002
_VIRTUAL_TERMINAL = 0x0004  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
_EVENT_MODIFY_STATE = 0x0002
_DETACHED_PROCESS, _NEW_GROUP, _NO_WINDOW, _BREAKAWAY = 0x00000008, 0x00000200, 0x08000000, 0x01000000
_ACCESS_DENIED = 5
_NO_STREAMS = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)


def _last_error():
    return ctypes.WinError(ctypes.get_last_error()).strerror


def _known_folder(guid, fallback):
    # A GUID's first three fields are little-endian in memory.
    buffer, path = ctypes.create_string_buffer(uuid.UUID(guid).bytes_le, 16), c_wchar_p()
    if _shell32.SHGetKnownFolderPath(buffer, 0, None, byref(path)) != 0:
        return fallback
    try:
        return path.value
    finally:
        _ole32.CoTaskMemFree(path)


def _find_chrome():
    given = os.environ.get("BROWSERD_CHROME")
    if given:
        return os.path.realpath(given)
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe") as key:
                path = winreg.QueryValue(key, None).strip().strip('"')
        except OSError:
            continue
        if os.path.isfile(path):
            return os.path.realpath(path)
    places = [os.environ.get(name) for name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    candidates = [os.path.join(place, "Google", "Chrome", "Application", "chrome.exe") for place in places if place]
    for path in candidates:
        if os.path.isfile(path):
            return os.path.realpath(path)
    return candidates[0] if candidates else r"C:\Program Files\Google\Chrome\Application\chrome.exe"


NAME = "Windows"
CHROME = _find_chrome()
# OverlayScrollbar: Windows' own scrollbars take 15px of the viewport, and a background tab's viewport flips between the
# two widths as it is laid out, which moves every point read off a screenshot. Beside a debugging port,
# --no-startup-window also keeps Chrome running after its last window closes.
CHROME_FLAGS = ["--enable-features=OverlayScrollbar", "--no-startup-window"]
BACKGROUND_WINDOWS = False  # Chrome shows a background window on screen first, then minimizes it (measured)
_LOCAL = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
# Resolved, so every profile's folder in it is given in one spelling: README.md says why.
CHROME_DATA = os.path.realpath(os.path.join(_LOCAL, "Google"))
DATA = os.path.join(_LOCAL, "browserd")
# Asked of Windows, since OneDrive may have moved it.
DESKTOP = _known_folder("B4BFCC3A-DB2C-424C-B029-7FE99A87C641", os.path.expanduser(r"~\Desktop"))
EXTRA_ROOTS = []
COMMAND_KEY = "Control"
REUSE_ADDRESS = False


def _same_file(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


@contextlib.contextmanager
def _process(pid, access=_QUERY_LIMITED):
    process = _kernel32.OpenProcess(access, False, pid)
    if not process:
        if access == _QUERY_LIMITED and ctypes.get_last_error() != 87:  # ERROR_INVALID_PARAMETER: no such pid
            # A process of another user, or an elevated one, cannot be read, and must not pass for gone. kill_chrome
            # asks for more access, and leaves alone a process it may not end.
            raise Unanswered("could not read pid %d: %s" % (pid, _last_error()))
        yield None
        return
    try:
        code = DWORD()
        exited = _kernel32.GetExitCodeProcess(process, byref(code)) and code.value != 259  # STILL_ACTIVE
        yield None if exited else process  # an exited one's handle is still held open by someone
    finally:
        _kernel32.CloseHandle(process)


def _image(process):
    size = DWORD(32768)
    buffer = ctypes.create_unicode_buffer(size.value)
    if not _kernel32.QueryFullProcessImageNameW(process, 0, buffer, byref(size)):
        raise Unanswered("could not read a process's image: %s" % _last_error())
    return buffer.value


def _command_line(process):
    size, failed = ULONG(), "could not read a process's command line (NTSTATUS 0x%08X)"
    status = _ntdll.NtQueryInformationProcess(process, _COMMAND_LINE, None, 0, byref(size)) & 0xFFFFFFFF
    if status != 0xC0000004 and size.value == 0:  # STATUS_INFO_LENGTH_MISMATCH
        raise Unanswered(failed % status)
    buffer = ctypes.create_string_buffer(size.value)
    status = _ntdll.NtQueryInformationProcess(process, _COMMAND_LINE, buffer, size, byref(size)) & 0xFFFFFFFF
    if status != 0:
        raise Unanswered(failed % status)
    # A UNICODE_STRING: its length in bytes, its capacity, then a pointer to its text, which sits in the buffer.
    length = struct.unpack_from("H", buffer.raw, 0)[0]
    pointer = c_void_p.from_buffer(buffer, ctypes.sizeof(c_void_p)).value
    return ctypes.wstring_at(pointer, length // 2) if pointer else ""


def command(pid):
    with _process(pid) as process:
        return _command_line(process) if process else ""


def _arguments(line):
    if not line:
        return []
    count = c_int()
    words = _shell32.CommandLineToArgvW(line, byref(count))
    if not words:
        raise Unanswered("could not split a command line: %s" % _last_error())
    try:
        return words[:count.value]
    finally:
        _kernel32.LocalFree(ctypes.cast(words, c_void_p))


def switches(pid):
    return _switches(_arguments(command(pid)))


def _switches(words):
    # Chromium's own reading on Windows: - or / starts a switch too, names are lowercased, and the last of a name wins.
    found = {}
    for word in words[1:]:
        if word == "--":
            break
        if given := re.match(r"(?:--|-|/)(.+)", word, re.DOTALL):
            name, _, value = given[1].partition("=")
            found[name.lower()] = value
    return found


def _tcp_table(family):
    size, why = DWORD(0), "it kept growing"
    for _ in range(5):  # the table can grow between asking its size and reading it
        buffer = ctypes.create_string_buffer(size.value or 4)
        error = _iphlpapi.GetExtendedTcpTable(buffer, byref(size), False, family, _TCP_LISTENERS, 0)
        if error == 0:
            return buffer.raw
        if error != 122:  # ERROR_INSUFFICIENT_BUFFER
            why = ctypes.WinError(error).strerror
            break
    raise Unanswered("could not read the TCP table to check which Chrome holds a port (%s)" % why)


def listeners(port):
    pids = set()
    # MIB_TCPROW_OWNER_PID: state, local address, local port, remote address, remote port, pid, each a DWORD.
    # MIB_TCP6ROW_OWNER_PID: local address (16 bytes), scope, port, remote address (16), scope, port, state, pid.
    for family, row in ((socket.AF_INET, "8xI8xI"), (socket.AF_INET6, "20xI28xI")):
        table = _tcp_table(family)
        rows = struct.unpack_from("I", table)[0]
        for held, pid in struct.iter_unpack(row, table[4:4 + rows * struct.calcsize(row)]):
            # The port sits in the DWORD's low two bytes in network order.
            if socket.ntohs(held & 0xFFFF) == port:
                pids.add(pid)
    return sorted(pids)


def chrome_owner(folder):
    # Chrome's own proof that it holds a folder is a message-only window titled with the folder as spelled at launch, so
    # folder must come in that one spelling. Never open Chrome's lockfile instead: that makes a starting Chrome fail.
    folder = folder.rstrip("\\/") or folder
    window, pids = None, []
    while window := _user32.FindWindowExW(HWND(-3), window, "Chrome_MessageWindow", folder):  # HWND_MESSAGE
        pids.append(_window_pid(window))
    for pid in pids:
        with _process(pid) as process:
            # The image, unlike argv[0], is the file the process runs; a helper of Chrome's names a --type.
            if (process and _same_file(_image(process), CHROME)
                    and "type" not in _switches(_arguments(_command_line(process)))):
                return pid
    return None


def launch_chrome(args):
    # Chrome opens every window, the user's Ctrl+N ones too, in the show state it was started with, so none shows on
    # screen first (measured with --no-startup-window); opens._by_user un-minimizes the user's. Detached and in a group
    # of its own, Chrome runs on past the server.
    startup = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW, wShowWindow=7)  # SW_SHOWMINNOACTIVE
    try:
        return _spawn([CHROME, *args], _DETACHED_PROCESS | _NEW_GROUP, startupinfo=startup, **_NO_STREAMS)
    except OSError as exc:
        raise Unanswered("could not start Chrome: %s" % exc)


def _spawn(argv, flags, **popen):
    # Out of this process's job, since a terminal's job may end everything in it as the terminal closes. A job that
    # allows no breakaway refuses the flag, and the process then stays in it.
    try:
        return subprocess.Popen(argv, creationflags=flags | _BREAKAWAY, **popen)
    except OSError as exc:
        if getattr(exc, "winerror", None) != _ACCESS_DENIED:
            raise
    return subprocess.Popen(argv, creationflags=flags, **popen)


def kill_chrome(pid):
    # One handle is checked and killed, so a pid reused since it was read is never what dies.
    with _process(pid, _QUERY_LIMITED | 0x0001) as process:  # PROCESS_TERMINATE
        if process and _same_file(_image(process), CHROME):
            _kernel32.TerminateProcess(process, 1)


def _window_pid(window):
    pid = DWORD()
    _user32.GetWindowThreadProcessId(window, byref(pid))
    return pid.value


def front():
    window = _user32.GetForegroundWindow()
    return _window_pid(window) or None if window else None


def _top_window(pid):
    found = []

    def each(window, _):
        if (_window_pid(window) == pid and _user32.IsWindowVisible(window)
                and not _user32.GetWindow(window, 4)  # GW_OWNER
                and _user32.GetWindowTextLengthW(window) > 0):
            found.append(window)
        return not found

    _user32.EnumWindows(_ON_WINDOW(each), 0)  # top of the z-order first
    return found[0] if found else None


def bring(pid):
    window = _top_window(pid)
    if window is None:
        return False
    if _user32.IsIconic(window):
        _user32.ShowWindow(window, 9)  # SW_RESTORE
    if _user32.SetForegroundWindow(window) and front() == pid:
        return True
    # Windows lets only the app in front give the focus away, or a thread sharing input with it; failing that,
    # SwitchToThisWindow is what Alt+Tab calls. Press no key to get it: a stray Alt would reach the app in front.
    ours, theirs = _kernel32.GetCurrentThreadId(), _user32.GetWindowThreadProcessId(_user32.GetForegroundWindow(), None)
    joined = theirs and theirs != ours and _user32.AttachThreadInput(ours, theirs, True)
    try:
        _user32.BringWindowToTop(window)
        _user32.SetForegroundWindow(window)
    finally:
        if joined:
            _user32.AttachThreadInput(ours, theirs, False)
    if front() != pid:
        _user32.SwitchToThisWindow(window, True)
        time.sleep(0.05)
    return front() == pid


# What top-level windows did, newest last: (when, kind, pid, window, the pid that had the focus before a "front"). Kept
# because Windows tells of it 10 to 55ms before Chrome tells of the tab that did it (measured).
_HISTORY = collections.deque(maxlen=4096)
_watching = threading.Lock()
_watcher = []
# EVENT_SYSTEM_FOREGROUND, EVENT_SYSTEM_MINIMIZEEND and EVENT_OBJECT_SHOW, as happened names them.
_KINDS = {0x0003: "front", 0x0017: "restored", 0x8002: "shown"}


def _watch_windows(ready):
    focused = front()

    def heard(hook, event, window, object_id, child, thread, at):
        nonlocal focused
        # A top-level window's own event (OBJID_WINDOW, CHILDID_SELF), not a caret's or a control's.
        if not window or object_id != 0 or child != 0 or _user32.GetAncestor(window, 2) != window:  # GA_ROOT
            return
        pid, kind = _window_pid(window), _KINDS[event]
        _HISTORY.append((time.monotonic(), kind, pid, window, focused if kind == "front" else None))
        if kind == "front":
            focused = pid

    callback = _ON_EVENT(heard)  # held here as long as the hooks are, or Windows would call freed memory
    hooks = [_user32.SetWinEventHook(event, event, None, callback, 0, 0, 0)  # WINEVENT_OUTOFCONTEXT, every process
             for event in _KINDS]
    ready.set()
    if all(hooks):
        message = MSG()
        while _user32.GetMessageW(byref(message), None, 0, 0) > 0:  # the hooks are called from this thread's messages
            _user32.DispatchMessageW(byref(message))


def happened(pid, since):
    with _watching:
        if not _watcher:
            ready = threading.Event()
            _watcher.append(threading.Thread(target=_watch_windows, args=(ready,), daemon=True))
            _watcher[0].start()
            ready.wait(5)
    return [(kind, window, before) for when, kind, owner, window, before in list(_HISTORY)
            if owner == pid and when >= since]


def minimize(window):
    if _user32.IsWindowVisible(window) and not _user32.IsIconic(window):
        _user32.ShowWindow(window, 6)  # SW_MINIMIZE, which gives the focus to the window under it


def lock(handle):
    # msvcrt's own blocking lock gives up after 10s, and browserd start can hold this one longer.
    handle.seek(0)
    while True:
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            return
        except OSError:
            time.sleep(0.1)


def spawn_detached(argv, **popen):
    # A console never shown, so no window pops up for it or its children; a group of its own, so a Ctrl+C where browserd
    # start ran does not reach it.
    return _spawn(argv, _NO_WINDOW | _NEW_GROUP, **popen)


def hidden() -> dict:
    return {"creationflags": _NO_WINDOW}


# rd through \\?\ reaches node_modules' paths past 260 characters, as install.ps1's Remove-Tree does; asked again, since
# the folder is held until browserd has exited.
_REMOVE_LATER = r"""
import os, subprocess, sys, time
folder = sys.argv[1]
time.sleep(1)
for attempt in range(60):
    subprocess.run(["cmd.exe", "/d", "/c", "rd", "/s", "/q", "\\\\?\\" + folder], stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    if not os.path.exists(folder):
        break
    time.sleep(0.5)
"""


def remove_own_folder(folder):
    # This process works in the folder, and cmd is still reading browserd.cmd and the bin shim there, so another
    # process, which must work elsewhere, removes it once they have let it go.
    try:
        spawn_detached([sys.executable, "-c", _REMOVE_LATER, folder], cwd=tempfile.gettempdir(), **_NO_STREAMS)
    except OSError as exc:
        raise Unanswered("could not start removing %s (%s)" % (folder, exc))
    return False


def drop_from_user_path(folder):
    # Read and written unexpanded, as install.ps1 does, so the PATH's %VARIABLES% stay as they are.
    wanted = os.path.normcase(os.path.normpath(folder))
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0,
                            winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as key:
            try:
                value, kind = winreg.QueryValueEx(key, "Path")
            except FileNotFoundError:
                return False
            entries = value.split(";")
            kept = [entry for entry in entries if not entry or os.path.normcase(os.path.normpath(entry)) != wanted]
            if len(kept) == len(entries):
                return False
            winreg.SetValueEx(key, "Path", 0, kind, ";".join(kept))
    except OSError as exc:
        raise Unanswered("could not change the user's PATH (%s)" % exc)
    # Explorer, and each terminal opened from it, reads the PATH again once told the environment changed.
    _user32.SendMessageTimeoutW(_HWND_BROADCAST, _WM_SETTINGCHANGE, 0, "Environment", _SMTO_ABORTIFHUNG, 5000,
                                byref(c_size_t()))
    return True


def ansi(stream):
    # Windows 10's console reads ANSI codes once asked to.
    try:
        handle = msvcrt.get_osfhandle(stream.fileno())
    except (OSError, ValueError):
        return False
    mode = DWORD()
    if not _kernel32.GetConsoleMode(handle, byref(mode)):
        return False
    return bool(mode.value & _VIRTUAL_TERMINAL or _kernel32.SetConsoleMode(handle, mode.value | _VIRTUAL_TERMINAL))


def _event(run, kind):
    # Named after the records folder, not the code's, so two checkouts never stop each other and an installed copy's new
    # version stops the old one it replaced. In the session's own namespace (Local\), with the default security, which
    # lets only this user open them.
    tag = hashlib.sha1(os.path.normcase(os.path.realpath(run)).encode("utf-8")).hexdigest()[:12]
    return "Local\\browserd-%s-%s" % (tag, kind)


def listen_for_stop(run, on_request):
    signal.signal(signal.SIGINT, lambda number, frame: on_request("stop"))
    signal.signal(signal.SIGBREAK, lambda number, frame: on_request("stop"))
    kinds, handles = ("stop", "restart"), []  # the handles stay open for the server's life
    for kind in kinds:
        name = _event(run, kind)
        handle = _kernel32.CreateEventW(None, False, False, name)  # auto-reset, not set
        if not handle:
            raise Unanswered("could not make the event %s: %s" % (name, _last_error()))
        _kernel32.ResetEvent(handle)  # one left set was a request of the server before this one
        handles.append(handle)
    array = (HANDLE * len(handles))(*handles)

    def wait():
        while (which := _kernel32.WaitForMultipleObjects(len(handles), array, False, 0xFFFFFFFF)) < len(kinds):
            on_request(kinds[which])

    threading.Thread(target=wait, daemon=True).start()


def request_stop(pid, run, restart):
    handle = _kernel32.OpenEventW(_EVENT_MODIFY_STATE, False, _event(run, "restart" if restart else "stop"))
    if not handle:
        raise Unanswered("the browser MCP server (pid %d) is not listening for browserd stop and restart: %s"
                         % (pid, _last_error()))
    try:
        _kernel32.SetEvent(handle)
    finally:
        _kernel32.CloseHandle(handle)


def quit_hint(pid):
    return "taskkill /F /PID %d (forced, so Chrome offers to restore its tabs next time)" % pid


def remote_path(path):
    # Only a path on a drive letter is ever opened: just resolving \\host\share sends the user's credentials to that
    # host, and \\?\ and \\.\ reach devices.
    drive = ntpath.splitdrive(path)[0]
    return bool(drive) and not re.fullmatch(r"[A-Za-z]:", drive) or path[:2] in ("\\\\", "//", "\\/", "/\\")


def python_problem():
    if sysconfig.get_platform().startswith("mingw"):
        return ("this Python (%s) is MSYS2's, whose paths are not Windows'; run browserd with the Python from "
                "python.org or the Microsoft Store (py -3)" % sys.executable)
    return None


def bind_exclusive(sock):
    # Without it, a second socket that sets SO_REUSEADDR could bind the same port beside this one.
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
