import contextlib
import io
import itertools
import json
import os
import sys
import tempfile
import threading
import time
import types
import typing
import unittest
from pathlib import Path
from unittest import mock

import measure
import paths
import state
from harness.tool import Kept
from tests import pretend

RESULT = json.dumps({"type": "result", "subtype": "success"})
TASKS = {"read-01": False, "read-02": False, "mail-01": True}  # and whether each is signed in


class Tool(pretend.Tool):
    without = ("read-02",)
    fault: str | None = None

    def check(self, names, opened):
        self.told.append(("check", names))
        if self.fault:
            raise RuntimeError(self.fault)


class KeptTool(Tool):
    without = ()
    kept = Kept("Signed", ("*.maker.test",))


class Versioned(Tool):
    without = ()

    def version(self, *given):
        return "-".join(given).replace("my-branch", "bbbbbbb")

    def base(self, version):
        return "aaaaaaa"


def stand_in(module, name, does):
    fake = mock.create_autospec(getattr(module, name))
    setattr(fake, "side_effect" if callable(does) else "return_value", does)
    return fake


# With these functions alone: the whole of a module takes a tenth of a second.
def part(module, **does):
    return types.SimpleNamespace(**{name: stand_in(module, name, do) for name, do in does.items()})


class Aborted(BaseException):  # the real one ends the process
    pass


class Case(unittest.TestCase):
    def setUp(self):
        data = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.told, self.ports = [], lambda: []
        self.plain, self.kept, self.versioned = Tool(), KeptTool(), Versioned()
        self.machine = pretend.machine(births=lambda pids: dict.fromkeys(pids, "today"), replace=os.replace)
        self.browsers = pretend.browsers(folder=lambda name: Path("Chrome-" + name))
        self.browsers.Chrome = measure.browsers.Chrome
        self.checks = part(measure.checks, before=[], connection=None, wait_online=None, watch=self._watch)
        self.abort = part(measure.abort, alone=None, armed=None, opened=self._opened, start=None, abort=self._abort,
                          close=None)
        self.abort.LEDGER = data / "started.txt"
        self.claude = part(measure.claude, check=None, version="2.1.352")
        self.google = stand_in(measure.testbed, "check_google", lambda port: self.told.append(("google", port)))
        self.batch = stand_in(measure.run, "batch", self._batch)
        self.show = stand_in(measure.report, "show", None)
        self.grade = stand_in(measure.judge, "grade", [])
        self.recordings = stand_in(measure.everyday, "check", None)
        seconds = itertools.count(1_800_000_000)  # a folder is named by its second, and a test makes several in one
        clock = mock.Mock(wraps=time, localtime=lambda: time.localtime(next(seconds)))
        tasks = {name: mock.Mock(signed_in=signed_in) for name, signed_in in TASKS.items()}
        for target, name, value in (
                (paths, "RESULTS", data / "results"), (paths, "INVALID", data / "_invalid"),
                (measure, "TOOLS", {"plain": self.plain, "kept": self.kept, "versioned": self.versioned}),
                (measure, "WIDTH", 3),
                (measure, "machine", self.machine), (state, "machine", self.machine),
                (state, "time", clock),
                (measure, "browsers", self.browsers), (measure, "checks", self.checks), (measure, "abort", self.abort),
                (measure, "claude", self.claude), (measure, "own_commit", lambda: "ccccccc"),
                (measure.testbed, "check_google", self.google), (measure.run, "batch", self.batch),
                (measure.report, "show", self.show), (measure.judge, "grade", self.grade),
                (measure.everyday, "TASKS", list(TASKS)), (measure.everyday, "QUICK", ["read-01"]),
                (measure.everyday, "load", lambda: tasks), (measure.everyday, "check", self.recordings)):
            self.enterContext(mock.patch.object(target, name, value))
        self.enterContext(mock.patch.dict(os.environ))

    @contextlib.contextmanager
    def _opened(self, port, folder, reach=None, *, kept=True):
        self.told.append(("opened", port, folder.name, reach, kept))
        yield
        self.told.append(("closed", port))

    def _watch(self, abort, connection_lost, ports):
        self.ports, self.connection_lost = ports, connection_lost
        self.over = threading.Event()
        return self.over

    def _abort(self, why, again=None):
        self.told.append(("aborted", why))
        raise Aborted

    def _batch(self, folder, tool, chromes, testbed, wanted, model, recording=False):
        self.told.append(("batch", [chrome.port for chrome in chromes], testbed and testbed.port, wanted))
        for task, rep in wanted:
            (folder / ("%s-r%d.jsonl" % (task, rep))).write_text(RESULT, encoding="utf-8")

    # What it prints, and its exit code or last words.
    def call(self, *words) -> tuple[str, typing.Any]:
        with (mock.patch.object(sys, "argv", ["measure.py", *words]),
              contextlib.redirect_stdout(io.StringIO()) as said):
            try:
                measure.main()
                code = 0
            except SystemExit as exc:
                code = exc.code
        return said.getvalue(), code

    def folders(self):
        return sorted(paths.RESULTS.glob("*"))

    def ran(self):
        return [thing[3] for thing in self.told if thing[0] == "batch"]


