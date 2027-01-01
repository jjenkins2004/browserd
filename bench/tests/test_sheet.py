import contextlib
import csv
import io
import json
import time
from unittest import mock

import sheet
import state
from tests import test_report

NOON = time.mktime(time.strptime("2026-12-31 12:00:00", state.CLOCK))


class Sheet(test_report.Case):
    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.object(sheet, "SHEETS", sheet.paths.RESULTS.parent / "sheets"))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def batch(self, version, runs, **config):
        folder = self.folder(version, **{
            "started": "2026-12-31 11:59:00", "plan": {"email-03": len(runs)}, "pins": {"claude_code": "2.1.358"},
            "starts": [{"time": "2026-12-31 11:59:00", "commit": "aaa", "chrome": "159", "pid": 1, "born": "1"}],
        } | config)
        for number, run in enumerate(runs, 1):
            self.run_of(folder, "email-03-r%d" % number, **run)
            lines = [{"met": True}, {"met": run.get("passed", True)}]
            verdict = {"passed": run.get("passed", True), "share": 1, "why": "said SECRET", "items": lines}
            (folder / ("email-03-r%d.grade.json" % number)).write_text(json.dumps(verdict), encoding="utf-8")
        return folder

    def made(self, *folders, **given):
        sheet.write(folders, **given)
        [page], [table] = (list(sheet.SHEETS.glob("*" + end)) for end in (".md", ".csv"))
        with table.open(encoding="utf-8") as opened:
            return page.read_text(encoding="utf-8"), list(csv.DictReader(opened))

    def test_the_page_sets_tools_against_models_and_the_table_has_every_run(self):
        ours = self.batch("abc1234", [{"seconds": 10}, {"seconds": 30, "passed": False}])
        theirs = self.batch("pretend-1.0", [{"seconds": 50}], arm="pretend", model=test_report.HAIKU)
        page, runs = self.made(ours, theirs)
        self.assertIn("# Benchmark V6, 2026-12-31\n", page)
        self.assertRegex(page, r"\| browserd abc1234 \| 1/2 \| \d\.\d\d \| 20 \| – \| – \| – \|\n"
                               r"\| pretend-1.0 \| – \| – \| – \| 1/1 \| \d\.\d\d \| 50 \|")
        self.assertEqual([(run["tool"], run["rep"], run["result"], run["lines_met"], run["lines"]) for run in runs], [
            ("browserd abc1234", "1", "passed", "2", "2"), ("browserd abc1234", "2", "failed", "1", "2"),
            ("pretend-1.0", "1", "passed", "2", "2")])

    def test_no_text_of_a_run_gets_into_it(self):
        folder = self.batch("abc1234", [{"gaps": ["https://SECRET.example/"], "results": [{"content": "SECRET"}]}])
        page, [run] = self.made(folder)
        self.assertEqual(run["missing_pages"], "1")
        self.assertNotIn("SECRET", page + str(run))

    def test_a_timed_out_run_has_no_cost_and_no_tokens_rather_than_none_spent(self):
        page, [run] = self.made(self.batch("abc1234", [{"ended": False, "passed": False}]))
        self.assertEqual([run[name] for name in ("result", "seconds", "cents", "turns", "tokens_in", "tokens_out")],
                         ["timed out", "900", "", "", "", ""])
        self.assertIn("| browserd abc1234 | 0/1 | – | 900 |", page)

    def test_a_tool_never_ran_only_what_none_of_its_batches_ran(self):
        every = dict.fromkeys(sheet.everyday.TASKS, 1)
        all_but_one = {task: 1 for task in every if task != "calendar-02"}
        for one, other, said in ((every, {"email-03": 1}, ""), ({"email-03": 1}, every, ""),
                                 (all_but_one, all_but_one, "; never ran `calendar-02`")):
            with self.subTest(said), mock.patch.object(state, "left", return_value=[]):
                folders = [self.batch("abc1234-%d-%s" % (len(one), model), [{}], plan=plan, model=model,
                                      browser_version="abc1234") for plan, model in (
                    (one, test_report.SONNET), (other, test_report.HAIKU))]
                sheet.write(folders, "%d" % len(one))
            page = (sheet.SHEETS / ("2026-12-31_V6_%d.md" % len(one))).read_text(encoding="utf-8")
            self.assertIn("  - browserd abc1234: TO WRITE%s\n" % said, page)

    def test_each_start_of_a_batch_is_told_with_the_runs_it_did(self):
        folder = self.batch("abc1234", [{}, {}, {}], starts=[
            {"time": "2026-12-31 %s:00" % at, "commit": commit, "chrome": "159", "pid": 1, "born": "1"}
            for at, commit in (("11:59", "aaa"), ("12:30", "bbb"))])
        for number, late in ((1, 0), (2, 0), (3, 3600)):
            path = folder / ("email-03-r%d.jsonl" % number)
            path.write_text(path.read_text(encoding="utf-8").replace('"_t": 5.0', '"_t": %f' % (NOON + late)),
                            encoding="utf-8")
        page, _ = self.made(folder)
        self.assertIn("| 2026-12-31 11:59:00 | aaa | 2 |", page)
        self.assertIn("| 2026-12-31 12:30:00 | bbb | 1 |", page)

    def test_what_makes_no_whole_sheet_writes_none(self):
        whole, ungraded = self.batch("abc1234", [{}]), self.batch("bcd2345", [{}])
        (ungraded / "email-03-r1.grade.json").unlink()
        for why, folders in (
                ("bcd2345 is not graded", [whole, ungraded]),
                ("is not finished", [self.batch("cde3456", [{}], plan={"email-03": 2})]),
                ("one version of the benchmark, .* V5 and V6", [whole, self.batch(
                    "def4567", [{}], benchmark_version="V5")]),
                ("one Claude Code", [whole, self.batch("efa5678", [{}], pins={"claude_code": "2.2.0"})])):
            with self.assertRaisesRegex(SystemExit, why):
                sheet.write(folders)
        self.assertFalse(sheet.SHEETS.exists())

    def test_a_sheet_is_never_written_over(self):
        folder = self.batch("abc1234", [{}])
        page, _ = self.made(folder)
        with self.assertRaisesRegex(SystemExit, "2026-12-31_V6 is there already"):
            sheet.write([folder])
        sheet.write([folder], "again")
        self.assertEqual(sorted(path.name for path in sheet.SHEETS.iterdir()), [
            "2026-12-31_V6.csv", "2026-12-31_V6.md", "2026-12-31_V6_again.csv", "2026-12-31_V6_again.md"])
