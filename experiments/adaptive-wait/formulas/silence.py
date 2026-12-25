"""Rules that judge one request by what happens around it: a later request answered first, silence since the last
answer, and a place this tab already asked without an answer."""
import judge


class Around(judge.Today):
    def __init__(self, each=judge.NEVER, total=5_000, overtaken=judge.NEVER, silence=judge.NEVER, known=judge.NEVER):
        self.each, self.total, self.overtaken, self.silence, self.known = each, total, overtaken, silence, known

    def start(self, history):
        self.unanswered = history.unanswered
        self.last_answer = self.last_sent = -judge.NEVER

    def answered(self, answer):
        if answer.took >= judge.CACHED:
            self.last_answer = max(self.last_answer, answer.at)
            self.last_sent = max(self.last_sent, answer.at - answer.took)

    def request_limit(self, request, now, silent):
        sent = now - request.age
        return min(self.each,
                   self.overtaken if self.last_sent > sent else judge.NEVER,
                   max(self.last_answer - sent, 0) + self.silence,
                   self.known if request.place in self.unanswered else judge.NEVER)

    def total_limit(self, now, silent):
        return self.total


FORMULAS = {
    "overtaken 2 s, else 3 s": lambda: Around(3_000, overtaken=2_000),
    "overtaken 2 s, else 3 s, 8 in all": lambda: Around(3_000, 8_000, overtaken=2_000),
    "overtaken 2 s, else 3 s, 10 in all": lambda: Around(3_000, 10_000, overtaken=2_000),
    "the same, known 1 s, 8 in all": lambda: Around(3_000, 8_000, overtaken=2_000, known=1_000),
    "overtaken 2 s alone": lambda: Around(overtaken=2_000),
    "silence 2 s alone": lambda: Around(silence=2_000),
    "known 1 s alone": lambda: Around(known=1_000),
    "known 0 s alone": lambda: Around(known=0),
    "known 0 s, else 3 s": lambda: Around(3_000, known=0),
    "known 0 s, else 3 s, 10 in all": lambda: Around(3_000, 10_000, known=0),
}
