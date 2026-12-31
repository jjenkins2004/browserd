"""The runs of a batch: each of everyday's tasks through `claude -p` on one browser tool (harness/), its stream-json
transcript landing in the batch's folder as <task>-r<n>.jsonl.

    batch(folder, TOOLS["browserd"], chromes, testbed, [("email-03", 1), ("email-03", 2)], "claude-opus-5-6")

A run has one of the batch's Chromes to itself, which its task gets ready, reads and leaves with one blank tab
(suites/everyday/task.py). A run that something other than its agent spoiled is void: it is set aside and done again
after the others. What would spoil every run after it aborts the batch (abort.py), which closes all that still runs; a
signed-out test account ends the live runs alone.
"""
import concurrent.futures
import contextlib
import hashlib
import io
import json
import queue
import subprocess
import threading
import time
import typing

import abort
import checks
import claude
import machine
import matching
import state
import transcripts
from suites import everyday
from suites.everyday.task import REPLAY_FILE, put_files
from suites.testbed import GoogleError, SignedOut

FAULTS = (OSError, RuntimeError)  # what a Chrome, a tool or the test account fails with
# claude -p's own line is "Not logged in · Please run /login"; "Not logged in" alone also turns up when an agent
# reports a site it is logged out of.
LOGGED_OUT = "Please run /login"
RECORD = "record"  # hashed into the tokens in each landed.txt: renamed, every run would count as not recorded
TRIES = 2
SLEPT = 30
DEAD_AFTER = 2
# (run, why) of the last runs, in a row, that reached no browser: of the live ones, and of the others.
dead = {True: [], False: []}
# Held as a run lands too: one that ended beside those that abort the batch would count, though it met the same outage.
dead_lock = threading.RLock()


def finished(path):
    return path.exists() and bool(transcripts.results(path.read_text(encoding="utf-8", errors="replace")))


def cut_off(text):
    results = transcripts.results(text)
    if not results:
        return "it ended without a result"
    return str(results[-1].get("result") or results[-1].get("subtype")) if results[-1].get("is_error") else None


def refusal(text):
    """The error claude -p ended a run with before its first tool call, as a logged-out claude -p or a used-up plan
    ends every run, or None. Such a run says nothing of its task, so it runs again.

    Args:
        text (str): the run's stream-json transcript.
    """
    called = any(block.get("type") == "tool_use" for block in transcripts.blocks(text))
    return cut_off(text) if transcripts.results(text) and not called else None


def reached_browser(text, idle):
    """Whether a run's browser answered: False when its MCP server did not connect, or when a call failed and none
    that needs a Chrome succeeded. A run that made no call reached it, since answering from memory is the run's
    failure, not the browser's.

    Args:
        text (str): the run's stream-json transcript.
        idle (tuple[str, ...]): the tool's calls that can succeed with no page reached.
    """
    if any(server.get("status") != "connected" for event in transcripts.events(text) if event.get("subtype") == "init"
           for server in event.get("mcp_servers", [])):
        return False
    names, tried = {}, False
    for block in transcripts.blocks(text):
        if block.get("type") == "tool_use":
            names[block["id"]] = block.get("name", "")
        elif block.get("type") == "tool_result":
            if block.get("is_error"):
                tried = True
            elif not names.get(block.get("tool_use_id"), "").endswith(idle):
                return True
    return not tried


def _stamped(source, sink, begun):
    for number, line in enumerate(source):
        if number == 0:
            begun()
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


