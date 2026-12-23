#!/usr/bin/env python3
"""Run each task through `claude -p` once per arm and repeat: same model, same prompt, only the browser MCP differs.

    python bench/run.py --exp probe1 --arms next,playwright [--suite mcpuniverse] [--k 1] [--jobs 2] [--tasks sports]

Each run's stream-json transcript lands in the data folder's results/<exp>/<arm>/<task>-r<n>.jsonl. A run whose
transcript already ends in a result is skipped, so running the same --exp again finishes what is missing.

Every run cleans up after itself: its whole process tree is stopped (its MCP servers, and through them any Chrome they
started), each browserd session it started is closed on the browserd page, which closes that session's tabs, and a
`chrome` arm's Chrome is left holding one blank tab, as each of its runs begins too. Before a run starts, what an
earlier attempt of it left in its suite's RECORDS (its <token>.* files) is moved to results/_invalid/. schedule.py says
which runs go at once. The batch stops at the first sign that the runs are broken.
"""
import argparse
import contextlib
import functools
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import typing
import urllib.error
import urllib.request
from pathlib import Path

import browserd_call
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
from suites import everyday  # noqa: E402
from suites.everyday.task import Recorded  # noqa: E402

SUITES = {"mcpuniverse": mcpuniverse, "webgames": webgames, "formfactory": formfactory, "botwall": botwall,
          "miniwob": miniwob, "clicks": clicks, "haystack": haystack, "canvas": canvas, "popups": popups,
          "slides": slides, "traps": traps, "everyday": everyday}


def on_profile(arm, profile):
    """A browserd arm with its runs on profile."""
    return dict(arm, profile=profile, system="Your browser is browserd; its profile is %s." % profile)


def _browserd(port, profile, state=None):
    """A browserd arm: the server's MCP on port, its page on port + 1, its runs on profile unless the task names one,
    and its server's state.db where it is known, without which --width stays 1."""
    url = "http://127.0.0.1:%d/mcp" % port
    return on_profile({"mcp": {"browserd": {"type": "http", "url": url}}, "url": url,
                       "page": "http://127.0.0.1:%d" % (port + 1), "state": state}, profile)


STATE_FILE = os.path.join(RUN, "state.db")  # browserd's records: each profile's Chrome folder and DevTools port
MEASURED = str(paths.MEASURE / ".run" / "state.db")
# {profile: its Claude extension's device id}: the long-tasks batch's own file, as the lineup runs on its profiles.
DEVICES = Path(os.environ.get("BROWSERD_LONG_TASKS_DATA", paths.ROOT.parent / "browserd-long-tasks"),
               "claude-devices.json")
# Each `chrome` arm's window, in DIP, and how far each is set from the last: Chrome draws no tab in a minimized or a
# fully covered window, and Playwright's and Claude in Chrome's screenshots wait for a frame.
WINDOW, CASCADE = (1280, 900), (240, 60)
# claudechrome's system line; ready() fills in its profile's device id from DEVICES.
SELECT = ("Claude in Chrome's browser for this task is the one whose deviceId is {device}: select it with "
          "select_browser before any other browser action.")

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
    # measure.py's two sides, their commits in its experiment's config.json: each served in its turn by nextserver.py.
    "old": _browserd(9250, "Testbed", MEASURED),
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

CLAUDE = os.environ.get("BROWSERD_BENCH_CLAUDE", "claude")  # the Claude Code to run: a pinned binary, or PATH's
TIMEOUT = 900  # seconds a run may take before it is killed and counted as timed out
# Lines in a run's transcript that mean every run after it would fail the same way. claude -p's own line is "Not
# logged in · Please run /login"; "Not logged in" alone also turns up when an agent reports a site it is logged out of.
BROKEN = {"Please run /login": "claude -p is not logged in",
          "DevTools did not answer": "a browserd profile's Chrome has stopped answering"}
