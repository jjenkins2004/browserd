import contextlib
import io
import json
import time
from datetime import datetime
from unittest import mock

import export
import state
from harness.tool import Step
from tests import pretend, test_report

NOON = time.mktime(time.strptime("2026-12-31 12:00:00", state.CLOCK))


class Tool(pretend.Tool):
    def __init__(self, *inside):
        super().__init__()
        self.inside = inside

    def steps(self, name, given, text, error):
        return [*super().steps(name, given, text, error), *self.inside]


# What a run's transcript holds, by seconds after the run's start: (1, {block}) the model made, (2, None, {result}).
def transcript(*events, seconds=10, ended=NOON, timed_out=False):
    def at(after):
        return datetime.fromtimestamp(ended - seconds + after).astimezone().isoformat()
    lines: list[dict] = [{"type": "system", "written_at": at(0)}]
    for after, made, *result in events:
        lines.append({"timestamp": at(after), **({"type": "user", "message": {"content": [
            {"type": "tool_result", **result[0]}]}} if result else {
                "type": "assistant", "thinking_duration_ms": 1000 * made.get("took", 0), "message": {
                    "id": made.get("request", "m1"), "usage": test_report.used(2, 1000, 500), "content": [made]}})})
    if not timed_out:
        lines.append({"type": "result", "subtype": "success", "num_turns": 2, "duration_ms": 1000 * seconds,
                      "usage": {"output_tokens": 100}})
    return "\n".join(json.dumps({**line, "_t": ended}) for line in lines)


def call(name, id="c1", request="m1", **given):
    return {"type": "tool_use", "name": "mcp__pretend__" + name, "id": id, "input": given, "request": request}


def start(at="11:00", commit="aaa"):
    return {"time": "2026-12-31 %s:00" % at, "commit": commit, "chrome": "159", "pid": 1, "born": "1"}


SAID = (1, {"type": "text", "text": "SECRET"})


