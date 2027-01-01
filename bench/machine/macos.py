"""macOS: ioreg, pmset, sysctl, Mach's CPU ticks, caffeinate, AppKit through front.js, ps, process groups, signals,
flock, open and Chrome's SingletonLock."""
import contextlib
import ctypes
import fcntl
import os
import plistlib
import re
import shlex
import signal
import subprocess
import threading
import time
from pathlib import Path

NAME = "Mac"
APP = "/Applications/Google Chrome.app"
CHROME = APP + "/Contents/MacOS/Google Chrome"
CHROME_DATA = Path.home() / "Library/Application Support/Google"
HOMES_RULE = "//Users/**"
# Where a new window goes: past the screen's bottom right corner, of which a Mac keeps 40 px on the screen (measured).
WINDOW_AT = {"left": 20000, "top": 20000}
STOPS: dict[int, str] = {signal.SIGINT: "Ctrl-C", signal.SIGTERM: "it was asked to stop (SIGTERM)",
                         signal.SIGHUP: "its window was closed"}
if signal.getsignal(signal.SIGHUP) == signal.SIG_IGN:  # nohup's doing: the batch is to outlive its window
    del STOPS[signal.SIGHUP]
_holding = []


def _read(pattern, *argv):
    said = subprocess.run(argv, capture_output=True, text=True, errors="replace", check=True, timeout=20).stdout
    found = re.search(pattern, said)
    if found is None:
        raise ValueError("%s answered %r" % (" ".join(argv), said[:100]))
    return found[1]


def _ps(columns, pids):
    # In one language and time zone, as a birth is compared with what an earlier batch wrote. In a session of its own:
    # a second Ctrl-C would end it too, and a ps cut short lists nothing as running.
    done = subprocess.run(["ps", "-ww", "-o", columns, "-p", ",".join(map(str, pids))], capture_output=True, text=True,
                          env=dict(os.environ, LC_ALL="C", TZ="UTC0"), start_new_session=True)
    if done.stderr:  # ps that finds none of them says nothing
        raise RuntimeError("ps failed: " + done.stderr.strip())
    return done.stdout.splitlines()


def lid_closed() -> bool:
    return _read(r'"AppleClamshellState" = (Yes|No)', "ioreg", "-r", "-k", "AppleClamshellState", "-d", "1") == "Yes"


def on_battery() -> bool:
    return _read(r"Now drawing from '(.+)'", "pmset", "-g", "batt") != "AC Power"


def memory_critical() -> bool:
    # 1 is normal and 4 critical. 2 came in up to a fifth of a good batch, and slowed nothing.
    return int(_read(r"(\d+)", "sysctl", "-n", "kern.memorystatus_vm_pressure_level")) > 2


def cpu_times() -> tuple[int, int]:
    lib, ticks, count = ctypes.CDLL(None), (ctypes.c_uint * 4)(), ctypes.c_uint(4)
    if lib.host_statistics(lib.mach_host_self(), 3, ticks, ctypes.byref(count)):
        raise OSError("host_statistics gave no CPU times")
    return ticks[2], sum(ticks)


def slept() -> float:
    # Both clocks count seconds since the Mac started, but on macOS time.monotonic stands still while it sleeps.
    return time.clock_gettime(time.CLOCK_MONOTONIC) - time.monotonic()


def desktop_shown() -> bool:
    return True  # not asked: on a locked Mac too, pages take clicks once focus is emulated (measured)


def hold(ledger):
    own, front = str(os.getpid()), str(Path(__file__).with_name("front.js"))
    for argv in ["caffeinate", "-i", "-w", own], ["osascript", "-l", "JavaScript", front, str(ledger), own]:
        _holding.append(start(argv, stdin=subprocess.DEVNULL))


def start(argv, **popen):
    return subprocess.Popen(argv, start_new_session=True, **popen)


def kill_tree(pid):
    end = time.monotonic() + 10
    # macOS refuses (EPERM) a group left holding only zombies, as a timed-out claude is until proc.wait reaps it.
    with contextlib.suppress(ProcessLookupError, PermissionError):
        while time.monotonic() < end:
            os.killpg(pid, signal.SIGKILL)
            time.sleep(0.01)
        raise RuntimeError("the processes of group %d do not die" % pid)


def births(pids) -> dict[int, str]:
    if not pids:
        return {}
    rows = [line.split(None, 2) for line in _ps("pid=,stat=,lstart=", pids)]
    return {int(pid): born.strip() for pid, stat, born in rows if not stat.startswith("Z")}


def lock(handle):
    fcntl.flock(handle, fcntl.LOCK_EX)


def replace(source, target):
    os.replace(source, target)


def start_over(argv):
    for process in _holding:  # they would take argv for this program, and stay beside those it starts itself
        process.kill()
    os.execvp(argv[0], argv)


def end_by(number):
    # sh and bash stop a script at a Ctrl-C only if the command died of it. In C, as Python lets only the main
    # thread set a handler.
    ctypes.CDLL(None).signal(number, None)  # None: the default action
    os.kill(os.getpid(), number)
    threading.Event().wait()


def start_chrome(args):
    # Not as a child process: on a Mac that Chrome takes the front as it starts and at each tab a tool shows (measured).
    # -n: a Chrome of its own, even beside one already open on another folder.
    # Not --no-startup-window, beside which a person's Cmd+Q does not end it.
    done = subprocess.run(["open", "-gna", APP, "--args", "--silent-launch", *args], capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError("could not start Chrome: " + done.stderr.strip())


def chrome_pid(folder) -> int | None:
    try:
        pid = int(os.readlink(Path(folder, "SingletonLock")).rpartition("-")[2])  # a symlink to "<host>-<pid>"
    except FileNotFoundError:
        return None
    # A lock left by a crash can name a pid since reused by something else, such as the Chrome of another folder.
    command = "".join(_ps("command=", [pid])) + " "
    return pid if command.startswith(CHROME + " ") and "--user-data-dir=%s " % folder in command else None


def chrome_version() -> str:
    return plistlib.loads(Path(APP, "Contents/Info.plist").read_bytes())["CFBundleShortVersionString"]


def typed(argv) -> str:
    return shlex.join(argv)
