"""Rewrites a case as it would have gone on a worse connection: each request's time, then what the page did after it.
The connections are in connections.json, their sources in research/scenarios.md."""
import bisect
import copy
import json
import math
import random
from dataclasses import dataclass
from pathlib import Path

from cases import NEVER

HOME_ROUND_TRIP = 15
HOME_SPEED = 25_000
CACHED = 5
PACKET = 1_400
FIRST_WINDOW = 14_000
SETUP_TRIPS = 3
QUEUE_MOST = 600
TIMEOUT_LEAST = 200
SETUP_TIMEOUT = 1_000
ASKED = 100
REACTS = 75


@dataclass
class Connection:
    name: str
    round_trip: float
    spread: float
    speed: float
    loss: float
    good_spell: float
    bad_spell: float
    bad_round_trip: float
    bad_speed: float
    bad_loss: float
    freezes: float
    freeze: float
    freeze_spread: float
    lost: float
    work: float


def connections():
    with open(Path(__file__).with_name("connections.json")) as file:
        return [Connection(**row) for row in json.load(file)]


class Air:
    def __init__(self, connection, seed):
        self.connection, self.random = connection, random.Random(seed)
        self.turns, self.until, self.bad = [0.0], 0.0, [self.random.random() < self._share()]
        self.frozen, self._frozen_until = [], 0.0

    def _share(self):
        c = self.connection
        return c.bad_spell / (c.good_spell + c.bad_spell) if c.bad_spell else 0

    def is_bad(self, at):
        c = self.connection
        while c.bad_spell and self.turns[-1] <= at:
            length = self.random.expovariate(1 / (c.bad_spell if self.bad[-1] else c.good_spell))
            self.turns.append(self.turns[-1] + length)
            self.bad.append(not self.bad[-1])
        return self.bad[bisect.bisect_right(self.turns, at) - 1] if c.bad_spell else False

    def thaw(self, at):
        c = self.connection
        while c.freezes and self._frozen_until <= at:
            start = self._frozen_until + self.random.expovariate(c.freezes)
            length = self.random.lognormvariate(math.log(c.freeze), c.freeze_spread)
            self.frozen.append((start, start + length))
            self._frozen_until = start + length
        for start, end in reversed(self.frozen):
            if start <= at < end:
                return end
            if end <= at:
                break
        return at

    def round_trip(self, at):
        c = self.connection
        median = c.round_trip * (c.bad_round_trip if self.is_bad(at) else 1)
        return median * self.random.lognormvariate(0, c.spread)

    def speed(self, at):
        return self.connection.bad_speed if self.is_bad(at) else self.connection.speed

    def loses(self, at, packets=1):
        loss = self.connection.bad_loss if self.is_bad(at) else self.connection.loss
        return self.random.random() < 1 - (1 - loss) ** packets


