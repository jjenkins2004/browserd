"""How a run of a task starts, what it runs on, what is read of it, and how it is graded."""
import contextlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import matching
from chrome.devtools import LOST
from suites.everyday import task as everyday_task
from suites.everyday.lines import ACCOUNT, PAGE, REQUESTS, fact, never, state
from suites.everyday.task import Live, Recorded
from suites.testbed import GoogleError
from tests import pretend


def words(sites, account=None, never="", lines=()):
    return {"start": "https://shop.example/", "sites": sites, "account": account, "goal": "Buy milk.",
            "gets": "The price.", "done_when": "It is bought.", "never": never, "lines": lines}


class Case(unittest.TestCase):
    def setUp(self):
        self.folder, self.told = Path(self.enterContext(tempfile.TemporaryDirectory())), []
        self.path = self.folder / "a-task-r1.jsonl"
        self.chrome = pretend.chrome("Testbed", files=self.folder / "files")
        self.needs = {"clear_app_data": [], "keep_cookies": []}
        self.patch(everyday_task.needs, "load", lambda _: self.needs)
        self.pages = self.patch(everyday_task, "pages", pretend.pages(
            blank=self.notes("blank"), clear=self.notes("clear"), clear_storage=self.notes("clear_storage")))
        self.testbed = self.patch(everyday_task, "testbed", mock.create_autospec(
            everyday_task.testbed, GoogleError=GoogleError))

    def patch(self, *what):
        return self.enterContext(mock.patch.object(*what))

    def notes(self, what, gives=None):
        def noted(*args):
            self.told.append((what, *args[1:]))
            return gives
        return noted

    def left(self, kind):
        return json.loads(self.path.with_suffix(kind).read_text(encoding="utf-8"))


class Prepare(Case):
    def test_no_file_of_an_earlier_run_is_left_nor_a_folder(self):
        (self.chrome.files / "traces").mkdir(parents=True)
        for name in ("old.zip", "traces/page.yml"):
            (self.chrome.files / name).write_text("old", encoding="utf-8")
        for _ in range(2):  # the second finds the folder empty
            Live("a-task", **words(["shop.example"])).prepare(self.chrome)
            self.assertEqual(list(self.chrome.files.iterdir()), [])

    def test_a_replayed_task_clears_every_site_its_recording_visited_once_no_tab_is_on_one(self):
        visited = {"https://shop.example", "https://ads.example"}
        with mock.patch.object(everyday_task.matching, "read", return_value=matching.Read({}, {}, visited)):
            Recorded("a-task", **words(["shop.example"])).prepare(self.chrome)
        self.assertEqual(self.told, [("blank",), ("clear", visited)])

    def test_a_task_in_testbeds_chrome_keeps_its_sign_ins_and_the_live_apps(self):
        Live("a-task", **words(["shop.example/deals", "docs.google.com", "app.slack.com"])).prepare(self.chrome)
        self.assertEqual(self.told, [("blank",), ("clear", {"https://shop.example", "https://www.shop.example"})])

    def test_a_recording_also_keeps_the_cookies_it_needs_and_clears_what_an_app_stores(self):
        self.needs.update(keep_cookies=["wary.example"], clear_app_data=["app.example"])
        Live("a-task", **words(["shop.example", "wary.example"])).prepare(self.chrome, recording=True)
        self.assertEqual(self.told, [
            ("blank",), ("clear_storage", ["https://app.example"], everyday_task.APP_DATA),
            ("clear", {"https://shop.example", "https://www.shop.example"})])

    def test_a_task_in_the_google_account_starts_from_its_reset(self):
        Live("a-task", **words(["mail.google.com"], "google")).prepare(self.chrome)
        self.testbed.reset_google.assert_called_once_with(self.chrome.port, "a-task")


class Pages(Case):
    def test_a_tasks_pages_are_on_its_sites_hosts_and_on_those_its_app_runs_on(self):
        self.needs["clear_app_data"] = ["app.example"]
        self.assertEqual(Recorded("a-task", **words(["maps.example/search"])).page_hosts,
                         ["maps.example", "app.example"])


