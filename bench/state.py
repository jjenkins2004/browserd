"""What a batch's folder holds and what is still to do in it. README.md, "A batch", says what its files are."""
import collections
import functools
import json
import os
import re
import subprocess
import sys
import threading
import time

import landing
import machine
import paths
import transcripts

FILE = re.compile(r"(.+-r\d+)\.(.+)")
MEANT = ("arm", "browser_version", "model", "benchmark_version", "quick")
DONE, RUNNING, CUT, TODO = "done", "running", "cut off", "to do"
TIMEOUT = 900  # seconds a run may take before it is killed and counted as timed out
# Held to move a run's files, to write a folder's view and to change abort.py's ledger. An abort takes it for good, so
# nothing lands after it: an agent it killed would count as timed out.
lock = threading.RLock()


def save(path, data):
    whole = path.with_name(path.name + ".tmp")
    whole.write_text(json.dumps(data, indent=1), encoding="utf-8")
    machine.replace(whole, path)


def read(folder):
    return json.loads((folder / "config.json").read_text(encoding="utf-8"))


def plan(folder):
    config = read(folder)
    if "plan" not in config:
        raise SystemExit("%s is from before a folder held its plan: it can be shown, not carried on" % folder.name)
    return config["plan"]


def create(about, pins, plan):
    now = time.localtime()
    folder = paths.RESULTS / ("%s_%s" % (time.strftime("%Y-%m-%d_%H-%M-%S", now), about["browser_version"]))
    folder.mkdir(parents=True)
    save(folder / "config.json", {"benchmark": "everyday", **about, "machine": machine.NAME,
                                  "started": time.strftime("%Y-%m-%d %H:%M:%S", now), "pins": pins, "plan": plan,
                                  "starts": []})
    write(folder)
    return folder


def find(about):
    meant = {"machine": machine.NAME, **{key: about[key] for key in MEANT}}
    for path in sorted(paths.RESULTS.glob("*/config.json"), reverse=True):
        config = json.loads(path.read_text(encoding="utf-8"))
        if all(config.get(key) == value for key, value in meant.items()):
            return path.parent
    return None


def differs(folder, pins):
    held = read(folder)["pins"]
    return ["%s was %s and is now %s" % (pin, held.get(pin), pins.get(pin))
            for pin in sorted(held.keys() | pins.keys()) if held.get(pin) != pins.get(pin)]


def add(folder, wanted):
    held = plan(folder)
    save(folder / "config.json", {**read(folder), "plan": held | {
        task: max(runs, held.get(task, 0)) for task, runs in wanted.items()}})
    write(folder)


def start(folder, commit, chrome):
    plan(folder)
    with lock:
        for name in [name for name, run in runs(folder).items() if run["state"] != DONE]:
            if any(folder.glob(name + ".*")):
                _move(folder, name, CUT + ": the batch was killed")
        config, pid = read(folder), os.getpid()
        config["starts"].append({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "commit": commit, "chrome": chrome,
                                 "pid": pid, "born": machine.births([pid])[pid]})
        save(folder / "config.json", config)
        write(folder)


def redo(folder, names):
    held, found = plan(folder), runs(folder)
    chosen = {name: [run for run in found if name in (run, run.rpartition("-r")[0])] for name in names}
    if unknown := [name for name, its in chosen.items() if not its]:
        raise SystemExit("%s has no %s to do again. Its tasks: %s; one run of a task is <task>-r<n>"
                         % (folder.name, ", ".join(unknown), ", ".join(held)))
    with lock:
        for run in sorted({run for its in chosen.values() for run in its}):
            if any(folder.glob(run + ".*")):
                _move(folder, run, "asked for again")
        write(folder)


def land(folder, name):
    with lock:
        if (landed := folder / (name + ".jsonl")).exists():
            raise FileExistsError("%s has a result in %s already" % (name, folder.name))
        machine.replace(folder / (name + ".part"), landed)
        write(folder)


def set_aside(folder, name, why):
    with lock:
        _move(folder, name, why)
        write(folder)


def _move(folder, name, why):
    # The transcript first: with it gone, what a kill leaves here reads as cut off, never as a run that counts.
    files = sorted(folder.glob(name + ".*"), key=lambda path: path.suffix not in (".jsonl", ".part"))
    landing.set_aside("%s-%s" % (folder.name, name), why, *files)


