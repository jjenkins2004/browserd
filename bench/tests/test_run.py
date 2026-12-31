"""How one run goes, what makes it void, what aborts the batch, and how a batch's runs share its Chromes."""
import contextlib
import io
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import abort
import checks
import claude
import matching
import run
import state
from suites.everyday.task import Recorded
from suites.testbed import GoogleError, SignedOut
from tests import pretend

CHROME = pretend.chrome()
INIT = {"type": "system", "subtype": "init", "claude_code_version": "2.1.352",
        "mcp_servers": [{"name": "pretend", "status": "connected"}]}
RESULT = {"type": "result", "is_error": False, "result": "RESULT: milk\nDONE: yes"}


def called(name, failed=False):
    return [{"message": {"content": [{"type": "tool_use", "id": name, "name": "mcp__pretend__" + name}]}},
            {"message": {"content": [{"type": "tool_result", "tool_use_id": name, "is_error": failed}]}}]


GOOD = [INIT, *called("click"), RESULT]
UNREACHED = [INIT, *called("look_around"), *called("click", failed=True), RESULT]


class Aborted(BaseException):  # the real one ends the process
    pass


class Claude:
    pid = 71

    # An event may be a text as it is. Unless ends, it still works when its time is up.
    def __init__(self, events, ends=True):
        lines = [each if isinstance(each, str) else json.dumps(each) for each in events]
        self.stdin, self.stdout = mock.Mock(), io.BytesIO("".join(line + "\n" for line in lines).encode())
        self._ends = ends

    def wait(self, timeout=None):
        if timeout and not self._ends:
            raise subprocess.TimeoutExpired("claude", timeout)
        return 0


class Case(unittest.TestCase):
    process: Claude

    def setUp(self):
        self.folder, self.told = Path(self.enterContext(tempfile.TemporaryDirectory())), []
        self.machine = self.patch(run, "machine", pretend.machine())
        self.abort = self.patch(run, "abort", mock.create_autospec(abort))
        self.abort.abort.side_effect = Aborted
        self.state = self.patch(run, "state", mock.create_autospec(state, TIMEOUT=900))
        self.state.land.side_effect = lambda *_: self.told.append("land")
        self.state.read.return_value = {"pins": {"claude_code": "2.1.352"}}
        self.claude = self.patch(run, "claude", mock.create_autospec(claude, CLAUDE="claude"))
        self.checks = self.patch(run, "checks", mock.create_autospec(checks))
        self.matching = self.patch(run, "matching", mock.create_autospec(matching))
        self.patch(run, "dead", {True: [], False: []})

    def patch(self, *what):
        return self.enterContext(mock.patch.object(*what))

    # prepare, collect and ended are what it raises there.
    def task(self, name="email-03", signed_in=False, prepare=None, collect=None, tally=None, ended=None):
        task = mock.create_autospec(Recorded, instance=True, id=name, signed_in=signed_in, page_hosts=["shop.example"],
                                    recording=Path(name))

        @contextlib.contextmanager
        def during(chrome, path, token=None, lost=None):
            self.told.append("during")
            try:
                yield
            except BaseException:
                self.told.append("during cut short")
                raise
            self.told.append("during ended")
            path.with_suffix(".replay.json").write_text(json.dumps(tally or {"errors": []}), encoding="utf-8")
            if ended:
                raise ended

        def notes(what, raises):
            def noted(*args, **kwargs):
                self.told.append(what)
                if raises:
                    raise raises
            return noted

        task.prompt.return_value = "Buy milk, 2 €"
        task.prepare.side_effect, task.collect.side_effect = notes("prepare", prepare), notes("collect", collect)
        task.during.side_effect = during
        return task

    def go(self, task=None, events=GOOD, tool=None, ends=True, recording=False, erred=b"", rep=1):
        def start(kind, argv, **popen):
            self.told.append("claude")
            popen["stderr"].write(erred)
            self.process = Claude(events, ends)
            return self.process

        self.abort.start.side_effect = start
        tool = tool or pretend.Tool()
        tool.told = self.told
        said = run.Run(self.folder, tool, task or self.task(), rep, "a-model", recording).on(CHROME)
        assert said
        return said

    def set_aside(self):
        return [(call.args[1], call.args[2]) for call in self.state.set_aside.call_args_list]


