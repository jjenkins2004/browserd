#!/usr/bin/env python3
"""Run one batch: a suite's tasks through `claude -p` on one browser MCP server, its arm. measure.py and chain.py start
it, in the folder they made for it (paths.new_folder), whose config.json names the suite and the arm:

    python bench/run.py <folder> [--k 1] [--tasks sports]

Each run's stream-json transcript lands in the folder as <task>-r<n>.jsonl.

Every run cleans up after itself: its whole process tree is stopped (its MCP servers, and through them any Chrome they
started), an everyday run's open tabs are saved and closed (its task's collect), each browserd session it started is
closed on the browserd page, which closes that session's tabs, a `chrome` arm's Chrome is left holding one blank
tab, as each of its runs begins too, and a `chromes` arm's run stops the Chrome it started, or leaves the batch's
(keep_chromes) or Testbed's holding one blank tab, and removes its folder. schedule.py says which runs go at once.
The batch stops at the first sign that the runs are broken; chain.py then starts it once more, for the runs that
have no result yet.
"""
import argparse
import atexit
import contextlib
import functools
import hashlib
import io
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import typing
import urllib.error
import urllib.request
from pathlib import Path

import browserd_call
import claude
import paths
import procs
import schedule
import transcripts

sys.path.insert(0, str(paths.ROOT))  # the repo, for browserd's DevTools connection and records, here and in the suites
from browser.chrome import cdp  # noqa: E402
from browser.protocol.ws import WebSocketError  # noqa: E402
from browser.config.paths import RUN  # noqa: E402
from browser.records.state import State  # noqa: E402
from retired import (botwall, canvas, clicks, formfactory, haystack, mcpuniverse, miniwob, popups, slides,  # noqa: E402
                     traps, webgames)
from suites import everyday, testbed  # noqa: E402
from suites.everyday import task as everyday_task  # noqa: E402
from suites.everyday.task import Recorded  # noqa: E402
from tools import replaychrome  # noqa: E402

SUITES = {"mcpuniverse": mcpuniverse, "webgames": webgames, "formfactory": formfactory, "botwall": botwall,
          "miniwob": miniwob, "clicks": clicks, "haystack": haystack, "canvas": canvas, "popups": popups,
          "slides": slides, "traps": traps, "everyday": everyday}


def on_profile(arm, profile):
    """arm with its runs on profile, which a browserd arm's system line names."""
    if "browserd" not in arm["mcp"]:
        return dict(arm, profile=profile)
    return dict(arm, profile=profile, system="Your browser is browserd; its profile is %s." % profile)


def _browserd(port, profile, state=None):
    """A browserd arm: the server's MCP on port, its page on port + 1, its runs on profile unless the task names one,
    and its server's state.db where it is known, without which --width stays 1."""
    url = "http://127.0.0.1:%d/mcp" % port
    return on_profile({"mcp": {"browserd": {"type": "http", "url": url}}, "url": url,
                       "page": "http://127.0.0.1:%d" % (port + 1), "state": state}, profile)


STATE_FILE = os.path.join(RUN, "state.db")  # browserd's records: each profile's Chrome folder and DevTools port
MEASURED = str(paths.MEASURE / ".run" / "state.db")
DOWNLOADS = paths.MEASURE / ".run" / "downloads"  # where the browserd measure.py serves saves each profile's downloads
# {profile: its Claude extension's device id}: the long-tasks batch's own file, as the lineup runs on its profiles.
DEVICES = Path(os.environ.get("BROWSERD_LONG_TASKS_DATA", paths.ROOT.parent / "browserd-long-tasks"),
               "claude-devices.json")
# A `chrome` arm's window, in DIP: Chrome draws no tab in a minimized or a fully covered window, and Playwright's and
# Claude in Chrome's screenshots wait for a frame.
WINDOW = (1280, 900)
# Both Claude in Chrome arms' system line; {device} is filled in by ready() from DEVICES, or by Run from
# EVERYDAY_DEVICES.
SELECT = ("Claude in Chrome's browser for this task is the one whose deviceId is {device}: select it with "
          "select_browser before any other browser action.")
# everyday-claudechrome's own {profile: its Claude extension's device id}, in the data folder.
EVERYDAY_DEVICES = paths.DATA / "claude-devices.json"
# Where a `chromes` arm's run keeps its files: what its server writes ({out}), in a folder of its own that the run
# removes, and what the pages of a Chrome of its own download ({downloads}), in that Chrome's folder (in Testbed's,
# DOWNLOADS).
RUN_FILES = Path("/tmp/browserd-everyday-runs")

