"""Design 1, the wait after each action step, live: when the page has settled from the step, judged from what the tab's
recorder heard since the step began. The rule is ../../experiments/wait/rules/design1.ts's, numbers and conditions as
written there, but where README.md says the live rule and its hearing differ from that file's replay of a recording.
Nothing here talks to Chrome: recorder.Recorder feeds a Settling and asks it to judge.

Times are ms since the epoch, as world.js's are.
"""

import bisect
import math

from .recording import ADDED, REMOVED, UNSHOWN

COUNTED = {"Fetch", "XHR", "Document", "Script", "Stylesheet"}  # the request types waited on, as Chrome names them
NO_RESPONSE = 5000  # ms a counted request may go without a response before it is given up
QUIET = 50  # ms the page must then go without a counted change
CHURN_COUNT = 3  # an element changed this many times, each under CHURN_GAP ms apart, while no counted request was open,
CHURN_GAP = 50  # is churn: its changes count no more
# A CSS animation that runs more times than this is not waited for, as a loop is. In the bench's 2026-12-16 everyday run
# on its wait-new arm (../../experiments/bench/README.md), 478 animations looped forever, 597 ran once, none 2 or 3
# times and 3 more than 3: two in a shimmer on IKEA's cart, which held its wait to the cap, and a pulse on a Finviz
# page, which held none.
LOOPS = 3
# A navigation's time is when the recorder heard it and a request's is Chrome's own, so a navigation's document request
# can seem a few ms older than the navigation.
SKEW = 5
# ms after the action the wait gives up. Replayed under this file's rule, 12 of the 357 waits of the bench's 2026-12-16
# everyday run on its wait-new arm went past 5 s: most were held only by trackers and requests with no response, and
# two pages were still drawing (a flight search's results, a video player), where the step's line says the wait stopped
# with the page still busy.
CAP = 5000
BATCH_MOST = 20  # the most elements design1.ts's recording names in one batch of changes; a batch of as many counts


class Settled:
    """The wait's verdict on one step. by is what ended it: quiet (the rule's own end), dialog, cap, cancel
    (queue_cancel) or end (the recorder stopped). acted is when the step's action ended and end when the rule ended the
    wait, both None when it never ran; saw says what it saw then, in design1.ts's words, or with by end why the recorder
    stopped; given counts the requests it gave up, after NO_RESPONSE without a response; tab says whether the page
    opened a tab; framed whether the step was taken to act in a frame."""

    def __init__(self, by, end, saw, acted=None, framed=False, given=0, tab=False):
        self.by, self.end, self.saw, self.acted, self.framed = by, end, saw, acted, framed
        self.given, self.tab = given, tab


class _Hop:
    """One request, or one hop of a redirected one, as design1.ts's recording has each."""

    __slots__ = ("start", "kind", "main", "nav", "key", "response", "done")

    def __init__(self, start, kind, main, nav, key):
        self.start, self.kind, self.main, self.nav, self.key = start, kind, main, nav, key
        self.response: float | None = None
        self.done: float | None = None


def _responded(hop):
    return hop.response is not None and hop.response < hop.start + NO_RESPONSE


def _open_until(hop):
    """When a request stops holding the wait: at its response, or once it fails or NO_RESPONSE passes without one. One
    with no response yet and not given up gives a time past now, so judge sees it hold."""
    # design1.ts holds a request until it finishes. In the step records of the bench's 2026-12-16 everyday run on its
    # wait-new arm (in that arm's worktree's .run/logs, not the repo; ../../experiments/bench/README.md has the arm),
    # 99% of the 13,170 requests with a response that then finished did so within 50 ms of it, before the QUIET after it
    # ran out, and the 539 that never finished (ad trackers and their frames, sync streams) held the wait to its cap.
    if _responded(hop):
        return hop.response
    return min(math.inf if hop.done is None else hop.done, hop.start + NO_RESPONSE)