class OneRun(Case):
    def test_the_replay_holds_the_tool_and_the_tool_the_agent_until_the_tabs_are_read(self):
        self.assertRegex(self.go(), r"^email-03-r1: done in \d+s$")
        self.assertEqual([each if isinstance(each, str) else each[0] for each in self.told], [
            "prepare", "agent", "during", "beside", "claude", "collect", "after", "beside ended", "during ended",
            "land"])

    def test_the_agent_gets_the_tools_servers_flags_and_line_and_the_prompt_as_bytes(self):
        tool = pretend.Tool()
        agent = tool.agent(CHROME, [])._replace(flags=("--chrome",), tools="Read")
        with mock.patch.object(tool, "agent", return_value=agent) as asked:
            self.go(tool=tool)
        asked.assert_called_once_with(CHROME, ["shop.example"])
        command = self.abort.start.call_args.args[1]
        given = dict(zip(command, command[1:]))
        self.assertEqual(json.loads(given["--mcp-config"]), {"mcpServers": agent.mcp})
        self.assertEqual((given["--model"], given["--tools"]), ("a-model", "Read"))
        self.assertIn("--chrome", command)
        # Without these three it has the owner's own servers, settings and session too.
        self.assertIn("--strict-mcp-config", command)
        self.assertEqual(given["--setting-sources"], "project")
        self.assertIs(self.abort.start.call_args.kwargs["env"], self.claude.env.return_value)
        self.assertEqual(given["--append-system-prompt"], run.everyday.SYSTEM + " " + agent.system)
        self.process.stdin.write.assert_called_once_with("Buy milk, 2 €".encode())

    def test_an_agent_starts_in_its_chromes_folder_which_is_emptied_before_each_run(self):
        # In one that all shared, what a tool saved there was found, or written over, by another run.
        self.go()
        self.assertEqual(self.abort.start.call_args.kwargs["cwd"], CHROME.files)

    def test_each_event_is_stamped_and_neither_half_an_emoji_nor_a_warning_stops_the_transcript(self):
        self.go(events=["a warning", {"type": "user", "text": "cut \ud83d"}, *GOOD])
        warning, cut, *rest = (self.folder / "email-03-r1.part").read_text(encoding="utf-8").splitlines()
        self.assertEqual((warning, len(rest)), ("a warning", len(GOOD)))
        self.assertIn("cut \\ud83d", cut)
        self.assertTrue(all("_t" in json.loads(line) for line in (cut, *rest)))

    def test_how_long_claude_took_to_start_is_told_once(self):
        self.go()
        self.checks.started.assert_called_once()

    def test_a_run_that_takes_too_long_is_killed_and_counts(self):
        self.assertEqual(self.go(events=[INIT], ends=False), "email-03-r1: timed out after 900s")
        self.machine.kill_tree.assert_called_once_with(Claude.pid)
        self.assertEqual(self.told[-1], "land")

    def test_a_run_that_something_else_spoiled_is_void(self):
        retried = {"type": "system", "subtype": "api_retry"}
        failed = {**RESULT, "is_error": True, "result": "API Error: 500"}
        for why, spoiled in {
            "claude -p had to ask the service again": lambda: self.go(events=[retried, *GOOD]),
            r"claude -p failed \(it ended without a result": lambda: self.go(events=GOOD[:-1]),
            r"claude -p failed \(API Error: 500": lambda: self.go(events=[*GOOD[:-1], failed]),
            r"its replay failed \(a fake raised": lambda: self.go(self.task(tally={"errors": ["a fake raised"]})),
            r"could not read its tabs \(an alert": lambda: self.go(self.task(collect=RuntimeError("an alert"))),
            r"could not read what it left in its account \(no answer":
                lambda: self.go(self.task(ended=RuntimeError("no answer"))),
            "it chose another's browser": lambda: self.go(tool=pretend.Tool(void="it chose another's browser")),
        }.items():
            with self.subTest(why):
                self.state.reset_mock()
                self.assertRegex(spoiled(), "^email-03-r1: void, and set aside: " + why)
                self.assertRegex(self.set_aside()[0][1], why)
                self.state.land.assert_not_called()

    def test_a_run_the_machine_slept_through_is_void(self):
        self.machine.slept.side_effect = [100, 100 + run.SLEPT + 1]
        self.assertIn("void, and set aside: the machine slept for 31s", self.go())


