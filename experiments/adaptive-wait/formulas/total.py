"""Limits on the whole wait: by how fast answers come, by whether anything still arrives, and by whether a request is
still open."""
from fixed import Fixed
from judge import CACHED, NEVER
from median import usual

USUAL = 175
WEIGHT = 5
LATELY = 1_000


class BySpeed(Fixed):
    def __init__(self, each, shortest, longest):
        super().__init__(each)
        self.shortest, self.longest = shortest, longest

    def start(self, history):
        self.here = [a.took for a in history.earlier if a.took >= CACHED]
        self.there = [a.took for a in history.elsewhere if a.took >= CACHED]

    def answered(self, answer):
        if answer.took >= CACHED:
            self.here.append(answer.took)

    def total_limit(self, now, silent):
        if now < self.shortest:
            return self.shortest
        took = usual(self.here, self.there, WEIGHT)
        return 5_000 if took is None else min(self.longest, max(self.shortest, 5_000 * took / USUAL))


class WhileArriving(Fixed):
    def __init__(self, each, total, longest):
        super().__init__(each, total)
        self.longest = longest

    def total_limit(self, now, silent) -> float:
        return min(self.longest, max(self.total, now - silent + LATELY))


class WhileAnswered(WhileArriving):
    def start(self, history):
        self.last = -NEVER

    def answered(self, answer):
        self.last = answer.at

    def total_limit(self, now, silent):
        return min(self.longest, max(self.total, self.last + LATELY))


class NoneOpen(Fixed):
    def __init__(self, each, total, shorter):
        super().__init__(each, total)
        self.shorter, self.open, self.was_open = shorter, False, False

    def request_limit(self, request, now, silent):
        self.open = self.open or request.age < self.each
        return self.each

    def total_limit(self, now, silent):
        self.was_open, self.open = self.open, False
        return self.total if self.was_open else self.shorter


FORMULAS = {
    "2 s a request": lambda: Fixed(2_000),
    "2 s a request, 10 s in all": lambda: Fixed(2_000, 10_000),
    "2 s a request, 3 s, 10 s while answered": lambda: WhileAnswered(2_000, 3_000, 10_000),
    "without the limit on a request": lambda: WhileAnswered(NEVER, 3_000, 10_000),
    "without the longer total": lambda: Fixed(2_000, 3_000),
    "changes count too": lambda: WhileArriving(2_000, 3_000, 10_000),
    "2 s a request, total by speed 3-15 s": lambda: BySpeed(2_000, 3_000, 15_000),
    "2 s a request, 5 s, 3 s if none open": lambda: NoneOpen(2_000, 5_000, 3_000),
}