ARMS = {
    # The main server, on the research profile: the lineup's browserd, and canvas and popups.
    "browserd": _browserd(9230, "research"),
    # browserd from the worktree nextserver.py serves, beside the main server, on a Chrome of its own.
    "next": _browserd(9250, "Bench"),
    # The main server, on the profile signed in to Google, for suites that need a login (slides).
    "experiments": _browserd(9230, "experiments"),
    # The text-check experiment's three arms: main at 94ba345 (click_down's on), main without on, and main with the
    # click guard back in on's place; each a worktree of its own (browserd-arm-<name>) served by nextserver.py. Their
    # profiles' names say nothing of the arm, since the agent reads them.
    "trap-on": _browserd(9250, "BenchA"),
    "trap-none": _browserd(9260, "BenchB"),
    "trap-guard": _browserd(9270, "BenchC"),
    # Design 1's arms (../experiments/findings/wait-design1.md), run one after the other on the same Chrome folders: the
    # main server, whose installed code is main before Design 1, and a worktree with it served by nextserver.py, whose
    # own profiles take over those folders once the main server's Chromes on them have quit. Each everyday task
    # picks its runs' profile, Testbed or Replay.
    "wait-old": _browserd(9230, "Testbed"),
    "wait-new": _browserd(9250, "Testbed"),
    # The commit measure.py measures, served by nextserver.py.
    "new": _browserd(9250, "Testbed", MEASURED),
    # wait-new's browserd on the live sites, recording them for everyday's replays (suites/everyday/task.py).
    "record": dict(_browserd(9250, "Testbed"), record=True),
    # The other three arms each drive the headed Chrome of a main-server browserd profile of their own ("chrome"):
    # playwright and devtools over DevTools at "{cdp}", which ready() fills in from browserd's records as a batch
    # starts, and claudechrome through the Claude extension signed in there.
    "playwright": {
        # Playwright MCP, pinned so a release mid-batch cannot change the arm.
        "mcp": {"playwright": procs.server(["npx", "@playwright/mcp@0.0.82", "--cdp-endpoint", "{cdp}"])},
        "system": "",
        "chrome": "lt-capex",
    },
    "devtools": {
        # The chrome-devtools-mcp browserd pins and runs under each tab, on its own: stock tools.
        "mcp": {"devtools": procs.server([str(paths.ROOT / "node_modules/.bin/chrome-devtools-mcp"), "--browserUrl",
                                          "{cdp}", "--no-usage-statistics"])},
        "system": "",
        "chrome": "lt-parks",
    },
    # Playwright MCP on everyday. The server works in every tab of the Chrome it attaches to, so a run has its Chrome
    # to itself. A replayed task's run gets one in a window of its own, started for it on one of "chromes". A live
    # task's run gets Testbed's: measure.py's browserd sets it up ("url", "page"), then the run shows it
    # (testbed.shown). Run fills in {cdp}, {out} and {downloads}; ready() turns "npx" into the command.
    "everyday-playwright": dict(
        _browserd(9250, "Testbed"),
        # --allow-unrestricted-file-access: the task's files (task.UPLOADS) are outside the folder the server starts
        # in, and without it it refuses to upload them or open one in a tab.
        mcp={"playwright": {"args": ["--cdp-endpoint", "{cdp}", "--output-dir", "{out}",
                                     "--allow-unrestricted-file-access"]}},
        npx=("@playwright/mcp", "0.0.82"),
        # Attached to a Chrome it did not start, the server neither says where a download went nor sets where it
        # goes, so the run does (testbed.downloading), and this line says where (Run._downloads).
        system="A file a page downloads is saved in {downloads}.",
        chromes=(9343, 9344, 9345),
        version="playwright-mcp-0.0.82",
    ),
    # Claude in Chrome on everyday. The extension has to be signed in in the Chrome it drives, so a replayed task's
    # run gets one of the Chromes keep_chromes starts for the batch, each on the kept folder of a profile that holds
    # one ("folders", by port) and reaching no host but the extension's own service ("reach"), and a live task's run
    # gets Testbed's, which holds one too. Run fills in {device}, from EVERYDAY_DEVICES, and {downloads}. The rest is
    # claudechrome's, below, but for the line that says where downloads go, which is everyday-playwright's.
    "everyday-claudechrome": dict(
        _browserd(9250, "Testbed"),
        mcp={"allow": {"command": sys.executable, "args": [str(paths.BENCH / "allow.py")]}},
        # Its upload tool takes only a file the session's Read tool may read (measured: refused without the tool,
        # whatever --add-dir or a Read rule allowed). So the agent has Read, denied under /Users.
        tools="Read",
        # The extension refuses, without asking, a site that a batch of steps reaches after its first step, unless a
        # rule approves the site. So a run's rules approve its task's own sites (Run._command).
        approves_sites=True,
        flags=["--chrome", "--permission-prompt-tool", "mcp__allow__approve", "--add-dir", str(everyday_task.UPLOADS),
               "--disallowedTools", "mcp__allow__approve", "ClaudeInChromeDomain(claude.ai)", "Read(//Users/**)"],
        system=SELECT + " A file a page downloads is saved in {downloads}.",
        chromes=(9343, 9344, 9345),
        folders={9343: "BenchClaude1", 9344: "BenchClaude2", 9345: "BenchClaude3"},
        reach=("claude.ai", "*.claude.ai", "claude.com", "*.claude.com", "*.anthropic.com", "*.claudeusercontent.com"),
        version="claude-in-chrome",  # version() adds the extension's
    ),
    "claudechrome": {
        # Claude in Chrome: Claude Code's own --chrome tools, through the Claude extension signed in on the profile.
        # Every profile's extension connects to every claude --chrome, and a run acts in none until it selects one, so
        # its system line names the profile's (SELECT). Claude Code asks before each of its actions on a site no rule
        # names, and bypassPermissions does not answer it, so allow.py answers every ask with allow, hidden from the
        # model; claude.ai, where the extension is signed in, is denied.
        "mcp": {"allow": {"command": sys.executable, "args": [str(paths.BENCH / "allow.py")]}},
        "flags": ["--chrome", "--permission-prompt-tool", "mcp__allow__approve",
                  "--disallowedTools", "mcp__allow__approve", "ClaudeInChromeDomain(claude.ai)"],
        "system": SELECT,
        "chrome": "lt-trip",
        # It works in a tab of its own, opened behind the blank one, and Chrome draws only a window's front tab.
        "own_tab": True,
    },
}

