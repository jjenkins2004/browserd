"""Limits on one request from how much this connection's answer times vary: TCP's mean and deviations (RFC 6298), a high
percentile times a factor, and a multiple of the slowest recent answer."""
import judge
from cases import COUNTED

WINDOW = 20
LEAST = 2_000
MOST = 3_000
UNKNOWN = 3_000


def tcp(times, factor):
    mean, deviation = times[0], times[0] / 2
    for t in times[1:]:
        deviation += (abs(mean - t) - deviation) / 4
        mean += (t - mean) / 8
    return mean + factor * deviation


def percentile(times, factor):
    return factor * sorted(times)[int(0.95 * (len(times) - 1))]


def slowest(times, factor):
    return factor * max(times)


class Spread(judge.Today):
    def __init__(self, estimate, factor, total=5_000, elsewhere=False):
        self.estimate, self.factor, self.total, self.elsewhere = estimate, factor, total, elsewhere

    def start(self, history):
        known = [*history.elsewhere, *history.earlier] if self.elsewhere else history.earlier
        self.times = [a.took for a in known if self.counts(a)][-WINDOW:]
        self.limit = self.find()

    def counts(self, answer):
        return answer.took >= judge.CACHED and answer.kind in COUNTED

    def answered(self, answer):
        if self.counts(answer):
            self.times = [*self.times, answer.took][-WINDOW:]
            self.limit = self.find()

    def find(self):
        if not self.times:
            return UNKNOWN
        return min(MOST, max(LEAST, self.estimate(self.times, self.factor)))

    def request_limit(self, request, now, silent):
        return self.limit

    def total_limit(self, now, silent):
        return self.total


FORMULAS = {
    "slowest x1.5, 2 to 3 s": lambda: Spread(slowest, 1.5),
    "slowest x1.5, 8 s in all": lambda: Spread(slowest, 1.5, total=8_000),
    "slowest x1.5, 10 s in all": lambda: Spread(slowest, 1.5, total=10_000),
    "slowest x1.5, others', 8 s in all": lambda: Spread(slowest, 1.5, total=8_000, elsewhere=True),
    "tcp 4, 8 s in all": lambda: Spread(tcp, 4, total=8_000),
    "p95 x2, 8 s in all": lambda: Spread(percentile, 2, total=8_000),
}
