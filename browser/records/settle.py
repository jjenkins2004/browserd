"""The wait after an action step: a Settling, fed what recorder.Recorder hears, judges when the page has settled from
it (README.md, "The wait's rule"). No I/O. Times are ms since the epoch, as world.js's are."""

import bisect
import math

from .recording import ADDED, REMOVED, UNSHOWN

COUNTED = {"Fetch", "XHR", "Document", "Script", "Stylesheet"}
QUIET = 50  # ms
CHURN_COUNT = 3
CHURN_GAP = 50  # ms
# In the bench's everyday run of 2026-12-16, 478 animations looped forever, 597 ran once, none 2 or 3 times and 3 more
# than 3: two in a shimmer on IKEA's cart, which held its wait to the cap.
LOOPS = 3
# ms. 14 of the 360 waits of that run went past 5 s, most held only by trackers and requests with no response.
CAP = 5000
BATCH_MOST = 20


class Settled:
    def __init__(self, by, end, saw, acted=None, framed=False, tab=False):
        self.by, self.end, self.saw, self.acted, self.framed, self.tab = by, end, saw, acted, framed, tab


class _Hop:
    def __init__(self, start, kind, main, nav, key):
        self.start, self.kind, self.main, self.nav, self.key, self.end = start, kind, main, nav, key, math.inf


class Settling:
    def __init__(self, began):
        self.began, self.acted, self.framed = began, None, False
        self._hops, self._current = [], {}
        self._navigations = []
        self._batches, self._times, self._churn = [], {}, {}
        self._changes, self._animations = [], set()
        self._dialog, self._tabs, self._downloads = math.inf, [], []

    def sent(self, request_id, kind, main, nav, key, at, redirect=False):
        if redirect:
            self.finished(request_id, at)
        if at >= self.began:
            hop = self._current[request_id] = _Hop(at, kind, main, nav, key)
            self._hops.append(hop)

    def responded(self, request_id, at):
        # A request ends at its response, not when it finishes: in the everyday run of 2026-12-16, 99% of the 13,170
        # answered requests that finished did so within 50 ms of the response, before QUIET ran out, and the 539 that
        # never did (ad trackers, sync streams) held the wait to its cap.
        hop = self._current.get(request_id)
        if hop is not None and hop.end == math.inf:
            hop.end = at

    def finished(self, request_id, at):
        self.responded(request_id, at)
        self._current.pop(request_id, None)

    def navigated(self, main, phase, at, disposition=None):
        if at >= self.began and (phase != "requested" or disposition == "currentTab"):
            self._navigations.append((at, phase, main))

    def changed(self, document, cross, events):
        at, batch = None, {}
        for time, element, kind in zip(events[::3], events[1::3], events[2::3]):
            if kind in (ADDED, REMOVED) or kind >= UNSHOWN:  # their parent's change names an added or removed element
                continue
            if time != at:
                at, batch = time, {}
                self._batches.append((at, cross, batch))
            batch[document, element] = batch.get((document, element), frozenset()) | {kind}

    def animated(self, document, entries):
        for at, _, kind, duration, delay, iterations in entries:
            # A loop's iterations is "Infinity", and an animation whose timing could not be read has none.
            timed = isinstance(duration, (int, float)) and isinstance(iterations, (int, float))
            if at >= self.began and timed and iterations <= LOOPS:
                # transitionrun comes as a transition is made, before its delay; animationstart once a delay has passed.
                waits = delay if kind == "transition" else min(delay, 0)
                # Into a set, as each read gives them again.
                self._animations.add((at, at + waits + duration * iterations))

    def dialog(self, at):
        if at >= self.began and self._dialog == math.inf:
            self._dialog = at

    def tab(self, at):
        self._tabs.append(at)

    def download(self, at):
        self._downloads.append(at)

    def start(self, acted, framed):
        self.acted, self.framed = acted, framed

    def judge(self, covered, now):
        assert self.acted is not None, "start comes first"
        requests, navigations = self._request_spans(), self._navigation_spans()
        self._take_batches(requests)
        spans = [*requests, *navigations, *self._animations]
        cap = self.acted + CAP
        t = self.acted + QUIET
        while True:
            if self._dialog <= min(t, cap):
                return self._report("dialog", max(self.acted, self._dialog), requests, navigations)
            if t > min(cap, covered):
                return self._report("cap", cap, requests, navigations) if cap <= max(covered, now) else None
            held = [end for start, end in spans if start <= t and end > t - QUIET]
            changed = bisect.bisect_right(self._changes, t)
            if changed and self._changes[changed - 1] > t - QUIET:
                held.append(self._changes[changed - 1])
            if not held:
                return self._report("quiet", t, requests, navigations)
            t = max(held) + QUIET

    def cancel(self, now):
        return self._report("cancel", now, self._request_spans(), self._navigation_spans())

    def _request_spans(self):
        seen, spans = set(), []
        for hop in sorted(self._hops, key=lambda hop: hop.start):
            if hop.kind in COUNTED and (hop.nav or hop.key not in seen) and (hop.main or self.framed):
                spans.append((hop.start, hop.end))
            seen.add(hop.key)
        return spans

    def _navigation_spans(self):
        spans = []
        for at, phase, main in self._navigations:
            if phase in ("requested", "started", "opened"):  # requested too: a form's submit can start later
                commit, stop = self._first(main, "committed", at), self._first(main, "stopped", at)
                end = self._first(main, "dcl", commit)
                if end == math.inf and stop < commit:
                    end = stop
                spans.append((at, min(end, self._first(main, "closed", at))))
        return spans

    def _first(self, main, phase, since):
        return next((at for at, step, frame in self._navigations
                     if step == phase and frame == main and at >= since), math.inf)

    def _take_batches(self, requests):
        taken = [(at, batch) for at, cross, batch in self._batches if at >= self.began and (self.framed or not cross)]
        self._batches = []
        for at, batch in taken:
            for changed in batch.items():
                times = self._times[changed] = (self._times.get(changed, []) + [at])[-CHURN_COUNT:]
                fast = all(later - earlier < CHURN_GAP for earlier, later in zip(times, times[1:]))
                if changed not in self._churn and len(times) == CHURN_COUNT and fast and not any(
                        start <= time < end for start, end in requests for time in times):
                    self._churn[changed] = at
        # After the churn, so a batch made the same ms as the one that makes an element churn does not count it.
        for at, batch in taken:
            if len(batch) >= BATCH_MOST or any(self._churn.get(changed, math.inf) > at for changed in batch.items()):
                bisect.insort(self._changes, at)

    def _report(self, by, end, requests, navigations):
        pending = any(start <= end < until for start, until in navigations)
        still = sum(start <= end < until for start, until in requests)
        churning = sum(at <= end for at in self._churn.values())
        tab = any(self.began <= at <= end for at in self._tabs)
        download = any(self.began <= at <= end for at in self._downloads)
        parts = [pending and "navigation pending", still and "%d requests open" % still,
                 churning and "%d churning elements" % churning, tab and "new tab", download and "download"]
        saw = "dialog" if by == "dialog" else ", ".join(part for part in parts if part) or "quiet"
        return Settled(by, end, saw, self.acted, self.framed, tab)