TIMEOUT = 900  # seconds a run may take before it is killed and counted as timed out
# Lines in a run's transcript that mean every run after it would fail the same way. claude -p's own line is "Not
# logged in · Please run /login"; "Not logged in" alone also turns up when an agent reports a site it is logged out of.
BROKEN = {"Please run /login": "claude -p is not logged in",
          "DevTools did not answer": "a browserd profile's Chrome has stopped answering"}
# Calls that can succeed with no page reached: browserd's, Claude in Chrome's that list or pick the browsers its
# extension connected, or find its tab group, and a read of a file.
IDLE = ("session_start", "tab_list", "list_connected_browsers", "select_browser", "tabs_context_mcp", "Read")
DEAD_AFTER = 2  # runs in a row that reached no browser, after which the batch stops
dead = 0  # the latest runs in a row that reached no browser
free_ports = queue.SimpleQueue()  # a `chromes` arm's ports that no run's Chrome is on, which ready() fills
_kept = contextlib.ExitStack()  # the Chromes keep_chromes started
atexit.register(_kept.close)
dead_lock = threading.Lock()
stop = threading.Event()


def finished(path):
    """Whether the run ended in a result of its own; one that met a BROKEN line says nothing of its task, so it runs
    again."""
    if not path.exists():
        return False
    text = path.read_text(encoding="utf-8", errors="replace")
    return (any(event.get("type") == "result" for event in transcripts.events(text))
            and not any(line in text for line in BROKEN) and refusal(text) is None)


def refusal(text):
    """The error claude -p ended a run with before its first tool call, as a logged-out claude -p or a used-up plan
    ends every run, or None. Such a run says nothing of its task, so it runs again.

    Args:
        text (str): the run's stream-json transcript.
    """
    called, result = False, None
    for event in transcripts.events(text):
        content = (event.get("message") or {}).get("content")
        blocks = content if isinstance(content, list) else []
        called = called or any(block.get("type") == "tool_use" for block in blocks)
        if event.get("type") == "result":
            result = event
    if result is None or called or not result.get("is_error"):
        return None
    return str(result.get("result") or result.get("subtype"))


def reached_browser(text):
    """Whether a run's browser answered: False when its MCP server did not connect, or when a call failed and none
    that needs a Chrome succeeded. A run that made no call reached it, since answering from memory is the run's
    failure, not the browser's.

    Args:
        text (str): the run's stream-json transcript.
    """
    names, tried = {}, False
    for event in transcripts.events(text):
        if event.get("subtype") == "init" and any(server.get("status") != "connected"
                                                  for server in event.get("mcp_servers", [])):
            return False
        content = (event.get("message") or {}).get("content")
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "tool_use":
                names[block["id"]] = block.get("name", "")
            elif block.get("type") == "tool_result":
                if block.get("is_error"):
                    tried = True
                elif not names.get(block.get("tool_use_id"), "").endswith(IDLE):
                    return True
    return not tried


def _stamped(source, sink, sessions):
    """Copy claude -p's stream-json lines from source to sink, each with _t, the time it arrived in epoch seconds, and
    add the browserd sessions they start to sessions."""
    for line in source:
        sessions.update(browserd_call.SESSION.findall(line))
        try:
            event = json.loads(line)
        except ValueError:
            event = None
        if not isinstance(event, dict):
            sink.write(line)
            continue
        sink.write(json.dumps(dict(event, _t=time.time()), ensure_ascii=False) + "\n")
        sink.flush()


