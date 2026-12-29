"""The best of each family beside the fixed limits they have to beat, with today's whole wait and with one that ends at
3 s, or at 10 s while answers still come."""
from fixed import Fixed
from median import Usual
from silence import Around
from spread import Spread, slowest
from total import WhileAnswered


def while_answered(limits):
    class Both(limits):
        def start(self, history):
            super().start(history)
            self.arriving = WhileAnswered(None, 3_000, 10_000)
            self.arriving.start(history)

        def answered(self, answer):
            super().answered(answer)
            self.arriving.answered(answer)

        def total_limit(self, now, silent):
            return self.arriving.total_limit(now, silent)
    return Both


FORMULAS = {
    "2 s a request": lambda: Fixed(2_000),
    "2.5 s a request": lambda: Fixed(2_500),
    "3 s a request": lambda: Fixed(3_000),
    "4 x usual, 2 to 3 s": Usual,
    "slowest x1.5, 2 to 3 s": lambda: Spread(slowest, 1.5),
    "2 s if overtaken, else 3 s": lambda: Around(3_000, overtaken=2_000),
    "2 s a request; 3 s in all, 10 while answered": lambda: while_answered(Fixed)(2_000),
    "2.5 s a request; 3 s in all, 10 while answered": lambda: while_answered(Fixed)(2_500),
    "4 x usual, 2 to 3 s; 3 s in all, 10 while answered": lambda: while_answered(Usual)(),
    "slowest x1.5, 2 to 3 s; 3 s in all, 10 while answered": lambda: while_answered(Spread)(slowest, 1.5),
    "2 s if overtaken, else 3 s; 3 s in all, 10 while answered": lambda: while_answered(Around)(3_000, overtaken=2_000),
}
