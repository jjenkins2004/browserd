"""Scores formulas on the simulated connections. python3 contest.py build writes the slowed cases to DATA;
python3 contest.py FILE... scores the FORMULAS of each file of formulas/, on the sites kept for tuning, or on the
held-back ones with --check."""
import collections
import hashlib
import importlib
import pickle
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import judge
import network
from cases import DATA, load

SEEDS = 3
EASY = 1_000
NEEDED_CUT = 5
DEARER_CUT = 10
OTHER_CUT = 1
WORKERS = 3


def held_back(site):
    return hashlib.sha256(site.encode()).digest()[0] % 3 == 0


def slow(job):
    part, connection, seed = job
    mine = [case for case in load() if held_back(case.site) == (part == "check")]
    hard, easy = [], []
    for prepared in judge.prepare(network.slowed(mine, connection, seed)):
        outcome = judge.run(prepared, judge.NoLimit())
        if outcome.waited < EASY:
            easy.append(outcome)
        else:
            hard.append(prepared)
    return hard, easy


def build():
    with ProcessPoolExecutor(WORKERS) as pool:
        for part in ("tune", "check"):
            jobs = [(part, connection, seed) for connection in network.connections() for seed in range(SEEDS)]
            out = {(job[1].name, job[2]): made for job, made in zip(jobs, pool.map(slow, jobs))}
            for key, (hard, easy) in out.items():
                print(part, *key, len(hard), "hard", len(easy), "easy")
            fresh = DATA / (part + ".new")
            with open(fresh, "wb") as file:
                pickle.dump(out, file)
            fresh.rename(DATA / (part + ".pkl"))


def read(name="tune"):
    with open(DATA / (name + ".pkl"), "rb") as file:
        return pickle.load(file)


def cost(outcomes, needed_cut=NEEDED_CUT):
    totals, sessions = collections.defaultdict(float), collections.defaultdict(set)
    for o in outcomes:
        totals[o.site] += o.waited / 1000 + (needed_cut if o.needed_cut else OTHER_CUT if o.how != "quiet" else 0)
        sessions[o.site].add(o.session)
    each = {site: total / len(sessions[site]) for site, total in totals.items()}
    return sum(each.values()) / len(each), each


def outcomes(make, slowed):
    out = collections.defaultdict(list)
    for (connection, _), (hard, easy) in slowed.items():
        out[connection] += easy + [judge.run(prepared, make()) for prepared in hard]
    return out


def better(each, base):
    draw, sites = random.Random(0), sorted(each)
    wins = sum(sum(each[s] - base[s] for s in draw.choices(sites, k=len(sites))) < 0 for _ in range(2_000))
    return 100 * wins / 2_000


def table(formulas, slowed):
    bases, totals = {}, collections.defaultdict(lambda: [0.0, 0.0])
    for name, make in {"today": judge.Today, **formulas}.items():
        for connection, found in outcomes(make, slowed).items():
            (mean, each), (dearer, _) = cost(found), cost(found, DEARER_CUT)
            bases.setdefault(connection, each)
            totals[name][0] += mean
            totals[name][1] += dearer
            sessions = len({o.session for o in found})
            cuts = sum(o.needed_cut for o in found)
            print("%-54s %-30s cost %5.2f, %5.2f if a needed cut costs %d | waited %5.2f s a session, %4.2f of it "
                  "wasted | needed cuts %4.1f in 1,000 waits, %4.1f s short | beats today in %3.0f%% of draws" % (
                      name, connection, mean, dearer, DEARER_CUT, sum(o.waited for o in found) / 1000 / sessions,
                      sum(o.wasted for o in found) / 1000 / sessions, 1000 * cuts / len(found),
                      sum(o.short for o in found) / 1000 / max(1, cuts), better(each, bases[connection])))
    print("mean over the connections")
    for name, (mean, dearer) in totals.items():
        print("%-54s %5.2f %5.2f" % (name, mean / len(bases), dearer / len(bases)))


if __name__ == "__main__":
    import contest

    names = [word for word in sys.argv[1:] if word != "--check"]
    if names == ["build"]:
        contest.build()
    else:
        sys.path.insert(0, str(Path(__file__).with_name("formulas")))
        found = {name: make for file in names for name, make in importlib.import_module(file).FORMULAS.items()}
        contest.table(found, contest.read("check" if "--check" in sys.argv else "tune"))