# Calls that can succeed with no page reached: browserd's, and Claude in Chrome's that list or pick the browsers its
# extension connected, or find its tab group.
IDLE = ("session_start", "tab_list", "list_connected_browsers", "select_browser", "tabs_context_mcp")
DEAD_AFTER = 2  # runs in a row of one arm that reached no browser, after which the batch stops
dead = {}  # arm name -> its runs in a row that reached no browser
dead_lock = threading.Lock()
stop = threading.Event()


def _env():
    # The parent Claude Code session's own variables would tie each child to it, and a child that does not wait
    # for its MCP server (Playwright's npx start takes seconds) begins its first turn with no browser tools.
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "MCP_CONNECTION"))}
    env["MCP_CONNECTION_NONBLOCKING"] = "false"
    env["DISABLE_AUTOUPDATER"] = "1"  # one Claude Code version for a whole batch
    return env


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


def token(exp, arm_name, task_name, rep):
    """The run's own id, which a suite puts in its page's URL to tell its runs' submissions apart."""
    return hashlib.sha1(("%s/%s/%s/%d" % (exp, arm_name, task_name, rep)).encode()).hexdigest()[:10]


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


def ready(names):
    """{name: arm} for the arms named, each `chrome` arm's "{cdp}" and "{device}" filled in: its profile's DevTools
    port from browserd's records, and its extension's device id from DEVICES; and its "slot" in the windows' cascade.
    Exits when an arm's Chrome is down or is not its profile's, or when a device id is missing."""
    devices = json.loads(DEVICES.read_text(encoding="utf-8")) if DEVICES.exists() else {}
    arms = {}
    for name in names:
        arm = ARMS[name]
        if "chrome" in arm:
            # Opened only for a chrome arm: a fresh checkout has no records to open.
            profile = State(STATE_FILE).profile(arm["chrome"])
            if profile is None:
                raise SystemExit("browserd has no profile %s, the %s arm's" % (arm["chrome"], name))
            try:
                cdp.Browser(profile).close()
            except (OSError, cdp.CdpError, WebSocketError) as exc:
                raise SystemExit("the %s arm's Chrome: %s" % (name, exc))
            endpoint = "http://127.0.0.1:%d" % profile.port
            arm = dict(arm, slot=sum("chrome" in a for a in arms.values()),
                       mcp={server: dict(entry, args=[arg.replace("{cdp}", endpoint) for arg in entry["args"]])
                            for server, entry in arm["mcp"].items()})
            system = typing.cast(str, arm["system"])
            if "{device}" in system:
                if arm["chrome"] not in devices:
                    raise SystemExit("%s gives no device id for %s, the %s arm's" % (DEVICES, arm["chrome"], name))
                arm = dict(arm, system=system.replace("{device}", devices[arm["chrome"]]),
                           device=devices[arm["chrome"]])
        arms[name] = arm
    return arms


def clear_chrome(arm):
    """Leave the arm's Chrome holding one blank tab, in a new window at the arm's slot in the cascade (WINDOW):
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
            "left": CASCADE[0] * arm["slot"], "top": CASCADE[1] * arm["slot"], "width": WINDOW[0], "height": WINDOW[1]})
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


def set_aside(records, run_token):
    """Move the <token>.* files an earlier attempt of a run left in records to results/_invalid/<records' name>/: a
    rerun keeps the run's token, so its score would read them too."""
    aside, stamp = paths.RESULTS / "_invalid" / records.name, int(time.time())
    for path in records.glob("%s.*" % run_token):
        aside.mkdir(parents=True, exist_ok=True)
        # All that follows the token, so <token>.json and <token>.replay.json stay apart.
        os.replace(path, aside / ("%s-%d%s" % (run_token, stamp, path.name[len(run_token):])))


class SuiteTask:
    domains = schedule.Domains(set(), set())
    during = None

    def __init__(self, suite, task):
        self.prompt = functools.partial(suite.prompt, task)
        self.prepare = functools.partial(suite.prepare, task) if hasattr(suite, "prepare") else None
        self.collect = functools.partial(suite.collect, task) if hasattr(suite, "collect") else None

    def profile(self, arm):
        return arm["profile"]


