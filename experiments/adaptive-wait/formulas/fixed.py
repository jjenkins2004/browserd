"""The formulas that know nothing of the connection: the bar every adaptive one has to beat."""
import judge


class Fixed(judge.Today):
    def __init__(self, each=judge.NEVER, total=5_000, pause=judge.QUIET):
        self.each, self.total, self.quiet = each, total, pause

    def request_limit(self, request, now, silent):
        return self.each

    def total_limit(self, now, silent) -> float:
        return self.total

    def pause(self, now):
        return self.quiet


FORMULAS = {
    "2 s a request": lambda: Fixed(2_000),
    "3 s a request": lambda: Fixed(3_000),
    "3 s in all": lambda: Fixed(total=3_000),
    "10 s in all": lambda: Fixed(total=10_000),
    "3 s a request, 10 s in all": lambda: Fixed(3_000, 10_000),
}
