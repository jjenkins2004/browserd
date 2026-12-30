"""The arms: the browser tools run.py runs a batch on, by the names measure.py takes, and what gets one ready: its
command, its Chromes and the Claude extension in them (check_extensions)."""
import concurrent.futures
import contextlib
import json
import queue
import socket
import subprocess
import sys
import time
from pathlib import Path

import abort
import paths
import procs
from browser import system
from browser.chrome import cdp, launch, profiles
from suites import testbed
from suites.everyday import task as everyday_task
from tools import replaychrome


def on_profile(arm, profile):
    """arm with its runs on profile, which a browserd arm's system line names."""
    if "browserd" not in arm["mcp"]:
        return dict(arm, profile=profile)
    return dict(arm, profile=profile, system="Your browser is browserd; its profile is %s." % profile)


def _browserd(port, profile, state=None):
    """A browserd arm: the server's MCP on port, its page on port + 1, its runs on profile unless the task names one,
    and its server's state.db where it is known, without which its runs go one at a time."""
    url = "http://127.0.0.1:%d/mcp" % port
    return on_profile({"mcp": {"browserd": {"type": "http", "url": url}}, "url": url,
                       "page": "http://127.0.0.1:%d" % (port + 1), "state": state}, profile)


MEASURED = str(paths.MEASURE / ".run" / "state.db")
SELECT = ("Claude in Chrome's browser for this task is the one whose deviceId is {device}: select it with "
          "select_browser before any other browser action.")
# {profile: its Claude extension's device id}, in the data folder.
EVERYDAY_DEVICES = paths.DATA / "claude-devices.json"

ARMS = {
    # The commit measure.py measures, served by nextserver.py.
    "browserd": _browserd(9250, "Testbed", MEASURED),
    # The browserd served by hand on 9250 (record.py), on the live sites, recording them for everyday's replays
    # (suites/everyday/task.py).
    "record": dict(_browserd(9250, "Testbed"), record=True),
    # Playwright MCP on everyday. The server works in every tab of the Chrome it attaches to, so a run has its Chrome
    # to itself. A replayed task's run gets one in a window of its own, started for it on one of "chromes". A live
    # task's run gets Testbed's: measure.py's browserd sets it up ("url", "page"), then the run shows it
    # (testbed.shown). run.Run fills in {cdp}, {out} and {downloads}; ready() turns "npx" into the command.
    "playwright": dict(
        _browserd(9250, "Testbed"),
        # --allow-unrestricted-file-access: the task's files (task.UPLOADS) are outside the folder the server starts
        # in, and without it it refuses to upload them or open one in a tab.
        mcp={"playwright": {"args": ["--cdp-endpoint", "{cdp}", "--output-dir", "{out}",
                                     "--allow-unrestricted-file-access"]}},
        npx=("@playwright/mcp", "0.0.82"),
        # Attached to a Chrome it did not start, the server neither says where a download went nor sets where it
        # goes, so the run does (testbed.downloading), and this line says where (run.Run._downloads).
        system="A file a page downloads is saved in {downloads}.",
        chromes=(9343, 9344, 9345),
        version="playwright-mcp-0.0.82",
    ),
    # Claude in Chrome on everyday. The extension has to be signed in in the Chrome it drives, so a replayed task's
    # run gets one of the Chromes keep_chromes starts for the batch, each on the kept folder of a profile that holds
    # one ("folders", by port) and reaching no host but the extension's own service ("reach"), and a live task's run
    # gets Testbed's, which holds one too. run.Run fills in {device}, from EVERYDAY_DEVICES, and {downloads}.
    # Every profile's extension connects to every claude --chrome, and a run acts in none until it selects one, so the
    # system line names its Chrome's extension (SELECT). Claude Code asks before each action on a site no rule names, and
    # bypassPermissions does not answer it, so allow.py answers every ask with allow, hidden from the model; claude.ai,
    # where the extension is signed in, is denied.
    "claude-in-chrome": dict(
        _browserd(9250, "Testbed"),
        mcp={"allow": {"command": sys.executable, "args": [str(paths.BENCH / "allow.py")]}},
        # Its upload tool takes only a file the session's Read tool may read (measured: refused without the tool,
        # whatever --add-dir or a Read rule allowed). So the agent has Read, denied under /Users.
        tools="Read",
        # The extension refuses, without asking, a site that a batch of steps reaches after its first step, unless a
        # rule approves the site. So a run's rules approve its task's own sites (run.Run.command).
        approves_sites=True,
        flags=["--chrome", "--permission-prompt-tool", "mcp__allow__approve", "--add-dir", str(everyday_task.UPLOADS),
               "--disallowedTools", "mcp__allow__approve", "ClaudeInChromeDomain(claude.ai)", "Read(//Users/**)"],
        system=SELECT + " A file a page downloads is saved in {downloads}.",
        chromes=(9343, 9344, 9345),
        without=("listings-filter-07",),
        folders={9343: "BenchClaude1", 9344: "BenchClaude2", 9345: "BenchClaude3"},
        reach=("claude.ai", "*.claude.ai", "claude.com", "*.claude.com", "*.anthropic.com", "*.claudeusercontent.com"),
        version="claude-in-chrome",  # version() adds the extension's
    ),
}
free_ports = queue.SimpleQueue()  # a `chromes` arm's ports that no run's Chrome is on, which ready() fills
_kept = contextlib.ExitStack()  # holds on to keep_chromes' Chromes, which would close once collected