class Run:
    def __init__(self, folder, tool, task, rep, model, recording):
        self.void = False
        self.on_testbed = recording or task.signed_in
        self._folder, self._tool, self._task, self._model = folder, tool, task, model
        self._name = "%s-r%d" % (task.id, rep)
        self._path = folder / (self._name + ".jsonl")
        self._token = token(folder.name, RECORD, task.id, rep) if recording else None

    def asks(self, chrome):
        agent = self._tool.agent(chrome, self._task.page_hosts)
        return [
            claude.CLAUDE, "-p",
            "--model", self._model,
            "--output-format", "stream-json", "--verbose",
            "--mcp-config", json.dumps({"mcpServers": agent.mcp}), "--strict-mcp-config",
            "--tools", agent.tools,
            "--permission-mode", "bypassPermissions",
            "--setting-sources", "project",
            "--no-session-persistence",
            *agent.flags,
            "--append-system-prompt", "%s %s" % (everyday.SYSTEM, agent.system)], self._task.prompt()

    def on(self, chrome):
        try:
            return "%s: %s" % (self._name, self._outcome(chrome))
        except SignedOut:
            raise
        except Exception as exc:  # here, as batch would meet it only once the runs before this one have ended
            abort.abort("%s failed in the benchmark's own code (%s: %s)" % (self._name, type(exc).__name__, exc))

    def _outcome(self, chrome):
        task, path = self._task, self._path
        started, asleep = time.time(), machine.slept()
        try:
            task.prepare(chrome, recording=self._token is not None)
        except SignedOut:
            raise
        except GoogleError as exc:  # perhaps this task's alone: Google's daily limit for mail ends only the mail tasks
            return self._voided("could not prepare its account (%s)" % exc)
        except FAULTS as exc:
            return self._unstarted("could not prepare its page (%s)" % exc)
        command, prompt = self.asks(chrome)

        def lost():
            # The agent would go on without the replay, and its tool may open a Chrome of its own, on the real sites.
            abort.abort("the %s Chrome was lost in the middle of %s" % (chrome.name, self._name))

        try:
            with contextlib.ExitStack() as begun:
                begun.enter_context(task.during(chrome, path, self._token, lost=lost))
                begun.enter_context(self._tool.beside(chrome))
                beside = begun.pop_all()
        except FAULTS as exc:
            return self._unstarted("could not start what it runs beside (%s)" % exc)
        # The transcript's name until all of the run is read and let go, so a run cut off before that runs again.
        part = path.with_suffix(".part")
        spoiled = []
        with beside:
            code = self._claude(chrome, part, command, prompt)
            seconds = time.time() - started
            said = part.read_text(encoding="utf-8", errors="replace")
            try:
                task.collect(chrome, path)
            except FAULTS as exc:
                spoiled.append("could not read its tabs (%s)" % exc)
            try:
                if why := self._tool.after(chrome, list(transcripts.blocks(said))):
                    spoiled.append(why)
            except FAULTS as exc:
                abort.abort("what the browser tool held for %s could not be let go (%s)" % (self._name, exc))
            try:
                beside.close()  # not left to the with, where a failed account snapshot would end the batch
            except FAULTS as exc:
                spoiled.append("could not read what it left in its account (%s)" % exc)
        if LOGGED_OUT in said + path.with_suffix(".err").read_text(encoding="utf-8", errors="replace"):
            abort.abort("claude -p is not logged in, in %s" % self._name)
        if error := refusal(said):
            abort.abort("claude -p ended %s before it began: %s" % (self._name, error[:300]))
        if self._token is None:  # a recording's runs are no results, and their folder pins nothing
            pinned = state.read(self._folder)["pins"]["claude_code"]
            for event in transcripts.events(said):
                if event.get("subtype") == "init" and (ran := event["claude_code_version"]) != pinned:
                    abort.abort("%s ran on Claude Code %s, but the batch's runs are of %s" % (self._name, ran, pinned))
        if (slept := machine.slept() - asleep) > SLEPT:
            spoiled.append("the machine slept for %.0fs of it" % slept)
        if any(event.get("subtype") == "api_retry" for event in transcripts.events(said)):
            spoiled.append("claude -p had to ask the service again, and its time holds the wait")
        if code is not None and (error := cut_off(said)):
            spoiled.append("claude -p failed (%s)" % error[:200])
        replayed = path.with_suffix(REPLAY_FILE)
        if replayed.exists() and (errors := json.loads(replayed.read_text(encoding="utf-8"))["errors"]):
            spoiled.append("its replay failed (%s)" % errors[0][:200])
        if spoiled:
            return self._voided("; ".join(spoiled))
        with dead_lock:
            state.land(self._folder, self._name)
            if reached_browser(said, self._tool.idle):
                dead[self.on_testbed].clear()
            else:
                self._no_browser("no browser call of it succeeded")
        return "timed out after %ds" % state.TIMEOUT if code is None else "done in %.0fs" % seconds

    def _claude(self, chrome, part, command, prompt):
        # backslashreplace writes back, as the same \uXXXX escape, a lone surrogate claude -p sent escaped (a page's
        # text cut mid-emoji); strict utf-8 would stop the copier and leave claude blocked on a full pipe.
        with (part.open("w", encoding="utf-8", errors="backslashreplace", newline="\n") as stdout,
              part.with_suffix(".err").open("wb") as stderr):
            asked = time.time()
            proc = abort.start("claude", command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr,
                               cwd=chrome.files, env=claude.env())  # emptied before each run, as tools save there
            lines = io.TextIOWrapper(typing.cast(typing.IO[bytes], proc.stdout), encoding="utf-8", errors="replace")

            def copy():
                try:
                    _stamped(lines, stdout, lambda: checks.started(type(self._task).__name__, time.time() - asked))
                except OSError as exc:  # unseen, it would leave claude blocked on a full pipe until its time is up
                    abort.abort("the transcript of %s could not be written (%s)" % (self._name, exc))

            copier = threading.Thread(target=copy, daemon=True)
            copier.start()
            try:
                # Bytes, so the prompt's line ends are the same on every OS. A claude that ended before reading it has
                # closed the pipe, as communicate allowed; its exit code and .err say why.
                with contextlib.suppress(OSError):
                    typing.cast(typing.IO[bytes], proc.stdin).write(prompt.encode("utf-8"))
                    typing.cast(typing.IO[bytes], proc.stdin).close()
                return proc.wait(timeout=state.TIMEOUT)
            except subprocess.TimeoutExpired:
                return None
            finally:
                machine.kill_tree(proc.pid)
                proc.wait()
                copier.join(timeout=30)  # a process outside the killed tree may still hold claude's stdout

    def _voided(self, why):
        self.void = True
        state.set_aside(self._folder, self._name, why)
        return "void, and set aside: " + why

    def _unstarted(self, why):
        said = self._voided(why)
        self._no_browser(why)
        return said

    def _no_browser(self, why):
        # Not at the first: it may be its task's own failure, or one slow answer of its Chrome.
        with dead_lock:
            row = dead[self.on_testbed]
            row.append((self, why))
            if len({run._task.id for run, _ in row}) < DEAD_AFTER:
                return
            for run, _ in row:
                if not run.void:
                    state.set_aside(run._folder, run._name,
                                    "no browser call succeeded, nor in the run before or after it")
            abort.abort("runs in a row reached no browser: " + "; ".join(
                "%s, %s" % (run._name, why) for run, why in row))


