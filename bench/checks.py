"""Whether this machine is fit to measure on, before a batch and all through it. README.md says why each check is there;
those of the machine itself know only macOS."""
import collections
import ctypes
import os
import re
import socket
import ssl
import statistics
import subprocess
import sys
import threading
import time
import urllib.request

import abort

MAC = sys.platform == "darwin"
AGENTS, LIVE = "api.anthropic.com", "docs.google.com"
TLS = ssl.create_default_context()  # its certificate check tells a host from a Wi-Fi's sign-in page
SETTLE = 900
UNREAD = 60
OUTSIDE, IDLE = 3, 20
# These draw and play for the benchmark's own Chromes as well as for the rest.
SHARED = {"WindowServer", "VTDecoderXPCService", "coreaudiod"}
SLOWER = 3.5  # times slower starts may get: 2.4 at most in 22 good batches, 4.5 or more in 3 that got loaded midway
_starts = collections.defaultdict(list)


def _read(pattern, *argv):
    said = subprocess.run(argv, capture_output=True, text=True, errors="replace", check=True, timeout=20).stdout
    found = re.search(pattern, said)
    if found is None:
        raise ValueError("%s answered %r" % (" ".join(argv), said[:100]))
    return found[1]


def lid():
    if _read(r'"AppleClamshellState" = (Yes|No)', "ioreg", "-r", "-k", "AppleClamshellState", "-d", "1") == "Yes":
        return "the Mac's lid is closed"


def power():
    if _read(r"Now drawing from '(.+)'", "pmset", "-g", "batt") != "AC Power":
        return "the Mac is on battery"


def memory(most=2):
    # 1 is normal and 4 critical. 2 came in up to a fifth of a good batch, and slowed nothing.
    if int(_read(r"(\d+)", "sysctl", "-n", "kern.memorystatus_vm_pressure_level")) > most:
        return "the Mac is out of memory" if most > 1 else "the Mac is short of memory"


def heat():
    if _read(r" (\d+)$", "notifyutil", "-g", "com.apple.system.thermalpressurelevel") != "0":
        return "the Mac is still hot from other work"


def _ticks():
    lib, ticks, count = ctypes.CDLL(None), (ctypes.c_uint * 4)(), ctypes.c_uint(4)
    if lib.host_statistics(lib.mach_host_self(), 3, ticks, ctypes.byref(count)):
        raise OSError("host_statistics gave no CPU times")
    return ticks[2], sum(ticks)  # idle, and all, over every core


def _idle(before, after):
    return 100 * (after[0] - before[0]) / max(after[1] - before[1], 1)


def busy():
    before = _ticks()
    time.sleep(10)
    idle = _idle(before, _ticks())
    if idle < 50:
        return "other programs keep the Mac busy: %.0f%% of it is idle" % idle


def _slept():
    # Both clocks count seconds since the Mac started, but on macOS time.monotonic stands still while it sleeps.
    def asleep():
        return time.clock_gettime(time.CLOCK_MONOTONIC) - time.monotonic()

    start = asleep()

    def slept():
        if asleep() - start > 1:
            return "the Mac slept for %.0f seconds" % (asleep() - start)

    return slept


def _seconds(shown):
    return sum(float(part) * 60 ** place for place, part in enumerate(reversed(shown.split(":"))))


def _others():
    mine, last = {str(os.getpid())}, None

    def others():
        nonlocal mine, last
        said = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,time=,comm="], capture_output=True, text=True,
                              errors="replace", check=True, timeout=20).stdout
        rows = [line.split(None, 3) for line in said.splitlines()]
        # One seen under this process stays its own, as a child whose parent has ended moves to launchd.
        # launchd starts the server's Chromes, so no parent tells that they are the batch's: its ledger does.
        mine = (mine | {str(pid) for _, pid in abort.alive()}) & {pid for pid, *_ in rows}
        while more := {pid for pid, parent, *_ in rows if parent in mine} - mine:
            mine |= more
        used = {(pid, comm.rpartition("/")[2]): _seconds(shown) for pid, _, shown, comm in rows if pid not in mine}
        now, before = (time.monotonic(), _ticks(), used), last
        last = now
        if before is None:
            return None
        cores = {program: (seconds - before[2][program]) / (now[0] - before[0]) for program, seconds in used.items()
                 if program in before[2] and program[1] not in SHARED}
        idle = _idle(before[1], now[1])
        if sum(cores.values()) >= OUTSIDE and idle <= IDLE:
            pid, name = max(cores, key=lambda program: cores[program])
            return "other programs use %.1f of the Mac's %d cores, %s (pid %s) the most, and %.0f%% is idle" % (
                sum(cores.values()), os.cpu_count() or 0, name, pid, idle)

    return others


def started(kind, seconds):
    _starts[kind].append(seconds)


def slow():
    for kind, seconds in list(_starts.items()):
        usual = sorted(seconds)[len(seconds) // 4]
        latest = statistics.median(seconds[-5:])
        if len(seconds) >= 8 and latest > SLOWER * usual:
            return "programs start %.1f times slower than before: claude in %.2f s, not %.2f, in the last 5 %s runs" % (
                latest / usual, latest, usual, kind)


def _chromes(ports):
    def chromes():
        for port in ports():
            try:
                urllib.request.urlopen("http://127.0.0.1:%d/json/version" % port, timeout=10).read()
            except OSError:
                return "the benchmark's Chrome on port %d does not answer" % port

    return chromes


def _answers(host, port=443):
    try:
        with socket.create_connection((host, port), 5) as plain, TLS.wrap_socket(plain, server_hostname=host):
            return True
    except OSError:
        return False


def connection():
    if _answers(AGENTS):
        return None
    return "%s does not answer%s" % (AGENTS, "" if _answers(LIVE) else ", nor does %s: there is no internet" % LIVE)


def wait_online(every=10, good=6):
    row = 0
    while row < good:
        time.sleep(every)
        row = row + 1 if _answers(AGENTS) and _answers(LIVE) else 0


def _ask(check):
    try:
        return check(), False
    except Exception as exc:  # any at all: a check that died unseen would leave the batch unwatched
        return "a check could not read its number: %s" % exc, True


def before():
    def failing(*checks):
        return {why: unread for why, unread in map(_ask, checks) if why}

    if MAC and (found := failing(lid, power)):
        return list(found)
    end, told = time.monotonic() + SETTLE, False
    while MAC and (found := failing(lambda: memory(most=1), heat, busy)):
        if any(found.values()) or time.monotonic() > end:
            return list(found)
        if not told:
            print("waiting up to %d minutes: %s" % (SETTLE // 60, "; ".join(found)), flush=True)
            told = True
        time.sleep(10)
    return []


def _keep(check, every, lasts, act, over):
    since = None
    while not over.wait(every):
        why, unread = _ask(check)
        if why is None:
            since = None
            continue
        since = since or time.monotonic()
        if time.monotonic() - since >= (max(lasts, UNREAD) if unread else lasts) and not over.is_set():
            act(why)
            return


def watch(abort, connection_lost, ports):
    over = threading.Event()
    # Each with the seconds between looks, and those it must keep failing: none for the lid, as the Mac sleeps 5 seconds
    # after it closes.
    checks = [(_chromes(ports), 10, 30, abort), (slow, 2, 0, abort), (connection, 5, 15, connection_lost)]
    if MAC:
        checks += [(lid, 1, 0, abort), (_slept(), 1, 0, abort), (power, 2, 10, abort), (memory, 2, 10, abort),
                   (_others(), 10, 60, abort)]
    for check in checks:
        threading.Thread(target=_keep, args=(*check, over), daemon=True).start()
    return over
