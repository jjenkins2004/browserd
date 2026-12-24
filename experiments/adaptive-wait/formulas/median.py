"""One request may hold the wait for a multiple of the tab's usual answer time. With a weight, the usual time starts
from other tabs' answers and moves to the tab's own."""
from statistics import median

import judge


def usual(here, there, weight):
    if not here:
        return median(there) if there else None
    if not there:
        return median(here)
    return (len(here) * median(here) + weight * median(there)) / (len(here) + weight)


class Usual(judge.Today):
    def __init__(self, times=4, least=2_000, most=3_000, unknown=2_000, weight=0, total=5_000):
        self.times, self.least, self.most, self.unknown = times, least, most, unknown
        self.weight, self.total = weight, total

    def start(self, history):
        self.here = [answer.took for answer in history.earlier]
        self.there = [answer.took for answer in history.elsewhere] if self.weight else []
        self.limit = self._limit()

    def answered(self, answer):
        self.here.append(answer.took)
        self.limit = self._limit()

    def _limit(self):
        took = usual(self.here, self.there, self.weight)
        return self.unknown if took is None else min(self.most, max(self.least, self.times * took))

    def request_limit(self, request, now, silent):
        return self.limit

    def total_limit(self, now, silent):
        return self.total


FORMULAS = {
    "4 x usual, 2 to 3 s": Usual,
    "with other tabs' answers": lambda: Usual(weight=5),
    "without the longest": lambda: Usual(most=5_000),
    "without the least": lambda: Usual(least=1_000),
    "8 x usual": lambda: Usual(times=8),
    "3 s if unknown": lambda: Usual(unknown=3_000),
    "8 s in all": lambda: Usual(total=8_000),
    "10 s in all": lambda: Usual(total=10_000),
}
