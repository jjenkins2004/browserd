"""Rules for the pause. contest.py keeps every wait under 1 s as it ended with 50 ms, so it cannot score them:
python3 formulas/still.py [--filled] scores them on all waits kept for tuning, one connection at a time."""
import collections
import copy
import random
import statistics
import sys
from dataclasses import replace
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import contest
import judge
import network
from cases import BUCKET, NEVER, load
from fixed import Fixed

MEASURED_ERROR = 0.3
LONGEST = 300
FILL = 10


class Reaction(judge.Today):
    def __init__(self, times=2):
        self.times = times

    def start(self, history):
        seen = history.reactions
        usual = self.times * statistics.median(seen) if len(seen) >= 3 else judge.QUIET
        self.ms = min(LONGEST, max(judge.QUIET, usual))

    def pause(self, now):
        return self.ms


class AfterAnswer(judge.Today):
    def __init__(self, ms=150, within=200, kinds=None):
        self.ms, self.within, self.kinds, self.last = ms, within, kinds, -NEVER

    def answered(self, answer):
        if self.kinds is None or answer.kind in self.kinds:
            self.last = answer.at

    def pause(self, now):
        return self.ms if now - self.last < self.within else judge.QUIET


class Slowness(judge.Today):
    slowness = 1

    def __init__(self, ignored: float = 1, longest=LONGEST, shown: float = 1):
        self.ignored, self.longest, self.shown = ignored, longest, shown

    def pause(self, now):
        slowness = self.slowness * self.shown
        return min(self.longest, judge.QUIET * slowness) if slowness > self.ignored else judge.QUIET


LOADING = {"Document"}
FORMULAS = {
    "50 ms": Fixed,
    "75 ms": lambda: Fixed(pause=75),
    "100 ms": lambda: Fixed(pause=100),
    "150 ms": lambda: Fixed(pause=150),
    "200 ms": lambda: Fixed(pause=200),
    "300 ms": lambda: Fixed(pause=300),
    "2 x reaction": Reaction,
    "1 x reaction": lambda: Reaction(1),
    "100 ms within 200 of an answer": lambda: AfterAnswer(100),
    "150 ms within 200 of an answer": AfterAnswer,
    "200 ms within 200 of an answer": lambda: AfterAnswer(200),
    "150 ms within 1 s of a document": lambda: AfterAnswer(150, 1_000, LOADING),
    "200 ms within 3 s of a document": lambda: AfterAnswer(200, 3_000, LOADING),
    "50 ms x slowness": Slowness,
    "50 ms x slowness over 1.5": lambda: Slowness(1.5),
    "50 ms x slowness over 2": lambda: Slowness(2),
    "50 ms x slowness over 2, to 200": lambda: Slowness(2, 200),
    "over 1.5, half of it shown": lambda: Slowness(1.5, shown=0.5),
    "over 2, half of it shown": lambda: Slowness(2, shown=0.5),
}


def run(prepared, formula, work, draw):
    formula.slowness = work * draw.lognormvariate(0, MEASURED_ERROR)
    return judge.run(prepared, formula)


def filled(case):
    new = copy.copy(case)
    new.changes = [at - BUCKET / 2 + step for at in case.changes for step in range(0, BUCKET, FILL)]
    return new


def score(formulas, fill=False):
    mine = [filled(case) if fill else case for case in load() if not contest.held_back(case.site)]
    connections = network.connections()
    connections.append(replace(connections[-1], name="computer half as slow", work=2))
    for connection in connections:
        found = collections.defaultdict(list)
        for seed in range(contest.SEEDS):
            prepared = judge.prepare(network.slowed(mine, connection, seed))
            for name, make in formulas.items():
                draw = random.Random(seed)
                found[name] += [run(one, make(), connection.work, draw) for one in prepared]
        base = found[next(iter(formulas))]
        sessions = len({o.session for o in base})
        for name, outcomes in found.items():
            added = sum(o.waited for o in outcomes) - sum(o.waited for o in base)
            avoided = sum(o.early for o in base) - sum(o.early for o in outcomes)
            print("%-30s %-32s cost %6.2f | %+6.2f s a session | early %5.1f in 1,000, %+6.2f fewer a session | "
                  "needed cuts %4.1f in 1,000" % (
                      connection.name, name, contest.cost(outcomes)[0], added / 1000 / sessions,
                      1000 * sum(o.early for o in outcomes) / len(outcomes), avoided / sessions,
                      1000 * sum(o.needed_cut for o in outcomes) / len(outcomes)), flush=True)


if __name__ == "__main__":
    score(FORMULAS, "--filled" in sys.argv)
