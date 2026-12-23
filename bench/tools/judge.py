#!/usr/bin/env python3
"""Grade an everyday experiment's runs: each run without a verdict gets one as <token>.json in the suite's RECORDS,
which the suite's score reads.

    python bench/tools/judge.py <exp> [--model M] [--jobs N]

The run's task grades it, on the lines it declares (Task.grade in ../suites/everyday/task.py). A run whose replay
reported errors is void, and gets no verdict however often it is judged: the replay failed, not the agent. To run
it again, set it aside (../README.md, "The stops"). One whose grading fails gets none either, and the next judge.py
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
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # bench/, for the imports below
import paths  # noqa: E402
import run  # noqa: E402


def selects_all(commit):
    """Whether Meta+A selects what a box holds on browserd at commit, by the test of it there: no transcript shows it.
    Raises RuntimeError when git has no such commit."""
    found = subprocess.run(["git", "-C", str(paths.ROOT), "grep", "-qF", "Meta+A selects what a box holds", commit,
                            "--", "tests"], capture_output=True, text=True)
    if found.returncode > 1:
        raise RuntimeError(found.stderr.strip())
    return found.returncode == 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("exp")
    parser.add_argument("--model", default="claude-sonnet-5-6")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    exp = paths.RESULTS / args.exp
    config = json.loads((exp / "config.json").read_text(encoding="utf-8"))
    suite = run.SUITES[config["suite"]]
    meta_a = {side: selects_all(commit) for side, commit in config.get("commits", {}).items()}
    tasks = suite.load()
    suite.RECORDS.mkdir(parents=True, exist_ok=True)
    todo = []
    for path in sorted(exp.glob("*/*.jsonl")):
        name, rep = path.stem.rsplit("-r", 1)
        run_token = run.token(exp.name, path.parent.name, name, int(rep))
        if not (suite.RECORDS / (run_token + ".json")).exists():
            todo.append((path, name, run_token))

    def one(path, name, run_token):
        label = "%s/%s" % (path.parent.name, path.stem)
        try:
            found = tasks[name].grade(path.read_text(encoding="utf-8", errors="replace"), run_token,
                                      # No commits: taken as a build without it.
                                      meta_a[path.parent.name] if meta_a else False, args.model)
            (suite.RECORDS / (run_token + ".json")).write_text(json.dumps(found, indent=2), encoding="utf-8")
        except Exception as exc:  # a line reads real sites' pages, and one that fails must not stop the others
            return "%s: not graded (%s: %s)" % (label, type(exc).__name__, exc)
        return "%s: %.0f%% of items met, %s" % (label, 100 * found["share"], found["why"])

    print("%d runs to grade" % len(todo), flush=True)
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for line in pool.map(lambda item: one(*item), todo):
            print(line, flush=True)


if __name__ == "__main__":
    main()