def prepare(task, arm, run_token):
    """Set the run's page up with the task's prepare, in a browserd session of the runner's own that it closes after;
    why that failed, or None."""
    endpoint = arm["url"]
    try:
        session = browserd_call.start(endpoint, arm["profile"], "bench prepare")
        try:
            task.prepare(arm, session, run_token)
        finally:
            close_sessions([session], arm["page"])
    except (OSError, ValueError, RuntimeError, cdp.CdpError, WebSocketError) as exc:
        return str(exc)
    return None


class Run:
    def __init__(self, suite, name, task, arm_name, arm, rep, model, max_turns, out):
        self._suite, self.task, self._arm_name = suite, task, arm_name
        self._arm = on_profile(arm, task.profile(arm)) if "profile" in arm else arm
        self._model, self._max_turns = model, max_turns
        self._path = out / arm_name / ("%s-r%d.jsonl" % (name, rep))
        self._token = token(out.name, arm_name, name, rep)
        self._label = "%s %s r%d" % (arm_name, name, rep)
        self._sessions = set()

    @property
    def domains(self):
        return self.task.domains

    def _command(self):
        return procs.command([
            CLAUDE, "-p",
            "--model", self._model,
            "--output-format", "stream-json", "--verbose",
            "--mcp-config", json.dumps({"mcpServers": self._arm["mcp"]}), "--strict-mcp-config",
            "--tools", "",
            "--permission-mode", "bypassPermissions",
            "--setting-sources", "project",
            "--no-session-persistence",
            "--max-turns", str(self._max_turns),
            *self._arm.get("flags", []),
            "--append-system-prompt", " ".join(filter(None, [self._suite.SYSTEM, self._arm["system"]]))])

    def _claude(self, part, done):
        # backslashreplace writes back, as the same \uXXXX escape, a lone surrogate claude -p sent escaped (a page's
        # text cut mid-emoji); strict utf-8 would stop the copier and leave claude blocked on a full pipe.
        with (part.open("w", encoding="utf-8", errors="backslashreplace", newline="\n") as stdout,
              part.with_suffix(".err").open("wb") as stderr):
            proc = subprocess.Popen(self._command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr,
                                    # The data folder, as a run loads the Claude Code settings of the folder it runs in.
                                    cwd=paths.DATA, env=_env(), **procs.TREE)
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

    @contextlib.contextmanager
    def _beside(self):
        if self.task.during is None or "profile" not in self._arm:
            yield
            return
        if self._arm["state"] is None:
            with self.task.during(self._arm, self._token):
                yield
            return
        with contextlib.closing(State(self._arm["state"])) as state:
            def owns(target):
                tab = state.tab_for_target(self._arm["profile"], target)
                return tab is not None and tab.session in self._sessions

            with self.task.during(self._arm, self._token, owns):
                yield

    def run(self):
        return "%s: %s" % (self._label, self._outcome())

    def _outcome(self):
        arm, path = self._arm, self._path
        if finished(path):
            return "already done"
        if stop.is_set():
            return "not run, the batch stopped"
        path.parent.mkdir(parents=True, exist_ok=True)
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
        if hasattr(self._suite, "RECORDS"):
            set_aside(self._suite.RECORDS, self._token)
        if self.task.prepare and "profile" in arm:
            problem = prepare(self.task, arm, self._token)
            if problem is not None:
                return "not run: could not prepare its page (%s)" % problem
        beside = contextlib.ExitStack()
        try:
            beside.enter_context(self._beside())
        except (OSError, ValueError, RuntimeError, cdp.CdpError, WebSocketError) as exc:
            return "not run: could not start what it runs beside (%s)" % exc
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
                    self.task.collect(self._token, transcript, arm["url"])
                except (OSError, ValueError, RuntimeError) as exc:
                    notes.append("could not collect what it left on its tabs (%s)" % exc)
            try:
                closed = close_sessions(browserd_call.SESSION.findall(transcript), arm["page"]) if "page" in arm else []
                if closed:
                    notes.append("closed session %s" % ", ".join(closed))
            except (OSError, ValueError) as exc:
                stop.set()
                notes.append("could not close its browserd sessions (%s), so the batch stops" % exc)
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

    def _broken(self, said, transcript):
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
            dead[self._arm_name] = 0 if reached_browser(said) else dead.get(self._arm_name, 0) + 1
            if dead[self._arm_name]:
                notes.append("no browser call succeeded")
            if dead[self._arm_name] >= DEAD_AFTER:
                stop.set()
                notes.append("the batch stops: %d %s runs in a row reached no browser" % (
                    dead[self._arm_name], self._arm_name))
        return notes