def token(folder_name, arm_name, task_name, rep):
    """The run's own id, which a suite puts in its page's URL to tell its runs' submissions apart."""
    return hashlib.sha1(("%s/%s/%s/%d" % (folder_name, arm_name, task_name, rep)).encode()).hexdigest()[:10]


def close_sessions(sessions, page_url):
    """Close each of the browserd sessions, as the browserd page at page_url's Close session does, and return the ids
    of those it closed; one closed already is passed over. Only the runner's own: every other session is the user's.

    Args:
        sessions (list[str]): session ids, as browserd_call.SESSION finds them in a run's transcript.
    """
    started = sorted(set(sessions))
    if not started:
        return []
    page = urllib.request.urlopen(page_url + "/", timeout=10).read().decode()
    found = re.search(r'const TOKEN = "([^"]+)"', page)
    if found is None:
        raise ValueError("the browserd page at %s gave no token" % page_url)
    token = found.group(1)
    closed = []
    for session in started:
        try:
            urllib.request.urlopen(urllib.request.Request(
                page_url + "/close-session", data=json.dumps({"session": session}).encode(), method="POST",
                headers={"Content-Type": "application/json", "Origin": page_url, "X-Browserd-Token": token}),
                timeout=60).read()
            closed.append(session)
        except urllib.error.HTTPError as exc:
            if "no open session" not in exc.read().decode(errors="replace"):
                raise
    return closed


def chosen(suite, wanted):
    """{name: task} for the suite's tasks whose name holds one of wanted's comma-separated parts; all when empty."""
    return {name: task for name, task in suite.load().items()
            if not wanted or any(part in name for part in wanted.split(","))}


def installed(package, version):
    """The node command of package at version, from the copy npx keeps of it: started through npx, a server asks the
    registry for the package at every start, which a run's time would count and a registry that is down would fail."""
    cache = subprocess.run(procs.command(["npm", "config", "get", "cache"]), capture_output=True, text=True,
                           check=True).stdout.strip()
    for about in Path(cache, "_npx").glob("*/node_modules/%s/package.json" % package):
        manifest = json.loads(about.read_text(encoding="utf-8"))
        if manifest["version"] == version:
            return procs.command(["node", str(about.with_name(next(iter(manifest["bin"].values()))))])
    raise SystemExit("npx keeps no %s at %s: run `npx %s@%s --version` once" % (package, version, package, version))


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


def await_sign_in(port, seconds):
    """Wait until the Claude extension of the Chrome on port holds a sign-in, by the token it keeps for the session,
    asked on its own options page, which opens in a tab beside those open; RuntimeError after seconds."""
    with testbed.connected(port, timeout=20) as call:
        with testbed.page(call, "chrome-extension://%s/options.html" % CLAUDE_EXTENSION) as evaluate:
            testbed.until(evaluate, "chrome.storage.session.get('accessToken').then(kept => 'accessToken' in kept)",
                          seconds)


def version(name):
    """The version an arm's results are filed under: the arm's own, and for Claude in Chrome the extension's, read from
    the folders of its Chromes. SystemExit unless each holds the same one version."""
    arm = ARMS[name]
    if "folders" not in arm:
        return arm["version"]
    held = {profile: sorted({json.loads(manifest.read_text(encoding="utf-8"))["version"] for manifest in Path(
        testbed.chrome_folder(profile), "Default", "Extensions", CLAUDE_EXTENSION).glob("*/manifest.json")})
        for profile in (arm["profile"], *arm["folders"].values())}
    if len({tuple(versions) for versions in held.values()}) != 1 or len(held[arm["profile"]]) != 1:
        # Chrome removes an updated extension's old folder half a minute after its next start (seen once, 2026-12-29).
        found = ", ".join("%s %s" % (profile, " and ".join(versions) or "none") for profile, versions in held.items())
        raise SystemExit("the Claude extension is not at one version in the %s arm's Chromes (%s): open each Chrome on "
                         "the network until its extension has updated, and once more for a minute, which removes the "
                         "old version's folder" % (name, found))
    return "%s-%s" % (arm["version"], held[arm["profile"]][0])


