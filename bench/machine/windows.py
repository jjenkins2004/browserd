"""Windows 11: kernel32's clocks, memory and CPU times, a desktop of our own, console events, job objects, Chrome's
lockfile and PowerShell."""
import contextlib
import ctypes
import msvcrt
import os
import shlex
import signal
import struct
import subprocess
import sys
import threading
import time
import winreg
from ctypes import POINTER, byref, c_uint64, c_void_p
from ctypes.wintypes import BOOL, DWORD, HANDLE, LPCWSTR, LPWSTR, UINT, USHORT
from pathlib import Path

if not sys.flags.utf8_mode:  # else every file, pipe and print without an encoding would use the ANSI code page
    raise ImportError("on Windows the benchmark needs PYTHONUTF8=1")

NAME = "PC"
CHROME = winreg.QueryValue(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe")
CHROME_DATA = Path(os.environ["LOCALAPPDATA"], "Google")
HOMES_RULE = "//c/Users/**"
# Where a new window goes: on the screen, as nobody sees our own desktop, and far off the screen Chrome makes a page
# 16 px too wide (measured).
WINDOW_AT = {"left": 0, "top": 0}
STOPS: dict[int, str] = {signal.SIGINT: "Ctrl-C", signal.SIGBREAK: "its window was closed"}
DESKTOP, JOB = "browserd-bench", r"Global\browserd-bench-%d"

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_user32 = ctypes.WinDLL("user32", use_last_error=True)
_ntdll = ctypes.WinDLL("ntdll")

for _function, _returns, *_takes in (
    (_kernel32.CreateMemoryResourceNotification, HANDLE, ctypes.c_int),
    (_kernel32.QueryMemoryResourceNotification, BOOL, HANDLE, POINTER(BOOL)),
    (_kernel32.GetSystemTimes, BOOL, POINTER(c_uint64), POINTER(c_uint64), POINTER(c_uint64)),
    (_kernel32.GetTickCount64, c_uint64),
    (_kernel32.QueryUnbiasedInterruptTime, BOOL, POINTER(c_uint64)),
    (_kernel32.SetThreadExecutionState, DWORD, DWORD),
    (_kernel32.GetCurrentProcess, HANDLE),
    (_kernel32.OpenProcess, HANDLE, DWORD, BOOL, DWORD),
    (_kernel32.WaitForSingleObject, DWORD, HANDLE, DWORD),
    (_kernel32.GetProcessTimes, BOOL, HANDLE, *[POINTER(c_uint64)] * 4),
    (_kernel32.CloseHandle, BOOL, HANDLE),
    (_kernel32.DuplicateHandle, BOOL, HANDLE, HANDLE, HANDLE, POINTER(HANDLE), DWORD, BOOL, DWORD),
    (_kernel32.CreateJobObjectW, HANDLE, c_void_p, LPCWSTR),
    (_kernel32.OpenJobObjectW, HANDLE, DWORD, BOOL, LPCWSTR),
    (_kernel32.SetInformationJobObject, BOOL, HANDLE, ctypes.c_int, c_void_p, DWORD),
    (_kernel32.QueryInformationJobObject, BOOL, HANDLE, ctypes.c_int, c_void_p, DWORD, POINTER(DWORD)),
    (_kernel32.AssignProcessToJobObject, BOOL, HANDLE, HANDLE),
    (_kernel32.TerminateJobObject, BOOL, HANDLE, UINT),
    (_kernel32.ExitProcess, None, UINT),
    (_kernel32.SetConsoleCtrlHandler, BOOL, c_void_p, BOOL),
    (_kernel32.CreateFileW, HANDLE, LPCWSTR, DWORD, DWORD, c_void_p, DWORD, DWORD, HANDLE),
    (_ntdll.RtlGetCurrentPeb, c_void_p),
    (_ntdll.NtResumeProcess, ctypes.c_long, HANDLE),
    (_ntdll.NtQueryInformationFile, ctypes.c_long, HANDLE, c_void_p, c_void_p, DWORD, ctypes.c_int),
    (_user32.CreateDesktopW, HANDLE, LPCWSTR, c_void_p, c_void_p, DWORD, DWORD, c_void_p),
    (_user32.OpenInputDesktop, HANDLE, DWORD, BOOL, DWORD),
    (_user32.CloseDesktop, BOOL, HANDLE),
):
    _function.restype, _function.argtypes = _returns, _takes

_jobs = {}


def _did(answer):
    if not answer:
        raise ctypes.WinError(ctypes.get_last_error())
    return answer


class _Text(ctypes.Structure):  # UNICODE_STRING
    _fields_ = [("length", USHORT), ("size", USHORT), ("text", LPWSTR)]


# All we start opens its windows on a desktop nobody sees: on the person's, a Chrome's new tabs and popups took the
# keyboard (measured). Popen cannot name one, but a child gets the one in its parent's RTL_USER_PROCESS_PARAMETERS.
_given = _Text.from_address(c_uint64.from_address(_ntdll.RtlGetCurrentPeb() + 0x20).value + 0xC0)
if _given.text != DESKTOP:
    # MAXIMUM_ALLOWED: over SSH, one that another process made is refused to whoever asks for more. Never closed.
    _desktop = _did(_user32.CreateDesktopW(DESKTOP, None, None, 0, 0x02000000, None))
    _given.length, _given.size, _given.text = 2 * len(DESKTOP), 2 * len(DESKTOP) + 2, DESKTOP


# By itself Python hears Ctrl-C only once a wait for a process is over, and never hears its window close: Windows ends
# the process as Python's own handler returns.
@ctypes.WINFUNCTYPE(BOOL, DWORD)
def _stopped(event):
    number = signal.SIGINT if event == 0 else signal.SIGBREAK
    act = signal.getsignal(number)
    if not callable(act) or act == signal.default_int_handler:
        return False
    act(number, None)
    if event > 1:
        threading.Event().wait()
    return True


_did(_kernel32.SetConsoleCtrlHandler(_stopped, True))

# Timed waits of this process to 1 ms: else each ends at Windows' next tick, 8 ms late at the median and 16 at most
# (measured), and a replayed answer with it.
if ctypes.WinDLL("winmm").timeBeginPeriod(1):
    raise OSError("Windows gives no timer of 1 ms")


def lid_closed() -> bool:
    return False


def on_battery() -> bool:
    return False


_low_memory = _did(_kernel32.CreateMemoryResourceNotification(0))


def memory_critical() -> bool:
    low = BOOL()
    _did(_kernel32.QueryMemoryResourceNotification(_low_memory, byref(low)))
    return bool(low)


def cpu_times() -> tuple[int, int]:
    idle, kernel, user = c_uint64(), c_uint64(), c_uint64()
    _did(_kernel32.GetSystemTimes(byref(idle), byref(kernel), byref(user)))
    return idle.value, kernel.value + user.value  # kernel holds idle


def slept() -> float:
    awake = c_uint64()
    _did(_kernel32.QueryUnbiasedInterruptTime(byref(awake)))
    return _kernel32.GetTickCount64() / 1e3 - awake.value / 1e7  # only the second stands still while it sleeps


def desktop_shown() -> bool:
    desktop = _user32.OpenInputDesktop(0, False, 0x0100)  # DESKTOP_SWITCHDESKTOP
    if desktop:
        _user32.CloseDesktop(desktop)
    return bool(desktop)  # none over SSH, and none for us while the PC is locked


def hold(ledger):
    # ES_CONTINUOUS, ES_SYSTEM_REQUIRED and ES_DISPLAY_REQUIRED, until this thread ends: a Chrome draws nothing while
    # the screen is off (so its source says).
    _did(_kernel32.SetThreadExecutionState(0x80000003))


# The tree ends with this process, however that ends.
def start(argv, **popen):
    # Suspended until it is in its job, so nothing it starts is outside. In a group of its own, which hears no Ctrl-C.
    process = subprocess.Popen(argv, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | 0x4, **popen)
    try:
        handle = int(getattr(process, "_handle"))
        job, limits = _did(_kernel32.CreateJobObjectW(None, JOB % process.pid)), ctypes.create_string_buffer(144)
        struct.pack_into("I", limits, 16, 0x2000)  # KILL_ON_JOB_CLOSE, in JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        _did(_kernel32.SetInformationJobObject(job, 9, limits, 144))
        _did(_kernel32.AssignProcessToJobObject(job, handle))
        if failed := _ntdll.NtResumeProcess(handle):
            raise OSError("NtResumeProcess gave %#x" % (failed & 0xFFFFFFFF))
    except BaseException:
        process.kill()
        raise
    _jobs[process.pid] = job
    return process


def _in(job):
    listed = ctypes.create_string_buffer(8 + 8 * 1000)  # JOBOBJECT_BASIC_PROCESS_ID_LIST
    _did(_kernel32.QueryInformationJobObject(job, 3, listed, len(listed), None))
    return struct.unpack_from("%dQ" % struct.unpack_from("I", listed, 4), listed, 8)


def kill_tree(pid):
    # None once the last handle on it is gone: Windows is then killing the tree already.
    job = _jobs.pop(pid, None) or _kernel32.OpenJobObjectW(0xC, False, JOB % pid)  # QUERY and TERMINATE
    left = True
    while left:
        left = _in(job) if job else ()
        # Each waited for by itself: the job counts one out before it has let go of the files it holds open.
        dying = [_kernel32.OpenProcess(0x100000, False, one) for one in {pid, *left}]  # SYNCHRONIZE
        if job:
            _did(_kernel32.TerminateJobObject(job, 1))
        for process in filter(None, dying):
            if _kernel32.WaitForSingleObject(process, 10000):
                raise RuntimeError("the processes of job %d do not die" % pid)
            _kernel32.CloseHandle(process)
    if job:
        _kernel32.CloseHandle(job)


def births(pids) -> dict[int, str]:
    found = {}
    for pid in pids:
        process = _kernel32.OpenProcess(0x1000 | 0x100000, False, pid)  # QUERY_LIMITED_INFORMATION, SYNCHRONIZE
        if process:
            born, *rest = [c_uint64() for _ in range(4)]
            if _kernel32.WaitForSingleObject(process, 0) == 0x102 and _kernel32.GetProcessTimes(  # WAIT_TIMEOUT
                    process, byref(born), *map(byref, rest)):
                found[pid] = str(born.value)
            _kernel32.CloseHandle(process)
    return found


def lock(handle):
    while True:
        with contextlib.suppress(PermissionError):
            return msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        time.sleep(0.1)


def replace(source, target):
    # Refused while anyone has either file open, as `measure.py status` or a virus scanner may for a moment.
    end = time.monotonic() + 5
    while time.monotonic() < end:
        with contextlib.suppress(PermissionError):
            return os.replace(source, target)
        time.sleep(0.05)
    os.replace(source, target)


def start_over(argv):
    # Windows cannot turn one program into another: this one stays, to end as argv does.
    _kernel32.ExitProcess(subprocess.call(argv))


def end_by(number):
    _kernel32.ExitProcess(0xC000013A)  # STATUS_CONTROL_C_EXIT


def start_chrome(args):
    chrome = start([CHROME, *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # With a handle on its own job, the Chrome outlives this process, and as it ends its helpers do.
    _did(_kernel32.DuplicateHandle(_kernel32.GetCurrentProcess(), _jobs[chrome.pid], int(getattr(chrome, "_handle")),
                                   byref(HANDLE()), 0, False, 2))
    chrome.returncode = 0  # else Popen warns that nobody waited for it


def chrome_pid(folder) -> int | None:
    # Chrome holds this file open, which goes as it ends. Asked for its attributes alone, it lets anyone open it.
    file = _kernel32.CreateFileW(str(Path(folder, "lockfile")), 0x80, 7, None, 3, 0, None)
    if file == HANDLE(-1).value:
        if ctypes.get_last_error() in (2, 3, 5):  # no such file or folder, or on its way out
            return None
        raise ctypes.WinError(ctypes.get_last_error())
    pids, status = ctypes.create_string_buffer(8 + 8 * 64), ctypes.create_string_buffer(16)
    failed = _ntdll.NtQueryInformationFile(file, status, pids, len(pids), 47)  # FileProcessIdsUsingFileInformation
    _kernel32.CloseHandle(file)
    if failed:
        raise OSError("NtQueryInformationFile gave %#x" % (failed & 0xFFFFFFFF))
    count, first = struct.unpack_from("I4xQ", pids)
    return first if count else None  # without this process: one that asks for attributes alone does not count


def chrome_version() -> str:
    ask = "(Get-Item '%s').VersionInfo.ProductVersion" % CHROME
    return subprocess.run(["powershell", "-NoProfile", "-Command", ask], capture_output=True, text=True,
                          check=True).stdout.strip()


def typed(argv) -> str:
    return "& " + shlex.join(argv)  # PowerShell takes a quoted path without & for a text
