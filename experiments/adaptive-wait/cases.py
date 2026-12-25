"""Turns the benchmark night's step records into cases, one per wait, with each request's size joined from the page
recordings. Usage: python3 cases.py, which writes cases.pkl to DATA, outside the repo."""
import collections
import glob
import json
import math
import os
import pickle
import re
import statistics
import time
from dataclasses import dataclass
from pathlib import Path

PROJECTS = Path(__file__).resolve().parents[3]
DATA = PROJECTS / "browserd-bench" / "wait" / "2026-12-24-adaptive"
LOGS = PROJECTS / "browserd-measure" / ".run" / "logs"
RECORDINGS = PROJECTS / "browserd-bench" / "recordings" / "everyday-v2"
SINCE = time.mktime((2026, 12, 24, 2, 17, 0, 0, 0, -1))
COUNTED = {"Fetch", "XHR", "Document", "Script", "Stylesheet"}
BUCKET = 50
LOOPS = 3
SLACK = 10
WATCHED = 5_000
NEVER = math.inf
UNFOLLOWED = "not followed to its end"  # browser/records/recorder.py's


@dataclass
class Request:
    sent: float
    first: float
    done: float
    kind: str
    host: str
    path: str
    size: int
    counted: bool


@dataclass
class Case:
    session: str
    site: str
    tool: str
    at: float
    acted: float
    until: float
    requests: list
    changes: list
    navigations: list
    animations: list
    churning: bool


def sizes():
    seen = collections.defaultdict(list)
    for name in glob.glob(str(RECORDINGS / "*" / "entries.jsonl")):
        with open(name) as lines:
            for line in lines:
                entry = json.loads(line)
                headers = {h["name"].lower(): h["value"] for h in entry.get("headers") or []}
                length = headers.get("content-length", "")
                size = int(length) if length.isdigit() else 0
                if not size and entry.get("body"):
                    body = Path(name).parent / "bodies" / str(entry["body"])
                    size = os.path.getsize(body) // 4 if body.exists() else 0
                key = re.sub(r"^https?://", "", entry["url"].split("?")[0].split("#")[0])
                seen[key].append(size)
    return {key: int(statistics.median(found)) for key, found in seen.items()}


def rows(page, name, holder):
    return [dict(zip(page["columns"][name], row)) for row in holder.get(name, [])]


def worker_script(row):
    unanswered = row.get("response") is None and row.get("done") is None
    return row["type"] == "Script" and unanswered and bool(
        re.search(r"worker|^blob:|spreadsheets/j2", row["url"], re.I))


def match_ending(requests, wait, until):
    seen = set()
    for request in sorted(requests, key=lambda r: r.sent):
        place = request.host, request.path
        repeat = place in seen and request.kind != "Document"
        seen.add(place)
        if wait["by"] == "quiet" and request.sent <= wait["end"]:
            skipped = request.first > wait["end"] - BUCKET + SLACK
        else:
            skipped = repeat
        unknown = request.first == NEVER and until - request.sent < WATCHED
        request.counted = request.counted and not skipped and not unknown


def case(session, step, known):
    page, wait = step["page"], step["page"]["wait"]
    frames = page.get("frames", [])
    main = {n for n, frame in enumerate(frames) if "parent" not in frame} or {0}
    cross = {n for n, frame in enumerate(frames) if frame.get("cross")}
    framed = bool(wait.get("framed"))
    requests = []
    for row in rows(page, "requests", page) if page.get("requests") else []:
        if row["sent"] < 0 or worker_script(row) or row.get("error") == UNFOLLOWED and row.get("response") is None:
            continue
        first = row["response"] if row.get("response") is not None else row.get("done")
        host, _, path = row["url"].partition("/")
        requests.append(Request(row["sent"], NEVER if first is None else first,
                                NEVER if row.get("done") is None or row.get("error") == UNFOLLOWED else row["done"],
                                row["type"], host, path, known.get(row["url"], 0),
                                row["type"] in COUNTED and (row["frame"] in main or framed)))
    match_ending(requests, wait, page["until"])
    changes = sorted({n * BUCKET + BUCKET / 2 for doc in page.get("changes", []) if framed or doc["frame"] not in cross
                      for n, count in enumerate(doc.get("per_50ms", [])) if count})
    navigations = [(nav["start"], nav["dom"] if nav.get("dom") is not None else NEVER if nav.get("commit") is not None
                    else nav["start"]) for nav in page.get("navigations", [])
                   if nav.get("frame") in main and nav.get("start", -1) >= 0 and not nav.get("same")]
    animations = []
    for row in rows(page, "animations", page) if page.get("animations") else []:
        times = row.get("iterations", 1)
        if row["at"] >= 0 and isinstance(times, (int, float)) and times <= LOOPS and isinstance(
                row.get("duration"), (int, float)):
            delay = (row.get("delay") or 0) if row["kind"] == "transition" else 0
            animations.append((row["at"], row["at"] + delay + row["duration"] * times))
    site = (frames[0].get("url") or "").split("/")[0] if frames else ""
    return Case(session, site, step["tool"], step["began"], wait["acted"], page["until"],
                sorted(requests, key=lambda r: r.sent), changes, navigations, animations,
                "churning" in (wait.get("saw") or ""))


def build():
    known, cases = sizes(), []
    for name in sorted(glob.glob(str(LOGS / "*" / "*.jsonl"))):
        with open(name) as lines:
            steps = [json.loads(line) for line in lines]
        mine = [case(Path(name).stem, step, known) for step in steps
                if step.get("event") == "step" and isinstance(step.get("page"), dict) and step["at"] >= SINCE
                and step["page"].get("wait", {}).get("by") in ("quiet", "cap") and "bench-prepare" not in name]
        cases += sorted(mine, key=lambda c: c.at)
    return cases


def load():
    with open(DATA / "cases.pkl", "rb") as file:
        return pickle.load(file)


if __name__ == "__main__":
    import cases as module  # so the pickle names cases.Case, not __main__.Case

    built = module.build()
    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / "cases.pkl", "wb") as file:
        pickle.dump(built, file)
    counted = [r for c in built for r in c.requests if r.counted]
    print(len(built), "waits,", len({c.session for c in built}), "sessions,", len({c.site for c in built}), "sites")
    print(len(counted), "counted requests; size known for %d%%; never answered %d" % (
        100 * sum(r.size > 0 for r in counted) / len(counted), sum(r.first == NEVER for r in counted)))
    waits = [c for c in built if c.requests]
    print("waits with any request:", len(waits), "| first wait of a session:", len({c.session for c in built}))
