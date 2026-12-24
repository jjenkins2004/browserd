"""Ends each live recording where a formula would have ended the wait, and counts those with less than ENOUGH of the
words the page had 20 s after the action. Usage: python3 live/score.py"""
import pickle
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(HERE), str(HERE / "formulas")]
import judge
from cases import DATA, NEVER, Case, Request
from finalists import FORMULAS

ENOUGH = 0.9
CONNECTIONS = ("home", "weak", "moving")


def case(recording):
    requests = []
    for r in recording["requests"]:
        done = NEVER if r["last"] is None else r["last"]
        host, _, path = r["url"].partition("/")
        requests.append(Request(r["sent"], done if r["first"] is None else r["first"], done, r["type"], host, path, 0,
                                r["counted"]))
    return Case("", recording["site"], "", recording["at"], recording["acted"], recording["until"],
                sorted(requests, key=lambda r: r.sent), sorted(recording["changes"]),
                [(a, NEVER if b is None else b) for a, b in recording["navigation_spans"]], recording["animations"],
                False)


def history(case):
    earlier = [judge.Answer(-1, r.first - r.sent, r.kind)
               for r in sorted(case.requests, key=lambda r: r.first) if r.first != NEVER] if case else []
    return judge.History(earlier, [], frozenset(), [])


def shown(recording, at):
    final = set(recording["texts"][-1][1].split())
    now = [text for when, text in recording["texts"] if when <= at + 130]
    return len(final & set(now[-1].split())) / len(final) if final and now else 1.0


def main():
    recordings = {file.stem: pickle.loads(file.read_bytes()) for file in sorted((DATA / "live").glob("*.pkl"))}
    print("%-58s" % "" + "".join("%-40s" % name for name in CONNECTIONS))
    for name, make in {"today": judge.Today, **FORMULAS}.items():
        cells = []
        for connection in CONNECTIONS:
            waited, short = [], []
            for stem, recording in recordings.items():
                page, where, action = stem.rsplit("-", 2)
                if where != connection:
                    continue
                loaded = recordings.get("%s-%s-load" % (page, where)) if action != "load" else None
                formula, this = make(), case(recording)
                formula.start(history(case(loaded) if loaded else None))
                ms, how = judge.wait(this, formula)
                waited.append(ms)
                if shown(recording, this.acted + ms) < ENOUGH:
                    short.append((stem, how))
            cells.append("%5.2f s a wait, short %2d, by a limit %2d" % (
                sum(waited) / 1000 / len(waited), len(short), sum(how != "quiet" for _, how in short)))
        print("%-58s" % name + "".join("%-40s" % cell for cell in cells))


if __name__ == "__main__":
    main()