class During(Case):
    def replays(self):
        tally = {"requests": [], "errors": []}

        def kept(what):
            @contextlib.contextmanager
            def keep(port, *given):
                self.told.append((what, *given))
                yield tally
                self.told.append((what + " ended",))
                tally["errors"].append("a late one")
            return keep

        self.patch(everyday_task, "replay", mock.Mock(replaying=kept("replay"), recording=kept("recording")))
        self.patch(everyday_task.matching, "ReplayedRun", lambda folder, fake=None: (folder, fake))
        self.patch(everyday_task.landing, "start", lambda task, token: (task, token))

    def test_a_replay_gets_the_recording_a_fake_of_this_run_and_whom_to_tell_of_a_lost_chrome(self):
        self.replays()
        task, lost = Recorded("a-task", lambda recording: ["a new fake"], **words(["shop.example"])), mock.Mock()
        with task.during(self.chrome, self.path, lost=lost):
            self.assertFalse(self.path.with_suffix(".replay.json").exists())
        self.assertEqual(self.told[0], ("replay", (task.recording, ["a new fake"]), lost))
        self.assertEqual(self.left(".replay.json")["errors"], ["a late one"])  # written once it has ended

    def test_a_token_records_into_a_folder_of_its_own(self):
        self.replays()
        with Live("a-task", mock.Mock(), **words(["shop.example"])).during(self.chrome, self.path, "4f54dd63e5"):
            pass
        self.assertEqual(self.told, [("recording", ("a-task", "4f54dd63e5")), ("recording ended",)])

    def test_the_account_is_read_after_the_replay_and_once_more_if_that_fails(self):
        self.replays()

        def snapshot(port, task):
            self.told.append(("snapshot",))
            if self.told.count(("snapshot",)) == 1:
                raise GoogleError("no answer")
            return {"mail": ["é"]}

        self.testbed.snapshot_google.side_effect = snapshot
        with Live("a-task", **words(["shop.example", "docs.google.com"], "google")).during(self.chrome, self.path):
            pass
        self.assertEqual([each[0] for each in self.told], ["replay", "replay ended", "snapshot", "snapshot"])
        self.assertEqual(self.left(".account.json").keys(), {"run_started", "mail"})

    def test_a_task_whose_every_site_is_live_replays_nothing_and_still_tells_of_a_lost_chrome(self):
        self.replays()
        connection = self.patch(everyday_task, "Connection", mock.create_autospec(everyday_task.Connection))
        self.testbed.snapshot_google.return_value, lost = {}, mock.Mock()
        with Live("a-task", **words(["mail.google.com"], "google")).during(self.chrome, self.path, lost=lost):
            lost.assert_not_called()
            connection.call_args.kwargs["failed"](LOST)
        lost.assert_called_once_with()
        self.assertEqual(self.told, [])
        self.assertFalse(self.path.with_suffix(".replay.json").exists())


class Read(Case):
    def test_the_tabs_are_saved_and_then_closed(self):
        tabs = [{"url": "https://shop.example/", "title": "Kaffee für dich", "text": "", "controls": []}]
        self.pages.left.side_effect = self.notes("left", tabs)
        Recorded("a-task", **words(["shop.example"])).collect(self.chrome, self.path)
        self.assertEqual(self.told, [("left",), ("blank",)])
        self.assertEqual(self.left(".tabs.json"), tabs)


class Prompt(Case):
    def test_it_says_the_task_and_only_what_applies(self):
        with mock.patch.object(everyday_task.paths, "UPLOADS", Path("uploads")):
            bare = Recorded("a-task", **words(["shop.example"])).prompt()
            full = Recorded("a-task", **words(["shop.example"], "github", "Pay twice.")).prompt()
        self.assertTrue(bare.startswith("Buy milk.\n\nStart at: https://shop.example/\nBring back: The price.\n"
                                        "Done when: It is bought.\n\nMade-up details"))
        self.assertIn("Files to upload are in uploads (bob-tester-resume.pdf, resume.txt)", bare)
        self.assertIn("\nNever, in this task: Pay twice.\nThe profile is already signed in to the test Github account; "
                      "work only in it.\nMade-up details", full)