class Aborts(Case):
    def aborts(self, why, *args, **kwargs):
        with self.assertRaises(Aborted):
            self.go(*args, **kwargs)
        self.assertRegex(self.abort.abort.call_args.args[0], why)
        self.state.land.assert_not_called()

    def test_what_would_spoil_every_run_after_it_aborts(self):
        spent = {**RESULT, "is_error": True, "result": "You've hit your limit"}
        for why, given in {
            "claude -p is not logged in": {"erred": "Not logged in · Please run /login".encode()},
            "ended email-03-r1 before it began: You've hit your limit": {"events": [INIT, spent]},
            r"failed in the benchmark's own code \(KeyError": {"task": self.task(collect=KeyError("url"))},
        }.items():
            with self.subTest(why):
                self.aborts(why, **given)

    def test_a_claude_code_that_was_updated_in_the_middle_of_a_batch_aborts(self):
        updated = [{**INIT, "claude_code_version": "2.1.358"}, *GOOD[1:]]
        self.aborts("email-03-r1 ran on Claude Code 2.1.358, but the batch's runs are of 2.1.352", events=updated)
        self.state.read.return_value = {"plan": {}}  # record.py's folder
        self.go(events=updated, recording=True)

    def test_a_tool_that_does_not_let_go_of_what_it_held_aborts(self):
        tool = pretend.Tool()
        with mock.patch.object(tool, "after", side_effect=OSError("its page is gone")):
            self.aborts("could not be let go .its page is gone", tool=tool)

    def test_a_transcript_that_cannot_be_written_aborts(self):
        self.abort.abort.side_effect = None  # it is called on another thread
        self.patch(run, "_stamped", mock.Mock(side_effect=OSError("the disk is full")))
        self.go()
        self.assertRegex(self.abort.abort.call_args_list[0].args[0], "email-03-r1 could not be written .the disk is")

    def test_a_chrome_lost_beside_the_agent_aborts(self):
        task = self.task()
        self.go(task)
        with self.assertRaises(Aborted):
            task.during.call_args.kwargs["lost"]()
        self.assertRegex(self.abort.abort.call_args.args[0], "BenchRun1 Chrome was lost in the middle of email-03-r1")


