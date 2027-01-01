"""The set as a whole: each task can be loaded, run and graded, as far as its own words say."""
import inspect
import json
import types
import unittest
from pathlib import Path
from unittest import mock

from suites import everyday, needs
from suites.everyday.lines import ACCOUNT, PAGE, REQUESTS
from suites.everyday.task import Recorded

NEEDS = {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in Path(needs.__file__).parent.glob("*.json")}


class Set(unittest.TestCase):
    def test_the_set_is_every_task_module_under_its_own_id(self):
        modules = Path(everyday.__file__).parent.glob("*_[0-9][0-9].py")
        self.assertEqual(sorted(path.stem.replace("_", "-") for path in modules), sorted(everyday.TASKS))
        self.assertEqual([task.id for task in everyday.load().values()], everyday.TASKS)

    def test_the_quick_set_is_replayed_tasks_of_the_set(self):
        tasks = everyday.load()
        self.assertEqual([name for name in everyday.QUICK if not isinstance(tasks[name], Recorded)], [])

    def test_each_line_is_of_a_kind_there_is_and_reads_what_its_run_leaves(self):
        for name, task in everyday.load().items():
            left = {REQUESTS: task.on_recording, ACCOUNT: task.account == "google", PAGE: bool(task._page)}
            for line in task.lines:
                with self.subTest(name, line=line.text):
                    self.assertIn(line.kind, ("fact", "state", "never"))
                    self.assertEqual([source for source in line.sources if not left[source]], [])

    def test_each_check_takes_the_recording_and_its_lines_sources(self):
        for name, task in everyday.load().items():
            for line in task.lines:
                with self.subTest(name, line=line.text):
                    # A fact's check takes anything, and hands it to the task's own.
                    closure = inspect.getclosurevars(line.check).nonlocals
                    check = closure["right"] if line.kind == "fact" else line.check
                    inspect.signature(check).bind(None, *line.sources)

    def test_each_fake_is_made_of_a_recording_and_answers_requests(self):
        for name, task in everyday.load().items():
            if task._fake:
                with self.subTest(name):
                    self.assertTrue(task.on_recording)
                    inspect.signature(task._fake).bind(task.recording)
                    inspect.signature(task._fake.answer).bind(None, {}, None)


class Needs(unittest.TestCase):
    def test_each_file_is_a_tasks_and_names_only_what_there_is(self):
        for name, given in NEEDS.items():
            with self.subTest(name):
                self.assertIn(name, everyday.TASKS)
                self.assertLessEqual(given.keys(), needs.load("no-such-task").keys())

    def test_each_visit_says_why_where_and_what(self):
        for name, given in NEEDS.items():
            for kind, more in (("before", set()), ("routes", {"first"})):
                for visit in given.get(kind, []):
                    with self.subTest(name, why=visit.get("why")):
                        self.assertEqual(visit.keys() - more, {"why", "open", "steps"})
            for page in given.get("texts", []):
                with self.subTest(name):
                    self.assertEqual(page.keys(), {"name", "url", "script"})


class Check(unittest.TestCase):
    def test_the_named_tasks_recordings_are_checked_but_for_a_held_one_never_made(self):
        def task(recorded=True, held=None, replayed=True):
            return types.SimpleNamespace(on_recording=replayed, needs={"held": held},
                                         recording=mock.Mock(exists=lambda: recorded))

        tasks = {"kept": task(), "lost": task(recorded=False), "held": task(recorded=False, held="a bot check"),
                 "live": task(replayed=False), "unnamed": task()}
        with (mock.patch.object(everyday, "load", return_value=tasks),
              mock.patch.object(everyday.manifest, "problems", side_effect=[["lost: not there"], []]) as problems):
            with self.assertRaisesRegex(SystemExit, "lost: not there"):
                everyday.check(["kept", "lost", "held", "live"])
            problems.assert_called_once_with(["kept", "lost"])
            everyday.check(["kept"])
