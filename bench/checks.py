"""Whether this machine is fit to measure on, before a batch and all through it: each limit, how long it may be crossed,
and what is said then. The facts come from machine. README.md says why each check is there."""
import collections
import socket
import ssl
import statistics
import threading
import time

import machine
from chrome import browsers

AGENTS, LIVE = "api.anthropic.com", "docs.google.com"
TLS = ssl.create_default_context()  # its certificate check tells a host from a Wi-Fi's sign-in page
UNREAD = 60
IDLE = 10
SLOWER = 3.5  # times slower starts may get: 2.4 at most in 22 good batches, 4.5 or more in 3 that got loaded midway
_starts = collections.defaultdict(list)


def lid():
    if machine.lid_closed():
        return "the machine's lid is closed"


def power():
    if machine.on_battery():
        return "the machine is on battery"


def desktop():
    if not machine.desktop_shown():
        return "nothing is drawn on the machine's desktop: it is locked, or this was started from outside it (SSH)"


def memory():
    if machine.memory_critical():
        return "the machine's memory pressure is critical"


def _cpu():
    last = machine.cpu_times()

    def cpu():
        nonlocal last
        before, last = last, machine.cpu_times()
        idle = 100 * (last[0] - before[0]) / max(last[1] - before[1], 1)
        if idle <= IDLE:
            return "the machine's CPU is only %.0f%% idle" % idle

    return cpu


def _slept():
    start = machine.slept()

    def slept():
        if (seconds := machine.slept() - start) > 1:
            return "the machine slept for %.0f seconds" % seconds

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
            if not browsers.answers(port):
                return "the benchmark's Chrome on port %d does not answer" % port

    return chromes


def _answers(host):
    try:
        with socket.create_connection((host, 443), 5) as plain, TLS.wrap_socket(plain, server_hostname=host):
            return True
    except OSError:
        return False


def connection():
    if _answers(AGENTS):
        return None
    return "%s does not answer%s" % (AGENTS, "" if _answers(LIVE) else ", nor does %s: there is no internet" % LIVE)


def wait_online():
    row = 0
    while row < 6:
        time.sleep(10)
        row = row + 1 if _answers(AGENTS) and _answers(LIVE) else 0


def _ask(check):
    try:
        return check(), False
    except Exception as exc:  # any at all: a check that died unseen would leave the batch unwatched
        return "a check could not read its number: %s" % exc, True


def before():
    return [why for why, _ in map(_ask, (lid, power, desktop)) if why]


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
    # Each with the seconds between looks, and those it must keep failing: none for the lid, as a Mac sleeps 5 seconds
    # after it closes; 150 for the desktop, as Windows' administrator prompt hides it for up to 2 minutes.
    checks = [(lid, 1, 0, abort), (_slept(), 1, 0, abort), (power, 2, 10, abort), (desktop, 2, 150, abort),
              (memory, 2, 10, abort), (_cpu(), 2, 10, abort), (slow, 2, 0, abort), (_chromes(ports), 10, 30, abort),
              (connection, 5, 15, connection_lost)]
    for check in checks:
        threading.Thread(target=_keep, args=(*check, over), daemon=True).start()
    return over