def installed(package, version):
    """The node command of package at version, from the copy npx keeps of it: started through npx, a server asks the
    registry for the package at every start, which a run's time would count and a registry that is down would fail."""
    cache = subprocess.run(procs.command(["npm", "config", "get", "cache"]), capture_output=True, text=True,
                           check=True).stdout.strip()
    for about in Path(cache, "_npx").glob("*/node_modules/%s/package.json" % package):
        manifest = json.loads(about.read_text(encoding="utf-8"))
        if manifest["version"] == version:
            return procs.command(["node", str(about.with_name(next(iter(manifest["bin"].values()))))])
    raise RuntimeError("npx keeps no %s at %s: run `npx %s@%s --version` once" % (package, version, package, version))


@contextlib.contextmanager
def own_chrome(arm):
    """A Chrome for one run alone, on a port of its arm's no other run holds until the block ends: started for it in a
    window of its own, its pages testbed.PAGE in size, or, where the arm has "folders", the one keep_chromes started
    on that port. Yields the port."""
    port = free_ports.get()
    try:
        if "folders" in arm:
            yield port
            return
        with replaychrome.chrome(port, headless=False):
            with testbed.connected(port) as call:
                testbed.size(call)
            yield port
    finally:
        free_ports.put(port)


CLAUDE_EXTENSION = "fcoeoabgfenejglbffodgkkbkcdhcgfn"
SIGN_IN = 40  # seconds a Chrome's Claude extension has to sign itself in after the Chrome starts (it took under 24)
UPDATE = 60
QUIT = 15


def await_sign_in(port, seconds):
    """Wait until the Claude extension of the Chrome on port holds a sign-in, by the token it keeps for the session,
    asked on its own options page, which opens in a tab beside those open; RuntimeError after seconds."""
    with testbed.connected(port, timeout=20) as call:
        with testbed.page(call, "chrome-extension://%s/options.html" % CLAUDE_EXTENSION) as evaluate:
            testbed.until(evaluate, "chrome.storage.session.get('accessToken').then(kept => 'accessToken' in kept)",
                          seconds)


def _extension(profile):
    kept = Path(testbed.chrome_folder(profile), cdp.PROFILE, "Secure Preferences")
    settings = json.loads(kept.read_text(encoding="utf-8"))["extensions"]["settings"] if kept.exists() else {}
    if CLAUDE_EXTENSION not in settings:
        raise RuntimeError("the %s Chrome does not hold the Claude extension. Open it with\n  %s\nadd the extension, "
                           "sign in to it, and quit that Chrome" % (profile, testbed.by_hand(
                               profile, "https://chromewebstore.google.com/detail/" + CLAUDE_EXTENSION)))
    return settings[CLAUDE_EXTENSION]["manifest"]["version"]


