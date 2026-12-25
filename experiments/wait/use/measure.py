"""Measure what pages did after each action step of a flow run, in the terms of cases.ts's grids.

Usage: python3 measure.py <run>/logs, a folder of browserd session logs whose action steps carry the page field
(browser/records/README.md). Times are ms after the step began. With no ground truth on a real page, a change after a
quiet spell may be the action's effect or the page's own noise, so the quiet figures are upper bounds.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

# The request types counted as the action's own work (CDP's names); images, fonts, media, pings and sockets are not.
COUNTED = {"Fetch", "XHR", "Document", "Script", "Stylesheet"}
KIND = {"click": "click", "move_at": "pixel", "click_down": "pixel", "click_up": "pixel",
        "click_at": "pixel",
        "fill": "typing", "type": "typing", "type_text": "typing", "pick": "typing", "paste": "typing",
        "press_key": "key", "navigate_page": "navigate", "evaluate_script": "script"}
QUIETS = [100, 500, 1000, 2000]
UNFOLLOWED = "not followed to its end"  # browser/records/recorder.py's


def spread(values, points=(50, 90, 99)):
    values = sorted(values)
    if not values:
        return "none"
    cuts = " ".join(f"p{p} {values[min(len(values) - 1, len(values) * p // 100)]}" for p in points)
    return f"{cuts}, max {values[-1]} (n {len(values)})"


def rows(page, name, holder):
    """holder's list of rows called name (the page field itself, or one document of its changes), as dicts."""
    return [dict(zip(page["columns"][name], row)) for row in holder.get(name, [])]


def action_steps(logs):
    """The kind, tool and page field of each action step in a folder of session logs."""
    for log in sorted(Path(logs).glob("*.jsonl")):
        for line in log.open():
            step = json.loads(line)
            if step.get("event") == "step" and isinstance(step.get("page"), dict):
                yield KIND.get(step["tool"], "other"), step["tool"], step["page"]


def main(logs):
    steps = Counter()
    quiet_then_change = defaultdict(Counter)  # kind -> quiet ms -> steps with a quiet that long, then more change
    settled = defaultdict(list)  # kind -> the last main-frame change, for steps the page then left still 2 s or more
    request_ms = defaultdict(list)
    open_5s = Counter()
    navigation = defaultdict(list)
    animation_ms, loops, periods, tabs, dialogs = [], 0, [], [], []
    for kind, _, page in action_steps(logs):
        steps[kind] += 1
        buckets = Counter()
        for doc in page.get("changes", []):
            if doc["frame"] == 0:
                for at, n in enumerate(doc.get("per_50ms", [])):
                    buckets[at] += n
        active = sorted(at for at, n in buckets.items() if n)
        longest = max(((b - a - 1) * 50 for a, b in zip(active, active[1:])), default=0)
        for quiet in QUIETS:
            if longest >= quiet:
                quiet_then_change[kind][quiet] += 1
        if active and page["until"] - (active[-1] + 1) * 50 >= 2000:
            settled[kind].append((active[-1] + 1) * 50)
        held = False
        for request in rows(page, "requests", page):
            if request.get("sent", -1) < 0 or request["type"] not in COUNTED:
                continue
            done = request.get("done")
            if done is not None and request.get("error") != UNFOLLOWED:
                request_ms[request["type"]].append(round(done - request["sent"]))
            if (page["until"] if done is None else done) - request["sent"] >= 5000:
                held = True
        open_5s[kind] += held
        for nav in page.get("navigations", []):
            if nav.get("frame") == 0 and nav.get("start", -1) >= 0 and not nav.get("same"):
                for event in ("dom", "load"):
                    if nav.get(event) is not None:
                        navigation[event].append(round(nav[event] - nav["start"]))
        for animation in rows(page, "animations", page):
            if animation.get("iterations") == "Infinity":
                loops += 1
            elif isinstance(animation.get("duration"), (int, float)):
                animation_ms.append(round(animation["duration"] * (animation.get("iterations") or 1)))
        for doc in page.get("changes", []):
            for element in rows(page, "elements", doc):
                _, median = element.get("gaps") or (0, 0)
                if element["count"] >= 6 and median >= 10 and element["last"] - element["first"] >= 2000:
                    periods.append(median)
        tabs += [tab["at"] for tab in page.get("tabs", [])]
        dialogs += [dialog["opened"] for dialog in page.get("dialogs", [])]

    print("action steps:", dict(steps.most_common()))
    print("\nsteps whose main frame went quiet this long (ms), then changed again before the recording closed:")
    for kind, n in steps.most_common():
        print(f"  {kind:9}", "  ".join(f"{q}: {100 * quiet_then_change[kind][q] // n}%" for q in QUIETS))
    print("\nlast main-frame change, for steps the page then left still 2 s or more:")
    for kind, values in settled.items():
        print(f"  {kind:9}", spread(values, (50, 90)))
    print("\ncounted requests sent after the action that finished before the recording closed, ms to finish:")
    for kind, values in request_ms.items():
        print(f"  {kind:10}", spread(values), f"over 5 s: {sum(v > 5000 for v in values)}")
    print("steps with a counted request still open 5 s after it was sent:",
          {kind: f"{open_5s[kind]} of {n}" for kind, n in steps.most_common()})
    print("\nmain-frame navigations, ms from their start:")
    for event, values in navigation.items():
        print(f"  {event:5}", spread(values))
    print(f"\nfinite animations, ms: {spread(animation_ms, (50, 90))}; infinite ones: {loops}")
    print("elements changing 6+ times over 2 s+ with a median gap of 10 ms+, median ms between changes:",
          spread(periods, (10, 25, 50, 75, 90)))
    print(f"new tabs at ms: {sorted(tabs)}\ndialogs at ms: {sorted(dialogs)}")


if __name__ == "__main__":
    main(sys.argv[1])