@functools.cache  # a landed transcript is not written to again, and the view is written at each change
def _timed_out(path, written):
    return not transcripts.results(path.read_text(encoding="utf-8", errors="replace"))


def verdict(folder, name):
    try:
        return json.loads((folder / (name + ".grade.json")).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def runs(folder):
    config, kinds, asides = read(folder), collections.defaultdict(set), {}
    for path in folder.iterdir():
        if file := FILE.fullmatch(path.name):
            kinds[file[1]].add(file[2])
    for path in sorted(paths.INVALID.glob(folder.name + "-*/why.txt")):
        name = path.parent.name.removeprefix(folder.name + "-").rpartition("-")[0]
        asides[name] = path.read_text(encoding="utf-8").strip()
    last = config.get("starts", [])[-1:]
    alive = [start for start in last if machine.births([start["pid"]]).get(start["pid"]) == start["born"]]
    planned = ["%s-r%d" % (task, rep) for task, wanted in config.get("plan", {}).items()
               for rep in range(1, wanted + 1)]
    found: dict[str, dict] = {}
    for name in [*planned, *sorted(kinds.keys() - set(planned))]:
        why = asides.get(name, "")
        if "jsonl" in kinds[name]:
            path, grade = folder / (name + ".jsonl"), verdict(folder, name) or {}
            run = found[name] = {"state": DONE, "passed": grade.get("passed"), "share": grade.get("share")}
            if _timed_out(path, path.stat().st_mtime_ns):
                run["timed_out"] = True
        elif "part" in kinds[name] and alive:
            found[name] = {"state": RUNNING}
        elif kinds[name]:
            found[name] = {"state": CUT}
        else:
            found[name] = {"state": CUT if why.startswith(CUT) else TODO, **({"why": why} if why else {})}
    return found


def left(folder, wanted=None):
    # Every task's first run, then every second one, so that a batch that is stopped has some of each task.
    found, wanted = runs(folder), plan(folder) if wanted is None else wanted
    return [(task, rep) for rep in range(1, max(wanted.values(), default=0) + 1) for task, number in wanted.items()
            if rep <= number and found.get("%s-r%d" % (task, rep), {}).get("state") != DONE]


def summary(folder):
    return _summary(runs(folder))


def _summary(found):
    counts = collections.Counter(run["state"] for run in found.values())
    timed_out = sum("timed_out" in run for run in found.values())
    return ", ".join(["%d of %d runs done%s" % (counts[DONE], len(found),
                                                " (%d timed out)" % timed_out if timed_out else ""),
                      *("%d %s" % (counts[state], state) for state in (RUNNING, CUT, TODO) if counts[state])])


def typed(argv):
    return subprocess.list2cmdline(argv)  # not shlex's quotes, which Windows' shells do not take


def carry_on(folder):
    return typed([sys.executable, str(paths.BENCH / "measure.py"), folder.name])


def write(folder):
    with lock:
        missing, found = left(folder), runs(folder)
        save(folder / "runs.json", {
            "summary": _summary(found),
            "carry_on": carry_on(folder) if missing else None,
            "left": ["%s-r%d" % run for run in missing],
            "written": "%s by pid %d; with that gone, a run shown as running was cut off"
                       % (time.strftime("%Y-%m-%d %H:%M:%S"), os.getpid()),
            "runs": found})


def status(folders):
    blocks = []
    for folder in folders or [path.parent for path in sorted(paths.RESULTS.glob("*/config.json"))]:
        config = read(folder)
        missing = "plan" in config and left(folder)
        if not folders and not missing:
            continue
        found = runs(folder)
        lines = ["%s  %s" % (folder.name, config["model"]), "  " + _summary(found)]
        for state in (RUNNING, CUT, TODO):
            if names := [name for name, run in found.items() if run["state"] == state]:
                lines.append("  %s: %s" % (state, ", ".join(names)))
        if missing:
            lines.append("  carry on with: " + carry_on(folder))
        blocks.append("\n".join(lines))
    return "\n".join(blocks) or "no batch is unfinished"
