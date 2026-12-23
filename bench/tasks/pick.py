"""Draw everyday's tasks from the pool by selection.md's rules, over the tags tag.py wrote to tags.json.

    python bench/tasks/pick.py curve   for each count from 23, the lines still short of one task and of their target
    python bench/tasks/pick.py <n>     the pick at n tasks: each category's share and picks, then the hits per line

Each output also gives the gap: half the summed absolute differences between each category's share of the pick and
its share of categories.md's flows.
"""
import json
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20261217
tags = {i: set(lines) for i, lines in json.loads((HERE / "tags.json").read_text(encoding="utf-8")).items()}
flows = {flow["id"]: flow for path in sorted((HERE / "flows").glob("*.json"))
         for flow in json.loads(path.read_text(encoding="utf-8")) if flow["id"] in tags}
WEIGHT = {}  # {category: its flow count in categories.md's table}
for row in (HERE / "categories.md").read_text(encoding="utf-8").splitlines():
    match = re.match(r"\| \d+ \| (\S+) \|.*\| (\d+) \|$", row)
    if match:
        WEIGHT[match.group(1)] = int(match.group(2))
TOTAL = sum(WEIGHT.values())
LINES = sorted({line for lines in tags.values() for line in lines})
AVAIL = {line: sum(1 for lines in tags.values() if line in lines) for line in LINES}  # {line: how many flows hit it}
CATS = {}  # {category: its flows}
for i in flows:
    CATS.setdefault(flows[i]["category"], []).append(i)
# docs.google.com, Gmail, LinkedIn, YouTube and Amazon (../coverage.md, section 1)
TOP_SITES = [r"docs\.google\.com", r"mail\.google\.com", r"linkedin\.com", r"youtube\.com", r"amazon\.com"]


def target(line):
    return min(2, AVAIL[line])


def on(i, site):
    return re.search(site, " ".join(flows[i]["sites"]) + flows[i]["start"])


def pick(n):
    """The pick at n tasks: (its flow ids in pick order, {line: how many of them hit it}, the gap, {category: how many
    of them are in it}), or None when the categories' quotas add up to more than n or their caps leave fewer than n
    flows."""
    rng = random.Random(SEED)
    share = {c: w * n / TOTAL for c, w in WEIGHT.items()}
    quota = {c: min(max(1, int(s)), len(CATS[c])) for c, s in share.items()}
    cap = {c: min(quota[c] + 1, len(CATS[c])) for c in share}
    if sum(quota.values()) > n:
        return None
    chosen, taken = [], {c: 0 for c in share}
    hits = {line: 0 for line in LINES}

    def gain(i):
        # a line short of its target adds 1/N, N = the flows that hit it and could still be picked
        open_ = [j for j in flows if j not in chosen and taken[flows[j]["category"]] < cap[flows[j]["category"]]]
        return sum(1 / sum(1 for j in open_ if line in tags[j]) for line in tags[i] if hits[line] < target(line))

    def take(i):
        chosen.append(i)
        taken[flows[i]["category"]] += 1
        for line in tags[i]:
            hits[line] += 1

    def best(limit, among):
        candidates = [i for i in among if i not in chosen and taken[flows[i]["category"]] < limit[flows[i]["category"]]]
        if not candidates:
            return None
        return max(candidates, key=lambda i: (gain(i), share[flows[i]["category"]] - taken[flows[i]["category"]],
                                              rng.random()))

    for site in TOP_SITES:  # a top site with no task yet gets one, within the categories' caps
        if not any(on(i, site) for i in chosen):
            i = best(cap, [i for i in flows if on(i, site)])
            if i:
                take(i)
    while any(taken[c] < quota[c] for c in share):
        take(best(quota, flows))
    while len(chosen) < n:
        i = best(cap, flows)
        if i is None:
            return None
        take(i)
    gap = 0.5 * sum(abs(taken[c] / n - WEIGHT[c] / TOTAL) for c in share)
    return chosen, hits, gap, taken


if __name__ == "__main__":
    if sys.argv[1] == "curve":
        for n in range(23, 70):
            drawn = pick(n)
            if drawn is None:
                print(n, "cannot")
                continue
            chosen, hits, gap, _ = drawn
            print(n, round(gap, 3), "once:", [line for line in LINES if hits[line] < 1],
                  "twice:", [line for line in LINES if hits[line] < target(line)])
    else:
        n = int(sys.argv[1])
        drawn = pick(n)
        if drawn is None:
            sys.exit("%d tasks cannot be drawn" % n)
        chosen, hits, gap, taken = drawn
        for c in WEIGHT:
            picks = [i for i in chosen if flows[i]["category"] == c]
            print(f"{c:18} {WEIGHT[c] * n / TOTAL:4.1f} -> {taken[c]}  {picks}")
        print(round(gap, 3), {line: hits[line] for line in sorted(LINES, key=lambda line: hits[line])})
