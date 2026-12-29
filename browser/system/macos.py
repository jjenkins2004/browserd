"""macOS: lsof and ps, Chrome's SingletonLock, open, lsappinfo and AppKit, flock, and signals. README.md says what each
name is."""

import fcntl
import os
import re
import shutil
import signal
import subprocess

from . import Unanswered

__all__ = ["NAME", "CHROME", "CHROME_FLAGS", "BACKGROUND_WINDOWS", "APP", "CHROME_DATA", "DATA", "DESKTOP", "EXTRA_ROOTS", "COMMAND_KEY",
           "REUSE_ADDRESS", "command", "switches", "listeners", "chrome_owner", "launch_chrome",
           "kill_chrome", "front", "bring", "happened", "minimize", "lock", "spawn_detached", "hidden", "remove_own_folder", "drop_from_user_path", "ansi", "listen_for_stop", "request_stop",
           "quit_hint", "remote_path", "python_problem", "bind_exclusive"]

NAME = "macOS"
APP = "/Applications/Google Chrome.app"
CHROME = APP + "/Contents/MacOS/Google Chrome"
# Not --no-startup-window: ../chrome/README.md, "Agent Gotchas & Invariants", says why.
CHROME_FLAGS = ["--silent-launch"]
BACKGROUND_WINDOWS = True  # without it, Target.createTarget brings Chrome to the front, as it does for a tab
CHROME_DATA = os.path.expanduser("~/Library/Application Support/Google")
DATA = os.path.expanduser("~/Library/Application Support/browserd")
DESKTOP = os.path.expanduser("~/Desktop")
EXTRA_ROOTS = ["/private/tmp"]
COMMAND_KEY = "Meta"
REUSE_ADDRESS = True


def _run(*command):
    try:
        done = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=10)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unanswered("could not run %s to check which Chrome holds a port (%s)" % (command[0], exc))
    # A blocked lsof exits the way "nothing found" does; only stderr tells them apart.
    if done.stderr.strip():
        raise Unanswered("could not run %s to check which Chrome holds a port (%s)" % (command[0], done.stderr.strip()))
    return done.stdout


def command(pid):
    return _run("/bin/ps", "-ww", "-o", "command=", "-p", str(pid)).strip()


def switches(pid):
    # ps joins the arguments with spaces, so a value with a space in it is cut there; no switch read here has one.
    found = {}
    for word in command(pid).split()[1:]:
        if word == "--":
            break
        if word.startswith("--"):
            name, _, value = word[2:].partition("=")
            found[name] = value
    return found


def listeners(port):
    return sorted({int(pid) for pid in _run("/usr/sbin/lsof", "-w", "-nP", "-iTCP:%d" % port, "-sTCP:LISTEN",
                                            "-t").split()})


def chrome_owner(folder):
    # SingletonLock is a symlink to "<host>-<pid>".
    try:
        pid = int(os.readlink(os.path.join(folder, "SingletonLock")).rpartition("-")[2])
    except (OSError, ValueError):
        return None
    # A lock left by a crash can name a pid since reused by something else.
    return pid if (command(pid) + " ").startswith(CHROME + " ") else None


def launch_chrome(args):
    # -n: a Chrome of its own, even beside one already open on another folder. -g alone does not keep Chrome's first
    # window off the app in front: ../chrome/README.md.
    done = subprocess.run(["/usr/bin/open", "-gna", APP, "--args", *args], capture_output=True, text=True)
    if done.returncode != 0:
        raise Unanswered("could not start Chrome: %s" % (done.stderr.strip() or "open exited %d" % done.returncode))
    return None  # open hands Chrome to launchd: there is no process of ours to watch


def kill_chrome(pid):
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass  # it exited since its pid was read


def front():
    try:
        asn = subprocess.run(["/usr/bin/lsappinfo", "front"], capture_output=True, text=True, timeout=5).stdout.strip()
        info = subprocess.run(["/usr/bin/lsappinfo", "info", "-only", "pid", asn], capture_output=True, text=True,
                              timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    found = re.search(r'"pid"=(\d+)', info)
    return int(found.group(1)) if found else None


def bring(pid):
    # AppKit by pid needs no Automation permission, and reaches one copy of an app that runs several, as Chrome does.
    script = ('ObjC.import("AppKit"); '
              "$.NSRunningApplication.runningApplicationWithProcessIdentifier(%d).activateWithOptions(0)" % pid)
    try:
        done = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", script], capture_output=True,
                              text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.stdout.strip() == "true"


def happened(pid, since):
    return []  # Chrome tells of a tab before it takes the focus here (opens.from_page)


def minimize(window):
    pass


def lock(handle):
    fcntl.flock(handle, fcntl.LOCK_EX)


def spawn_detached(argv, **popen):
    return subprocess.Popen(argv, start_new_session=True, **popen)


def hidden():
    return {}


def remove_own_folder(folder):
    shutil.rmtree(folder)  # macOS lets a running program's own folder go
    return True


def drop_from_user_path(folder):
    return False  # no installer puts a folder of its own on a Mac's PATH


def ansi(stream):
    return True


def listen_for_stop(run, on_request):
    signal.signal(signal.SIGTERM, lambda number, frame: on_request("stop"))
    signal.signal(signal.SIGINT, lambda number, frame: on_request("stop"))
    signal.signal(signal.SIGHUP, lambda number, frame: on_request("restart"))


def request_stop(pid, run, restart):
    try:
        os.kill(pid, signal.SIGHUP if restart else signal.SIGTERM)
    except OSError as exc:
        raise Unanswered("could not signal pid %d (%s)" % (pid, exc))


def quit_hint(pid):
    return "kill %d (Cmd+Q quits whichever Chrome is in front)" % pid


def remote_path(path):
    return False  # a network share is a folder under /Volumes, mounted by the user


def python_problem():
    return None


def bind_exclusive(sock):
    pass  # a second bind of a port in use fails here without asking
