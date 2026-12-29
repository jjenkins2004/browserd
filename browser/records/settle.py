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
    __slots__ = ("start", "kind", "main", "nav", "key", "response", "done")

    def __init__(self, start, kind, main, nav, key):
        self.start, self.kind, self.main, self.nav, self.key = start, kind, main, nav, key
        self.response: float | None = None
        self.done: float | None = None


def _open_until(hop):
    # Not until it finishes: in the everyday run of 2026-12-16, 99% of the 13,170 answered requests that finished did so
    # within 50 ms of the response, before QUIET ran out, and the 539 that never did (ad trackers, sync streams) held
    # the wait to its cap.
    if hop.response is not None:
        return hop.response
    return math.inf if hop.done is None else hop.done


class Settling:
    def __init__(self, began):
        self.began = began
        self.acted: float | None = None
        self.framed = False
        self._hops = []
        self._current = {}
        self._navigations = []
        self._batches = []
        self._times = {}
        self._churn = {}
        self._changes = []
        self._animations = []
        self._animations_seen = set()
        self._dialog = None
        self._tabs, self._downloads = [], []

    def sent(self, request_id, kind, main, nav, key, at, redirect=False):
        if redirect and request_id in self._current:
            ended = self._current.pop(request_id)
            ended.response = ended.response if ended.response is not None else at
            ended.done = at
        if at >= self.began:
            hop = self._current[request_id] = _Hop(at, kind, main, nav, key)
            self._hops.append(hop)

    def responded(self, request_id, at):
        hop = self._current.get(request_id)
        if hop is not None and hop.response is None:
            hop.response = at

    def finished(self, request_id, at):
        hop = self._current.pop(request_id, None)
        if hop is not None:
            hop.done = at

    def navigated(self, main, phase, at, disposition=None):
        self._navigations.append((at, phase, disposition, main))

    def changed(self, document, cross, events):
        at, batch = None, {}
        for place in range(0, len(events), 3):
            time, element, kind = events[place:place + 3]
            if kind in (ADDED, REMOVED) or kind >= UNSHOWN:  # their parent's change names an added or removed element
                continue
            if time != at:
                if batch:
                    self._batches.append((at, cross, batch))
                at, batch = time, {}
            batch.setdefault((document, element), set()).add(kind)
        if batch:
            self._batches.append((at, cross, batch))

    def animated(self, document, entries):
        for entry in entries:
            at, element, kind, duration, delay, iterations = entry
            # Each read gives them again, and an element's transitions of two properties can start the same ms.
            seen = (document, *entry)
            if seen in self._animations_seen:
                continue
            self._animations_seen.add(seen)
            # A loop's iterations is "Infinity", and an animation whose timing could not be read has none.
            if not isinstance(duration, (int, float)) or not isinstance(iterations, (int, float)) or iterations > LOOPS:
                continue
            # transitionrun comes as a transition is made, before its delay; animationstart once a delay has passed.
            waits = delay if kind == "transition" else min(delay, 0)
            self._animations.append((at, at + waits + duration * iterations))

    def dialog(self, at):
        if self._dialog is None and at >= self.began:
            self._dialog = at

    def tab(self, at):
        self._tabs.append(at)

    def download(self, at):
        self._downloads.append(at)

    def start(self, acted, framed):
        self.acted, self.framed = acted, framed

    def judge(self, covered, now):
        acted = self.acted
        assert acted is not None, "start comes first"
        cap = acted + CAP
        requests = self._counted()
        self._take_batches(requests)
        navigations = self._navigation_spans()
        animations = [(start, end) for start, end in self._animations if start >= self.began]
        t = acted + QUIET
        while True:
            if self._dialog is not None and self._dialog <= min(t, cap):
                return self._verdict("dialog", max(acted, self._dialog), requests, navigations)
            if t > min(cap, covered):
                if cap <= covered or now >= cap:
                    return self._verdict("cap", cap, requests, navigations)
                return None
            since = t - QUIET
            held = [end for start, end in navigations if start <= t and end > since]
            held += [_open_until(hop) for hop in requests if hop.start <= t and _open_until(hop) > since]
            held += [end for start, end in animations if start <= t and end > since]
            last = bisect.bisect_right(self._changes, t)
            if last and self._changes[last - 1] > since:
                held.append(self._changes[last - 1])
            if not held:
                return self._verdict("quiet", t, requests, navigations)
            t = max(held) + QUIET

    def cancel(self, now):
        requests = self._counted()
        return self._verdict("cancel", now, requests, self._navigation_spans())

    def _verdict(self, by, end, requests, navigations):
        saw, tab = self._report(end, requests, navigations)
        return Settled(by, end, "dialog" if by == "dialog" else saw, self.acted, self.framed, tab)

    def _counted(self):
        seen, counted = set(), []
        for hop in sorted(self._hops, key=lambda hop: hop.start):
            repeat = hop.key in seen and not hop.nav
            seen.add(hop.key)
            if not repeat and hop.kind in COUNTED and (hop.main is not None or self.framed):
                counted.append(hop)
        return counted

    def _take_batches(self, requests):
        taken = [(at, batch) for at, cross, batch in self._batches if at >= self.began and (self.framed or not cross)]
        self._batches = []
        for at, batch in taken:
            for element, kinds in batch.items():
                changed = (element, frozenset(kinds))
                times = (self._times.get(changed, []) + [at])[-CHURN_COUNT:]
                self._times[changed] = times
                if changed in self._churn or len(times) < CHURN_COUNT:
                    continue
                fast = all(later - earlier < CHURN_GAP for earlier, later in zip(times, times[1:]))
                if fast and not any(hop.start <= time < _open_until(hop) for hop in requests for time in times):
                    self._churn[changed] = at
        # After the churn, so a batch made the same ms as the one that makes an element churn does not count it.
        for at, batch in taken:
            if len(batch) >= BATCH_MOST or not all(
                    self._churn.get((element, frozenset(kinds)), math.inf) <= at for element, kinds in batch.items()):
                bisect.insort(self._changes, at)

    def _navigation_spans(self):
        spans = []
        for at, phase, disposition, main in self._navigations:
            # Requested counts too: a form's submit can start later.
            if at < self.began or not (phase in ("started", "opened")
                                       or (phase == "requested" and disposition == "currentTab")):
                continue
            heard = [(when, step) for when, step, _, frame in self._navigations if frame == main and when >= at]
            commit = next((when for when, step in heard if step == "committed"), None)
            stop = next((when for when, step in heard if step == "stopped"), None)
            closed = next((when for when, step in heard if step == "closed"), math.inf)
            dom = None if commit is None else next((when for when, step in heard if step == "dcl" and when >= commit),
                                                   None)
            end = dom if dom is not None else stop if stop is not None and (commit is None or stop < commit) \
                else math.inf
            spans.append((at, min(end, closed)))
        return spans

    def _report(self, t, requests, navigations):
        still = sum(1 for hop in requests if hop.start <= t and _open_until(hop) > t)
        pending = any(start <= t < end for start, end in navigations)
        churning = sum(1 for at in self._churn.values() if at <= t)
        tab = any(self.began <= at <= t for at in self._tabs)
        download = any(self.began <= at <= t for at in self._downloads)
        parts = [pending and "navigation pending", still and "%d requests open" % still,
                 churning and "%d churning elements" % churning, tab and "new tab", download and "download"]
        return ", ".join(part for part in parts if part) or "quiet", tab
