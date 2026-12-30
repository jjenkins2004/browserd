"""Closes all that a batch started: abort(why) in the middle, close() at its end, alone() at the next start. All go by
the ledger, which holds the kind, pid and birth time of each process that start and note were given."""
import contextlib
import ctypes
import os
import shlex
import signal
import subprocess
import sys
import threading
import time

import paths
import procs
import state
from browser import system

LEDGER = paths.DATA / "started.txt"
SERVER, CHROME = "server", "chrome"
SERVED = "server's chrome"  # the server quits it as it stops, so it is asked only once that is gone
GIT = "git"
# These are asked to quit, any other kind is killed at once: git would leave its lock file, a Chrome lose its sign-ins.
ASKED = (CHROME, GIT)
SIGNALS = {"SIGINT": "Ctrl-C", "SIGTERM": "it was asked to stop (SIGTERM)", "SIGHUP": "its window was closed"}
LIMIT = 30  # seconds an abort may take; the closing takes up to 14

_aborting = threading.Lock()
_held = None  # measure.lock, until this process ends: only its holder keeps a ledger
_batch = None
_signalled = None


def alone():
    global _held
    _held = (paths.DATA / "measure.lock").open("w")
    system.lock(_held)
    if still := close_left():
        raise SystemExit("an earlier batch left these open, and they would not close: " + ", ".join(still))


def armed(folder, carry_on):
    global _batch
    _batch = folder, carry_on
    for name in SIGNALS:
        number = getattr(signal, name)
        if name == "SIGHUP" and signal.getsignal(number) == signal.SIG_IGN:
            continue  # nohup's doing: the batch is to outlive its window
        signal.signal(number, _on_signal)


def _on_signal(number, frame):
    global _signalled
    _signalled = number
    # In a thread of its own, which a second Ctrl-C does not interrupt.
    threading.Thread(target=abort, args=(SIGNALS[signal.Signals(number).name],)).start()


def _say(text):
    # Either may fail, on a closed window or a full disk, and must not keep the closing from being done. Not through
    # sys.stdout, whose lines measure.py puts in the log too.
    if _batch:
        with contextlib.suppress(OSError), (_batch[0] / "log.txt").open("a", encoding="utf-8") as log:
            log.write(text + "\n")
    with contextlib.suppress(OSError):
        print(text, file=sys.__stdout__, flush=True)


def _write(kind, pid):
    if _held and (born := procs.births([pid]).get(pid)):
        with LEDGER.open("a", encoding="utf-8") as ledger:
            ledger.write("%s\t%d\t%s\n" % (kind, pid, born))


def note(kind, pid):
    with state.lock:
        _write(kind, pid)


def start(kind, argv, **popen):
    with state.lock:
        process = subprocess.Popen(argv, **procs.TREE, **popen)
        try:
            _write(kind, process.pid)
        except BaseException:
            procs.kill_tree(process.pid)
            raise
    return process


def alive():
    rows = [line.split("\t") for line in LEDGER.read_text(encoding="utf-8").splitlines()] if LEDGER.exists() else []
    births = procs.births([int(pid) for _, pid, _ in rows])
    return sorted({(kind, int(pid)) for kind, pid, born in rows if births.get(int(pid)) == born})


def _still(seconds, but=None):
    end = time.monotonic() + seconds
    while (left := [row for row in alive() if row[0] != but]) and time.monotonic() < end:
        time.sleep(0.1)
    return left


def close_left():
    for kind, pid in alive():
        if kind == SERVER:
            with contextlib.suppress(system.Unanswered):  # it has ended since
                system.request_stop(pid, str(paths.MEASURE / ".run"), restart=False)
        elif kind in ASKED:
            system.kill_chrome(pid)
        elif kind != SERVED:
            procs.kill_tree(pid)
    for _, pid in _still(10, but=SERVED):
        procs.kill_tree(pid)
    for kind, pid in alive():
        if kind == SERVED:
            system.kill_chrome(pid)
    for _, pid in _still(3):
        procs.kill_tree(pid)
    left = _still(1)
    if not left:
        LEDGER.unlink(missing_ok=True)
    return ["%s (pid %d)" % row for row in left]


def close():
    if left := close_left():
        _say("STILL OPEN, for the next start to close: " + ", ".join(left))


def _set_aside_cut(folder, why):
    names = sorted(part.stem for part in folder.glob("*.part"))
    for name in names:
        state.set_aside(folder, name, "%s: %s" % (state.CUT, why))
    _say("cut off: " + (", ".join(names) or "no run"))
    _say(state.summary(folder))


def abort(why, again=None):
    if not _aborting.acquire(blocking=False):
        threading.Event().wait()  # another thread is at it, and ends the process
    threading.Timer(LIMIT, os._exit, [1]).start()
    threading.excepthook = lambda args: None  # what other threads meet as their Chromes close is no fault
    why = why.encode("utf-8", "backslashreplace").decode()  # a page's text cut mid-emoji holds what no file takes
    _say("ABORT: " + why)
    assert _batch
    folder, carry_on = _batch
    state.lock.acquire(timeout=2)
    try:
        left = close_left()
    except Exception as exc:
        left = ["perhaps all of it, as looking failed: %s" % exc]
    try:
        _set_aside_cut(folder, why)
    except (Exception, SystemExit) as exc:
        _say("the runs that were cut off could not be set aside (%s: %s)" % (type(exc).__name__, exc))
    _say("STILL OPEN, for the next start to close: " + ", ".join(left) if left else "all the batch started is closed")
    if again and not left and not _signalled:
        _say("waiting until the connection is back, then this runs by itself: " + shlex.join(again))
        os.execvp(again[0], again)
    _say("carry on with: " + shlex.join(carry_on))
    if _signalled:
        # sh and bash stop a script at a Ctrl-C only if the command died of it. In C, as Python lets only the main
        # thread set a handler.
        ctypes.CDLL(None).signal(_signalled, None)  # None: the default action
        os.kill(os.getpid(), _signalled)
        threading.Event().wait()
    os._exit(1)
