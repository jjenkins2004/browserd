import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import paths
import state
from tests import pretend

ABOUT = {"arm": "pretend", "browser_version": "1", "model": "claude-opus-5-6", "benchmark_version": "V6",
         "quick": False}
PINS = {"claude_code": "2.1.352", "model": "claude-opus-5-6"}
ENDED = '{"type": "result"}\n'


class Case(unittest.TestCase):
    def setUp(self):
        data = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.births = {os.getpid(): "today"}
        self.machine = pretend.machine(births=lambda pids: self.births, replace=os.replace)
        for target, name, value in ((paths, "RESULTS", data / "results"), (paths, "INVALID", data / "_invalid"),
                                    (state, "machine", self.machine), (state.landing, "machine", self.machine)):
            self.enterContext(mock.patch.object(target, name, value))

    def batch(self, plan=None, day="2027-01-04", **about):
        with mock.patch.object(state.time, "strftime", lambda form, *when: day):
            return state.create(ABOUT | about, PINS, plan or {"email-03": 2, "forms-01": 1})

    def put(self, folder, name, text=""):
        (folder / name).write_text(text, encoding="utf-8")

    def states(self, folder):
        return {name: run["state"] for name, run in state.runs(folder).items()}


class ABatch(Case):
    def test_its_folder_says_what_it_is_of_and_on_which_machine(self):
        config = state.read(self.batch())
        self.assertEqual({key: config[key] for key in ("benchmark", "model", "machine", "pins", "plan")}, {
            "benchmark": "everyday", "model": "claude-opus-5-6", "machine": self.machine.NAME, "pins": PINS,
            "plan": {"email-03": 2, "forms-01": 1}})

    def test_the_newest_folder_of_the_same_batch_on_this_machine_is_the_one_carried_on(self):
        self.batch(day="2027-01-01")
        newest = self.batch(day="2027-01-02")
        for other in ({"arm": "other"}, {"browser_version": "2"}, {"model": "claude-haiku-5-5"},
                      {"benchmark_version": "V7"}, {"quick": True}):
            self.batch(day="2027-01-03-" + "".join(other), **other)
        self.assertEqual(state.find(ABOUT), newest)
        self.machine.NAME = "another"
        self.assertIsNone(state.find(ABOUT))

    def test_its_plan_only_grows(self):
        folder = self.batch({"email-03": 2, "forms-01": 1, "maps-places-02": 1})
        state.add(folder, {"email-03": 1, "forms-01": 3, "calendar-02": 1})
        self.assertEqual(state.plan(folder), {"email-03": 2, "forms-01": 3, "maps-places-02": 1, "calendar-02": 1})

    def test_a_start_is_noted_and_sets_aside_what_a_killed_batch_left(self):
        folder = self.batch()
        self.put(folder, "email-03-r1.part")
        self.put(folder, "email-03-r1.err")
        state.start(folder, "c7c7980", "159.0.0.0")
        [start] = state.read(folder)["starts"]
        self.assertEqual((start["commit"], start["chrome"], start["pid"], start["born"]),
                         ("c7c7980", "159.0.0.0", os.getpid(), "today"))
        self.assertEqual(list(folder.glob("email-03-r1.*")), [])
        self.assertEqual(state.runs(folder)["email-03-r1"], {
            "state": state.CUT, "why": "cut off: the batch was killed"})