def version(name):
    arm = ARMS[name]
    return arm["version"] + ("-" + _extension(arm["profile"]) if "folders" in arm else "")


@contextlib.contextmanager
def _opened(profile):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        chrome = profiles.Profile(profile, testbed.chrome_folder(profile), free.getsockname()[1])
    testbed.preload_pages(chrome.folder)
    launch.launch(chrome)
    pid = cdp.owner(chrome.folder)
    abort.note(abort.CHROME, pid)
    try:
        with testbed.connected(chrome.port) as call:
            testbed.size(call)
        yield chrome.port
    finally:
        system.kill_chrome(pid)  # asks it to quit, so it saves what it holds
        deadline = time.monotonic() + QUIT
        while cdp.owner(chrome.folder) is not None:
            if time.monotonic() > deadline:
                raise RuntimeError("the %s Chrome (pid %d) does not quit" % (profile, pid))
            time.sleep(0.25)


def _update(port, held):
    with testbed.connected(port) as call, testbed.page(call, "chrome://extensions") as evaluate:
        testbed.until(evaluate, "document.readyState === 'complete' && !!chrome.developerPrivate", 20)
        evaluate("void chrome.developerPrivate.autoUpdate()")  # not awaited: with no update to get it may never end
        with contextlib.suppress(RuntimeError):  # check_extensions looks again, and says so
            testbed.until(evaluate, "chrome.developerPrivate.getExtensionInfo('%s').then(it => it.version !== '%s')"
                          % (CLAUDE_EXTENSION, held), UPDATE)


def _signed_in(profile, held, behind):
    with _opened(profile) as port:
        if behind:
            _update(port, held)
        try:
            await_sign_in(port, SIGN_IN)
        except RuntimeError:
            return False
    return True


def check_extensions():
    arm = ARMS["claude-in-chrome"]
    chromes = (arm["profile"], *arm["folders"].values())
    held = {profile: _extension(profile) for profile in chromes}
    # Again after an update that came by itself meanwhile, and after one Chrome only finishes at its next start.
    for _ in range(3):
        newest = max(held.values(), key=lambda version: [int(part) for part in version.split(".")])
        with concurrent.futures.ThreadPoolExecutor(len(chromes)) as pool:
            signed_in = dict(zip(chromes, pool.map(
                lambda profile: _signed_in(profile, held[profile], held[profile] != newest), chromes)))
        if out := [profile for profile, is_in in signed_in.items() if not is_in]:
            raise RuntimeError(
                "the Claude extension is not signed in in the Chrome of %s. Open each with its command, sign in to "
                "claude.ai there and then to the extension, and quit that Chrome:\n  %s" % (
                    ", ".join(out), "\n  ".join(testbed.by_hand(profile, "https://claude.ai") for profile in out)))
        held = {profile: _extension(profile) for profile in chromes}
        if len(set(held.values())) == 1:
            return
    raise RuntimeError("the Claude extension stays at different versions, though each Chrome was asked to update it: "
                       + ", ".join("%s %s" % pair for pair in held.items()))


def keep_chromes(arm):
    # Once for the batch, not for each run: the extension signs itself in as its Chrome starts, through a page that a
    # replay would answer in its service's place.
    for port, profile in arm["folders"].items():
        folder = testbed.chrome_folder(profile)
        testbed.preload_pages(folder)
        _kept.enter_context(replaychrome.chrome(port, headless=False, profile=folder, reach=arm["reach"]))
        with testbed.connected(port) as call:
            testbed.size(call)
    for port, profile in arm["folders"].items():
        try:
            await_sign_in(port, SIGN_IN)
        except RuntimeError:
            raise RuntimeError("the Claude extension of the %s Chrome is not signed in" % profile)


def ready(name):
    arm = ARMS[name]
    if "npx" in arm:
        command = installed(*arm["npx"])
        arm = dict(arm, mcp={server: {"command": command[0], "args": command[1:] + entry["args"]}
                             for server, entry in arm["mcp"].items()})
    for port in arm.get("chromes", ()):
        free_ports.put(port)
    if "folders" in arm:
        keep_chromes(arm)
    return arm
