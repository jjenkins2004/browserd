"""Closes all that a batch started: abort(why) in the middle, close() at its end, alone() at the next start. All go by
the ledger, a row for each thing begun, its columns set apart by tabs:

    opening  port  folder               a Chrome, before it starts: it has a pid only once it answers
    chrome   pid   birth  port  folder  the same Chrome once it has answered; machine/front.js reads the first two
    <kind>   pid   birth                anything else, from start()
"""
import contextlib
import os
import signal
import sys
import threading
import time
from pathlib import Path

import machine
import paths
import state
from chrome import browsers

LEDGER = paths.DATA / "started.txt"
OPENING, CHROME = "opening", "chrome"
LIMIT = 30  # seconds an abort may take
KILLED, QUIT = 5, 20  # and those of them it waits for the processes to die, then for the Chromes to quit

_aborting = threading.Lock()
_held = None  # measure.lock, until this process ends: only its holder keeps a ledger
_batch = None
_signalled = None


def alone():
    global _held
    _held = (paths.DATA / "measure.lock").open("w")
    machine.lock(_held)
    if still := close_left():
        raise SystemExit("an earlier batch left these open, and they would not close: " + ", ".join(still))


def armed(folder, carry_on):
    global _batch
    _batch = folder, carry_on
    for number in machine.STOPS:
        signal.signal(number, _on_signal)


def _on_signal(number, frame):
    global _signalled
    _signalled = number
    # In a thread of its own, which a second Ctrl-C does not interrupt.
    threading.Thread(target=abort, args=(machine.STOPS[number],)).start()


def _say(text):
    # Either may fail, on a closed window or a full disk, and must not keep the closing from being done. Not through
    # sys.stdout, whose lines measure.py puts in the log too.
    if _batch:
        with contextlib.suppress(OSError), (_batch[0] / "log.txt").open("a", encoding="utf-8") as log:
            log.write(text + "\n")
    with contextlib.suppress(OSError):
        print(text, file=sys.__stdout__, flush=True)


def _write(*row):
    with state.lock:
        if _held:
            with LEDGER.open("a", encoding="utf-8") as ledger:
                ledger.write("\t".join(map(str, row)) + "\n")


def _note(kind, pid, *chrome):
    if born := machine.births([pid]).get(pid):
        _write(kind, pid, born, *chrome)


def start(kind, argv, **popen):
    with state.lock:
        process = machine.start(argv, **popen)
        try:
            _note(kind, process.pid)
        except BaseException:
            machine.kill_tree(process.pid)
            raise
    return process


def opened(port, folder, reach=None, *, kept=True):
    return browsers.opened(port, folder, reach, kept=kept, before=lambda: _write(OPENING, port, folder),
                           after=lambda pid: _note(CHROME, pid, port, folder))


# What still runs, (kind, pid) or a Chrome's (kind, pid, port, folder), and the (port, folder) of each Chrome that had
# not answered yet, which may run or not.
def _read():
    written = LEDGER.read_text(encoding="utf-8") if LEDGER.exists() else ""
    # Up to the last row's end: one cut short, by a full disk or a power cut, keeps no other from being closed.
    rows = [line.split("\t") for line in written.split("\n")[:-1]]
    births = machine.births([int(row[1]) for row in rows if row[0] != OPENING])
    running, starting = set(), set()
    for kind, number, text, *chrome in rows:
        if kind == OPENING:
            starting.add((number, text))
            continue
        starting.discard(tuple(chrome))
        if births.get(int(number)) == text:
            running.add((kind, int(number), *chrome))
    return sorted(running), sorted(starting)


def _at_once(seconds, act, things):
    # Each in a thread of its own: one that hangs or fails keeps no other from being closed.
    threads = [threading.Thread(target=act, args=thing, daemon=True) for thing in things]
    for thread in threads:
        thread.start()
    end = time.monotonic() + seconds
    for thread in threads:
        thread.join(max(0, end - time.monotonic()))


def close_left():
    running, starting = _read()
    # The Chromes last: a tool that still ran would open one anew.
    _at_once(KILLED, machine.kill_tree, [(pid,) for kind, pid, *_ in running if kind != CHROME])
    _at_once(QUIT, browsers.quit, [
        *((int(port), Path(folder)) for port, folder in starting),
        *((int(chrome[0]), Path(chrome[1]), pid) for kind, pid, *chrome in running if kind == CHROME)])
    running, starting = _read()
    left = ["%s (pid %d)" % (kind, pid) for kind, pid, *_ in running]
    left += ["chrome (pid %d)" % pid for _, folder in starting if (pid := machine.chrome_pid(Path(folder)))]
    if not left:
        LEDGER.unlink(missing_ok=True)
    return left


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
    limit = threading.Timer(LIMIT, os._exit, [1])
    limit.start()
    threading.excepthook = lambda args: None  # what other threads meet as their Chromes close is no fault
    why = why.encode("utf-8", "backslashreplace").decode()  # a page's text cut mid-emoji holds what no file takes
    _say("ABORT: " + why)
    assert _batch and _held
    folder, carry_on = _batch
    state.lock.acquire(timeout=2)
    try:
        left = close_left()
    except Exception as exc:
        left = ["perhaps all of it, as looking failed: %s" % exc]
    try:
        _set_aside_cut(folder, why)
    except Exception as exc:
        _say("the runs that were cut off could not be set aside (%s: %s)" % (type(exc).__name__, exc))
    _say("STILL OPEN, for the next start to close: " + ", ".join(left) if left else "all the batch started is closed")
    if again and not left and not _signalled:
        _say("waiting until the connection is back, then this runs by itself: " + machine.typed(again))
        # Not every system can turn this process into the next: it may stay until that ends, which needs the lock.
        limit.cancel()
        _held.close()
        machine.start_over(again)
    _say("carry on with: " + machine.typed(carry_on))
    if _signalled:
        machine.end_by(_signalled)
    os._exit(1)
