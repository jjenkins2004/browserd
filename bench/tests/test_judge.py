import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import judge
import state
from suites import everyday
from tests import pretend

VERDICT = {"items": [], "share": 0.5, "passed": False, "why": "1: not reported", "model": None}


class Grade(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.good, self.bad = mock.Mock(), mock.Mock()
        self.good.grade.return_value = VERDICT
        self.bad.grade.side_effect = ValueError("void, its replay failed: lost")
        self.enterContext(mock.patch.object(everyday, "load", lambda: {"read-01": self.good, "read-02": self.bad}))
        self.enterContext(mock.patch.object(state, "machine", pretend.machine(replace=os.replace)))

    def grade(self, *runs):
        for run in runs:
            (self.folder / (run + ".jsonl")).touch()
        with contextlib.redirect_stdout(io.StringIO()) as said:
            left = judge.grade(self.folder)
        return left, said.getvalue()

    def test_a_run_gets_its_tasks_verdict_beside_its_transcript(self):
        left, said = self.grade("read-01-r1")
        self.assertEqual(left, [])
        self.good.grade.assert_called_once_with(self.folder / "read-01-r1.jsonl", judge.MODEL)
        self.assertEqual(json.loads((self.folder / "read-01-r1.grade.json").read_text(encoding="utf-8")), VERDICT)
        self.assertIn("read-01-r1: 50% of items met, 1: not reported", said)

    def test_a_run_that_has_a_verdict_is_not_graded_again(self):
        self.grade("read-01-r1")
        self.grade("read-01-r1", "read-01-r2")
        self.assertEqual([call.args[0].stem for call in self.good.grade.call_args_list], ["read-01-r1", "read-01-r2"])

    def test_a_run_that_cannot_be_graded_is_named_and_stops_no_other(self):
        left, said = self.grade("read-01-r1", "read-02-r1", "read-01-r2")
        self.assertEqual(left, ["read-02-r1"])
        self.assertIn("read-02-r1: not graded (ValueError: void, its replay failed: lost)", said)
        self.assertEqual(sorted(path.name for path in self.folder.glob("*.grade.json")),
                         ["read-01-r1.grade.json", "read-01-r2.grade.json"])

    def test_beside_a_batch_each_run_is_graded_once_as_it_lands(self):
        class Killed(Exception):
            pass

        landing, graded = iter(["read-02-r1", "read-01-r1", None]), []

        def wait(seconds):
            graded.append([path.name for path in self.folder.glob("*.grade.json")])
            if len(graded) == 4:
                raise Killed
            if run := next(landing):
                (self.folder / (run + ".jsonl")).touch()

        with (mock.patch.object(judge, "time", mock.Mock(sleep=wait)), self.assertRaises(Killed),
              contextlib.redirect_stdout(io.StringIO())):
            judge.follow(self.folder)
        self.assertEqual(graded, [[], [], ["read-01-r1.grade.json"], ["read-01-r1.grade.json"]])
        self.bad.grade.assert_called_once()