class OwnCommit(unittest.TestCase):
    def test_a_clone_that_git_refuses_stops_the_batch_in_gits_own_words(self):
        with (tempfile.TemporaryDirectory() as folder, mock.patch.object(paths, "ROOT", Path(folder)),
              self.assertRaisesRegex(RuntimeError, "not a git repository")):
            measure.own_commit()


class Words(Case):
    def test_a_batch_is_three_runs_of_each_task_but_those_its_tool_cannot_do(self):
        said, code = self.call("plain", "opus-5.6")
        self.assertEqual(code, False)
        self.assertIn("plain never runs read-02", said)
        [folder] = self.folders()
        config = state.read(folder)
        self.assertEqual((config["arm"], config["browser_version"], config["model"], config["plan"]),
                         ("plain", "pretend-1", "claude-opus-5-6", {"read-01": 3, "mail-01": 3}))
        self.assertEqual([(start["commit"], start["chrome"]) for start in config["starts"]], [("ccccccc", "159.0.0.0")])

    def test_what_carries_it_on_is_the_same_call_on_the_same_commit(self):
        for words in (["versioned", "my-branch", "claude-opus-5-6", "--skip", "mail-01", "--runs", "1"],
                      ["versioned", "my-branch", "claude-opus-5-6", "--only", "read-01"],
                      ["versioned", "my-branch", "claude-opus-5-6", "--against", "ccccccc", "--quick"]):
            with self.subTest(" ".join(words)):
                self.call(*words)
                self.assertEqual(self.abort.armed.call_args.args[1][2:], ["versioned", "bbbbbbb", *words[2:]])
        self.assertEqual(self.ran()[0], [("read-01", 1), ("read-02", 1)])

    def test_words_that_make_no_batch_are_refused_before_anything_starts(self):
        for words, why in ((["versioned", "opus-5.6"], "none of the command's forms"),
                           (["plain", "my-branch", "opus-5.6"], "none of the command's forms"),
                           (["plain", "opus-5.6", "--only", "read-03"], "no task named read-03"),
                           (["plain", "opus-5.6", "--only", "read-01", "--skip", "mail-01"], "give one of them"),
                           (["plain", "opus-5.6", "--redo", "read-01", "--runs", "2"], "in a call without it"),
                           (["plain", "opus-5.6", "--only", "read-02"], "runs none of those tasks"),
                           (["plain", "opus-9"], "no prices for claude-opus-9"),
                           (["plain", "opus-5.6", "--quick"], "--quick is for a change to browserd"),
                           (["versioned", "my-branch", "opus-5.6", "--against", "x"], "goes with")):
            with self.subTest(" ".join(words)):
                self.assertIn(why, self.call(*words)[1])
        self.machine.hold.assert_not_called()

    def test_a_lost_connection_is_waited_out_before_the_start(self):
        self.checks.connection.side_effect = lambda: "api.anthropic.com does not answer"
        self.call("plain", "opus-5.6")
        self.checks.wait_online.assert_called_once_with()


