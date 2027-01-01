import builtins
import contextlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import abort
import landing
import manifest
import paths
import record
import replaychrome
from harness.browserd import Browserd
from suites.everyday.task import Recorded
from tests import pretend

ROUTE = {"why": "a click on a result opens it", "open": ["https://shop.com/a", "https://shop.com/b"],
         "steps": [{"tool": "click", "name": "Next"}]}


# On a pretended Testbed's Chrome with browserd on it. told notes in order what is done to them.
class Case(unittest.TestCase):
    def setUp(self):
        self.data = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.told, self.fails, self.refused, self.hanging = [], {}, set(), []
        self.reply = "RESULT: one\nBLOCKED: none"
        self.landing: Path | None = None  # where a recording under way goes
        self.machine = pretend.machine(replace=os.replace)
        self.abort = mock.create_autospec(abort, instance=False)
        self.abort.opened.side_effect = self.opened
        self.browserd = mock.create_autospec(Browserd, instance=True)
        self.browserd.version.return_value = "abc1234"
        self.browserd.start.side_effect = lambda *args: self.told.append("browserd started")
        self.browserd.session.side_effect = self.session
        (self.data / record.EXP).mkdir()
        for target, name, value in (
                (landing, "LANDINGS", self.data / "landing"), (paths, "INVALID", self.data / "_invalid"),
                (manifest, "RECORDINGS", self.data / "recordings"), (record, "RUNS", self.data / record.EXP),
                (landing, "machine", self.machine), (record, "machine", self.machine), (record, "abort", self.abort),
                (record, "BROWSERD", self.browserd),
                (record, "browsers", pretend.browsers(by_hand="open it", folder=self.data, free_port=1)),
                (record.run, "batch", mock.create_autospec(record.run.batch, side_effect=self.batch)),
                (time, "sleep", lambda seconds: self.told.append("waited")), (builtins, "input", self.input)):
            self.enterContext(mock.patch.object(target, name, value))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    @contextlib.contextmanager
    def opened(self, port, folder, reach=None, *, kept=True):
        self.told.append("opened")
        yield
        self.told.append("closed")

    @contextlib.contextmanager
    def session(self, chrome):
        yield self.call

    def call(self, tool, **arguments):
        if tool == "tab_open":
            self.told.append(arguments["url"])
            self.fetched(arguments["url"])
            return "t1 opened"
        [step] = arguments["steps"]
        self.told.append(step["name"])
        if step["name"] in self.fails:
            raise RuntimeError(self.fails[step["name"]])
        self.fetched("https://shop.com/" + step["name"])

    def fetched(self, url):
        if self.landing:
            with (self.landing / "entries.jsonl").open("a", encoding="utf-8") as entries:
                entries.write(json.dumps({"type": "Document", "url": url,
                                          "status": 403 if url in self.refused else 200}) + "\n")

    def input(self, prompt):
        self.told.append("asked")
        raise EOFError

    def task(self, id="shop-01", **needs):
        task = mock.create_autospec(Recorded, instance=True, id=id, start="https://shop.com/", page_hosts=["shop.com"],
                                    on_recording=True, needs={"held": None, "by_hand": [], "before": [], "routes": [],
                                                              "texts": []} | needs)

        @contextlib.contextmanager
        def during(chrome, path, token=None, lost=lambda: None):
            folder = self.landing = landing.start(id, token)
            (folder / "bodies").mkdir()
            (folder / "entries.jsonl").touch()
            if not (folder / "clock.json").exists():
                self.clock(folder, time.time())
            yield
            self.landing = None
            path.with_suffix(".replay.json").write_text(json.dumps({"errors": self.hanging}), encoding="utf-8")

        task.during.side_effect = during
        return task

    def clock(self, folder, seconds):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "clock.json").write_text(json.dumps({"anchor": seconds * 1000}), encoding="utf-8")

    def batch(self, folder, tool, chromes, testbed, wanted, model, recording=False):
        [(task_id, rep)] = wanted
        self.told.append("%s r%d" % (task_id, rep))
        path = record.transcript(task_id, rep)
        self.assertTrue(recording)
        with self.task(task_id).during(testbed, path, record.run.token(folder.name, record.ARM, task_id, rep)):
            self.fetched("https://shop.com/")
        if self.reply is not None:
            path.write_text(json.dumps({"type": "result", "result": self.reply}) + "\n", encoding="utf-8")

    def urls(self, task_id="shop-01"):
        entries = manifest.RECORDINGS / task_id / "entries.jsonl"
        return [json.loads(line)["url"] for line in entries.read_text(encoding="utf-8").splitlines()]

    def aside(self):
        return [path.read_text(encoding="utf-8").strip() for path in paths.INVALID.glob("*/why.txt")]


