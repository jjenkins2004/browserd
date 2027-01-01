import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import manifest


class Case(unittest.TestCase):
    def setUp(self):
        data = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.recordings, self.list = data / "recordings", data / "recordings.json"
        self.list.write_text("{}", encoding="utf-8")
        self.enterContext(mock.patch.object(manifest, "RECORDINGS", self.recordings))
        self.enterContext(mock.patch.object(manifest, "LIST", self.list))

    def record(self, task):
        folder = self.recordings / task
        (folder / "bodies").mkdir(parents=True)
        (folder / "texts").mkdir()
        (folder / "clock.json").write_text('{"anchor": 1767225600000}', encoding="utf-8")
        for name in ("one", "two"):
            (folder / "bodies" / name).write_text(name, encoding="utf-8")
        (folder / "entries.jsonl").write_text("".join(json.dumps(entry) + "\n" for entry in (
            {"body": "two"}, {"body": "one"}, {"status": 204})), encoding="utf-8")
        os.utime(folder / "entries.jsonl", (1767312000, 1767312000))
        return folder

    def rows(self):
        return json.loads(self.list.read_text(encoding="utf-8"))


class TheList(Case):
    def test_a_recording_is_listed_with_its_size_and_days(self):
        self.record("email-03")
        manifest.write(["email-03"])
        row = self.rows()["email-03"]
        self.assertEqual((row["entries"], row["first_recorded"], row["last_recorded"]), (3, "2026-01-01", "2026-01-02"))

    def test_the_other_rows_stay(self):
        self.record("email-03")
        self.record("calendar-02")
        manifest.write(["email-03"])
        before = self.rows()["email-03"]
        manifest.write(["calendar-02"])
        self.assertEqual([*self.rows()], ["calendar-02", "email-03"])
        self.assertEqual(self.rows()["email-03"], before)

    def test_a_recording_that_cannot_be_read_leaves_the_list_as_it_was(self):
        self.record("email-03")
        with self.assertRaises(OSError):
            manifest.write(["email-03", "never-recorded"])
        self.assertEqual(self.rows(), {})


class Problems(Case):
    def setUp(self):
        super().setUp()
        self.folder = self.record("email-03")
        manifest.write(["email-03"])

    def test_a_recording_that_matches_is_no_problem_whatever_its_dates(self):
        os.utime(self.folder / "entries.jsonl", (0, 0))
        self.assertEqual(manifest.problems(["email-03"]), [])

    def test_a_body_a_page_text_or_a_clock_that_changed_is_a_problem(self):
        for file in ("bodies/one", "texts/driving.json", "clock.json"):
            with self.subTest(file):
                (self.folder / file).write_text('{"anchor": 0}', encoding="utf-8")
                [problem] = manifest.problems(["email-03"])
                self.assertIn("differs from the one in the list", problem)
                manifest.write(["email-03"])

    def test_a_half_copied_recording_is_a_problem(self):
        whole = (self.folder / "entries.jsonl").read_text(encoding="utf-8")
        (self.folder / "entries.jsonl").write_text(whole[:-5], encoding="utf-8")
        self.assertIn("cut short", manifest.problems(["email-03"])[0])
        (self.folder / "entries.jsonl").write_text(whole, encoding="utf-8")
        (self.folder / "bodies" / "two").unlink()
        self.assertIn("missing", manifest.problems(["email-03"])[0])

    def test_a_recording_that_is_not_listed_is_a_problem(self):
        self.record("calendar-02")
        self.assertIn("not in the list", manifest.problems(["calendar-02"])[0])