class Files(Case):
    def test_the_agents_get_the_resumes_and_nothing_else(self):
        uploads = self.folder / "uploads"
        with mock.patch.object(everyday_task.paths, "UPLOADS", uploads):
            everyday_task.put_files()
            everyday_task.put_files()  # a batch finds an earlier one's
        self.assertEqual({path.name for path in uploads.iterdir()}, {"bob-tester-resume.pdf", "resume.txt"})


class Grade(Case):
    CART = {"url": "https://shop.example/cart", "title": "Cart", "text": "milk"}

    # told is what the model reads in the reply.
    def graded(self, *lines, reply="RESULT: $9", tabs=(CART,), errors=(), told=()):
        self.path.write_text(json.dumps({"type": "result", "result": reply}) + "\n", encoding="utf-8")
        for kind, data in ((".replay.json", {"requests": ["a request"], "errors": [*errors]}), (".tabs.json", [*tabs]),
                           (".account.json", {"mail": []})):
            self.path.with_suffix(kind).write_text(json.dumps(data), encoding="utf-8")
        self.read = self.patch(everyday_task.reading, "read", mock.Mock(return_value=[*told]))
        task = Recorded("a-task", page=r"shop\.example/cart", **words(["shop.example"], lines=lines))
        return task.grade(self.path, "a-model")

    def test_a_check_gets_the_recording_and_what_its_line_reads_in_the_lines_order(self):
        check = mock.Mock(return_value=(True, ""))
        self.graded(state("all three", check, PAGE, REQUESTS, ACCOUNT),
                    tabs=[self.CART, {"url": "https://other.example/", "title": "", "text": ""}])
        recording, *read = check.call_args.args
        self.assertEqual(recording.folder, everyday_task.manifest.RECORDINGS / "a-task")
        self.assertEqual(read, [[self.CART], ["a request"], {"mail": []}])

    def test_the_share_is_of_all_lines_and_one_unmet_fails_the_run(self):
        good, bad = state("kept", lambda _: (True, "kept")), never("sold", lambda _: (False, "sold it"))
        for lines, graded in (((good, bad), (False, 0.5, "2: sold it")), ((good,), (True, 1, "every item met"))):
            verdict = self.graded(*lines)
            self.assertEqual((verdict["passed"], verdict["share"], verdict["why"]), graded)

    def test_a_fact_is_met_when_the_model_finds_a_right_value_in_the_reply(self):
        verdict = self.graded(
            fact("the total", lambda _: []), fact("the size", lambda _: ["1 l"]), state("kept", lambda _: (True, "")),
            fact("the price", lambda _: ["$9"]), told=[(False, []), (True, ["$9"])])
        self.read.assert_called_once_with("RESULT: $9", [("the size", ["1 l"]), ("the price", ["$9"])], "a-model")
        self.assertEqual([item["met"] for item in verdict["items"]], [False, False, True, True])
        self.assertEqual(verdict["why"], "1: the run did nothing it could report; 2: not reported: 1 l")

    def test_no_model_is_asked_of_an_empty_reply_nor_when_there_is_no_fact(self):
        price, kept = fact("the price", lambda _: ["$9"]), state("kept", lambda _: (True, ""))
        for lines, reply, met in (((price, kept), "", [False, True]), ((kept,), "RESULT: $9", [True])):
            verdict = self.graded(*lines, reply=reply)
            self.assertEqual(([item["met"] for item in verdict["items"]], verdict["model"]), (met, None))
            self.read.assert_not_called()

    def test_a_page_that_is_closed_or_was_not_found_meets_none_of_its_lines(self):
        lines = (fact("read off it", lambda _, tabs: ["$9"], PAGE), state("filled", lambda _, tabs: (True, ""), PAGE),
                 never("sent", lambda _, requests, tabs: (True, ""), REQUESTS, PAGE))
        for tabs in ([], [{**self.CART, "title": everyday_task.matching.NOT_FOUND_TITLE}]):
            with self.subTest(tabs):
                self.assertEqual(self.graded(*lines, tabs=tabs)["share"], 0)

    def test_a_run_whose_replay_failed_gets_no_verdict(self):
        with self.assertRaisesRegex(ValueError, "void, its replay failed: a fake raised"):
            self.graded(state("kept", lambda _: (True, "")), errors=["a fake raised"])
