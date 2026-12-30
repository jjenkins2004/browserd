#!/usr/bin/env python3
"""Run one batch: everyday's tasks through `claude -p` on one browser MCP server, its arm (arms.py). measure.py and
record.py start it, through chain.py, in the folder they made for it, whose config.json names the arm:

    python bench/run.py <folder> --model claude-sonnet-5-5 [--k 1] [--tasks email]

Each run's stream-json transcript lands in the folder as <task>-r<n>.jsonl.

Every run cleans up after itself: its whole process tree is stopped (its MCP servers, and through them any Chrome they
started), its open tabs are saved and closed (its task's collect), each browserd session it started is closed on the
browserd page, which closes that session's tabs, and a `chromes` arm's run stops the Chrome it started, or leaves the
batch's (arms.keep_chromes) or Testbed's holding one blank tab, and removes its folder. schedule.py says which runs go
at once. The batch stops at the first sign that the runs are broken; chain.py then starts it once more, for the runs
that have no result yet.
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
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

import arms
import browserd_call
import claude
import paths
import procs
import schedule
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
DEAD_AFTER = 2  # runs in a row that reached no browser, after which the batch stops
dead = 0  # the latest runs in a row that reached no browser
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


def chosen(wanted):
    return {name: task for name, task in everyday.load().items()
            if not wanted or any(part in name for part in wanted.split(","))}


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
    def __init__(self, name, task, arm_name, arm, rep, model, out):
        self.task, self._model = task, model
        self._arm = arms.on_profile(arm, task.profile(arm))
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
            proc = subprocess.Popen(self._command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr,
                                    cwd=claude.folder(), env=claude.env(), **procs.TREE)
            lines = io.TextIOWrapper(typing.cast(typing.IO[bytes], proc.stdout), encoding="utf-8", errors="replace")
            copier = threading.Thread(target=_stamped, args=(lines, stdout, self._sessions), daemon=True)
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
        with self._own:
            return "%s: %s" % (self._label, self._outcome())

    def _outcome(self):
        arm, path = self._arm, self._path
        if finished(path):
            return "already done"
        if stop.is_set():
            return "not run, the batch stopped"
        started = time.time()
        for left in path.parent.glob(path.stem + ".*.json"):  # by an earlier attempt that was cut off
            left.unlink()
        if "chromes" in arm and isinstance(self.task, Recorded):
            try:
                arm = self._arm = dict(arm, port=self._own.enter_context(arms.own_chrome(arm)))
            except (OSError, RuntimeError, WebSocketError) as exc:
                return "not run: could not start its Chrome (%s)" % exc
        problem = prepare(self.task, arm)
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
            code = self._claude(part)
            said = part.read_text(encoding="utf-8", errors="replace")
            transcript = said + path.with_suffix(".err").read_text(encoding="utf-8", errors="replace")
            try:
                self.task.collect(arm, path, owns)
            except (OSError, ValueError, RuntimeError, cdp.CdpError, WebSocketError) as exc:
                notes.append("could not collect what it left on its tabs (%s)" % exc)
            try:
                closed = close_sessions(browserd_call.SESSION.findall(transcript), arm["page"])
                if closed:
                    notes.append("closed session %s" % ", ".join(closed))
            except (OSError, ValueError) as exc:
                stop.set()
                notes.append("could not close its browserd sessions (%s), so the batch stops" % exc)
            try:
                beside.close()  # not left to the with, where a failed account snapshot would crash the batch
            except testbed.GoogleError as exc:
                notes.append("could not read what it left in its account (%s)" % exc)
        notes += self._broken(said, transcript)
        os.replace(part, path)
        ended = "TIMED OUT after %ds" % TIMEOUT if code is None else "exit %d in %.0fs" % (code, time.time() - started)
        return "; ".join([ended, *notes])

    def _kept_stop(self):
        """Stop the batch where a run could not start on a Chrome the batch keeps (arms.keep_chromes), and say so:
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


def passes(runs, width):
    recorded = [run for run in runs if isinstance(run.task, Recorded)]
    # The rest go one at a time: they share the test accounts and Testbed's Chrome.
    return [(recorded, width), ([run for run in runs if run not in recorded], 1)]


def main():
    # A run's line may name a page in any language.
    typing.cast(io.TextIOWrapper, sys.stdout).reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--k", type=int, default=1)
    parser.add_argument("--width", type=int, default=1, help="everyday's replayed tasks at once")
    parser.add_argument("--model", required=True)
    parser.add_argument("--tasks", default="", help="comma-separated substrings of task names; all when empty")
    args = parser.parse_args()

    config = args.folder / "config.json"
    about = json.loads(config.read_text(encoding="utf-8"))
    if not arms.ARMS[about["arm"]].get("record"):
        everyday.check()
    if args.width < 1:
        parser.error("--width is at least 1")
    tasks = chosen(args.tasks)
    if problem := arms.unfit(about["arm"], args.width):
        parser.error(problem)
    arm = arms.ready(about["arm"])
    config.write_text(encoding="utf-8", data=json.dumps({
        **about, "model": args.model, "system": everyday.SYSTEM, "k": args.k, "server": arm,
        "tasks": list(tasks)}, indent=2))
    runs = [Run(name, task, about["arm"], arm, rep, args.model, args.folder)
            for rep in range(1, args.k + 1) for name, task in tasks.items()]
    print("%d runs, %d at a time" % (len(runs), args.width), flush=True)
    for group, at_once in passes(runs, args.width):
        for line in schedule.run_pass(group, at_once):
            print(line, flush=True)


if __name__ == "__main__":
    main()