def keep_chromes(arm):
    """Start the arm's Chromes on their kept folders ("folders"), each in a window of its own, for as long as this
    process lives. Started once, not for each run: as it starts, a Chrome's Claude extension signs itself in again
    through a page of its service, which a replay would answer in the service's place. SystemExit unless each
    extension is signed in."""
    for port, profile in arm["folders"].items():
        _kept.enter_context(replaychrome.chrome(port, headless=False, profile=testbed.chrome_folder(profile),
                                                reach=arm["reach"]))
    for port, profile in arm["folders"].items():
        try:
            await_sign_in(port, SIGN_IN)
        except RuntimeError:
            raise SystemExit("the Claude extension of the %s Chrome is not signed in" % profile)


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
    if "chrome" not in arm:
        return arm
    # Opened only for a chrome arm: a fresh checkout has no records to open.
    profile = State(STATE_FILE).profile(arm["chrome"])
    if profile is None:
        raise SystemExit("browserd has no profile %s, the %s arm's" % (arm["chrome"], name))
    try:
        cdp.Browser(profile).close()
    except (OSError, cdp.CdpError, WebSocketError) as exc:
        raise SystemExit("the %s arm's Chrome: %s" % (name, exc))
    endpoint = "http://127.0.0.1:%d" % profile.port
    arm = dict(arm, mcp={server: dict(entry, args=[arg.replace("{cdp}", endpoint) for arg in entry["args"]])
                         for server, entry in arm["mcp"].items()})
    system = typing.cast(str, arm["system"])
    if "{device}" in system:
        devices = json.loads(DEVICES.read_text(encoding="utf-8")) if DEVICES.exists() else {}
        if arm["chrome"] not in devices:
            raise SystemExit("%s gives no device id for %s, the %s arm's" % (DEVICES, arm["chrome"], name))
        arm = dict(arm, system=system.replace("{device}", devices[arm["chrome"]]), device=devices[arm["chrome"]])
    return arm


def clear_chrome(arm):
    """Leave the arm's Chrome holding one blank tab, in a new window of size WINDOW:
    Playwright and chrome-devtools-mcp see every tab of it, and an earlier run's tab could still submit a form or post
    a reward under that run's token. A tab an open browserd session owns is someone else's and stays. Returns the blank
    tab's target."""
    state = State(STATE_FILE)
    browser = cdp.Browser(state.profile(arm["chrome"]))
    try:
        blank = browser.call("Target.createTarget", url="about:blank", newWindow=True)["targetId"]
        window = browser.call("Browser.getWindowForTarget", targetId=blank)["windowId"]
        # browserd starts its Chromes so that each new window opens minimized, and a minimized window keeps its
        # bounds until it is made normal.
        browser.call("Browser.setWindowBounds", windowId=window, bounds={"windowState": "normal"})
        browser.call("Browser.setWindowBounds", windowId=window, bounds={
            "left": 0, "top": 0, "width": WINDOW[0], "height": WINDOW[1]})
        live = {session.id for session in state.open_sessions()}
        owned = {tab.target for tab in state.open_tabs(arm["chrome"]) if tab.session in live}
        for info in browser.call("Target.getTargets")["targetInfos"]:
            if info["type"] == "page" and info["targetId"] not in owned | {blank}:
                browser.call("Target.closeTarget", targetId=info["targetId"])
        return blank
    finally:
        browser.close()


def close_when_replaced(arm, blank, done):
    """Close the blank tab clear_chrome left once the run has opened a tab of its own, so that tab comes to the front
    of the window; give up when done is set."""
    browser = cdp.Browser(State(STATE_FILE).profile(arm["chrome"]))

    def pages():
        return {info["targetId"] for info in browser.call("Target.getTargets")["targetInfos"]
                if info["type"] == "page"}

    try:
        kept = pages()  # the blank tab, and any an open browserd session owns, which clear_chrome keeps
        while not done.wait(2):
            now = pages()
            if now - kept:
                if blank in now:
                    browser.call("Target.closeTarget", targetId=blank)
                return
    finally:
        browser.close()


def selected(text):
    """The device ids a run's select_browser calls named."""
    return {(block.get("input") or {}).get("deviceId") for block in transcripts.blocks(text)
            if block.get("type") == "tool_use" and block.get("name", "").endswith("select_browser")}


class SuiteTask:
    domains = schedule.Domains(set(), set())
    during = None

    def __init__(self, suite, task):
        self.prompt = functools.partial(suite.prompt, task)
        self.prepare = functools.partial(suite.prepare, task) if hasattr(suite, "prepare") else None
        self.collect = (lambda arm, token, path, transcript, owns: suite.collect(task, token, transcript, arm["url"])
                        ) if hasattr(suite, "collect") else None

    def profile(self, arm):
        return arm["profile"]


def prepare(task, arm, run_token):
    """Set the run's page up with the task's prepare, in a browserd session of the runner's own that it closes after,
    or in none where the run has a Chrome of its own, which browserd knows nothing of; why that failed, or None."""
    try:
        if "port" in arm:
            task.prepare(arm, None, run_token)
            return None
        session = browserd_call.start(arm["url"], arm["profile"], "bench prepare")
        try:
            task.prepare(arm, session, run_token)
        finally:
            close_sessions([session], arm["page"])
    except testbed.SignedOut as exc:
        stop.set()
        return "%s, so the batch stops" % exc
    except (OSError, ValueError, RuntimeError, cdp.CdpError, WebSocketError) as exc:
        return str(exc)
    return None


def every_tab(target):
    """A `chromes` arm's owns: its server works in every tab of the Chrome it attaches to, the blank one its run begins
    on among them. In a profile's Chrome only during takes it; collect takes testbed.shown's."""
    return True


