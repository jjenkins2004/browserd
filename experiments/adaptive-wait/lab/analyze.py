"""Prints the two tables behind the page-load rule of ../network.py, from slowload.py's loads: how far each rule puts a
page's events from when they came, and what a slowed processor does to its pauses. Usage: python3 analyze.py"""
import bisect
import collections
import itertools
import math
import pickle
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cases import COUNTED, DATA

MOST_LOAD = 40
SILENCE = 50
SHORTEST_PAUSE = 5
SHOWN = 0.95
ROW = "%-12sx%.1f / x%.1f   silence %4.0f / %4.0f / %4.0f / %4.0f   late %4.0f / %4.0f / %4.0f / %4.0f"


@dataclass
class Request:
    kind: str
    main: bool
    sent: float
    response: float
    done: float
    asked_by: str
    set_time: float
    late: float | None


class Load:
    def __init__(self, saved):
        start = saved["hops"][0][0]
        self.requests, seen = {}, collections.Counter()
        for sent, kind, main, navigation, _, response, done, about in saved["hops"]:
            name = about["method"], kind, about["stable"]
            seen[name] += 1
            first = next((at for at in (response, done) if at is not None), math.inf)
            given = about.get("given")
            late = first - given["at"] - given["new_ms"] if given and given["answer"] != "missed" else None
            self.requests[(*name, seen[name])] = Request(
                kind, main is not None, sent - start, first - start, (first if done is None else done) - start,
                about["by"], given["new_ms"] if given else 0, None if navigation or first == math.inf else late)
        self.answers = sorted((request.done, key) for key, request in self.requests.items()
                              if request.kind in COUNTED and request.done < math.inf)
        self.marks = {}
        for at, mark in saved["marks"]:
            if len(mark) >= 4:
                self.marks.setdefault(mark, at - start)
        self.ready = next(at for at, phase, *_ in saved["nav"] if phase == "dcl") - start
        self.changes = [at - start for at in saved["changes"]]
        self.animations = [(begun - start, over - start) for begun, over in saved["anim"]]
        words = [(at - start, set(text.split())) for at, text in saved["text"]]
        final = words[-1][1]
        self.shown = next(at for at, there in words if len(final & there) >= SHOWN * len(final))


def loads():
    found = collections.defaultdict(lambda: collections.defaultdict(list))
    for file in sorted((DATA / "lab" / "calm").glob("*.pkl")):
        page, model, _ = file.stem.split("-")
        saved = pickle.loads(file.read_bytes())
        if max(saved["busy"]) <= MOST_LOAD:
            found[page][model].append(Load(saved))
    return found


def events(before, after):
    found = [(request.sent, after.requests[key].sent, key) for key, request in before.requests.items()
             if key in after.requests]
    for at, marks in itertools.groupby(before.marks, before.marks.get):
        there = [after.marks[mark] for mark in marks if mark in after.marks]
        if there:
            found.append((at, statistics.median(there), None))
    return sorted(found, key=lambda event: event[0])


def answered_by(load, at):
    return load.answers[:bisect.bisect_right(load.answers, at, key=lambda answer: answer[0])]


def nothing_moves(before, after):
    return lambda at, later: 0


def last_answer(within):
    def rule(before, after):
        def shift(at, later):
            for answered, key in reversed(answered_by(before, at)):
                if at - answered > within:
                    break
                if key in later:
                    return later[key]
            return 0
        return shift
    return rule


def gate(before, after):
    asked = [key for key, request in before.requests.items() if key in after.requests and request.main
             and request.kind in ("Script", "Stylesheet") and request.asked_by in ("parser", "other")
             and request.done <= before.ready + 5]
    opens = max(before.requests[key].done for key in asked)
    document = next(iter(before.requests))

    def shift(at, later):
        if at < opens:
            return later.get(document, 0)
        return max(before.requests[key].done + later[key] for key in asked) - opens
    return shift


RULES = {"nothing moves": nothing_moves, "last answer within 50 ms": last_answer(50),
         "last answer within 200 ms": last_answer(200), "last answer": last_answer(math.inf), "gate": gate}


def errors(before, after, rule, real):
    shift, later, found = rule(before, after), {}, []
    for at, came, key in events(before, after):
        moved = shift(at, later)
        if key is None:
            found.append(abs(at + moved - came))
            continue
        old, new = before.requests[key], after.requests[key]
        if old.kind not in COUNTED:
            continue
        if old.main:
            found.append(abs(at + moved - came))
        if old.done < math.inf:
            timed = real and new.done < math.inf
            later[key] = moved + (new.done - new.sent - (old.done - old.sent) if timed else new.set_time - old.set_time)
    return found


def quantile(values, share):
    return sorted(values)[min(len(values) - 1, int(share * len(values)))]


def rule_table(pages):
    pairs = {"recorded twice": [models["recorded"][:2] for models in pages.values()],
             "patchy": [(models["recorded"][0], load) for models in pages.values() for load in models["patchy"]],
             "one held 3 s": [(models["recorded"][0], load) for models in pages.values()
                              for model in ("hold1", "hold2") for load in models[model]]}
    print("How far each rule is off, ms: median / 90%, the mean over the pairs of loads")
    print("%-44s%20s%20s" % ("", "real answer times", "set delays only"))
    for name, compared in pairs.items():
        for rule, make in RULES.items():
            cells = []
            for real in (True, False):
                off = [errors(before, after, make, real) for before, after in compared]
                cells.append("%.0f / %.0f" % tuple(statistics.mean(quantile(each, share) for each in off)
                                                   for share in (0.5, 0.9)))
            print("%-16s%-28s%20s%20s" % (name, rule, *cells))


def pause_growth(before, after):
    old, new = 0, 0
    for at, came, _ in events(before, after):
        first, second = answered_by(before, at)[-1:], answered_by(after, came)[-1:]
        if first and second and first[0][1] == second[0][1] and at - first[0][0] >= SHORTEST_PAUSE:
            old += at - first[0][0]
            new += came - second[0][0]
    return new / old


def longest_silence(load):
    busy = [(request.sent, request.response) for request in load.requests.values()
            if request.kind in COUNTED and request.main]
    busy += [(at, at) for at in load.changes] + load.animations + [(load.shown, load.shown)]
    longest, until = 0, load.ready
    for begun, over in sorted(busy):
        if begun <= load.shown:
            longest, until = max(longest, begun - until), max(until, over)
    return longest if longest > SILENCE else 0


def lateness(load):
    return quantile([request.late for request in load.requests.values()
                     if request.kind in COUNTED and request.late is not None], 0.5)


def processor_table(pages):
    print("\nHow many times as long the pauses from an answer to what follows are on a processor 4 / 12 times slower")
    print("Then, ms, recorded / recorded again / 4 / 12 times slower: the longest silence between DOMContentLoaded and")
    print("the text being there, and how much later than set the median answer reaches the page")
    rows = []
    for page, models in pages.items():
        compared = [*models["recorded"][:2], models["cpu4"][0], models["cpu12"][0]]
        rows.append([pause_growth(compared[0], load) for load in compared[2:]]
                    + [measure(load) for measure in (longest_silence, lateness) for load in compared])
        print(ROW % (page, *rows[-1]))
    print(ROW % ("median", *map(statistics.median, zip(*rows))))


if __name__ == "__main__":
    found = loads()
    rule_table(found)
    processor_table(found)
