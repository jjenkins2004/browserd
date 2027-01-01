"""Opens a Chrome, the same for every tool, and quits it."""
import contextlib
import json
import shutil
import socket
import subprocess
import time
import typing
import urllib.request
from pathlib import Path

import machine
from chrome import pages
from chrome.devtools import Connection

PAGE = pages.PAGE
TESTBED = "Testbed"
FLAGS = (
    "--profile-directory=Default", "--no-first-run", "--no-default-browser-check", "--mute-audio",
    "--hide-crash-restore-bubble",
    # A page is as wide, and asks for the same images, on any screen: the sites were recorded at ratio 1.
    "--force-device-scale-factor=1", "--enable-features=OverlayScrollbar",
    "--blink-settings=preferredColorScheme=0",  # dark, as recorded: in light, YouTube's results came out shorter
    "--allow-pre-commit-input",  # else a tab that loads in the background drops every key press and click
    "--silent-debugger-extension-api",  # else the bar shown while an extension debugs a tab makes pages 56 px shorter
    # Else screenshots of a covered window hang; its input needs pages.focused even so.
    "--disable-backgrounding-occluded-windows",
    # With an update waiting and no window open, Chrome otherwise restarts itself. It reads only the last
    # --disable-features.
    "--disable-features=SmartRestart")
# The user agent of the Chrome that made the recordings: a headless Chrome's own says it is one, and a site's script may
# then act another way.
HEADLESS = ("--headless=new", "--no-startup-window",
            "--user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/159.0.0.0 Safari/537.36")


class Chrome(typing.NamedTuple):
    name: str
    port: int
    files: Path


def folder(name) -> Path:
    return machine.CHROME_DATA / ("Chrome-" + name)


def by_hand(name, url) -> str:
    return machine.typed([machine.CHROME, "--user-data-dir=%s" % folder(name), url])


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _taken(port):
    with socket.socket() as probe:
        probe.settimeout(0.3)  # what listens answers at once, but Windows takes 2 s to say that nothing does
        return probe.connect_ex(("127.0.0.1", port)) == 0


def answers(port) -> bool:
    if not _taken(port):
        return False
    try:
        urllib.request.urlopen("http://127.0.0.1:%d/json/version" % port, timeout=10).close()
        return True
    except OSError:
        return False


def refuse_taken(port, folder):
    if pid := machine.chrome_pid(folder):
        raise RuntimeError("the Chrome of %s is open (pid %d), and no batch started it: quit it first" % (folder, pid))
    if _taken(port):
        raise RuntimeError("port %d is taken, and no batch started what holds it: quit that first" % port)


# reach: the hosts it reaches besides 127.0.0.1, as --host-resolver-rules patterns like *.example.com, or None for the
# real network. before() is called just before it starts, after(its pid) once it answers.
@contextlib.contextmanager
def opened(port, folder, reach=None, *, kept=True, headless=False, before=lambda: None, after=lambda pid: None):
    refuse_taken(port, folder)
    if not kept and folder.exists():
        shutil.rmtree(folder)
    with _settings(folder / "Default" / "Preferences") as settings:
        # "Preload pages" off: what a page's speculation rules load never passes the replay.
        settings.setdefault("net", {})["network_prediction_options"] = 2
    with _settings(folder / "Local State") as settings:  # browserd refuses a folder without this file
        settings.pop("restart", None)  # left pending for an update, it starts a second Chrome as this one quits
    # A kept folder's cookies are sealed with the real keychain's key, and the mock one would read none of them.
    flags = [*FLAGS, *(HEADLESS if headless else ()), *(() if kept else ("--use-mock-keychain",))]
    if reach is not None:
        flags += ["--host-resolver-rules=MAP * ~NOTFOUND" + "".join(" , EXCLUDE " + host for host in (
            "127.0.0.1", *reach)), "--webrtc-ip-handling-policy=disable_non_proxied_udp"]
    before()
    with _started(["--user-data-dir=%s" % folder, "--remote-debugging-port=%d" % port, *flags], headless):
        pid = None
        try:
            # Less than front.js's LISTED, which gives it that long to be in the ledger.
            pid = _until(lambda: answers(port) and machine.chrome_pid(folder), 20)
            if not pid:
                raise RuntimeError("the Chrome of %s did not open port %d in 20 s" % (folder, port))
            after(pid)
            pages.blank(port)
            yield
        finally:
            quit(port, folder, pid)


@contextlib.contextmanager
def _settings(path):
    settings = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    yield settings
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".bench")  # an abort may end this process in the middle of the write
    part.write_text(json.dumps(settings), encoding="utf-8")
    machine.replace(part, path)


def _started(args, headless):
    if headless:
        return machine.start([machine.CHROME, *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
    machine.start_chrome(args)
    return contextlib.nullcontext()


# pid is that of a Chrome that has answered: without it, one may still be starting, and is waited for.
def quit(port, folder, pid=None):
    pid = pid or _until(lambda: machine.chrome_pid(folder), 6)
    if not pid or not machine.births([pid]):
        return

    def gone():
        # Asked, not killed: a killed one loses the sign-ins it had not saved yet. Again until it goes, as one still
        # starting does not listen yet.
        if answers(port):
            with contextlib.suppress(OSError, RuntimeError), Connection(port) as chrome:
                chrome.call("Browser.close", wait=5)
        return not machine.births([pid])

    _until(gone, 10)
    machine.kill_tree(pid)  # what is left of it: helpers, or a hung Chrome


def _until(found, seconds):
    end = time.monotonic() + seconds
    while not (value := found()) and time.monotonic() < end:
        time.sleep(0.1)
    return value
