#!/usr/bin/env python3
"""Paired comparison of one results folder against others, per task: wins, losses, exact two-sided sign test. key is
the scores.json field compared, passed unless named (lenient on MCP-Universe, whose runs without one are left out).

    python bench/tools/paired.py [--key lenient] <folder> <folder> [more folders...]
Reads each folder's scores.json (run report.py first).
"""
import collections
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # bench/, for paths
import paths  # noqa: E402


def sign_p(wins, losses):
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


given = sys.argv[1:]
key = "passed"
if given[:1] == ["--key"]:
    key, given = given[1], given[2:]
rates = []
for folder in given:
    rate = collections.defaultdict(list)
    for r in json.loads((paths.RESULTS / folder / "scores.json").read_text()):
        if r.get(key) is not None:
            rate[r["task"]].append(r[key])
    rates.append({task: sum(got) / len(got) for task, got in rate.items()})
mine = rates[0]
for folder, theirs in zip(given[1:], rates[1:]):
    both = sorted(mine.keys() & theirs.keys())
    won, lost = [t for t in both if mine[t] > theirs[t]], [t for t in both if mine[t] < theirs[t]]
    print("%s vs %s (%d tasks): better on %2d, worse on %2d, sign test p=%.3f" % (
        given[0], folder, len(both), len(won), len(lost), sign_p(len(won), len(lost))))
    print("   better:", ", ".join(won))
    print("   worse: ", ", ".join(lost))