class CarryOn(Case):
    def test_the_same_call_does_only_what_is_missing_and_a_finished_batch_is_not_checked_again(self):
        self.call("plain", "opus-5.6", "--runs", "1")
        self.call("plain", "opus-5.6", "--runs", "2")
        self.assertEqual(self.ran(), [[("read-01", 1), ("mail-01", 1)], [("read-01", 2), ("mail-01", 2)]])
        self.assertEqual(state.plan(self.folders()[0]), {"read-01": 2, "mail-01": 2})
        self.checks.before.reset_mock()
        self.call("plain", "opus-5.6", "--runs", "2")
        self.assertEqual((len(self.folders()), len(self.ran())), (1, 2))
        self.checks.before.assert_not_called()

    def test_a_call_that_waited_for_another_finds_what_that_did(self):
        def the_other():
            self.abort.alone.side_effect = lambda: None
            self.call("plain", "opus-5.6", "--only", "read-01", "--runs", "1")

        self.abort.alone.side_effect = the_other
        self.call("plain", "opus-5.6", "--runs", "1")
        self.assertEqual((len(self.folders()), self.ran()), (1, [[("read-01", 1)], [("mail-01", 1)]]))

    def test_its_runs_are_graded_and_the_folder_shown(self):
        self.grade.side_effect = lambda folder: (folder / "read-01-r1.grade.json").write_text('{"passed": true}') and []
        self.call("plain", "opus-5.6", "--only", "read-01")
        [folder] = self.folders()
        self.show.assert_called_once_with([folder])
        self.assertTrue(json.loads((folder / "runs.json").read_text(encoding="utf-8"))["runs"]["read-01-r1"]["passed"])

    def test_a_folder_is_carried_on_by_its_name(self):
        self.call("versioned", "my-branch", "opus-5.6", "--runs", "1")
        [folder] = self.folders()
        (folder / "mail-01-r1.jsonl").unlink()
        self.call(folder.name)
        self.assertEqual(self.ran()[1:], [[("mail-01", 1)]])
        self.assertIn("not with a folder", self.call(folder.name, "--new")[1])

    def test_a_run_or_a_whole_task_asked_for_again_is_set_aside_and_done_again_alone(self):
        self.call("versioned", "my-branch", "opus-5.6", "--runs", "2")
        (self.folders()[0] / "mail-01-r1.jsonl").unlink()
        self.call("versioned", "my-branch", "opus-5.6", "--redo", "read-01-r2,read-02")
        self.assertCountEqual(self.ran()[1], [("read-01", 2), ("read-02", 1), ("read-02", 2)])
        self.assertEqual(len(list(paths.INVALID.glob("*-read-0*"))), 3)
        self.call(*self.abort.armed.call_args.args[1][2:])  # what carries it on, which is not to do it a third time
        self.assertEqual(len(self.ran()), 2)

    def test_new_starts_over_and_the_same_call_without_it_carries_that_on(self):
        self.call("plain", "opus-5.6", "--runs", "1")
        self.call("plain", "opus-5.6", "--runs", "1", "--new")
        self.call("plain", "opus-5.6", "--runs", "2")
        self.assertEqual([len(state.runs(folder)) for folder in self.folders()], [2, 4])

    def test_a_batch_from_before_claude_code_changed_is_not_carried_on(self):
        self.call("plain", "opus-5.6", "--runs", "1")
        self.claude.version.side_effect = lambda: "2.1.353"
        self.checks.before.reset_mock()
        self.assertRegex(self.call("plain", "opus-5.6")[1],
                         "claude_code was 2.1.352 and is now 2.1.353.*measure.py plain claude-opus-5-6 --new")
        self.checks.before.assert_not_called()

    def test_the_runs_of_another_benchmark_version_are_neither_added_to_nor_graded(self):
        with mock.patch.object(measure.everyday, "VERSION", "V5"):
            self.call("plain", "opus-5.6", "--runs", "1")
        [folder] = self.folders()
        self.assertIn("benchmark_version was V5", self.call(folder.name, "--runs", "2")[1])
        self.assertIn("runs without a grade", self.call(folder.name)[1])
        self.assertEqual((len(self.ran()), self.grade.call_count), (1, 1))

    def test_a_tool_that_its_own_check_updated_does_not_carry_the_batch_on(self):
        versions = ["1.0.124"]
        with mock.patch.object(self.plain, "version", lambda: versions[-1]):
            self.call("plain", "opus-5.6", "--runs", "1")
            with mock.patch.object(self.plain, "check", lambda names, opened: versions.append("1.0.125")):
                self.assertIn("browser_version was 1.0.124 and is now 1.0.125", self.call("plain", "opus-5.6")[1])

    def test_a_batch_that_runs_did_not_finish_says_how_to_carry_on(self):
        self.batch.side_effect = None
        said, code = self.call("plain", "opus-5.6", "--only", "read-01")
        self.assertRegex(said, "NOT FINISHED: 3 runs have no result: read-01-r1, .*Carry on with: .*--only read-01")
        self.assertIn("NOT FINISHED", (self.folders()[0] / "log.txt").read_text(encoding="utf-8"))
        self.assertEqual(code, True)

    def test_a_batch_with_a_run_that_has_no_grade_is_not_finished(self):
        self.grade.return_value = ["mail-01-r1"]
        said, code = self.call("plain", "opus-5.6", "--runs", "1")
        self.assertIn("NOT FINISHED: 1 runs could not be graded: mail-01-r1.", said)
        self.assertEqual(code, True)


