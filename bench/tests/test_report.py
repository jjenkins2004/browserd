import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import paths
import report
import state
from tests import pretend

SONNET, HAIKU = "claude-sonnet-5-6", "claude-haiku-5-5"


def used(fresh=0, written=0, reread=0, five_minutes=0):
    return {"input_tokens": fresh, "cache_creation_input_tokens": written, "cache_read_input_tokens": reread,
            "cache_creation": {"ephemeral_5m_input_tokens": five_minutes}}


class Stops(pretend.Tool):
    def failed(self, text):
        return text.startswith("stopped")


class Cents(unittest.TestCase):
    def test_the_first_request_is_priced_as_if_cached_and_as_it_was_billed(self):
        cached, billed = report.cents([used(written=1_000_000), used(written=1_000_000)], 1_000_000, SONNET)
        self.assertAlmostEqual(cached, 10 + 400 + 1000)  # a million tokens read, a million written, a million out
        self.assertAlmostEqual(billed, 400 + 400 + 1000)

    def test_a_long_prompt_costs_haiku_more_for_that_request_alone(self):
        short, long = used(fresh=1, reread=99_999), used(fresh=1, reread=100_000)
        self.assertAlmostEqual(report.cents([short, long], 0, HAIKU)[0],
                               (0.10 + 99_999 * 0.01 + 0.50 + 100_000 * 0.05) / 10_000)

    def test_what_it_cannot_price_stops_it(self):
        with self.assertRaisesRegex(SystemExit, "no prices for claude-new-6"):
            report.cents([used()], 0, "claude-new-6")
        with self.assertRaisesRegex(SystemExit, "a run made five-minute ones"):
            report.cents([used(five_minutes=5)], 0, SONNET)


class Case(unittest.TestCase):
    def setUp(self):
        data = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for target, name, value in ((paths, "RESULTS", data / "results"), (paths, "INVALID", data / "_invalid"),
                                    (state, "machine", pretend.machine()),
                                    (report, "TOOLS", {"browserd": Stops(), "pretend": pretend.Tool()})):
            self.enterContext(mock.patch.object(target, name, value))

    def folder(self, version, **config):
        folder = paths.RESULTS / version
        folder.mkdir(parents=True)
        config = {"benchmark": "everyday", "benchmark_version": "V6", "browser_version": version, "model": SONNET,
                  "arm": "browserd", "machine": "Mac", "started": "2026-12-30 20:00:00"} | config
        (folder / "config.json").write_text(json.dumps(config), encoding="utf-8")
        return folder

    def run_of(self, folder, name, results=(), passed=True, gaps=(), ended=True, seconds=30, written=10_000):
        # One request, told in an event for each block of its answer, as claude -p does.
        said = [{"type": "assistant", "message": {"id": "m1", "usage": used(written=written), "content": [block]}}
                for block in ({"type": "text"}, *({"type": "tool_use"} for _ in results))]
        said.append({"type": "user", "message": {"content": [{"type": "tool_result", **each} for each in results]}})
        if ended:
            said.append({"type": "result", "subtype": "success", "num_turns": 2, "duration_ms": seconds * 1000,
                         "total_cost_usd": 0.05, "usage": {
                             "input_tokens": 1, "cache_creation_input_tokens": written, "output_tokens": 100}})
        (folder / (name + ".jsonl")).write_text("\n".join(json.dumps({**event, "_t": 5.0}) for event in said),
                                                encoding="utf-8")
        (folder / (name + ".replay.json")).write_text(json.dumps({"gaps": list(gaps)}), encoding="utf-8")
        (folder / (name + ".grade.json")).write_text(json.dumps(
            {"passed": passed, "share": 1.0 if passed else 0.5, "why": "as told"}), encoding="utf-8")

    def shown(self, *folders):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            report.show(folders)
        return said.getvalue()


class Score(Case):
    def test_a_runs_failed_calls_are_the_marked_ones_and_those_its_tool_calls_failed(self):
        results = [{"is_error": True, "content": "no"}, {"content": "stopped at step 2"}, {"content": "done"}]
        for arm, failed in (("browserd", 2), ("pretend", 1)):
            folder = self.folder(arm, arm=arm)
            self.run_of(folder, "read-01-r1", results)
            [run] = report.score(folder)
            self.assertEqual((run["tool_calls"], run["tool_errors"]), (3, failed))

    def test_a_run_that_timed_out_failed_whatever_it_met_and_took_all_the_time_there_was(self):
        folder = self.folder("a")
        self.run_of(folder, "read-01-r1", passed=True, ended=False)
        [run] = report.score(folder)
        self.assertEqual((run["end"], run["passed"], run["seconds"], run["cents"]),
                         ("timed out", False, state.TIMEOUT, None))
        self.assertIn("no price for 1 that timed out", self.shown(folder))

    def test_the_scores_are_kept_in_the_folder(self):
        folder = self.folder("a")
        self.run_of(folder, "read-01-r2")
        scores = report.score(folder)
        self.assertEqual(json.loads((folder / "scores.json").read_text(encoding="utf-8")), scores)
        self.assertEqual((scores[0]["task"], scores[0]["rep"], scores[0]["seconds"]), ("read-01", 2, 30.0))