class NoBrowser(Case):
    def test_a_browser_is_reached_by_a_call_that_needs_a_page(self):
        lost = {**INIT, "mcp_servers": [{"name": "pretend", "status": "failed"}]}
        for what, events, reached in [
            ("a page's call, after one that failed",
             [INIT, *called("click", failed=True), *called("read"), RESULT], True),
            ("no call: it answered from memory", [INIT, RESULT], True),
            ("only calls that need no page, and a failed one", UNREACHED, False),
            ("its server did not connect", [lost, *GOOD], False)]:
            with self.subTest(what):
                text = "\n".join(map(json.dumps, events))
                self.assertEqual(run.reached_browser(text, pretend.Tool.idle), reached)

    def test_two_tasks_in_a_row_that_reached_none_abort_and_no_run_of_theirs_counts(self):
        self.go(self.task("email-03"), UNREACHED)
        self.go(self.task("email-03"), UNREACHED, rep=2)
        with self.assertRaises(Aborted):
            self.go(self.task("app-qa-01"), UNREACHED)
        self.assertEqual([name for name, _ in self.set_aside()], ["email-03-r1", "email-03-r2", "app-qa-01-r1"])

    def test_a_run_that_ends_as_they_abort_does_not_land(self):
        beside, landed = threading.Thread(target=self.go, args=(self.task("calendar-02"),)), []

        def set_aside(*_):
            if not landed:
                beside.start()
                beside.join(0.2)
            landed.append(self.told.count("land"))

        self.state.set_aside.side_effect = set_aside
        self.go(self.task("email-03"), UNREACHED)
        with self.assertRaises(Aborted):
            self.go(self.task("app-qa-01"), UNREACHED)
        beside.join()  # the real abort never lets go of it
        self.assertEqual(landed, [2, 2])

    def test_one_task_alone_aborts_nothing_nor_do_two_with_a_good_run_between(self):
        for name, events in [("email-03", UNREACHED), ("email-03", UNREACHED), ("calendar-02", GOOD),
                             ("app-qa-01", UNREACHED)]:
            self.go(self.task(name), events)
        self.abort.abort.assert_not_called()

    def test_two_tasks_in_a_row_that_could_not_start_abort(self):
        class SignedOutTool(pretend.Tool):
            def beside(self, chrome):
                raise RuntimeError("signed out")

        self.assertIn("could not prepare its page (no answer)", self.go(self.task(prepare=RuntimeError("no answer"))))
        with self.assertRaises(Aborted):
            self.go(self.task("app-qa-01"), tool=SignedOutTool())
        self.assertEqual(self.told[-1], "during cut short")  # so the account of a live task is not read
        self.assertNotIn("claude", self.told)
        self.assertEqual([name for name, _ in self.set_aside()], ["email-03-r1", "app-qa-01-r1"])
        self.assertRegex(self.abort.abort.call_args.args[0], r"email-03-r1, .*no answer.*app-qa-01-r1, .*signed out")

    def test_live_runs_that_reach_none_abort_whatever_the_replayed_ones_beside_them_do(self):
        self.go(self.task("email-03", signed_in=True), UNREACHED)
        self.go(self.task("app-qa-01"), UNREACHED)  # one task of each kind is no row
        self.go(self.task("app-qa-01"), GOOD)
        with self.assertRaises(Aborted):
            self.go(self.task("email-08", signed_in=True), UNREACHED)
        self.assertEqual([name for name, _ in self.set_aside()], ["email-03-r1", "email-08-r1"])

    def test_an_account_that_could_not_be_reset_leaves_the_other_tasks_their_turn(self):
        for name in ("email-03", "email-08", "calendar-02"):
            self.assertIn("void", self.go(self.task(name, prepare=GoogleError("used up"))))