class Export(test_report.Case):
    def setUp(self):
        super().setUp()
        self.tool = Tool()
        for name, value in (("OUT", export.paths.RESULTS.parent / "out"),
                            ("TOOLS", {"browserd": self.tool, "pretend": self.tool})):
            self.enterContext(mock.patch.object(export, name, value))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def batch(self, name, *runs, task="shop-filter-04", met=(True, True), gaps=(), **config):
        runs = runs or (transcript(SAID),)
        folder = self.folder(name, **{
            "arm": "pretend", "browser_version": "pretend-1", "started": "2026-12-31 11:00:00",
            "pins": {"claude_code": "2.1.358"}, "plan": {task: len(runs)},
            "starts": [start()]} | config)
        for number, text in enumerate(runs, 1):
            path = folder / ("%s-r%d.jsonl" % (task, number))
            path.write_text(text, encoding="utf-8")
            path.with_suffix(".replay.json").write_text(json.dumps({"gaps": gaps}), encoding="utf-8")
            path.with_suffix(".grade.json").write_text(json.dumps({
                "passed": all(met), "share": 1, "why": "SECRET",
                "items": [{"text": "Line %d" % place, "met": is_met, "why": "SECRET"}
                          for place, is_met in enumerate(met)]}), encoding="utf-8")
        return folder

    def made(self, *folders):
        export.write(folders)
        [out] = export.OUT.iterdir()
        return [(out / name).read_text(encoding="utf-8") for name in ("results.json", "write-up.md")]

    def run_of(self, *events, **given):
        [run] = json.loads(self.made(self.batch("batch", transcript(*events, **given)))[0])["runs"]
        return run

    def test_a_run_is_told_request_by_request_with_when_each_thing_began_and_how_long_it_took(self):
        self.tool.inside = Step("look", "", 0.4), Step("many", ended="not run")
        run = self.run_of(
            (3, {"type": "thinking", "took": 1.5}), (3.5, call("open", url="https://www.walmart.com/ip/1")),
            (5, None, {"tool_use_id": "c1", "content": "opened"}), (9, {"type": "text", "request": "m2"}))
        self.assertEqual(run["requests"], [
            [2, 1000, 500, ["think", 1.5, 1.5], ["open@walmart.com", 3.5, 1.5, [["look", 0.4], "many!not run"]]],
            [2, 1000, 500, ["say", 9]]])

    def test_a_run_has_its_result_cost_and_the_lines_it_missed(self):
        text, _ = self.made(self.batch("batch", transcript(SAID), met=(True, False), gaps=["https://shop.com"]))
        top = json.loads(text)
        [run] = top["runs"]
        del run["requests"]
        self.assertEqual(run, {
            "run": "shop-filter-04-r1", "model": test_report.SONNET, "result": "failed", "missed": [1],
            "start": datetime.fromtimestamp(NOON - 10).astimezone().isoformat(" "), "seconds": 10,
            "cents": 0.5054, "out": 100, "missing_pages": 1})
        self.assertEqual(top["tasks"], {"shop-filter-04": ["Line 0", "Line 1"]})

    def test_the_data_says_what_ran_on_what_and_at_which_prices(self):
        top = json.loads(self.made(self.batch("sonnet"), self.batch("haiku", model=test_report.HAIKU))[0])
        self.assertEqual([top[key] for key in ("benchmark", "tool", "machine", "claude_code")],
                         ["everyday V6", "pretend-1", "Mac", "2.1.358"])
        kinds = "uncached", "written to the cache", "read from the cache", "out"
        starts = [{"time": "2026-12-31 11:00:00", "benchmark_commit": "aaa", "chrome": "159"}]
        self.assertEqual(top["models"], {
            test_report.SONNET: {"batch": "sonnet", "starts": starts,
                                 "dollars_a_million_tokens": dict(zip(kinds, (2, 4, 0.1, 10)))},
            test_report.HAIKU: {"batch": "haiku", "starts": starts,
                                "dollars_a_million_tokens": dict(zip(kinds, (0.1, 0.2, 0.01, 0.5))),
                                "in_a_request_over_100000_tokens": dict(zip(kinds, (0.5, 1, 0.05, 2.5)))}})

    def test_no_word_of_an_agent_or_a_page_gets_into_either_file(self):
        self.tool.inside = (Step("SECRET", "https://SECRET.com/"),)
        for text in self.made(self.batch("batch", transcript(
                SAID, (2, call("SECRET", url="https://SECRET.com/", text="SECRET")),
                (3, None, {"tool_use_id": "c1", "content": "SECRET", "is_error": True})), gaps=["https://SECRET.com"])):
            self.assertNotIn("SECRET", text)
            self.assertEqual("unlisted@elsewhere!failed" in text, text.startswith("{"))

    def test_an_address_is_told_by_the_tasks_site_it_is_on(self):
        for url, told in (("https://www.walmart.com/ip/1", "@walmart.com"), ("walmart.com", "@walmart.com"),
                          ("http://shop.walmart.com:80", "@walmart.com"), ("https://notwalmart.com/", "@elsewhere"),
                          ("https://walmart.com.evil.net/", "@elsewhere"), ("file:///C:/tmp/a.pdf", "@elsewhere"),
                          ("https://www.google.com/maps/place", "@google.com/maps"), ("", "")):
            self.assertEqual(export.site(url, ["walmart.com", "google.com/maps"]), told, url)

    def test_the_tools_get_the_seconds_in_which_the_model_wrote_nothing(self):
        for made, seconds in (([["think", 1, 2], ["say", 4]], 0), ([["look", 2, 3], ["look", 4, 3]], 3),
                              ([["look", 2, 3], ["say", 6]], 0), ([["look", 4, None]], 6)):
            self.assertEqual(export.waited({"seconds": 10, "requests": [[2, 0, 0, *made]]}), seconds, made)

    def test_a_timed_out_run_has_no_cost_rather_than_none_spent(self):
        text, page = self.made(self.batch("batch", transcript((15, call("look")), timed_out=True, seconds=900)))
        [run] = json.loads(text)["runs"]
        self.assertEqual([run[key] for key in ("result", "seconds", "cents", "out")], ["timed out", 900, None, None])
        self.assertEqual(run["requests"][0][3], ["look!no answer", 15, None])
        self.assertIn("**✗ 900s\xa0·\xa0cost unknown**<br><sub>agent 15\xa0·\xa0tools 885</sub>", page)
        self.assertIn("| Sonnet 5.6 | shop-filter-04-r1 | 2 of 2, timed out |", page)

    def test_the_write_up_has_each_models_batch_and_each_run(self):
        early = transcript(SAID, ended=NOON - 9000)
        late = transcript((2, call("look")), (6, None, {"tool_use_id": "c1"}))
        _, page = self.made(self.batch("sonnet", early, late, starts=[
            start("09:00"), start("10:00"), start("11:30", "bbb")]),
                            self.batch("haiku", model=test_report.HAIKU, met=(True, False)))
        self.assertIn("# pretend-1, benchmark V6, 2026-12-31\n", page)
        self.assertIn("| Sonnet 5.6 | 09:00 to 09:30, 11:30 to 12:00 | `aaa`, `bbb` | 2 of 2 | $0.01 |\n"
                      "| Haiku 5.5 | 11:00 to 12:00 | `aaa` | 0 of 1 | $0.00 |\n", page)
        self.assertIn("| Haiku 5.5 | shop-filter-04-r1 | 1 of 2 |\n", page)
        self.assertIn("### Sonnet 5.6\n\n| Task | Run 1 | Run 2 |\n| --- | --: | --: |\n"
                      "| shop-filter-04 | 10s\xa0·\xa00.51¢<br><sub>agent 10\xa0·\xa0tools 0</sub> "
                      "| 10s\xa0·\xa00.51¢<br><sub>agent 6\xa0·\xa0tools 4</sub> |\n", page)

    def test_the_write_up_counts_the_tasks_and_their_lines_and_names_those_never_run(self):
        recorded = self.batch("sonnet", met=(True,) * 5)
        again = export.paths.INVALID / "sonnet-shop-filter-04-r1-123"
        again.mkdir(parents=True)
        (again / "shop-filter-04-r1.jsonl").touch()
        (again / "why.txt").write_text("its replay failed", encoding="utf-8")
        live = self.batch("haiku", task="calendar-02", model=test_report.HAIKU)
        with mock.patch.object(export.everyday, "TASKS", ["calendar-02", "email-03", "shop-filter-04"]):
            _, page = self.made(recorded, live)
        self.assertIn("1 tasks ran on a saved copy of their sites and 1 in the real apps", page)
        self.assertIn("It never ran `email-03`. Runs set aside and done again: 1.", page)
        self.assertIn("A task has 2 to 5 lines", page)

    def test_batches_that_make_no_whole_folder_make_none(self):
        whole, ungraded = self.batch("whole"), self.batch("ungraded", model=test_report.HAIKU)
        (ungraded / "shop-filter-04-r1.grade.json").unlink()
        for why, folders in (
                ("shop-filter-04-r1 of ungraded is not graded", [whole, ungraded]),
                ("is not finished", [self.batch("cut", plan={"shop-filter-04": 2})]),
                ("one model", [whole, self.batch("again")]),
                ("one tool at one version", [whole, self.batch("other", browser_version="pretend-2")]),
                ("one version of the benchmark", [whole, self.batch("older", benchmark_version="V5")]),
                ("one machine", [whole, self.batch("mac", machine="PC")]),
                ("one Claude Code", [whole, self.batch("newer", pins={"claude_code": "2.2.0"})])):
            with self.subTest(why), self.assertRaisesRegex(SystemExit, why):
                export.write(folders)
        self.assertFalse(export.OUT.exists())

    def test_results_are_never_written_over(self):
        folder = self.batch("batch", arm="browserd", browser_version="abc1234")
        self.made(folder)
        with self.assertRaisesRegex(FileExistsError, "2026-12-31_V6_browserd-abc1234"):
            export.write([folder])