class Settling:
    """One action step's wait, from the step's start: the recorder feeds it what the tab does (requests, the main
    frame's navigations, each frame's changes and CSS animations, dialogs, tabs, downloads), starts it once the step has
    acted, and asks judge, after each read of the frames, whether the page has settled."""

    def __init__(self, began):
        """
        Args:
            began (float): when the step began: watching starts there.
        """
        self.began = began
        self.acted: float | None = None  # when the step's action ended, once start says
        self.framed = False
        self._hops = []  # every request sent since the step began, a redirect's hops each on its own, in the order sent
        self._current = {}  # the recorder's request id -> its latest hop, until it finished
        self._navigations = []  # (time, phase, disposition, main frame id) of the main frames' navigations, as heard
        # (time, in a cross-site frame, {(document, element): its kinds}), one document's changes in one ms each, until
        # judge takes them in
        self._batches = []
        self._times = {}  # (element, kinds) -> its last CHURN_COUNT change times
        self._churn = {}  # (element, kinds) -> when it became churn
        self._changes = []  # the times of counted changes, sorted
        self._animations = []  # (start, scheduled end) of finite CSS animations and transitions
        self._animations_seen = set()
        self._dialog = None
        self._tabs, self._downloads = [], []

    # What the recorder heard.

    def sent(self, request_id, kind, main, nav, key, at, redirect=False):
        """A request sent at at, or with redirect, a redirect's next hop: the hop before it ends there. kind is Chrome's
        resource type, main the id of the main frame that sent it (the tab's or a followed tab's) or None for another
        frame, nav whether it is a navigation's document request, and key tells its url, query included, from any
        other's."""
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
        """A request finished or failed at at."""
        hop = self._current.pop(request_id, None)
        if hop is not None:
            hop.done = at

    def navigated(self, main, phase, at, disposition=None):
        """A step of a navigation of the main frame whose id is main, heard at at: requested (with Chrome's
        disposition), started, committed, samedoc (a move within the document), dcl (DOMContentLoaded) or stopped (it
        stopped loading); for a followed tab, opened (the page opened it, and the wait follows it from at) or closed."""
        self._navigations.append((at, phase, disposition, main))

    def changed(self, document, cross, events):
        """A read of one document's changes: world.js's flat [time, element, kind, ...] events, in the order made; cross
        when the document is in a cross-site frame. The changes made in one ms are one batch, the elements it changed
        and the kinds of change each had; added and removed elements are left out, as their parent's change names
        them, and so is a change that shows nothing on the page (world.js says which do)."""
        at, batch = None, {}
        for place in range(0, len(events), 3):
            time, element, kind = events[place:place + 3]
            if kind in (ADDED, REMOVED) or kind >= UNSHOWN:
                continue
            if time != at:
                if batch:
                    self._batches.append((at, cross, batch))
                at, batch = time, {}
            batch.setdefault((document, element), set()).add(kind)
        if batch:
            self._batches.append((at, cross, batch))

    def animated(self, document, entries):
        """A read of one document's CSS animations and transitions that started: world.js's [time, element, kind,
        duration, delay, iterations] entries, read again until they age out. A loop's iterations is "Infinity", and an
        animation whose timing could not be read has none. Neither is waited for, nor is one that runs more than LOOPS
        times."""
        for entry in entries:
            at, element, kind, duration, delay, iterations = entry
            seen = (document, *entry)  # an element's transitions of two properties can start the same ms
            if seen in self._animations_seen:
                continue
            self._animations_seen.add(seen)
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

    # The wait.

    def start(self, acted, framed):
        """The step has acted: its action ended at acted, and framed says whether it acted in a frame, so the frames'
        requests and the cross-site frames' changes count."""
        self.acted, self.framed = acted, framed

    def judge(self, covered, now):
        """The verdict once the page has settled, or None while the wait goes on.

        Args:
            covered (float): the time up to which every frame has been read and every event heard.
            now (float): the time now; from CAP after the action, the wait gives up whatever covered is.
        """
        acted = self.acted
        assert acted is not None, "start comes first"
        cap = acted + CAP
        requests = self._counted()
        self._take_batches(requests)
        navigations = self._navigation_spans(requests)
        animations = [(start, end) for start, end in self._animations if start >= self.began]
        # The wait ends at the first t, from QUIET after the action, whose last QUIET ms held no counted change and
        # nothing it waits on: so the page gets QUIET ms to react to each of them letting go.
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
        """The verdict of a wait queue_cancel stopped at now."""
        requests = self._counted()
        return self._verdict("cancel", now, requests, self._navigation_spans(requests))

    def _verdict(self, by, end, requests, navigations):
        saw, given, tab = self._report(end, requests, navigations)
        return Settled(by, end, "dialog" if by == "dialog" else saw, self.acted, self.framed, given, tab)

    def _counted(self):
        """The hops the wait counts: of a counted type, from a main frame unless the step acted in a frame, and not a
        repeat of a url requested since the step began (polling), but a navigation's."""
        seen, counted = set(), []
        for hop in sorted(self._hops, key=lambda hop: hop.start):
            repeat = hop.key in seen and not hop.nav
            seen.add(hop.key)
            if not repeat and hop.kind in COUNTED and (hop.main is not None or self.framed):
                counted.append(hop)
        return counted

    def _take_batches(self, requests):
        """Take in the batches read since the last judge: mark churn, and keep each batch's time that counts as a
        change. A batch of BATCH_MOST elements or more counts whatever they are, as design1.ts's recording names no more
        of one. Churn comes first, so a batch made the same ms as the one that makes an element churn does not count
        it, as in design1.ts."""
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
        for at, batch in taken:
            if len(batch) >= BATCH_MOST or not all(
                    self._churn.get((element, frozenset(kinds)), math.inf) <= at for element, kinds in batch.items()):
                bisect.insort(self._changes, at)

    def _navigation_spans(self, requests):
        """(start, end) of each main-frame navigation begun since the step: from when the page asked for it (a form's
        submit can start later), Chrome began it or the page opened its tab, until DOMContentLoaded of the document it
        committed, or until it stopped without committing or its tab closed; one whose document request has no
        response is given up with it."""
        spans = []
        for at, phase, disposition, main in self._navigations:
            if at < self.began or not (phase in ("started", "opened")
                                       or (phase == "requested" and disposition == "currentTab")):
                continue
            heard = [(when, step) for when, step, _, frame in self._navigations if frame == main and when >= at]
            commit = next((when for when, step in heard if step == "committed"), None)
            stop = next((when for when, step in heard if step == "stopped"), None)
            closed = next((when for when, step in heard if step == "closed"), math.inf)
            dom = None if commit is None else next((when for when, step in heard if step == "dcl" and when >= commit),
                                                   None)
            document = next((hop for hop in requests if hop.nav and hop.kind == "Document" and hop.main == main
                             and hop.start >= at - SKEW), None)
            end = dom if dom is not None else stop if stop is not None and (commit is None or stop < commit) \
                else math.inf
            if document is not None and not _responded(document):
                end = min(end, document.start + NO_RESPONSE)
            spans.append((at, min(end, closed)))
        return spans

    def _report(self, t, requests, navigations):
        """(saw, given, tab) at t: what the wait names, in design1.ts's words (what it still waited on, what it gave up
        on, and what it only reports), and the parts an agent is told."""
        given = sum(1 for hop in requests if not _responded(hop)
                    and hop.start + NO_RESPONSE <= min(t, math.inf if hop.done is None else hop.done))
        still = sum(1 for hop in requests if hop.start <= t and _open_until(hop) > t)
        pending = any(start <= t < end for start, end in navigations)
        churning = sum(1 for at in self._churn.values() if at <= t)
        tab = any(self.began <= at <= t for at in self._tabs)
        download = any(self.began <= at <= t for at in self._downloads)
        parts = [pending and "navigation pending", still and "%d requests open" % still,
                 given and "%d requests given up" % given, churning and "%d churning elements" % churning,
                 tab and "new tab", download and "download"]
        return ", ".join(part for part in parts if part) or "quiet", given, tab