class Checks(Case):
    def stopped(self, *words):
        _, code = self.call(*words)
        self.assertEqual((self.folders(), self.told), ([], []))
        return code

    def test_a_changed_recording_an_unfit_machine_a_taken_port_or_an_open_chrome_stops_it(self):
        self.recordings.side_effect = SystemExit("read-01: its recording differs")
        self.assertIn("its recording differs", self.stopped("plain", "opus-5.6"))
        self.browsers.refuse_taken.side_effect = [None, None, None, RuntimeError("the Chrome of Testbed is open")]
        self.assertEqual("not started: the Chrome of Testbed is open", self.stopped("plain", "opus-5.6"))
        self.browsers.refuse_taken.assert_called_with(9346, Path("Chrome-Testbed"))
        self.checks.before.side_effect = lambda: ["the machine is on battery"]
        self.assertIn("the machine is on battery", self.stopped("plain", "opus-5.6"))

    def test_a_model_that_does_not_answer_or_its_own_tools_failing_check_stops_it(self):
        self.plain.fault = "npx keeps no copy"
        self.assertEqual(self.stopped("plain", "opus-5.6"), "not started: npx keeps no copy")
        self.abort.close.assert_called_once_with()  # else a Chrome its check could not open stays in the ledger
        self.claude.check.side_effect = RuntimeError("claude -p failed on claude-opus-5-6")
        self.assertEqual(self.stopped("plain", "opus-5.6"), "not started: claude -p failed on claude-opus-5-6")

    def test_another_tools_failing_check_is_told_and_stops_nothing(self):
        self.kept.fault = "signed out"
        said, code = self.call("plain", "opus-5.6")
        self.assertIn("THE KEPT BATCHES WILL NOT START until you see to this: signed out", said)
        self.assertEqual(code, False)
        self.assertEqual(self.kept.told, [("check", ["Signed1", "Signed2", "Signed3", "Testbed"])])


