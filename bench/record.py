#!/usr/bin/env python3
"""Record the sites of everyday's tasks, which every counted run then replays:

    python bench/record.py [--tasks a,b] [--passes 3] [--again] [--browserd main]

Each pass has an agent do each task once on the live sites, in Testbed's Chrome with browserd, one at a time: a task is
recorded a few times, as a replay times each answer by the median over its recordings. The routes no agent run is sure
to take are visited and recorded too (suites/needs/, which holds all a task takes besides its runs), most after the
passes. Each run and each page of a route (a URL it opens, with the route's steps run on it) is checked before it
joins the task's recording, and a bad one is set aside in _invalid/ with the reason (landing.py). A route ends
at the first bot check, wait page, sign-in page or refusal it meets: the pages before it are kept, and no other route
opens that site until the next start. Then the texts of pages some tasks' lines read are saved into the recordings, and
last the recordings' rows in the list counted runs are held to (manifest.py) are written, for a commit.

Run it in a terminal, with Testbed's Chrome closed: it opens and closes that itself, and serves browserd at the commit
--browserd names. Before each pass it waits there for a person to undo, in that Chrome, what a script may not; with no
terminal, the tasks that need one are left out. Stopped at any point and started again, it does what is missing: a
task's runs up to --passes, those set aside, and each page of a route not in its recording, one whose URL or steps
changed included. It fails when something is still missing at the end, and says what.

A task's recording is of one day, since its pages take the day of its first run for today: once that day is over,
nothing more is added to it, and --again sets it aside with its runs, to record the tasks named from the start.
"""
import argparse
import datetime
import json
import re
import sys
import time
import typing
import urllib.parse

import abort
import landing
import machine
import manifest
import paths
import replaychrome
import run
from chrome import browsers
from harness import TOOLS
from harness.browserd import Browserd
from suites import everyday, testbed
from suites.everyday import evidence
from suites.everyday.task import REPLAY_FILE

# Hashed into the tokens in each landed.txt, for a route's page with the word "route" in pages(): with either renamed,
# every one would count as not recorded. run.py says the same of RECORD.
EXP, ARM = "v2rec-everyday", run.RECORD
RUNS = paths.DATA / "recordings" / EXP  # the agents' runs, which every start adds to: they are no results
MODEL = "claude-sonnet-5-5"
BROWSERD = typing.cast(Browserd, TOOLS["browserd"])  # by name, as the steps in suites/needs/ are browserd's
SETTLE = 3  # seconds a visited page gets, once open and after each step, to fetch what it loads late
DRAWN = 4  # seconds a page whose text is saved gets after its script: Maps fills in each trip's details last


def transcript(task_id, rep):
    return RUNS / ("%s-r%d.jsonl" % (task_id, rep))


def missing(task_id, passes):
    """The task's first run up to passes that is not done, or None."""
    return next((rep for rep in range(1, passes + 1) if not run.finished(transcript(task_id, rep))), None)


def closed(task_id):
    """Why nothing more may join the task's recording, or None."""
    clock = manifest.RECORDINGS / task_id / "clock.json"
    if not clock.exists():
        return None
    day = datetime.date.fromtimestamp(json.loads(clock.read_text(encoding="utf-8"))["anchor"] / 1000)
    if day != datetime.date.today():
        return "its recording is of %s; --again sets it aside" % day
    return None


def walls(task, token):
    return landing.walls(landing.LANDINGS / token, task.page_hosts)


def testbed_open():
    return abort.opened(testbed.CHROME.port, browsers.folder(testbed.CHROME.name))


def visit(entry, reasons_to_stop=lambda: []):
    at = "browserd's session"
    try:
        with BROWSERD.session(testbed.CHROME) as call:  # its end closes the tabs
            for url in entry["open"]:
                at = url
                tab = call("tab_open", url=url).split()[0]
                time.sleep(SETTLE)
                for step in entry["steps"]:  # each a queue of its own, as one of over 50s answers before it is done
                    at = "%s at %s" % (url, json.dumps(step)[:200])
                    if reasons := reasons_to_stop():
                        return "; ".join(reasons)
                    call("queue", tab=tab, steps=[step])
                    time.sleep(SETTLE)
    except (OSError, ValueError, RuntimeError) as exc:
        return "%s stopped: %s" % (at, exc)
    return None


def land(task, token, path, name, why):
    """Add what token recorded to the task's recording; or, when why or a check of it says it is bad, set it aside
    with what is beside path, as name: what was wrong, or None."""
    folder = landing.LANDINGS / token
    if why is None:
        hanging = json.loads(path.with_suffix(REPLAY_FILE).read_text(encoding="utf-8"))["errors"]
        why = "; ".join(walls(task, token) + hanging) or None
    if why is None:
        landing.add(task.id, token)
        return None
    if not folder.exists():  # it never began
        return why
    return "%s; set aside in %s" % (why, landing.set_aside(name, why, folder, *path.parent.glob(path.stem + ".*")))