class Show(Case):
    def test_folders_of_two_benchmarks_models_or_machines_do_not_compare(self):
        first = self.folder("a")
        for key, other, what in (("benchmark_version", "V5", "versions of the benchmark"), ("model", HAIKU, "models"),
                                 ("machine", "PC", "machines")):
            with self.subTest(key), self.assertRaisesRegex(SystemExit, "of different %s.*\n.*\n.*%s" % (what, other)):
                self.shown(first, self.folder(key, **{key: other}))

    def test_folders_are_summed_up_on_the_runs_that_all_have(self):
        one, two = self.folder("a"), self.folder("b")
        for name in ("read-01-r1", "read-01-r2"):
            self.run_of(one, name)
        self.run_of(two, "read-01-r2", passed=False)
        said = self.shown(one, two)
        self.assertIn("summed up on the 1 runs that every folder has, of their 2 and 1", said)
        self.assertRegex(said, r"1: a +1/1 +100%")
        self.assertRegex(said, r"2: b +0/1 +0%")

    def test_the_summary_comes_again_without_the_runs_that_met_a_missing_page_in_either(self):
        one, two = self.folder("a"), self.folder("b")
        for folder, gapped in ((one, "read-01-r1"), (two, "read-01-r2")):
            for name in ("read-01-r1", "read-01-r2", "read-01-r3"):
                self.run_of(folder, name, gaps=["https://a.test/x"] * 2 if name == gapped else [])
        said = self.shown(one, two)
        self.assertRegex(said, r"(?s)1: a +3/3.*without the 2 runs that in any folder asked .*1: a +1/1.*2: b +1/1")
        self.assertIn("1: a r1 asked for a page its recording lacks, 2x https://a.test/x", said)
        self.assertNotIn("the same without", self.shown(one))

    def test_a_row_has_the_mean_prices_the_whole_bill_and_the_middle_run(self):
        folder, call = self.folder("a"), {"content": "done"}
        self.run_of(folder, "read-01-r1", seconds=90, written=40_000)
        self.run_of(folder, "read-01-r2", [call], seconds=10)
        self.run_of(folder, "read-01-r3", [call] * 6, seconds=20)
        said = self.shown(folder).splitlines()
        [row] = [number for number, line in enumerate(said) if line.startswith("browser ")]
        self.assertEqual(dict(zip(said[row].split()[1:], said[row + 1].split()[2:])), {
            "passed": "3/3", "rate": "100%", "cents": "0.30", "asBilled": "8.10", "billed$": "0.15", "med.s": "20",
            "med.turn": "2", "med.calls": "1", "med.tokIn": "10001", "med.tokOut": "100", "toolErr": "0",
            "noBrowse": "1", "ends": "{'success':"})

    def test_a_folder_and_each_task_show_their_passes_and_the_mean_share_of_the_lines_met(self):
        folder = self.folder("a")
        self.run_of(folder, "read-01-r1")
        for name in ("read-01-r2", "read-02-r1"):
            self.run_of(folder, name, passed=False)  # which meets half of its lines
        said = self.shown(folder)
        self.assertIn("items met 67%, a run's mean share of its task's lines", said)
        self.assertRegex(said, r"(?m)^read-01 +1/2 75% *\nread-02 +0/1 50%")

    def test_two_folders_of_any_tools_get_a_verdict_and_one_or_three_none(self):
        folders = [self.folder("a"), self.folder("b", arm="pretend"), self.folder("c")]
        for folder in folders:
            self.run_of(folder, "read-01-r1")
        self.assertIn("b against a, on the 1 runs of 1 tasks", self.shown(*folders[:2]))
        self.assertNotIn("against", self.shown(folders[0]))
        self.assertNotIn("against", self.shown(*folders))

    def test_a_folder_from_before_v6_is_still_shown(self):
        folder = self.folder("old", arm="everyday-playwright", benchmark_version="V4", commit_title="as it was then")
        self.run_of(folder, "read-01-r1")
        (folder / "read-01-r1.replay.json").unlink()
        config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        (folder / "config.json").write_text(json.dumps({key: config[key] for key in config if key != "machine"}),
                                            encoding="utf-8")
        self.assertRegex(self.shown(folder), r"V4, claude-sonnet-5-6, as it was then(?s:.*)1: old +1/1")

    def test_a_batch_that_is_not_through_says_so_and_what_was_set_aside(self):
        folder = self.folder("a", plan={"read-01": 2}, starts=[])
        self.run_of(folder, "read-01-r1")
        aside = paths.INVALID / "a-read-01-r2-1"
        aside.mkdir(parents=True)
        (aside / "read-01-r2.part").touch()
        (aside / "why.txt").write_text("cut off: the lid", encoding="utf-8")
        said = self.shown(folder)
        self.assertIn("UNFINISHED: " + state.summary(folder), said)
        self.assertIn("1 run set aside, in %s" % paths.INVALID, said)

    def test_a_run_without_a_verdict_is_left_out_of_the_passes(self):
        folder = self.folder("a")
        for name in ("read-01-r1", "read-01-r2"):
            self.run_of(folder, name)
        (folder / "read-01-r2.grade.json").unlink()
        said = self.shown(folder)
        self.assertRegex(said, r"1: a +1/1 ")
        self.assertIn("not graded 1, left out of passed and items met", said)
