"""The runs of a batch: each of everyday's tasks through `claude -p` on one browser MCP server, its arm (arms.py), its
stream-json transcript landing in the batch's folder as <task>-r<n>.jsonl.

    batch(folder, "browserd", [("email-03", 1), ("email-03", 2)], "claude-opus-5-6", width=4)

Every run cleans up after itself: its whole process tree is stopped (its MCP servers, and through them any Chrome they
started), its open tabs are saved and closed (its task's collect), each browserd session it started is closed on the
browserd page, which closes that session's tabs, and a `chromes` arm's run stops the Chrome it started, or leaves the
batch's (arms.keep_chromes) or Testbed's holding one blank tab, and removes its folder. schedule.py says which runs go
at once. A run that something other than its agent spoiled is void: it is set aside and done again after the others.
What would spoil every run after it aborts the batch (abort.py).
"""
import contextlib
import hashlib
import io
import json
import re
import shutil
import subprocess
import threading
import time
import typing
import urllib.error
import urllib.request
from pathlib import Path

import abort
import arms
import browserd_call
import checks
import claude
import paths
import procs
import schedule
import state
import transcripts
from browser.chrome import cdp
from browser.protocol.ws import WebSocketError
from browser.records.state import State
from suites import everyday, testbed
from suites.everyday import task as everyday_task
from suites.everyday.task import Recorded

# Where a `chromes` arm's run keeps its files: what its server writes ({out}), in a folder of its own that the run
# removes, and what the pages of a Chrome of its own download ({downloads}), in that Chrome's folder (in Testbed's,
# DOWNLOADS).
RUN_FILES = Path("/tmp/browserd-everyday-runs")
DOWNLOADS = paths.MEASURE / ".run" / "downloads"  # where the browserd measure.py serves saves each profile's downloads

TIMEOUT = 900  # seconds a run may take before it is killed and counted as timed out
# Lines in a run's transcript that mean every run after it would fail the same way. claude -p's own line is "Not
# logged in · Please run /login"; "Not logged in" alone also turns up when an agent reports a site it is logged out of.
BROKEN = {"Please run /login": "claude -p is not logged in",
          "DevTools did not answer": "a browserd profile's Chrome has stopped answering"}
# Calls that can succeed with no page reached: browserd's, Claude in Chrome's that list or pick the browsers its
# extension connected, or find its tab group, and a read of a file.
IDLE = ("session_start", "tab_list", "list_connected_browsers", "select_browser", "tabs_context_mcp", "Read")
TRIES = 2
SLEPT = 30
DEAD_AFTER = 2
dead = {}
dead_lock = threading.Lock()
ports = {}


def finished(path):
    return path.exists() and any(event.get("type") == "result" for event in transcripts.events(
        path.read_text(encoding="utf-8", errors="replace")))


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


def cut_off(text):
    results = [event for event in transcripts.events(text) if event.get("type") == "result"]
    if not results:
        return "it ended without a result"
    return str(results[-1].get("result") or results[-1].get("subtype")) if results[-1].get("is_error") else None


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


def _stamped(source, sink, sessions, begun):
    for number, line in enumerate(source):
        if number == 0:
            begun()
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


def selected(text):
    """The device ids a run's select_browser calls named."""
    return {(block.get("input") or {}).get("deviceId") for block in transcripts.blocks(text)
            if block.get("type") == "tool_use" and block.get("name", "").endswith("select_browser")}


def prepare(task, arm):
    """Set the run's page up with the task's prepare, in a browserd session of the runner's own that it closes after,
    or in none where the run has a Chrome of its own, which browserd knows nothing of; why that failed, or None."""
    try:
        if "port" in arm:
            task.prepare(arm, None)
            return None
        session = browserd_call.start(arm["url"], arm["profile"], "bench prepare")
        try:
            task.prepare(arm, session)
        finally:
            close_sessions([session], arm["page"])
    except testbed.SignedOut as exc:  # the same for every live run after it
        abort.abort(str(exc))
    except (OSError, ValueError, RuntimeError, cdp.CdpError, WebSocketError) as exc:
        return str(exc)
    return None


def every_tab(target):
    """A `chromes` arm's owns: its server works in every tab of the Chrome it attaches to, the blank one its run begins
    on among them. In a profile's Chrome only during takes it; collect takes testbed.shown's."""
    return True