class TheNamesRecordingsKnow(unittest.TestCase):
    def test_a_run_and_a_route_page_have_the_names_they_were_recorded_under(self):
        self.assertEqual(record.run.token(record.RUNS.name, record.ARM, "maps-places-01", 1), "a253a75a9f")
        self.assertEqual([*record.pages("shop-01", ROUTE)], ["14245806c6", "d14c2dfc9a"])

    def test_a_route_page_keeps_its_name_with_a_new_reason_and_not_with_a_new_step(self):
        named = record.pages("shop-01", ROUTE).keys()
        self.assertEqual(record.pages("shop-01", {**ROUTE, "why": "said better"}).keys(), named)
        self.assertFalse(record.pages("shop-01", {**ROUTE, "steps": []}).keys() & named)

class Routes(Case):
    def setUp(self):
        super().setUp()
        self.clock(manifest.RECORDINGS / "shop-01", time.time())

    def record(self, *routes, checked=None):
        return record.record_routes({"shop-01": self.task(routes=[*routes])}, False, checked or set())

    def test_a_page_already_in_it_is_not_opened_again(self):
        self.record({**ROUTE, "open": ["https://shop.com/a"]})
        self.told.clear()
        self.record({**ROUTE})
        self.assertNotIn("https://shop.com/a", self.told)
        self.assertIn("https://shop.com/b", self.told)

    def test_a_bot_check_ends_the_route_before_its_next_step_and_keeps_the_site_from_the_others(self):
        self.refused.add("https://shop.com/b")
        wrong = self.record(ROUTE, {**ROUTE, "open": ["https://shop.com/c"]})
        self.assertEqual([each for each in self.told if each != "waited"],
                         ["https://shop.com/a", "Next", "https://shop.com/b"])
        self.assertIn("a bot check, sign-in page or refusal at https://shop.com/b (403)", wrong["shop-01"])
        self.assertIn("https://shop.com/c left for the next start", wrong["shop-01"])
        self.assertEqual(self.urls(), ["https://shop.com/a", "https://shop.com/Next"])

    def test_a_step_that_fails_sets_its_page_aside_and_is_named(self):
        self.fails["Next"] = "browserd's queue failed: no such button"
        wrong = self.record(ROUTE)["shop-01"]
        self.assertIn('https://shop.com/a at {"tool": "click", "name": "Next"} stopped: browserd\'s queue failed',
                      wrong)
        self.assertEqual(len(self.aside()), 1)

    def test_a_route_that_has_to_come_first_is_not_put_after_a_run(self):
        (manifest.RECORDINGS / "shop-01" / "landed.txt").write_text("a-run\n", encoding="utf-8")
        wrong = record.record_routes({"shop-01": self.task(routes=[{**ROUTE, "first": True}])}, True, set())
        self.assertIn("--again", wrong["shop-01"])
        self.assertEqual(self.told, [])


class APass(Case):
    def test_a_run_joins_the_recording_only_when_it_ended_met_no_wall_and_kept_its_connection(self):
        self.assertEqual(record.agent_pass({"shop-01": self.task()}, 1), {})
        self.assertEqual(self.urls(), ["https://shop.com/"])
        good = self.reply
        for id, reply, refused, hanging, why in (
                ("told", "BLOCKED: a sign-in wall", (), [], "a sign-in wall"), ("silent", "done", (), [], "(nothing)"),
                ("cut-off", None, (), [], "did not finish"), ("unsaid", good, ["https://shop.com/"], [], "a bot check"),
                ("lost", good, (), ["the connection to the Chrome was lost"], "was lost")):
            with self.subTest(id):
                self.reply, self.refused, self.hanging = reply, {*refused}, hanging
                self.assertIn(why, record.agent_pass({id: self.task(id)}, 1)[id])
                self.assertEqual(landing.landed(id), [])

    def test_a_recording_of_an_earlier_day_gets_nothing_more(self):
        self.clock(manifest.RECORDINGS / "shop-01", time.time() - 2 * 86400)
        wrong = record.agent_pass({"shop-01": self.task(by_hand=["empty the cart"])}, 1)
        self.assertIn("--again", wrong["shop-01"])
        self.assertEqual(self.told, ["opened", "closed"])