class Batch(Case):
    def batch(self, on, wanted, recording=False, chromes=2):
        tasks = {name: self.task(name, signed_in=name.startswith("email")) for name, _ in wanted}
        self.patch(run.everyday, "load", mock.Mock(return_value=tasks))
        self.put_files = self.patch(run, "put_files", mock.Mock())
        self.patch(run.Run, "on", on)
        with contextlib.redirect_stdout(io.StringIO()) as said:
            run.batch(self.folder, pretend.Tool(), [pretend.chrome("BenchRun%d" % n) for n in range(1, chromes + 1)],
                      pretend.chrome("Testbed"), wanted, "a-model", recording)
        return said.getvalue().splitlines()

    def test_each_chrome_has_one_run_at_a_time_and_testbeds_those_signed_in_beside_the_others(self):
        ended, busy, ran = threading.Semaphore(0), set(), []

        def on(one, chrome):
            self.assertNotIn(chrome.name, busy)
            busy.add(chrome.name)
            if one._name == "app-qa-01-r1":  # it takes as long as all the others together
                self.assertTrue(all(ended.acquire(timeout=1) for _ in range(5)))
            busy.remove(chrome.name)
            ran.append((one._name, chrome.name))
            ended.release()
            return one._name

        wanted = [("email-03", 1), ("app-qa-01", 1), ("email-08", 1), ("app-qa-01", 2), ("app-qa-01", 3),
                  ("app-qa-01", 4)]
        self.assertCountEqual(self.batch(on, wanted), ["%s-r%d" % pair for pair in wanted])
        last, first = ran.pop()
        [other] = {"BenchRun1", "BenchRun2"} - {first}
        self.assertEqual(last, "app-qa-01-r1")
        self.assertEqual([name for name, chrome in ran if chrome == other],
                         ["app-qa-01-r2", "app-qa-01-r3", "app-qa-01-r4"])
        self.assertEqual([name for name, chrome in ran if chrome == "Testbed"], ["email-03-r1", "email-08-r1"])
        self.put_files.assert_called_once_with()

    def test_a_signed_out_account_ends_the_live_runs_alone_and_says_so(self):
        ran = []

        def on(one, chrome):
            ran.append(one._name)
            if chrome.name == "Testbed":
                raise SignedOut("the account is signed out")
            return one._name

        said = self.batch(on, [("email-03", 1), ("email-08", 1), ("app-qa-01", 1), ("app-qa-01", 2)])
        self.assertCountEqual(ran, ["email-03-r1", "app-qa-01-r1", "app-qa-01-r2"])
        self.assertRegex("\n".join(said),
                         "NO MORE LIVE TASKS THIS TIME.* once the batch has ended.*: the account is signed out")

    def test_a_run_that_meets_the_sign_out_is_left_to_be_done(self):
        with self.assertRaises(SignedOut):
            self.go(self.task(prepare=SignedOut("the account is signed out")))
        self.abort.abort.assert_not_called()
        self.assertEqual((self.set_aside(), self.told), ([], ["prepare"]))

    def test_every_recording_is_read_before_the_first_run(self):
        self.batch(lambda one, chrome: self.assertEqual(self.matching.read.call_count, 2) or one._name,
                   [("app-qa-01", 1), ("calendar-02", 1), ("app-qa-01", 2)])
        self.assertCountEqual(self.matching.read.call_args_list,
                              [mock.call(Path("app-qa-01")), mock.call(Path("calendar-02"))])

    def test_a_void_run_is_done_once_more_after_the_others(self):
        ran = []

        def on(one, chrome):
            ran.append(one._name)
            one.void = one._name == "app-qa-01-r1"
            return one._name

        self.batch(on, [("app-qa-01", 1), ("app-qa-01", 2)], chromes=1)
        self.assertEqual(ran, ["app-qa-01-r1", "app-qa-01-r2", "app-qa-01-r1"])

    def test_the_first_runs_prompt_is_looked_at_before_any_run(self):
        self.claude.check_prompt.side_effect = RuntimeError("it holds the owner's own instructions")
        on = mock.Mock()
        with self.assertRaisesRegex(RuntimeError, "the owner's own"):
            self.batch(on, [("app-qa-01", 1)])
        on.assert_not_called()
        self.assertEqual(self.claude.check_prompt.call_args.args[1], "Buy milk, 2 €")

    def test_a_recording_runs_every_task_in_testbeds_chrome(self):
        ran = []
        self.batch(lambda one, chrome: ran.append((one._name, chrome.name)) or "", [("app-qa-01", 1)], recording=True)
        self.assertEqual(ran, [("app-qa-01-r1", "Testbed")])
        self.matching.read.assert_not_called()

    def test_a_recording_is_prepared_for_and_made_under_its_runs_name(self):
        task = self.task("maps-places-01")
        self.go(task, recording=True)
        task.prepare.assert_called_once_with(CHROME, recording=True)
        self.assertEqual(task.during.call_args.args[2], run.token(self.folder.name, run.RECORD, "maps-places-01", 1))