class Tab:
    def __init__(self, connection, seed):
        self.air, self.hosts, self.stalled, self.busy = Air(connection, seed), set(), {}, []

    def request(self, request, sent, loses):
        air, took = self.air, request.first - request.sent
        if request.first == NEVER:
            return NEVER, NEVER
        rest = max(0, request.done - request.first) if request.done != NEVER else 0
        if took <= CACHED:
            return sent + took, sent + took + rest
        if air.random.random() < air.connection.lost and loses:
            return NEVER, NEVER
        size = request.size or 2_000
        now = max(sent, self.stalled.get(request.host, 0))
        if request.host not in self.hosts:
            self.hosts.add(request.host)
            for _ in range(SETUP_TRIPS):
                now += air.round_trip(now) - HOME_ROUND_TRIP
                wait = SETUP_TIMEOUT
                while air.loses(now) and wait <= 8 * SETUP_TIMEOUT:
                    now, wait = now + wait, wait * 2
        now += air.round_trip(now) - HOME_ROUND_TRIP + min(self._free(now) - now, QUEUE_MOST)
        wait = max(TIMEOUT_LEAST, 2 * air.connection.round_trip)
        while air.loses(now, 2) and wait <= 32 * TIMEOUT_LEAST:
            now, wait = now + wait, wait * 2
            self.stalled[request.host] = now
        first = air.thaw(max(now + took, sent + CACHED))
        trips = self._trips(size, air.connection.round_trip, air.speed(first))
        sent_by = self._carry(first, max(0, size / air.speed(first) - size / HOME_SPEED))
        extra = trips * air.round_trip(first) - self._trips(size, HOME_ROUND_TRIP, HOME_SPEED) * HOME_ROUND_TRIP
        if air.loses(first, min(40, size // PACKET)):
            extra += air.round_trip(first)
        return first, air.thaw(max(sent_by, first + max(0, extra)) + rest)

    def _free(self, at):
        place = bisect.bisect_right(self.busy, (at, NEVER)) - 1
        return max(at, self.busy[place][1]) if place >= 0 else at

    def _carry(self, at, length):
        if not length:
            return at
        at = self._free(at)
        place = bisect.bisect_right(self.busy, (at, NEVER))
        while place < len(self.busy) and self.busy[place][0] - at < length:
            at = max(at, self.busy[place][1])
            place += 1
        self.busy.insert(place, (at, at + length))
        return at + length

    @staticmethod
    def _trips(size, round_trip, speed):
        window, trips = FIRST_WINDOW, 0
        while window < size and window / round_trip < speed:
            window, trips = window * 2, trips + 1
        return trips


class Page:
    def __init__(self, case, work):
        self.case, self.work = case, work
        self.anchors, self.gates = [], []
        self.documents = [r for r in case.requests if r.kind == "Document" and r.counted and r.first != NEVER]
        for document in self.documents:
            ready = min((b for a, b in case.navigations if b >= document.first), default=NEVER)
            asked = [r for r in case.requests if document.first <= r.sent <= finished(document) + ASKED]
            gate = [r for r in asked if r.kind in ("Script", "Stylesheet") and r.counted and finished(r) <= ready]
            self.gates.append((document, {id(r) for r in asked}, {id(r) for r in gate}, []))

    def needs(self, request):
        return request.kind == "Document" or any(id(request) in gate for _, _, gate, _ in self.gates)

    def sent(self, request):
        for document, asked, _, _ in self.gates:
            if id(request) in asked:
                return self.after(request.sent, next(a for a in self.anchors if a[0] == finished(document)))
        return self.at(request.sent)

    def at(self, at):
        place = bisect.bisect_right(self.anchors, (at, NEVER)) - 1
        if place < 0 or not self.documents and at - self.anchors[place][0] > REACTS:
            return max(at, self.after(at, (self.case.acted, 0.0)))
        return self.after(at, self.anchors[place])

    def after(self, at, anchor):
        came, shift = anchor
        return came + shift + (at - came) * (self.work if at > came else 1)

    def answered(self, request, fresh):
        if not request.counted or request.first == NEVER:
            return
        came = finished(request)
        shift = finished(fresh) - came if fresh.first != NEVER else 0.0
        if not self.documents or request.kind == "Document":
            bisect.insort(self.anchors, (came, shift))
        for _, _, gate, done in self.gates:
            if id(request) in gate:
                done.append((came, came + shift))
                if len(done) == len(gate):
                    last = max(before for before, _ in done)
                    bisect.insort(self.anchors, (last, max(now for _, now in done) - last))


def finished(request):
    return max(request.first, request.done) if request.done != NEVER else request.first


def slowed(cases, connection, seed):
    out, tab, session, start = [], Tab(connection, seed), None, 0.0
    for case in cases:
        if case.session != session:
            session, start = case.session, case.at
            tab = Tab(connection, "%s %s %s" % (session, connection.name, seed))
        base = (case.at - start) * 1000
        new, page, requests = copy.copy(case), Page(case, connection.work), []
        for request in case.requests:
            fresh = copy.copy(request)
            fresh.sent = max(page.sent(request), min(request.sent, 0))
            first, done = tab.request(request, base + fresh.sent, not page.needs(request))
            fresh.first, fresh.done = first - base, done - base
            requests.append(fresh)
            page.answered(request, fresh)
        new.session = "%s %s" % (case.session, seed)
        new.requests = sorted(requests, key=lambda r: r.sent)
        new.changes = sorted(page.at(at) for at in case.changes)
        new.navigations = [(page.at(a), b if b == NEVER else max(page.at(a), page.at(b))) for a, b in case.navigations]
        new.animations = [(page.at(a), page.at(a) + b - a) for a, b in case.animations]
        if case.tool == "navigate_page":  # it returns only at DOMContentLoaded, so a later page starts the wait later
            loaded = zip(case.navigations, new.navigations)
            new.acted = max([case.acted] + [to + (case.acted - end) * connection.work
                                            for (_, end), (_, to) in loaded if end <= case.acted])
        out.append(new)
    return out