def land_run(task, rep):
    """land() for an agent run, which is bad too when it did not finish or says it was blocked."""
    path = transcript(task.id, rep)
    token = run.token(EXP, ARM, task.id, rep)
    if run.finished(path):
        reply = evidence.final_reply(path.read_text(encoding="utf-8", errors="replace"))
        said = "".join(re.findall(r"^\W*BLOCKED:\s*(.*)", reply, re.M)[-1:])
        why = None if said.lower().startswith("none") else "its reply says BLOCKED: %s" % (said or "(nothing)")
    else:
        why = "the run did not finish"
    problem = land(task, token, path, "%s-%s-r%d" % (EXP, task.id, rep), why)
    print("%s r%d: %s" % (task.id, rep, problem or "recorded"), flush=True)
    return problem


def ask_person(tasks):
    """Have a person at the terminal do what each of tasks needs first: those left out, all of them with no terminal."""
    skipped = []
    for task_id, task in tasks.items():
        print("\n%s needs a person first, in Testbed's Chrome, which this opens:\n  %s" % (
            task_id, browsers.by_hand(testbed.CHROME.name, task.start)))
        for step in task.needs["by_hand"]:
            print("  - " + step)
        try:
            if input("Press Enter once it is done, or type skip to leave the task out until the next start: "):
                skipped.append(task_id)
        except EOFError:
            skipped.append(task_id)
    if machine.chrome_pid(browsers.folder(testbed.CHROME.name)):
        print("Quit Testbed's Chrome, and the recording goes on.", flush=True)
        while machine.chrome_pid(browsers.folder(testbed.CHROME.name)):
            time.sleep(1)
    return skipped


def make_ready(task):
    if why := closed(task.id):
        return why
    for entry in task.needs["before"]:
        # A wait page can take the tab away as it passes, which fails the visit; the next one then meets no wait page.
        if problem := visit(entry) and visit(entry):
            return "not recorded, as a visit before it failed (%s): %s" % (entry["why"], problem)
    return None


def one_run(task, rep):
    """The task's before visits, then its agent run: what went wrong, or None."""
    if why := make_ready(task):
        return why
    run.batch(RUNS, BROWSERD, [], testbed.CHROME, [(task.id, rep)], MODEL, recording=True)
    return land_run(task, rep)


def agent_pass(tasks, passes):
    """One more agent run of each of tasks that is short of passes of them: {task id: what went wrong}."""
    due = {task_id: rep for task_id in tasks if (rep := missing(task_id, passes))}
    by_hand = {task_id: tasks[task_id] for task_id in due if tasks[task_id].needs["by_hand"] and not closed(task_id)}
    # For all tasks at once, to be free to leave once the runs start; and before our Chrome opens on the same folder.
    skipped = ask_person(by_hand) if by_hand else []
    wrong = dict.fromkeys(skipped, "not run, as what it needs a person for was not done")
    if due.keys() - wrong.keys():
        with testbed_open():
            for task_id, rep in due.items():
                if task_id not in wrong and (problem := one_run(tasks[task_id], rep)):
                    wrong[task_id] = problem
    return wrong


def pages(task_id, route):
    found = {}
    for n, url in enumerate(route["open"], 1):
        page = {**route, "why": "", "open": [url]}
        # Named by what it does, to be recorded again once that is changed, and not when its why is reworded.
        does = task_id + json.dumps(page, sort_keys=True)
        found[run.token(EXP, "route", does, route["open"][:n].count(url))] = page
    return found


def opened_hosts(visits):
    return {urllib.parse.urlsplit(url).hostname for entry in visits for url in entry["open"]}


def record_route(task, route, checked):
    asked, landed = pages(task.id, route), landing.landed(task.id)
    due = {token: page for token, page in asked.items() if token not in landed}
    if not due:
        return None
    if route.get("first") and set(landed) - asked.keys():
        return "the route it has to begin with is not all in it; --again sets the recording aside"
    if not route.get("first") and not (manifest.RECORDINGS / task.id).exists():
        return "not recorded, as the task has no agent run yet"
    if met := opened_hosts([route, *task.needs["before"]]) & checked:
        return "%s left for the next start, as a route met a bot check on %s" % (route["open"][0], ", ".join(met))
    if why := make_ready(task):
        return why
    try:
        task.prepare(testbed.CHROME, recording=True)
    except (OSError, RuntimeError) as exc:
        return "its Chrome could not be made ready: %s" % exc
    for token, page in due.items():
        path = RUNS / (token + ".jsonl")
        with task.during(testbed.CHROME, path, token):
            problem = visit(page, lambda: walls(task, token))
        if walls(task, token):
            checked |= opened_hosts([route])
        problem = land(task, token, path, "%s-%s-route" % (EXP, task.id), problem)
        print("%s, the route's page %s: %s" % (task.id, page["open"][0], problem or "recorded"), flush=True)
        if problem:
            return problem
    return None


