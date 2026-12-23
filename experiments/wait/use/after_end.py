"""Estimate where Design 1 (../rules/design1.ts) would have ended on each click, typing and key step of a flow run, and
what the page did after that.

Usage: python3 after_end.py <run>/logs, as for measure.py. A step's record counts changes per 50 ms, so the end taken
is the close of the first 50 ms bucket, closing at FROM or later, with no change outside cross-site frames, no counted
request open, no finite CSS animation running and no main-frame navigation short of DOMContentLoaded. The records keep
a url's host and path only, so requests that differ only in their query count as repeats here. pick and paste are left
out: each makes several calls, so its action spreads over its step. With no ground truth, work after that end may be
the action's or the page's own, so the counts are rough.

It also prints when that work's effect landed, leaving out the page's own background work (TRACKERS), and the share of
steps whose effect landed within each of DEFAULTS after the end: how long the wait branch's expect must wait by default
to see an action's late effect.
"""
import re
import sys
from collections import Counter, defaultdict

from measure import COUNTED, action_steps, rows, spread

BUCKET = 50
# The earliest end, ms after the step began: a tool's first change or request, a median of 33 ms after a click's step
# began and 117 ms after a fill's, plus the rule's 50 ms, rounded up to a whole bucket.
FROM = {"fill": 200}
FROM_OTHERS = 100
NO_RESPONSE = 5000
FOLLOWED = 300  # ms after a request finished in which a change counts as its effect
DEFAULTS = (500, 1000, 2000, 3000, 5000, 10000)  # ms, the waits whose share of steps covered is printed
# Urls of the page's own background work, not an action's effect: analytics, ads, logging, consent, bot checks and
# web fonts.
# Written by hand from the 12-14 run's late requests, so some ad traffic still passes.
TRACKERS = re.compile(r"[/.-]c?log\b|initialLog|/log/|logImpressions|collect(or)?\b|analytics|doubleclick|googleads|googleadservices|"
                      r"googletagmanager|gtag|facebook|bing\.com|teads|bid-request|beacon|bricks-co|ingest|jserror|GARecord|"
                      r"tommy-v2-log|unagi|metrics|consent|onetrust|datadome|audioeye|contentsquare|adn\.cloud|flashb|"
                      r"bugsnag|bug-snag|gsi/status|checkbuild|preloadassets|/waa|OneCollector|exception|events\.data|"
                      r"gen_204|awacs|elevar|rmkt|fonts\.googleapis", re.I)


def counted_requests(page):
    """(sent, held until, type, url) of each main-frame counted request sent from the step on, leaving out repeats of a
    url (a document's never is) and holding one with no response only 5 s."""
    seen, out = set(), []
    for request in sorted(rows(page, "requests", page), key=lambda r: r.get("sent", -1)):
        if request.get("sent", -1) < 0 or request["type"] not in COUNTED or request.get("frame") != 0:
            continue
        repeat = request["url"] in seen and request["type"] != "Document"
        seen.add(request["url"])
        if repeat:
            continue
        sent, done, response = request["sent"], request.get("done"), request.get("response")
        held = float("inf") if done is None else done
        if response is None or response >= sent + NO_RESPONSE:
            held = min(held, sent + NO_RESPONSE)
        out.append((sent, held, request["type"], request["url"]))
    return out


def main(logs):
    steps, ended, changed, worked = Counter(), Counter(), Counter(), Counter()
    delays, landed = defaultdict(list), defaultdict(list)
    for kind, tool, page in action_steps(logs):
        if kind not in ("click", "typing", "key") or tool in ("pick", "paste"):
            continue
        steps[kind] += 1
        buckets = Counter()
        frames = page.get("frames", [])
        for doc in page.get("changes", []):
            if doc["frame"] >= len(frames) or not frames[doc["frame"]].get("cross"):
                for at, n in enumerate(doc.get("per_50ms", [])):
                    buckets[at] += n
        requests = counted_requests(page)
        documents = [(sent, held) for sent, held, rtype, _ in requests if rtype == "Document"]
        navigations = []
        for nav in page.get("navigations", []):
            if nav.get("frame") != 0 or nav.get("start", -1) < 0 or nav.get("same"):
                continue
            # Held to DOMContentLoaded once committed; one that never committed, as long as its document request.
            held = nav["dom"] if nav.get("dom") is not None else float("inf")
            if nav.get("commit") is None:
                held = next((h for sent, h in documents if sent >= nav["start"]), held)
            navigations.append((nav["start"], held))
        # Finite CSS animations and transitions, waited to their scheduled end; the recorder logs a transition at
        # transitionrun, before its delay, and an animation at animationstart, after it.
        animations = [(a["at"], a["at"] + ((a.get("delay") or 0) if a["kind"] == "transition" else 0)
                       + a["duration"] * (a.get("iterations") or 1)) for a in rows(page, "animations", page)
                      if a["at"] >= 0 and isinstance(a.get("duration"), (int, float))
                      and a.get("iterations") != "Infinity"]
        busy = [(sent, held) for sent, held, _, _ in requests] + navigations + animations
        for at in range(FROM.get(tool, FROM_OTHERS) // BUCKET - 1, int(page["until"] // BUCKET)):
            lo, hi = at * BUCKET, (at + 1) * BUCKET
            if not buckets[at] and not any(start < hi and held > lo for start, held in busy):
                end = hi
                break
        else:
            continue
        ended[kind] += 1
        if any(buckets[at] for at in buckets if at * BUCKET >= end):
            changed[kind] += 1
        # New work: a counted request sent after the end that a change followed, or a navigation begun after it, each
        # as (when it began, when its effect landed, its url): a request's at the close of the last change bucket in
        # FOLLOWED after it finished, a navigation's at its DOMContentLoaded, or its document request's finish if it
        # never committed (never, if the record has neither). A request still open with no response at 5 s is left
        # out: held only to the 5 s cap, it has no finish for a change to follow.
        work = []
        for sent, held, _, url in requests:
            if sent >= end and held < page["until"] and held != sent + NO_RESPONSE:
                after = [at for at in range(int(held // BUCKET), int((held + FOLLOWED) // BUCKET) + 1) if buckets[at]]
                if after:
                    work.append((sent, (after[-1] + 1) * BUCKET, url))
        work += [(start, held, "") for start, held in navigations if start >= end]
        if work:
            worked[kind] += 1
            delays[kind].append(round(min(sent for sent, _, _ in work) - end))
        effects = [at for _, at, url in work if not TRACKERS.search(url)]
        if effects:
            landed[kind].append(max(effects) - end)
    for kind, n in steps.most_common():
        print(f"{kind}: {n} steps, an end in {ended[kind]}; after it, the page changed in {changed[kind]} "
              f"and new work began in {worked[kind]}, ms after the end: {spread(delays[kind], (25, 50, 75, 90))}")
    landed["all"], ended["all"] = sum(landed.values(), []), sum(ended.values())
    for kind in [*steps, "all"]:
        times, n = landed[kind], ended[kind]
        if not n:
            continue
        finite = [round(ms) for ms in times if ms != float("inf")]
        covered = ", ".join(f"{ms / 1000:g}s {100 * (n - sum(at > ms for at in times)) / n:.1f}%" for ms in DEFAULTS)
        print(f"{kind}: new work other than background work after the end in {len(times)} of {n} steps, its effect "
              f"landed, ms after the end: {spread(finite, (50, 75, 90, 95))}, never in its record "
              f"{len(times) - len(finite)}; steps covered by a wait of {covered}")


if __name__ == "__main__":
    main(sys.argv[1])
