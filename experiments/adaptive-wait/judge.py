"""Scores a formula: browserd's rule run over cases with the formula's limits on one request and on the whole wait,
against a wait that knows which requests the page needs."""
import bisect
import collections
import json
import re
from dataclasses import dataclass
from pathlib import Path

from cases import NEVER

QUIET = 50
CACHED = 10
LONGEST = 30_000
UNANSWERED = 4_000
SOON = 3_000
REACTION = 1_000


@dataclass
class Answer:
    at: float
    took: float
    kind: str


@dataclass
class Open:
    place: str
    age: float


@dataclass
class History:
    earlier: list
    elsewhere: list
    unanswered: frozenset
    reactions: list


class Today:
    def start(self, history):
        pass

    def answered(self, answer):
        pass

    def request_limit(self, request, now, silent) -> float:
        return NEVER

    def total_limit(self, now, silent) -> float:
        return 5_000

    def pause(self, now) -> float:
        return QUIET


class NoLimit(Today):
    def total_limit(self, now, silent):
        return LONGEST


def needs():
    with open(Path(__file__).with_name("labels.json")) as file:
        rules = [(re.compile(row["host"], re.I), re.compile(row["path"], re.I), re.compile(row.get("type", ".*")),
                  row["label"] != "not needed") for row in json.load(file)]
    known = {}

    def needed(request):
        key = request.host, request.path, request.kind
        if key not in known:
            known[key] = next(needed for host, path, kind, needed in rules if host.search(request.host)
                              and path.search("/" + request.path) and kind.fullmatch(request.kind))
        return known[key]
    return needed


def wait(case, formula, needed=None):
    acted, t = case.acted, case.acted + QUIET
    requests = [r for r in case.requests if r.counted and (needed is None or r.first != NEVER and needed(r))]
    answers = sorted((r for r in case.requests if r.first != NEVER), key=lambda r: r.first)
    spans = case.navigations + case.animations
    fed, sent, answered, open_requests = 0, 0, 0.0, []
    while True:
        now = t - acted
        while fed < len(answers) and answers[fed].first <= t:
            r = answers[fed]
            answered = r.first
            formula.answered(Answer(r.first - acted, r.first - r.sent, r.kind))
            fed += 1
        pause = formula.pause(now)
        last = bisect.bisect_right(case.changes, t)
        change = case.changes[last - 1] if last else 0
        silent = t - max(change, answered, acted)
        total = formula.total_limit(now, silent)
        if now >= total:
            return now, "total"
        while sent < len(requests) and requests[sent].sent <= t:
            open_requests.append(requests[sent])
            sent += 1
        open_requests = [r for r in open_requests if r.first > t - pause]
        held = [end for start, end in spans if start <= t and end > t - pause] + [acted] * (acted > t - pause)
        if change > t - pause and not case.churning:
            held.append(change)
        gave_up = False
        for r in open_requests:
            if r.first <= t:
                held.append(r.first)
                continue
            limit = formula.request_limit(Open(r.host + "/" + r.path, t - r.sent), now, silent)
            if t - r.sent < limit:
                held.append(min(r.first, r.sent + limit - pause))
            else:
                gave_up = True
        if not held:
            return now, "gave up" if gave_up else "quiet"
        t = max(min(max(held) + pause, t + 100, acted + total), t + 10)


def prepare(cases):
    needed, elsewhere, out = needs(), collections.deque(maxlen=400), []
    past, silent, reactions, session, start = [], set(), [], None, 0.0
    for case in cases:
        if case.session != session:
            elsewhere.extend(Answer(0, *row[1:]) for row in past[-100:])
            session, past, silent, reactions, start = case.session, [], set(), [], case.at
        base = (case.at - start) * 1000
        begun = base + case.acted
        earlier = [Answer(at - begun, *rest) for at, *rest in past[-300:] if at <= begun]
        real = [r for r in case.requests if r.counted and r.first != NEVER and needed(r)]
        history = History(earlier, list(elsewhere), frozenset(silent), reactions[-100:])
        out.append(Prepared(case, history, wait(case, NoLimit(), needed)[0], real))
        past += [(base + r.first, r.first - r.sent, r.kind)
                 for r in sorted(case.requests, key=lambda r: r.first) if r.first != NEVER]
        silent |= {r.host + "/" + r.path for r in case.requests if r.counted and min(r.first, case.until) - r.sent
                   >= UNANSWERED}
        reactions += reacted(case)
    return out


def reacted(case):
    out = []
    for request in case.requests:
        if request.counted and request.done != NEVER:
            place = bisect.bisect_left(case.changes, request.done)
            if place < len(case.changes) and case.changes[place] - request.done < REACTION:
                out.append(case.changes[place] - request.done)
    return out


@dataclass
class Prepared:
    case: object
    history: History
    ideal: float
    real: list


@dataclass
class Outcome:
    site: str
    session: str
    waited: float
    wasted: float
    how: str
    needed_cut: bool
    short: float
    early: bool


def run(prepared, formula):
    formula.start(prepared.history)
    case = prepared.case
    ms, how = wait(case, formula)
    end = case.acted + ms
    cut = how != "quiet" and prepared.ideal > ms and (
        any(r.sent < end < r.first for r in prepared.real)
        or any(a < end < b < NEVER for a, b in case.navigations))
    early = not cut and any(end <= r.sent < end + SOON for r in prepared.real)
    return Outcome(case.site, case.session, ms, max(0, ms - prepared.ideal), how, cut,
                   prepared.ideal - ms if cut else 0, early)
