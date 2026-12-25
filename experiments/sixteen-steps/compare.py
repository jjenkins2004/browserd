"""What changed from one batch of the everyday benchmark to another, a row a measure:
python3 compare.py <results folder A> <results folder B>"""
import argparse
import itertools
import random
import statistics
import sys

import transcripts

DOLLARS_A_MILLION = {"input_tokens": 2, "cache_creation_input_tokens": 4, "cache_read_input_tokens": 0.2,
                     "output_tokens": 10}
RESAMPLES = 4000


def cents(run, *kinds):
    return sum(run.result["usage"][kind] * DOLLARS_A_MILLION[kind] for kind in kinds) / 10_000


def times_sent(run, tool):
    return sum(step.sent["tool"] == tool for step in run.steps)


def times_pressed(run, way):
    return sum(step.press == way for step in run.steps)


MEASURES = {
    "passed, % of runs": lambda run: 100 * run.passed,
    "seconds": lambda run: run.result["duration_ms"] / 1000,
    "cents": lambda run: 100 * run.result["total_cost_usd"],
    "  read for the first time": lambda run: cents(run, "input_tokens", "cache_creation_input_tokens"),
    "  read again": lambda run: cents(run, "cache_read_input_tokens"),
    "  written": lambda run: cents(run, "output_tokens"),
    "model replies": lambda run: run.replies,
    "snapshots": lambda run: times_sent(run, "take_snapshot"),
    "used a script, % of runs": lambda run: 100 * (times_sent(run, "evaluate_script") > 0),
    "clicks by name": lambda run: times_pressed(run, "by name"),
    "clicks by uid": lambda run: times_pressed(run, "by uid"),
    "presses at a point": lambda run: times_pressed(run, "at a point"),
    "output tokens": lambda run: run.result["usage"]["output_tokens"],
}


def by_task(batch, measure):
    values = {}
    for run in batch:
        values.setdefault(run.task, []).append(measure(run))
    return values


def every_split(before, after):
    runs = before + after
    return [(sum(runs) - sum(chosen)) / len(after) - sum(chosen) / len(before)
            for chosen in itertools.combinations(runs, len(before))]


def likely_range(changes):
    resampled = [statistics.fmean(random.choices(changes, k=len(changes))) for _ in range(RESAMPLES)]
    low, *_, high = statistics.quantiles(resampled, n=40)
    return low, high


def p_value(before, after, change):
    splits = [every_split(before[task], after[task]) for task in before]
    as_far = sum(abs(statistics.fmean(map(random.choice, splits))) >= abs(change) - 1e-9 for _ in range(RESAMPLES))
    return (as_far + 1) / (RESAMPLES + 1)


def row(before, after):
    random.seed(1)
    changes = [statistics.fmean(after[task]) - statistics.fmean(before[task]) for task in before]
    change = statistics.fmean(changes)
    return (statistics.fmean(map(statistics.fmean, before.values())),
            statistics.fmean(map(statistics.fmean, after.values())), change, *likely_range(changes),
            p_value(before, after, change), sum(each < 0 for each in changes), len(changes))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs=2, metavar="folder")
    folders = parser.parse_args().folders
    a, b = map(transcripts.read_batch, folders)
    if {run.task for run in a} != {run.task for run in b}:
        sys.exit("the two batches ran different tasks")
    for letter, folder, batch in zip("AB", folders, (a, b)):
        print("%s  %s: %d of %d passed" % (letter, folder, sum(run.passed for run in batch), len(batch)))
    print("\n%-26s %9s %9s %9s  %-20s %7s  %s" % ("mean of a run", "A", "B", "change", "95% range", "p", "fell in"))
    for name, measure in MEASURES.items():
        print("%-26s %9.2f %9.2f %+9.2f  %+9.2f %+9.2f  %7.4f  %d of %d tasks" % (
            name, *row(by_task(a, measure), by_task(b, measure))))
    medians = [statistics.median(map(MEASURES["seconds"], batch)) for batch in (a, b)]
    print("%-26s %9.2f %9.2f" % ("seconds, median run", *medians))


if __name__ == "__main__":
    main()