def record_routes(tasks, first, checked):
    """Record the routes of tasks that come first in a recording, or the others: {task id: what went wrong}."""
    wrong = {}
    for task_id, task in tasks.items():
        problems = []
        for route in task.needs["routes"]:
            if route.get("first", False) == first and (problem := record_route(task, route, checked)):
                problems.append("a route: " + problem)
        if problems:
            wrong[task_id] = "; ".join(problems)
    return wrong


def save_texts(task_id, texts):
    """Write texts/<name>.json into the recording for each page of texts (suites/needs/) where it is missing or older
    than the recording: a list of the different texts the replayed page showed over the loads recorded of it, for a
    task's lines to read what no stored answer says in the open, such as Google Maps' trips, which it sends encrypted.
    What went wrong, one line for each page that has none."""
    folder, problems = manifest.RECORDINGS / task_id, []
    responses = folder / "entries.jsonl"
    entries = [json.loads(line) for line in responses.read_text(encoding="utf-8").splitlines()]
    for page in texts:
        out = folder / "texts" / (page["name"] + ".json")
        if out.exists() and out.stat().st_mtime >= responses.stat().st_mtime:
            continue
        loads = sum(entry["type"] == "Document" and entry["url"] == page["url"] for entry in entries)
        if not loads:
            problems.append("no text of its page %s: no load of %s is recorded" % (page["name"], page["url"]))
            continue
        shown, why = [], None
        with replaychrome.replayed(folder, page["url"], browsers.free_port()) as tab:
            for load in range(loads):
                if load:
                    tab.open(page["url"])
                try:
                    tab.evaluate("(%s)()" % page["script"])
                except RuntimeError as exc:  # a load that lacks an answer the script asks for
                    why = exc
                    continue
                time.sleep(DRAWN)
                shown.append(tab.evaluate("document.body.innerText"))
        if shown:
            out.parent.mkdir(exist_ok=True)
            out.write_text(json.dumps(list(dict.fromkeys(shown)), ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            problems.append("no text of its page %s: %s" % (page["name"], why))
    return problems


def record(tasks, passes, version):
    checked = set()  # the hosts where a route met a bot check in this start
    with testbed_open():
        BROWSERD.start(version, [testbed.CHROME], RUNS / "server.log", abort.start)
        unbegun = record_routes(tasks, first=True, checked=checked)
    begun = {task_id: task for task_id, task in tasks.items() if task_id not in unbegun}
    left = {}
    for _ in range(passes):  # a task that failed is left for the next start: its site may need time or a person
        left |= agent_pass({task_id: task for task_id, task in begun.items() if task_id not in left}, passes)
    with testbed_open():
        return [unbegun, left, record_routes(begun, first=False, checked=checked)]


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--tasks", help="comma-separated task ids (default: every task with a site to "
                                        "record, but those held)")
    parser.add_argument("--passes", type=int, default=3, help="agent runs of each task in all")
    parser.add_argument("--again", action="store_true", help="first set aside what --tasks have")
    parser.add_argument("--browserd", default="main", help="the commit of browserd to record with (%(default)s)")
    args = parser.parse_args()
    if args.again and not args.tasks:
        parser.error("--again takes --tasks")
    tasks = {task_id: task for task_id, task in everyday.load().items() if task.on_recording}
    if args.tasks:
        tasks = {task_id: tasks[task_id] for task_id in args.tasks.split(",")}
    else:
        tasks = {task_id: task for task_id, task in tasks.items() if not task.needs["held"]}
    version = BROWSERD.version(args.browserd)
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / "config.json").write_text(json.dumps({"benchmark": "everyday", "arm": ARM, "plan": {}}), encoding="utf-8")
    machine.hold(abort.LEDGER)
    abort.alone()
    BROWSERD.check([testbed.CHROME.name], abort.opened)

    if args.again:
        for task_id in tasks:
            runs = RUNS.glob(task_id + "-r*")
            aside = landing.set_aside("%s-%s" % (EXP, task_id), "recorded again from the start",
                                      manifest.RECORDINGS / task_id, *runs)
            print("%s: what it had is in %s" % (task_id, aside))
    # --again is done by here: what carries on after a stop would set aside what this start records.
    abort.armed(RUNS, [sys.executable, *(word for word in sys.argv if word != "--again")])
    # Runs this command was stopped after, before it checked them.
    for task_id, task in tasks.items():
        for rep in range(1, args.passes + 1):
            token = run.token(EXP, ARM, task_id, rep)
            if (run.finished(transcript(task_id, rep)) and token not in landing.landed(task_id)
                    and (landing.LANDINGS / token).exists()):
                land_run(task, rep)

    try:
        found = record(tasks, args.passes, version)
    finally:
        abort.close()
    recorded = [task_id for task_id in tasks if (manifest.RECORDINGS / task_id).exists()]
    found.append({task_id: "; ".join(problems) for task_id in recorded
                  if (problems := save_texts(task_id, tasks[task_id].needs["texts"]))})
    manifest.write(recorded)
    wrong = ["%s: %s" % pair for problems in found for pair in problems.items()]
    if wrong:
        raise SystemExit("Still missing:\n  " + "\n  ".join(wrong))


if __name__ == "__main__":
    main()