class Run:
    def __init__(self, suite, name, task, arm_name, arm, rep, model, max_turns, out):
        self._suite, self.task = suite, task
        self._arm = on_profile(arm, task.profile(arm)) if "profile" in arm else arm
        self._model, self._max_turns = model, max_turns
        self._path = out / ("%s-r%d.jsonl" % (name, rep))
        self._token = token(out.name, arm_name, name, rep)
        self._label = "%s r%d" % (name, rep)
        self._sessions = set()
        # What a `chromes` arm's run removes or stops at its end: the Chrome it started, if any, and its folders of
        # RUN_FILES.
        self._own = contextlib.ExitStack()
        self._files = RUN_FILES / self._token

    @property
    def domains(self):
        return self.task.domains

    def _command(self):
        return procs.command([
            claude.CLAUDE, "-p",
            "--model", self._model,
            "--output-format", "stream-json", "--verbose",
            "--mcp-config", json.dumps({"mcpServers": self._arm["mcp"]}), "--strict-mcp-config",
            "--tools", self._arm.get("tools", ""),
            "--permission-mode", "bypassPermissions",
            "--setting-sources", "project",
            "--no-session-persistence",
            *(["--max-turns", str(self._max_turns)] if self._max_turns else []),
            *self._arm.get("flags", []),
            # A rule covers one exact host, so each host's www. form needs its own.
            *(["--settings", json.dumps({"permissions": {"allow": [
                "ClaudeInChromeDomain(%s%s)" % (www, host) for host in self.task.page_hosts for www in ("", "www.")]}})]
              if self._arm.get("approves_sites") else []),
            "--append-system-prompt", " ".join(filter(None, [self._suite.SYSTEM, self._arm["system"]]))])

    def _claude(self, part, done):
        # backslashreplace writes back, as the same \uXXXX escape, a lone surrogate claude -p sent escaped (a page's
        # text cut mid-emoji); strict utf-8 would stop the copier and leave claude blocked on a full pipe.
        with (part.open("w", encoding="utf-8", errors="backslashreplace", newline="\n") as stdout,
              part.with_suffix(".err").open("wb") as stderr):
            proc = subprocess.Popen(self._command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr,
                                    # A retired suite's run starts in the data folder, the only place two of its
                                    # servers upload a form's file from (retired/formfactory.py).
                                    cwd=claude.folder() if self._suite is everyday else paths.DATA,
                                    env=claude.env(), **procs.TREE)
            lines = io.TextIOWrapper(typing.cast(typing.IO[bytes], proc.stdout), encoding="utf-8", errors="replace")
            copier = threading.Thread(target=_stamped, args=(lines, stdout, self._sessions), daemon=True)
            copier.start()
            try:
                # Bytes, so the prompt's line ends are the same on every OS. A claude that ended before reading it has
                # closed the pipe, as communicate allowed; its exit code and .err say why.
                with contextlib.suppress(OSError):
                    typing.cast(typing.IO[bytes], proc.stdin).write(self.task.prompt(self._token).encode("utf-8"))
                    typing.cast(typing.IO[bytes], proc.stdin).close()
                return proc.wait(timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                return None
            finally:
                done.set()
                procs.stop_tree(proc.pid)
                proc.wait()
                copier.join(timeout=30)  # a process outside the stopped tree may still hold claude's stdout

    @property
    def _downloads(self):
        """Where a `chromes` arm's run has its Chrome save what its pages download: its Chrome's folder of RUN_FILES,
        or in a profile's Chrome browserd's folder for the profile, which browserd sets again every 30 s over any other.
        The same for every run on a Chrome, as the system line names it: a line that changed with each run would keep
        the prompt out of the cache."""
        if "port" in self._arm:
            return RUN_FILES / ("downloads-%d" % self._arm["port"])
        return DOWNLOADS / self._arm["profile"]

    def _placed(self) -> dict[str, typing.Any]:
        """The run's arm with {cdp}, {out}, {downloads} and {device} filled in: its Chrome, its own new folder of
        RUN_FILES, which goes with the run, _downloads, and its Chrome's extension. _downloads is emptied: its agent
        could take an earlier run's file there for its own."""
        shutil.rmtree(self._files, ignore_errors=True)  # an earlier attempt's, cut off
        self._files.mkdir(parents=True)
        self._own.callback(shutil.rmtree, self._files, ignore_errors=True)
        self._downloads.mkdir(parents=True, exist_ok=True)
        for left in self._downloads.iterdir():
            left.unlink()
        if "port" in self._arm:
            self._own.callback(shutil.rmtree, self._downloads, ignore_errors=True)
        values = {"{cdp}": "http://127.0.0.1:%d" % everyday_task.port(self._arm), "{out}": str(self._files),
                  "{downloads}": str(self._downloads)}
        device = {}
        if "{device}" in self._arm["system"]:
            profile = self._arm["folders"][self._arm["port"]] if "port" in self._arm else self._arm["profile"]
            device["device"] = values["{device}"] = json.loads(EVERYDAY_DEVICES.read_text(encoding="utf-8"))[profile]

        def filled(text):
            for name, value in values.items():
                text = text.replace(name, value)
            return text

        return dict(self._arm, **device, system=filled(self._arm["system"]),
                    mcp={server: dict(entry, args=[filled(arg) for arg in entry["args"]])
                         for server, entry in self._arm["mcp"].items()})

    @contextlib.contextmanager
    def _beside(self):
        if self.task.during is None or "profile" not in self._arm:
            yield None
            return
        if "chromes" in self._arm:
            port = everyday_task.port(self._arm)
            # testbed.shown ends before during does, so the blank tab it leaves is there when during's end opens a
            # tab of its own (Live's read of the account). The run sets where a profile's Chrome saves downloads too,
            # rather than count on browserd's setting still holding as its agent starts.
            with (testbed.downloading(port, self._downloads),
                  self.task.during(self._arm, self._token, self._path, every_tab)):
                if "port" in self._arm and "folders" not in self._arm:
                    with testbed.focused(port):
                        yield every_tab
                else:
                    # Claude in Chrome's extension debugs each tab itself. With the harness's focus connection beside
                    # it, a click that opened a tab (docs-sheets-06's Preview) hung 30 s, and both tabs then froze.
                    with testbed.shown(port, focus="folders" not in self._arm) as owns:
                        if "folders" in self._arm:
                            # Here, beside shown's blank tab: the window of a tab that closes alone closes with it.
                            # Checked before the agent starts: a run with its extension signed out would still end
                            # in a result, and count as done.
                            await_sign_in(port, 5)
                        yield owns
            return
        if self._arm["state"] is None:
            with testbed.devtools(self._arm["profile"]) as call:
                before = {info["targetId"] for info in call("Target.getTargets")["targetInfos"]}

            def owns(target):
                return target not in before

            with self.task.during(self._arm, self._token, self._path, owns):
                yield owns
            return
        with contextlib.closing(State(self._arm["state"])) as state:
            def owns(target):
                tab = state.tab_for_target(self._arm["profile"], target)
                return tab is not None and tab.session in self._sessions

            with self.task.during(self._arm, self._token, self._path, owns):
                yield owns

    def run(self):
        with self._own:
            return "%s: %s" % (self._label, self._outcome())

    def _outcome(self):
        arm, path = self._arm, self._path
        if finished(path):
            return "already done"
        if stop.is_set():
            return "not run, the batch stopped"
        done = threading.Event()  # the run has ended
        if "chrome" in arm:
            try:
                blank = clear_chrome(arm)
            except (OSError, cdp.CdpError, WebSocketError) as exc:
                stop.set()
                return "not run: could not clear its Chrome (%s), so the batch stops" % exc
            if arm.get("own_tab"):
                threading.Thread(target=close_when_replaced, args=(arm, blank, done), daemon=True).start()
        started = time.time()
        left = [*path.parent.glob(path.stem + ".*.json")]  # by an earlier attempt that was cut off
        if hasattr(self._suite, "RECORDS"):
            left += self._suite.RECORDS.glob(self._token + ".*")
        for file in left:
            file.unlink()
        if "chromes" in arm and isinstance(self.task, Recorded):
            try:
                arm = self._arm = dict(arm, port=self._own.enter_context(own_chrome(arm)))
            except (OSError, RuntimeError, WebSocketError) as exc:
                return "not run: could not start its Chrome (%s)" % exc
        if self.task.prepare and "profile" in arm:
            problem = prepare(self.task, arm, self._token)
            if problem is not None:
                return "not run: could not prepare its page (%s)%s" % (problem, self._kept_stop())
        beside = contextlib.ExitStack()
        try:
            if "chromes" in arm:
                arm = self._arm = self._placed()
            owns = beside.enter_context(self._beside())
        except (OSError, ValueError, RuntimeError, cdp.CdpError, WebSocketError) as exc:
            return "not run: could not start what it runs beside (%s)%s" % (exc, self._kept_stop())
        # The transcript's name until collect and cleanup are done, so a run cut off before them runs again.
        part = path.with_suffix(".part")
        notes = []
        # Held until collect has read the run's tabs and its sessions are closed: a replay's end closes every tab of the
        # run still on a replayed page.
        with beside:
            code = self._claude(part, done)
            said = part.read_text(encoding="utf-8", errors="replace")
            transcript = said + path.with_suffix(".err").read_text(encoding="utf-8", errors="replace")
            if self.task.collect and "profile" in arm:
                try:
                    self.task.collect(arm, self._token, path, transcript, owns)
                except (OSError, ValueError, RuntimeError, cdp.CdpError, WebSocketError) as exc:
                    notes.append("could not collect what it left on its tabs (%s)" % exc)
            try:
                closed = close_sessions(browserd_call.SESSION.findall(transcript), arm["page"]) if "page" in arm else []
                if closed:
                    notes.append("closed session %s" % ", ".join(closed))
            except (OSError, ValueError) as exc:
                stop.set()
                notes.append("could not close its browserd sessions (%s), so the batch stops" % exc)
            try:
                beside.close()  # not left to the with, where a failed account snapshot would crash the batch
            except testbed.GoogleError as exc:
                notes.append("could not read what it left in its account (%s)" % exc)
        if "chrome" in arm:
            try:
                clear_chrome(arm)
            except (OSError, cdp.CdpError, WebSocketError) as exc:
                stop.set()
                notes.append("could not clear its Chrome (%s), so the batch stops" % exc)
        notes += self._broken(said, transcript)
        os.replace(part, path)
        ended = "TIMED OUT after %ds" % TIMEOUT if code is None else "exit %d in %.0fs" % (code, time.time() - started)
        return "; ".join([ended, *notes])

    def _kept_stop(self):
        """Stop the batch where a run could not start on a Chrome the batch keeps running (keep_chromes), and say so:
        the Chrome, down or its extension signed out, would fail each run that takes its port next in seconds, most
        of the batch. chain.py starts the batch once more, and with it the Chromes."""
        if "folders" not in self._arm or "port" not in self._arm:
            return ""
        stop.set()
        return ", so the batch stops"

    def _broken(self, said, transcript):
        global dead
        notes = []
        strays = selected(said) - {self._arm["device"]} if "device" in self._arm else set()
        if strays:
            stop.set()
            notes.append("the batch stops: it selected another arm's browser (%s)" % ", ".join(map(str, strays)))
        for line, why in BROKEN.items():
            if line in transcript:
                stop.set()
                notes.append("the batch stops: %s" % why)
        error = refusal(said)
        if error is not None:
            stop.set()
            notes.append("the batch stops: claude -p ended the run before it began: %s" % error[:200])
        with dead_lock:
            dead = 0 if reached_browser(said) else dead + 1
            if dead:
                notes.append("no browser call succeeded")
            if dead >= DEAD_AFTER:
                stop.set()
                notes.append("the batch stops: %d runs in a row reached no browser" % dead)
        return notes


def unfit(name, tasks, width):
    """Why the arm named cannot run tasks, up to width at once, or None."""
    arm = ARMS[name]
    ports = arm.get("chromes", ())
    if width > 1 and not arm.get("state") and width > len(ports):
        return ("--width above 1 needs a browserd arm whose state.db is known, or an arm with as many `chromes` "
                "(ARMS)")
    return None


def passes(runs, width):
    recorded = [run for run in runs if isinstance(run.task, Recorded)]
    # The rest go one at a time: live ones share the accounts, clear_chrome would close another run's tabs, and Claude
    # in Chrome's one extension serves one run.
    return [(recorded, width), ([run for run in runs if run not in recorded], 1)]


def main():
    # A run's line may name a page in any language.
    typing.cast(io.TextIOWrapper, sys.stdout).reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--k", type=int, default=1)
    parser.add_argument("--width", type=int, default=1, help="everyday's replayed tasks at once")
    parser.add_argument("--model", default="claude-sonnet-5")
    parser.add_argument("--max-turns", type=int, help="default: the suite's MAX_TURNS")
    parser.add_argument("--tasks", default="", help="comma-separated substrings of task names; all when empty")
    args = parser.parse_args()

    config = args.folder / "config.json"
    about = json.loads(config.read_text(encoding="utf-8"))
    suite = SUITES[about["benchmark"]]
    if hasattr(suite, "check") and not ARMS[about["arm"]].get("record"):
        suite.check()
    if args.width < 1:
        parser.error("--width is at least 1")
    max_turns = args.max_turns or suite.MAX_TURNS
    tasks = chosen(suite, args.tasks)
    if problem := unfit(about["arm"], tasks, args.width):
        parser.error(problem)
    arm = ready(about["arm"])
    config.write_text(encoding="utf-8", data=json.dumps({
        **about, "model": args.model, "system": suite.SYSTEM, "max_turns": max_turns, "k": args.k, "server": arm,
        "tasks": list(tasks)}, indent=2))
    runs = [Run(suite, name, task if suite is everyday else SuiteTask(suite, task), about["arm"], arm, rep, args.model,
                max_turns, args.folder)
            for rep in range(1, args.k + 1) for name, task in tasks.items()]
    print("%d runs, %d at a time" % (len(runs), args.width if suite is everyday else 1), flush=True)
    for group, at_once in passes(runs, args.width):
        for line in schedule.run_pass(group, at_once):
            print(line, flush=True)


if __name__ == "__main__":
    main()