class Run:
    def __init__(self, name, task, arm_name, arm, rep, model, folder):
        self.void = False
        self.task, self._model = task, model
        self._arm = arms.on_profile(arm, task.profile(arm))
        self._folder, self._task_name, self._name = folder, name, "%s-r%d" % (name, rep)
        self._path = folder / (self._name + ".jsonl")
        self._token = token(folder.name, arm_name, name, rep)
        self._sessions = set()
        # What a `chromes` arm's run removes or stops at its end: the Chrome it started, if any, and its folders of
        # RUN_FILES.
        self._own = contextlib.ExitStack()
        self._files = RUN_FILES / self._token

    @property
    def domains(self):
        return self.task.domains

    def command(self):
        return procs.command([
            claude.CLAUDE, "-p",
            "--model", self._model,
            "--output-format", "stream-json", "--verbose",
            "--mcp-config", json.dumps({"mcpServers": self._arm["mcp"]}), "--strict-mcp-config",
            "--tools", self._arm.get("tools", ""),
            "--permission-mode", "bypassPermissions",
            "--setting-sources", "project",
            "--no-session-persistence",
            *self._arm.get("flags", []),
            # A rule covers one exact host, so each host's www. form needs its own.
            *(["--settings", json.dumps({"permissions": {"allow": [
                "ClaudeInChromeDomain(%s%s)" % (www, host) for host in self.task.page_hosts for www in ("", "www.")]}})]
              if self._arm.get("approves_sites") else []),
            "--append-system-prompt", " ".join(filter(None, [everyday.SYSTEM, self._arm["system"]]))])

    def _claude(self, part):
        # backslashreplace writes back, as the same \uXXXX escape, a lone surrogate claude -p sent escaped (a page's
        # text cut mid-emoji); strict utf-8 would stop the copier and leave claude blocked on a full pipe.
        with (part.open("w", encoding="utf-8", errors="backslashreplace", newline="\n") as stdout,
              part.with_suffix(".err").open("wb") as stderr):
            asked = time.time()
            proc = abort.start("claude", self.command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr,
                               cwd=claude.folder(), env=claude.env())
            lines = io.TextIOWrapper(typing.cast(typing.IO[bytes], proc.stdout), encoding="utf-8", errors="replace")

            def copy():
                try:
                    _stamped(lines, stdout, self._sessions,
                             lambda: checks.started(type(self.task).__name__, time.time() - asked))
                except OSError as exc:  # unseen, it would leave claude blocked on a full pipe until its time is up
                    abort.abort("the transcript of %s could not be written (%s)" % (self._name, exc))

            copier = threading.Thread(target=copy, daemon=True)
            copier.start()
            try:
                # Bytes, so the prompt's line ends are the same on every OS. A claude that ended before reading it has
                # closed the pipe, as communicate allowed; its exit code and .err say why.
                with contextlib.suppress(OSError):
                    typing.cast(typing.IO[bytes], proc.stdin).write(self.task.prompt().encode("utf-8"))
                    typing.cast(typing.IO[bytes], proc.stdin).close()
                return proc.wait(timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                return None
            finally:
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
            devices = json.loads(arms.EVERYDAY_DEVICES.read_text(encoding="utf-8"))
            device["device"] = values["{device}"] = devices[profile]

        def filled(text):
            for name, value in values.items():
                text = text.replace(name, value)
            return text

        return dict(self._arm, **device, system=filled(self._arm["system"]),
                    mcp={server: dict(entry, args=[filled(arg) for arg in entry["args"]])
                         for server, entry in self._arm["mcp"].items()})

    @contextlib.contextmanager
    def _beside(self):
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
                            arms.await_sign_in(port, 5)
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
        try:
            with self._own:
                return "%s: %s" % (self._name, self._outcome())
        except Exception as exc:  # here, as the schedule would raise it only once the runs beside this one have ended
            abort.abort("%s failed in the benchmark's own code (%s: %s)" % (self._name, type(exc).__name__, exc))

    def _voided(self, why):
        self.void = True
        state.set_aside(self._folder, self._name, why)
        return "void, and set aside: " + why

    def _unstarted(self, why):
        if "folders" in self._arm and "port" in self._arm:  # a kept Chrome, which would fail each run after it too
            abort.abort("%s %s" % (self._name, why))
        return self._voided(why)

    def _outcome(self):
        arm, path = self._arm, self._path
        started, awake = time.time(), time.monotonic()
        if "chromes" in arm and isinstance(self.task, Recorded):
            try:
                arm = self._arm = dict(arm, port=self._own.enter_context(arms.own_chrome(arm)))
            except (OSError, RuntimeError, WebSocketError) as exc:
                return self._voided("could not start its Chrome (%s)" % exc)
        problem = prepare(self.task, arm)
        if problem is not None:
            return self._unstarted("could not prepare its page (%s)" % problem)
        beside = contextlib.ExitStack()
        try:
            if "chromes" in arm:
                arm = self._arm = self._placed()
            owns = beside.enter_context(self._beside())
        except (OSError, ValueError, RuntimeError, cdp.CdpError, WebSocketError) as exc:
            return self._unstarted("could not start what it runs beside (%s)" % exc)
        # The transcript's name until collect and cleanup are done, so a run cut off before them runs again.
        part = path.with_suffix(".part")
        spoiled = []
        # Held until collect has read the run's tabs and its sessions are closed: a replay's end closes every tab of the
        # run still on a replayed page.
        with beside:
            ports[self._name] = everyday_task.port(arm)
            code = self._claude(part)
            del ports[self._name]
            seconds = time.time() - started
            said = part.read_text(encoding="utf-8", errors="replace")
            transcript = said + path.with_suffix(".err").read_text(encoding="utf-8", errors="replace")
            try:
                self.task.collect(arm, path, owns)
            except (OSError, ValueError, RuntimeError, cdp.CdpError, WebSocketError) as exc:
                spoiled.append("could not read its tabs (%s)" % exc)
            try:
                close_sessions(browserd_call.SESSION.findall(transcript), arm["page"])
            except (OSError, ValueError) as exc:
                abort.abort("the browserd sessions of %s could not be closed (%s)" % (self._name, exc))
            try:
                beside.close()  # not left to the with, where a failed account snapshot would end the batch
            except testbed.GoogleError as exc:
                spoiled.append("could not read what it left in its account (%s)" % exc)
        for line, why in BROKEN.items():
            if line in transcript:
                abort.abort("%s, in %s" % (why, self._name))
        if error := refusal(said):
            abort.abort("claude -p ended %s before it began: %s" % (self._name, error[:300]))
        # Unlike time.time, time.monotonic stands still on macOS and Linux while the machine sleeps.
        slept = (time.time() - started) - (time.monotonic() - awake)
        if slept > SLEPT:
            spoiled.append("the machine slept for %.0fs of it" % slept)
        if any(event.get("subtype") == "api_retry" for event in transcripts.events(said)):
            spoiled.append("claude -p had to ask the service again, and its time holds the wait")
        if code is not None and (error := cut_off(said)):
            spoiled.append("claude -p failed (%s)" % error[:200])
        if "device" in self._arm and selected(said) - {self._arm["device"]}:
            spoiled.append("it chose another run's browser")
        replayed = path.with_suffix(everyday_task.REPLAY_FILE)
        if replayed.exists() and (errors := json.loads(replayed.read_text(encoding="utf-8"))["errors"]):
            spoiled.append("its replay failed (%s)" % errors[0][:200])
        if spoiled:
            return self._voided("; ".join(spoiled))
        state.land(self._folder, self._name)
        self._count_dead(said)
        return "timed out after %ds" % TIMEOUT if code is None else "done in %.0fs" % seconds

    def _count_dead(self, said):
        with dead_lock:
            if reached_browser(said):
                dead.clear()
                return
            dead[self._task_name] = self._name
            if len(dead) < DEAD_AFTER:
                return
            for name in dead.values():
                state.set_aside(self._folder, name, "no browser call succeeded, nor in the run before or after it")
            abort.abort("runs in a row reached no browser: " + ", ".join(dead.values()))


def passes(runs, width):
    recorded = [run for run in runs if isinstance(run.task, Recorded)]
    # The rest go one at a time: they share the test accounts and Testbed's Chrome.
    return [(recorded, width), ([run for run in runs if run not in recorded], 1)]


def batch(folder, arm_name, wanted, model, width):
    if not wanted:
        return
    arm, tasks = arms.ready(arm_name), everyday.load()
    for attempt in range(TRIES):
        runs = [Run(name, tasks[name], arm_name, arm, rep, model, folder) for name, rep in wanted]
        if attempt == 0:
            claude.check_prompt(runs[0].command(), runs[0].task.prompt())
        for group, at_once in passes(runs, width):
            for line in schedule.run_pass(group, at_once):
                print(line, flush=True)
        wanted = [pair for pair, run in zip(wanted, runs) if run.void]
        if not wanted:
            return