def passes(suite, runs, arms, jobs, width):
    if suite is everyday:
        recorded = [run for run in runs if isinstance(run.task, Recorded)]
        return [(recorded, width), ([run for run in runs if run not in recorded], 1)]  # live ones share the accounts
    # A round is one task on every arm: the arms see each site at about the same time, and no arm has two runs at once:
    # clear_chrome would close another run's tabs, and Claude in Chrome's one extension serves one run.
    return [(runs[at:at + len(arms)], jobs) for at in range(0, len(runs), len(arms))]


def main():
    # A run's line may name a page in any language.
    typing.cast(io.TextIOWrapper, sys.stdout).reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--exp", required=True)
    parser.add_argument("--suite", default="mcpuniverse", choices=SUITES)
    parser.add_argument("--arms", required=True, help="comma-separated names from ARMS")
    parser.add_argument("--k", type=int, default=1)
    parser.add_argument("--jobs", type=int, default=2, help="arms at once, on every suite but everyday")
    parser.add_argument("--width", type=int, default=1, help="everyday's replayed tasks at once, in one Chrome")
    parser.add_argument("--model", default="claude-sonnet-5")
    parser.add_argument("--max-turns", type=int, help="default: the suite's MAX_TURNS")
    parser.add_argument("--tasks", default="", help="comma-separated substrings of task names; all when empty")
    args = parser.parse_args()

    suite = SUITES[args.suite]
    names = list(dict.fromkeys(args.arms.split(",")))  # an arm named twice would have two runs at once
    if hasattr(suite, "check") and not any(ARMS[name].get("record") for name in names):
        suite.check()
    if args.width < 1:
        parser.error("--width is at least 1")
    if args.width > 1 and not all(ARMS[name].get("state") for name in names):
        parser.error("--width above 1 needs browserd arms whose state.db is known (ARMS)")
    max_turns = args.max_turns or suite.MAX_TURNS
    out = paths.RESULTS / args.exp
    out.mkdir(parents=True, exist_ok=True)
    tasks = chosen(suite, args.tasks)
    arms = ready(names)
    # measure.py runs its two sides as two batches of one experiment: keep its commits and the other side's arm.
    config = out / "config.json"
    kept = json.loads(config.read_text(encoding="utf-8")) if config.exists() else {}
    config.write_text(encoding="utf-8", data=json.dumps({
        **kept, "suite": args.suite, "model": args.model, "system": suite.SYSTEM, "max_turns": max_turns, "k": args.k,
        "arms": {**kept.get("arms", {}), **arms}, "tasks": list(tasks)}, indent=2))
    runs = [Run(suite, name, task if suite is everyday else SuiteTask(suite, task), arm_name, arm, rep, args.model,
                max_turns, out)
            for rep in range(1, args.k + 1) for name, task in tasks.items() for arm_name, arm in arms.items()]
    print("%d runs, %d at a time" % (len(runs), args.width if suite is everyday else min(args.jobs, len(arms))),
          flush=True)
    for group, at_once in passes(suite, runs, arms, args.jobs, args.width):
        for line in schedule.run_pass(group, at_once):
            print(line, flush=True)


if __name__ == "__main__":
    main()
