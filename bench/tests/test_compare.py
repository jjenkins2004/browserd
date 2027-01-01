import typing
import unittest

import compare


def config(version, **more):
    return {"browser_version": version, "pins": {"claude_code": "2.1.352"}, **more}


# cents is one number for all tasks, or a list with one for each.
def runs(tasks=12, cents: typing.Any = 10.0, seconds=60.0, ended=0, reps=1, **more):
    return [{"task": "task-%02d" % task, "rep": rep, "cents": cents[task] if isinstance(cents, list) else cents,
             "seconds": seconds, "ended": ended, "passed": True, **more}
            for task in range(tasks) for rep in range(1, reps + 1)]


class Verdict(unittest.TestCase):
    def verdict(self, before, after, **more):
        return "\n".join(compare.verdict([config("old", **more), config("new", **more)], [before, after]))

    def test_a_change_that_every_task_shows_is_called_in_both_measures(self):
        after = runs(reps=2, seconds=90.0)
        for run in after:
            run["cents"] = 10.0 if run["rep"] == 1 else 6.0
        said = self.verdict(runs(reps=2), after)
        self.assertIn("new against old, on the 24 runs of 12 tasks that both have", said)
        self.assertIn("CHEAPER by about 20% (95% range -20% to -20%), in 12 of 12 tasks.", said)
        self.assertIn("SLOWER by about 50% (95% range +50% to +50%), in 12 of 12 tasks.", said)

    def test_a_change_whose_range_holds_none_is_not_called(self):
        said = self.verdict(runs(), runs(cents=[8.0, 12.0] * 6))
        self.assertIn("NO CLEAR CHANGE in cost: -2% (95% range", said)
        self.assertIn("lower in 6 of 12 tasks. Luck alone can do this.", said)

    def test_a_quick_batch_calls_only_what_is_past_its_own_limits(self):
        said = self.verdict(runs(), runs(cents=9.2, seconds=50.0), quick=True)
        self.assertIn("NO CLEAR CHANGE in cost: -8%, lower in 12 of 12 tasks. Luck alone can do this, and a real "
                      "change of up to about 14% can hide here.", said)
        self.assertIn("FASTER by about 17%, in 12 of 12 tasks. Trust the direction; the size can be off by 14 points.",
                      said)

    def test_a_quick_change_that_a_few_tasks_make_alone_is_not_called(self):
        said = self.verdict(runs(), runs(cents=[2.0] * 4 + [10.5] * 8), quick=True)
        self.assertIn("NO CLEAR CHANGE in cost: -40%, but too few tasks agree: lower in 4 of 12, higher in 8.", said)

    def test_fewer_tasks_than_ten_are_not_judged(self):
        said = self.verdict(runs(tasks=9), runs(tasks=9, cents=1.0))
        self.assertIn("NOT JUDGED in cost: only 9 tasks to compare, and it takes 10", said)

    def test_batches_hours_apart_are_judged_in_cost_and_not_in_time(self):
        said = self.verdict(runs(), runs(cents=8.0, seconds=30.0, ended=7200))
        self.assertIn("CHEAPER", said)
        self.assertIn("NOT JUDGED in time: the two ran 2.0 hours apart", said)
        self.assertNotIn("FASTER", said)

    def test_batches_of_two_versions_of_claude_code_are_not_judged(self):
        old = {**config("old"), "pins": {"claude_code": "2.1.285"}}
        self.assertEqual(compare.verdict([old, config("new")], [runs(), runs()]), [
            "NOT JUDGED: the runs are not known to be of one version of Claude Code: 2.1.285 and 2.1.352"])

    def test_only_the_runs_that_both_have_count(self):
        self.assertIn("on the 11 runs of 11 tasks", self.verdict(runs(), runs()[1:]))
        self.assertEqual(self.verdict(runs(tasks=1), runs(tasks=2)[1:]),
                         "NOT JUDGED: the two folders have no run in common")

    def test_a_run_that_timed_out_has_no_price_and_its_pair_is_left_out_of_the_cost(self):
        after = runs(reps=2)
        after[0].update(cents=None, seconds=900.0, passed=False)
        said = self.verdict(runs(reps=2), after)
        self.assertIn("NO CLEAR CHANGE in cost: +0%", said)
        self.assertIn("CHECK: task-00 failed in 1 of 2 runs, and in 0 with old.", said)
        self.assertIn("Passed: 23 of 24 runs, and 24 with old.", said)

    def test_runs_without_a_grade_are_named(self):
        self.assertIn("NOT GRADED: task-00-r1", self.verdict(runs(), runs(tasks=1, passed=None) + runs()[1:]))
