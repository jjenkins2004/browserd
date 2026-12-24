#!/usr/bin/env python3
"""Grade the everyday runs in a results folder: each run without a verdict gets one, <run>.grade.json beside its
transcript, which the suite's score reads.

    python bench/tools/judge.py <folder> [--model M] [--jobs N]

The run's task grades it, on the lines it declares (Task.grade in ../suites/everyday/task.py). A run whose replay
reported errors is void, and gets no verdict however often it is judged: the replay failed, not the agent. Set
it aside (../README.md, "The stops"). One whose grading fails gets none either, and the next judge.py
tries it again. A verdict holds:

    items    one for each line: {"kind", "text", "sources", "met", "why"}, and for a fact its "right" values and the
             "quotes" of the reply that the model relied on, unless it had no right value
    share    the share of them met
    passed   whether all are
    why      the unmet ones, by number, with each one's why; or "every item met"
    model    the model that read the reply, null when none was asked
"""
import argparse
import concurrent.futures
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # bench/, for the imports below
import paths  # noqa: E402
import run  # noqa: E402, F401: it puts the repo on the import path, which the suite needs
from suites import everyday  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--model", default="claude-opus-5-6")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    tasks = everyday.load()
    todo = [path for path in sorted((paths.RESULTS / args.folder).glob("*.jsonl"))
            if not everyday.grade_file(path).exists()]

    def one(path):
        try:
            found = tasks[path.stem.rsplit("-r", 1)[0]].grade(path, args.model)
            everyday.grade_file(path).write_text(json.dumps(found, indent=2), encoding="utf-8")
        except Exception as exc:  # a line reads real sites' pages, and one that fails must not stop the others
            return "%s: not graded (%s: %s)" % (path.stem, type(exc).__name__, exc)
        return "%s: %.0f%% of items met, %s" % (path.stem, 100 * found["share"], found["why"])

    print("%d runs to grade" % len(todo), flush=True)
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for line in pool.map(one, todo):
            print(line, flush=True)


if __name__ == "__main__":
    main()