def _take(chrome, runs):
    try:
        while True:
            # In one piece, as other threads print too.
            print(runs.get_nowait().on(chrome) + "\n", end="", flush=True)
    except queue.Empty:
        pass
    except SignedOut as exc:  # it would be the same for every live run after it
        print("NO MORE LIVE TASKS THIS TIME. Do what this says once the batch has ended, as it aborts when that Chrome "
              "is quit: %s\n" % exc, end="", flush=True)


def batch(folder, tool, chromes, testbed, wanted, model, recording=False):
    tasks = everyday.load()
    put_files()
    for attempt in range(TRIES):
        runs = [Run(folder, tool, tasks[name], rep, model, recording) for name, rep in wanted]
        if not runs:
            return
        if attempt == 0:
            claude.check_prompt(*runs[0].asks(testbed if runs[0].on_testbed else chromes[0]))
            if not recording:
                for task in {run._task for run in runs if run._task.on_recording}:
                    # Now, as reading it beside other runs keeps their answers waiting. Making a fake still does.
                    matching.read(task.recording)
        # The live ones, or a recording's, one at a time: they share the test accounts and Testbed's Chrome.
        own, shared = queue.SimpleQueue(), queue.SimpleQueue()
        for run in runs:
            (shared if run.on_testbed else own).put(run)
        with concurrent.futures.ThreadPoolExecutor(len(chromes) + 1) as pool:
            for lane in [pool.submit(_take, testbed, shared), *(pool.submit(_take, chrome, own) for chrome in chromes)]:
                lane.result()
        wanted = [pair for pair, run in zip(wanted, runs) if run.void]