class ARecording(Case):
    def test_it_takes_first_routes_then_the_passes_then_the_rest(self):
        def page(name, **more):
            return {**ROUTE, "open": ["https://shop.com/" + name], "steps": [], **more}

        task = self.task(routes=[page("later"), page("first", first=True)])
        self.assertEqual(record.record({"shop-01": task}, 2, "abc1234"), [{}, {}, {}])
        self.assertEqual([each for each in self.told if each != "waited"], [
            "opened", "browserd started", "https://shop.com/first", "closed", "opened", "shop-01 r1", "closed",
            "opened", "shop-01 r2", "closed", "opened", "https://shop.com/later", "closed"])

    def test_a_task_whose_first_route_failed_gets_no_run_that_would_come_before_it(self):
        self.refused.add("https://shop.com/a")
        unbegun, *_ = record.record({"shop-01": self.task(routes=[{**ROUTE, "first": True}])}, 1, "abc1234")
        self.assertEqual(([*unbegun], "shop-01 r1" in self.told), (["shop-01"], False))


class Texts(Case):
    def test_each_different_text_is_kept_once_of_the_recorded_loads_that_lack_no_answer(self):
        folder, url = manifest.RECORDINGS / "maps-01", "https://maps.com/dir"
        folder.mkdir(parents=True)
        (folder / "entries.jsonl").write_text(4 * (json.dumps({"type": "Document", "url": url}) + "\n"),
                                              encoding="utf-8")
        tab = mock.create_autospec(replaychrome.Page, instance=True)
        tab.evaluate.side_effect = ["", "27 min", RuntimeError, "", "31 min", "", "27 min"]
        with mock.patch.object(replaychrome, "replayed", autospec=True) as replayed:
            replayed.return_value.__enter__.return_value = tab
            self.assertEqual(record.save_texts("maps-01", [{"name": "driving", "url": url, "script": "shown"}]), [])
        self.assertEqual(json.loads((folder / "texts" / "driving.json").read_text(encoding="utf-8")),
                         ["27 min", "31 min"])
        self.assertEqual((replayed.call_count, tab.open.call_count), (1, 3))


class TheCommand(Case):
    def main(self, *words, held=None):
        with (mock.patch.object(sys, "argv", ["record.py", *words]),
              mock.patch.object(record.everyday, "load", lambda: {"shop-01": self.task(held=held)}),
              mock.patch.object(manifest, "write") as listed):
            record.main()
        return listed

    def test_what_was_recorded_is_listed_and_all_that_was_opened_is_closed(self):
        self.main("--passes", "1").assert_called_once_with(["shop-01"])
        self.abort.alone.assert_called_once_with()
        self.abort.close.assert_called_once_with()

    def test_a_task_that_is_held_is_recorded_only_when_it_is_named(self):
        self.main("--passes", "1", held="it buys something").assert_called_once_with([])
        self.main("--passes", "1", "--tasks", "shop-01", held="it buys something").assert_called_once_with(["shop-01"])

    def test_again_without_its_tasks_named_sets_nothing_aside(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.main("--again")
        self.assertEqual((self.aside(), self.told), ([], []))

    def test_again_sets_the_recording_and_its_runs_aside_first(self):
        self.main("--passes", "1")
        self.main("--passes", "1", "--tasks", "shop-01", "--again")
        self.assertEqual(self.aside(), ["recorded again from the start"])
        self.assertEqual(self.urls(), ["https://shop.com/"])

    def test_what_carries_on_after_a_stop_keeps_what_was_recorded_again(self):
        self.main("--passes", "1", "--tasks", "shop-01", "--again")
        _, *carry_on = self.abort.armed.call_args.args[1][1:]
        self.told.clear()
        self.main(*carry_on)
        self.assertEqual((carry_on, "shop-01 r1" in self.told), (["--passes", "1", "--tasks", "shop-01"], False))

    def test_a_run_that_was_not_checked_before_a_stop_is_checked_now(self):
        self.batch(record.RUNS, None, [], None, [("shop-01", 1)], "", recording=True)
        self.told.clear()
        self.main("--passes", "1")
        self.assertEqual(self.urls(), ["https://shop.com/"])
        self.assertNotIn("shop-01 r1", self.told)