class ItsRuns(Case):
    def test_a_run_counts_once_it_has_landed(self):
        folder = self.batch()
        state.start(folder, "c7c7980", "159.0.0.0")
        self.put(folder, "email-03-r1.part", ENDED)
        self.assertEqual(self.states(folder), {
            "email-03-r1": state.RUNNING, "email-03-r2": state.TODO, "forms-01-r1": state.TODO})
        state.land(folder, "email-03-r1")
        self.put(folder, "email-03-r1.grade.json", '{"passed": true, "share": 1}')
        self.assertEqual(state.runs(folder)["email-03-r1"], {"state": state.DONE, "passed": True, "share": 1})

    def test_a_run_under_way_was_cut_off_once_its_batch_is_gone(self):
        folder = self.batch()
        for day in "yesterday", "today":  # the second start carries the batch on
            self.births[os.getpid()] = day
            state.start(folder, "c7c7980", "159.0.0.0")
        self.put(folder, "email-03-r1.part")
        self.assertEqual(self.states(folder)["email-03-r1"], state.RUNNING)
        self.births[os.getpid()] = "tomorrow"
        self.assertEqual(self.states(folder)["email-03-r1"], state.CUT)

    def test_a_run_whose_agent_never_ended_is_done_and_timed_out(self):
        folder = self.batch()
        self.put(folder, "email-03-r1.jsonl", '{"type": "assistant"}\n')
        self.assertTrue(state.runs(folder)["email-03-r1"]["timed_out"])
        self.assertEqual(state.summary(folder), "1 of 3 runs done (1 timed out), 2 to do")

    def test_a_result_is_never_written_over(self):
        folder = self.batch()
        self.put(folder, "email-03-r1.jsonl", ENDED)
        self.put(folder, "email-03-r1.part")
        with self.assertRaises(FileExistsError):
            state.land(folder, "email-03-r1")

    def test_every_task_has_its_first_run_before_any_has_its_second(self):
        folder = self.batch({"email-03": 2, "forms-01": 1})
        self.put(folder, "email-03-r1.jsonl", ENDED)
        self.assertEqual(state.left(folder), [("forms-01", 1), ("email-03", 2)])
        self.assertEqual(state.left(folder, {"forms-01": 1}), [("forms-01", 1)])

    def test_a_run_set_aside_is_to_do_again_with_the_reason(self):
        folder = self.batch()
        self.put(folder, "email-03-r1.part")
        state.set_aside(folder, "email-03-r1", "its replay failed")
        self.assertEqual(state.runs(folder)["email-03-r1"], {"state": state.TODO, "why": "its replay failed"})

    def test_a_kill_in_the_middle_of_setting_a_run_aside_leaves_none_that_counts(self):
        folder = self.batch()
        self.put(folder, "email-03-r1.err")
        self.put(folder, "email-03-r1.jsonl", ENDED)
        with (mock.patch.object(self.machine, "replace", side_effect=[mock.DEFAULT, KeyboardInterrupt],
                                wraps=os.replace), self.assertRaises(KeyboardInterrupt)):
            state.set_aside(folder, "email-03-r1", "void")
        self.assertEqual(self.states(folder)["email-03-r1"], state.CUT)


class Shown(Case):
    def test_the_view_says_what_is_left_and_how_to_carry_on(self):
        folder = self.batch({"email-03": 1})
        view = json.loads((folder / "runs.json").read_text())
        self.assertEqual((view["summary"], view["left"]), ("0 of 1 runs done, 1 to do", ["email-03-r1"]))
        self.assertIn(folder.name, view["carry_on"])
        self.put(folder, "email-03-r1.part", ENDED)
        state.land(folder, "email-03-r1")
        self.assertIsNone(json.loads((folder / "runs.json").read_text())["carry_on"])

    def test_the_status_is_of_the_batches_that_are_not_finished(self):
        self.put(self.batch({"email-03": 1}, day="2027-01-01"), "email-03-r1.jsonl", ENDED)
        self.assertEqual(state.status([]), "no batch is unfinished")
        folder = self.batch({"email-03": 1}, day="2027-01-02")
        self.assertEqual(state.status([]).splitlines(), [
            "2027-01-02_1  claude-opus-5-6", "  0 of 1 runs done, 1 to do", "  to do: email-03-r1",
            "  carry on with: " + state.carry_on(folder)])

    def test_a_folder_from_before_there_were_plans_is_shown_and_not_carried_on(self):
        folder = paths.RESULTS / "2026-12-24_a1e8839"
        folder.mkdir(parents=True)
        self.put(folder, "config.json", '{"benchmark": "everyday", "arm": "new", "model": "claude-sonnet-5-5"}')
        self.put(folder, "email-03-r1.jsonl", ENDED)
        self.assertEqual(state.status([folder]).splitlines(), [
            "2026-12-24_a1e8839  claude-sonnet-5-5", "  1 of 1 runs done"])
        self.assertIsNone(state.find(ABOUT))
        with self.assertRaisesRegex(SystemExit, "not carried on"):
            state.start(folder, "c7c7980", "159.0.0.0")
