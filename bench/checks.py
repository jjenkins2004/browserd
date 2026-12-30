"""Whether this machine is fit to measure on, before a batch and all through it. README.md says why each check is there;
those of the machine itself know only macOS."""
import collections
import ctypes
import re
import socket
import ssl
import statistics
import subprocess
import sys
import threading
import time
import urllib.request

MAC = sys.platform == "darwin"
AGENTS, LIVE = "api.anthropic.com", "docs.google.com"
TLS = ssl.create_default_context()  # its certificate check tells a host from a Wi-Fi's sign-in page
UNREAD = 60
IDLE = 10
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


def memory():
    # 1 is normal and 4 critical. 2 came in up to a fifth of a good batch, and slowed nothing.
    if int(_read(r"(\d+)", "sysctl", "-n", "kern.memorystatus_vm_pressure_level")) > 2:
        return "the Mac's memory pressure is critical"


def _ticks():
    lib, ticks, count = ctypes.CDLL(None), (ctypes.c_uint * 4)(), ctypes.c_uint(4)
    if lib.host_statistics(lib.mach_host_self(), 3, ticks, ctypes.byref(count)):
        raise OSError("host_statistics gave no CPU times")
    return ticks[2], sum(ticks)  # idle, and all, over every core


def _cpu():
    last = _ticks()

    def cpu():
        nonlocal last
        before, last = last, _ticks()
        idle = 100 * (last[0] - before[0]) / max(last[1] - before[1], 1)
        if idle <= IDLE:
            return "the Mac's CPU is only %.0f%% idle" % idle

    return cpu


def _slept():
    # Both clocks count seconds since the Mac started, but on macOS time.monotonic stands still while it sleeps.
    def asleep():
        return time.clock_gettime(time.CLOCK_MONOTONIC) - time.monotonic()

    start = asleep()

    def slept():
        if asleep() - start > 1:
            return "the Mac slept for %.0f seconds" % (asleep() - start)

    return slept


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
    return [why for why, _ in map(_ask, (lid, power) if MAC else ()) if why]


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
                   (_cpu(), 2, 10, abort)]
    for check in checks:
        threading.Thread(target=_keep, args=(*check, over), daemon=True).start()
    return over