class Chromes(Case):
    def test_three_new_chromes_off_the_network_and_testbeds_on_it_stay_open_for_the_batch(self):
        self.call("plain", "opus-5.6", "--runs", "1")
        self.assertEqual(self.told, [
            *(("opened", port, "Chrome-BenchRun%d" % number, (), False)
              for number, port in enumerate((9347, 9348, 9349), 1)),
            ("opened", 9346, "Chrome-Testbed", None, True), ("google", 9346),
            ("batch", [9347, 9348, 9349], 9346, [("read-01", 1), ("mail-01", 1)]),
            ("closed", 9346), ("closed", 9349), ("closed", 9348), ("closed", 9347)])
        self.assertEqual(self.plain.told[-1],
                         ("start", "pretend-1", ["BenchRun1", "BenchRun2", "BenchRun3", "Testbed"]))
        self.assertEqual(self.abort.close.call_count, 2)  # once its Chromes are closed, and after the graders
        self.assertEqual(len({chrome.files for chrome in self.batch.call_args.args[2]}), 3)  # a run empties its own

    def test_the_runs_are_graded_beside_the_batch_by_a_process_of_its_own(self):
        self.batch.side_effect = lambda folder, *args: self.abort.start.assert_called_once()
        self.call("plain", "opus-5.6", "--only", "read-01")
        self.assertEqual(self.abort.start.call_args.args[1][1:],
                         [str(paths.BENCH / "judge.py"), self.folders()[0].name, "--follow"])

    def test_the_machine_is_kept_awake_and_its_checks_abort_until_the_chromes_close(self):
        self.call("plain", "opus-5.6", "--only", "read-01")
        self.machine.hold.assert_called_once_with(self.abort.LEDGER)
        self.assertIs(self.checks.watch.call_args.args[0], self.abort.abort)
        self.assertTrue(self.over.is_set())  # or they would find the closed Chromes dead

    def test_a_tool_with_chromes_of_its_own_gets_those_with_its_hosts(self):
        self.call("kept", "opus-5.6", "--only", "read-01")
        self.assertEqual(self.told[:3], [("opened", port, "Chrome-Signed%d" % number, ("*.maker.test",), True)
                                         for number, port in enumerate((9347, 9348, 9349), 1)])

    def test_without_a_live_task_testbeds_chrome_stays_closed(self):
        self.call("plain", "opus-5.6", "--only", "read-01")
        self.assertNotIn(9346, [thing[1] for thing in self.told])
        self.google.assert_not_called()

    def test_google_signed_out_leaves_the_live_tasks_and_closes_testbeds_chrome_for_whoever_signs_in(self):
        self.google.side_effect = measure.testbed.SignedOut("the test Google account is signed out")
        self.batch.side_effect = lambda *args: self.told.append(("batch", args[3], args[4], self.ports()))
        said, code = self.call("plain", "opus-5.6", "--runs", "1")
        self.assertIn("NO LIVE TASKS THIS TIME, as Google's account needs you: the test Google account is", said)
        self.assertEqual(self.told[4:6], [("closed", 9346),
                                          ("batch", None, [("read-01", 1)], [9347, 9348, 9349])])
        self.assertEqual(code, True)

    def test_a_fault_aborts_the_batch_while_its_chromes_are_still_open(self):
        self.batch.side_effect = RuntimeError("no such luck")
        with self.assertRaises(Aborted):
            self.call("plain", "opus-5.6")
        self.assertEqual(self.told[-1], ("aborted", "RuntimeError: no such luck"))

    def test_a_lost_connection_aborts_and_runs_the_same_call_again(self):
        self.call("plain", "opus-5.6", "--runs", "1")
        with self.assertRaises(Aborted):
            self.connection_lost("no internet")
        self.assertEqual(self.abort.abort.call_args.kwargs["again"][2:], ["plain", "claude-opus-5-6", "--runs", "1"])
        self.checks.wait_online.assert_not_called()
        self.call("plain", "opus-5.6", "--runs", "1")  # as that call finds the environment
        self.checks.wait_online.assert_called_once_with()


class Quick(Case):
    def test_it_runs_the_quick_tasks_on_the_base_and_on_the_version_and_compares_them(self):
        self.call("versioned", "my-branch", "opus-5.6", "--quick")
        self.assertEqual(self.ran(), [[("read-01", 1), ("read-01", 2)]] * 2)
        [base, version] = self.show.call_args.args[0]
        self.assertEqual([state.read(folder)["browser_version"] for folder in (base, version)], ["aaaaaaa", "bbbbbbb"])
        self.assertEqual((self.plain.told, self.kept.told), ([], []))  # their checks are left to a full batch

    def test_against_names_another_version_to_compare_with(self):
        self.call("versioned", "my-branch", "opus-5.6", "--quick", "--against", "ccccccc")
        self.assertEqual(state.read(self.show.call_args.args[0][0])["browser_version"], "ccccccc")

    def test_a_side_that_is_not_finished_is_compared_with_nothing(self):
        self.batch.side_effect = None
        _, code = self.call("versioned", "my-branch", "opus-5.6", "--quick")
        self.assertEqual((code, len(self.folders())), (1, 1))

    def test_a_task_it_never_ran_is_not_done_again_and_that_is_said_before_the_other_side_runs(self):
        quick = "versioned", "my-branch", "opus-5.6", "--quick"
        self.call(*quick)
        self.assertRegex(self.call(*quick, "--redo", "read-01,mail-01")[1], "_bbbbbbb has no mail-01 to do again")
        self.assertEqual(len(self.ran()), 2)

    def test_a_side_from_before_claude_code_changed_is_run_again(self):
        self.call("versioned", "my-branch", "opus-5.6", "--quick")
        self.claude.version.side_effect = lambda: "2.1.353"
        self.call("versioned", "my-branch", "opus-5.6", "--quick")
        self.assertEqual(len(self.ran()), 4)
