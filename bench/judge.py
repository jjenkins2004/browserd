#!/usr/bin/env python3
"""Grade the everyday runs in a results folder: each run without a verdict gets one, <run>.grade.json beside its
transcript, which the suite's score reads.

    python bench/judge.py <folder> [--model M] [--jobs N] [--follow]

The run's task grades it, on the lines it declares (Task.grade in suites/everyday/task.py). A run whose replay
reported errors is void, and gets no verdict however often it is judged: the replay failed, not the agent. One whose
grading fails gets none either, and the next judge.py tries it again. With --follow it grades each run as it lands, one
at a time and each once, until it is killed: measure.py has it beside the runs and, once they are done, grades what it
left. A verdict holds:

    items    one for each line: {"kind", "text", "sources", "met", "why"}, and for a fact its "right" values and the
             "quotes" of the reply that the model relied on, unless it had no right value
    share    the share of them met
    passed   whether all are
    why      the unmet ones, by number, with each one's why; or "every item met"
    model    the model that read the reply, null when none was asked
"""
import argparse
import concurrent.futures
import time

import paths
import state
from suites import everyday

MODEL = "claude-opus-5-6"
JOBS = 4


def ungraded(folder):
    return [path for path in sorted(folder.glob("*.jsonl")) if state.verdict(folder, path.stem) is None]


def _one(path, model):
    try:
        found = everyday.load()[path.stem.rsplit("-r", 1)[0]].grade(path, model)
        state.save(everyday.grade_file(path), found)
    except Exception as exc:  # a line reads real sites' pages, and one that fails must not stop the others
        return "%s: not graded (%s: %s)" % (path.stem, type(exc).__name__, exc)
    return "%s: %.0f%% of items met, %s" % (path.stem, 100 * found["share"], found["why"])


def grade(folder, model=MODEL, jobs=JOBS):
    todo = ungraded(folder)
    print("%d runs to grade" % len(todo), flush=True)
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        for line in pool.map(_one, todo, [model] * len(todo)):
            print(line, flush=True)
    return [path.stem for path in ungraded(folder)]


def follow(folder, model=MODEL):
    tried = set()
    while True:
        for path in ungraded(folder):
            if path not in tried:
                tried.add(path)
                print(_one(path, model), flush=True)
        time.sleep(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--jobs", type=int, default=JOBS)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    if args.follow:
        follow(paths.RESULTS / args.folder, args.model)
    if left := grade(paths.RESULTS / args.folder, args.model, args.jobs):
        print("still without a verdict: " + ", ".join(left))


if __name__ == "__main__":
    main()
