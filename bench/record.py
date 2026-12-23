#!/usr/bin/env python3
"""Record the sites of everyday's tasks, which every counted run then replays:

    python bench/record.py [--tasks a,b] [--passes 3] [--again]

Each pass has an agent do each task once on the live sites, one at a time (run.py's `record` arm, through chain.py): a
task is recorded a few times, as a replay times each answer by the median over its recordings. The routes no agent run
is sure to take are visited and recorded too (suites/needs/, which holds all a task takes besides its runs), most after
the passes. Each run and each page of a route (a URL it opens, with the route's steps run on it) is checked before it
joins the task's recording, and a bad one is set aside in results/_invalid/ with the reason (landing.py). A route ends
at the first bot check, wait page, sign-in page or refusal it meets: the pages before it are kept, and no other route
opens that site until the next start. Then the texts of pages some check scripts read are saved into the recordings
(pagetexts.py), and last the recordings' rows in the list counted runs are held to (manifest.py) are written, for a
commit.

Run it in a terminal, with the Testbed profile served by nextserver.py on 9250 from a worktree of the wait branch, whose
expect step suites/needs/ uses, and no one else using its Chrome. Before each pass it waits there for a person to undo
what a script may not; with no terminal, the tasks that need one are left out. Stopped at any point and started again,
it does what is missing: a task's runs up to --passes, those set aside, and each page of a route not in its recording,
one whose URL or steps changed included. It fails when something is still missing at the end, and says what.

A task's recording is of one day, since its pages take the day of its first run for today: once that day is over,
nothing more is added to it, and --again sets it aside with its runs, to record the tasks named from the start.
"""
import argparse
import contextlib
import datetime
import json
import signal
import threading
import time
import urllib.parse

import run  # first, as it puts the repo on the import path, for replay.py
import browserd_call
import chain
import landing
import manifest
import measure
import pagetexts
import paths
import procs
from browser.chrome import cdp
from suites import checks, everyday, needs, testbed

CHAIN, SUITE, ARM = "v2rec", "everyday", "record"
EXP = "%s-%s" % (CHAIN, SUITE)  # the experiment chain.py runs them as
LOG = paths.RESULTS / (EXP + ".log")
MODEL = measure.MODEL  # the counted runs' model, so that the ways recorded are the ones it takes
stop = threading.Event()  # set by a signal while routes are recorded
SETTLE = 3  # seconds a visited page gets, once open and after each step, to fetch what it loads late


def transcript(task_id, rep):
    return paths.RESULTS / EXP / ARM / ("%s-r%d.jsonl" % (task_id, rep))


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
    # An app may run on a host its site only leads to, as Notion's does.
    hosts = everyday.hosts(task) + needs.load(task["id"])["clear_app_data"]
    return landing.walls(landing.LANDINGS / token, hosts)


def end_if_stopped():
    if stop.is_set():
        raise SystemExit("stopped by a signal")


def visit(entry, label, reasons_to_stop=lambda: []):
    arm = run.ARMS[ARM]
    endpoint = arm["url"]
    try:
        session = browserd_call.start(endpoint, arm["profile"], label)
        try:
            testbed.start(endpoint, session, arm["profile"])  # at the right page size, if it is not running
            for url in entry["open"]:
                end_if_stopped()
                if reasons := reasons_to_stop():
                    return "; ".join(reasons)
                text, failed = browserd_call.call(endpoint, "tab_open", {"session": session, "url": url})
                if failed:
                    return "%s did not open: %s" % (url, text[:300])
                tab = text.split()[0]
                time.sleep(SETTLE)
                for step in entry["steps"]:  # each a queue of its own, as one of over 50s answers before it is done
                    end_if_stopped()
                    if reasons := reasons_to_stop():
                        return "; ".join(reasons)
                    text, failed = browserd_call.call(endpoint, "queue", {"session": session, "tab": tab,
                                                                          "steps": [step]})
                    if failed:
                        return "%s stopped at %s: %s" % (url, json.dumps(step)[:200], text[:300])
                    time.sleep(SETTLE)
                browserd_call.call(endpoint, "tab_close", {"session": session, "tabs": [tab]})
        finally:
            run.close_sessions([session], arm["page"])
    except (OSError, ValueError, RuntimeError, cdp.CdpError) as exc:
        return str(exc)
    return None


def land(task, token, name, why, *files):
    """Add what token recorded to the task's recording; or, when why or a check of it says it is bad, set it aside
    with files, as name: what was wrong, or None."""
    folder = landing.LANDINGS / token
    tally = everyday.RECORDS / (token + ".replay.json")
    if why is None:
        hanging = json.loads(tally.read_text(encoding="utf-8"))["errors"]
        why = "; ".join(walls(task, token) + hanging) or None
    if why is None:
        landing.add(task["id"], token)
        return None
    if not folder.exists():  # it never began
        return why
    return "%s; set aside in %s" % (why, landing.set_aside(name, why, *files, tally, folder))


def land_run(task, rep):
    """land() for an agent run, which is bad too when it did not finish or says it was blocked."""
    path = transcript(task["id"], rep)
    token = run.token(EXP, ARM, task["id"], rep)
    if run.finished(path):
        text = path.read_text(encoding="utf-8", errors="replace")
        said = checks.Run(text, [], landing.LANDINGS / token).blocked
        why = None if said.lower().startswith("none") else "its reply says BLOCKED: %s" % (said or "(nothing)")
    else:
        why = "the run did not finish: see %s" % LOG
    problem = land(task, token, "%s-%s-r%d" % (EXP, task["id"], rep), why,
                   path, path.with_suffix(".part"), path.with_suffix(".err"))
    print("%s r%d: %s" % (task["id"], rep, problem or "recorded"), flush=True)
    return problem


def person_did(task_id, steps):
    """Whether a person at the terminal says steps are done; not, with no terminal."""
    print("\n%s needs a person first:" % task_id)
    for step in steps:
        print("  - " + step)
    try:
        return input("Press Enter once it is done, or type skip to leave the task out until the next start: ") == ""
    except EOFError:
        return False


def make_ready(task):
    if why := closed(task["id"]):
        return why
    for entry in needs.load(task["id"])["before"]:
        label = "before recording " + task["id"]
        # A wait page can take the tab away as it passes, which fails the visit; the next one then meets no wait page.
        if problem := visit(entry, label) and visit(entry, label):
            return "not recorded, as a visit before it failed (%s): %s" % (entry["why"], problem)
    return None


def one_run(task, rep):
    """The task's before visits, then its agent run: what went wrong, or None."""
    if why := make_ready(task):
        return why
    going = chain.suite(CHAIN, ARM, SUITE, "--tasks %s --k %d --jobs 1 --model %s" % (task["id"], rep, MODEL))
    problem = land_run(task, rep)
    if not going:
        raise SystemExit("the batch stopped, and again when resumed: see %s" % LOG)
    return problem


def agent_pass(tasks, passes):
    """One more agent run of each of tasks that is short of passes of them: {task id: what went wrong}."""
    due, wrong = {}, {}
    # The person is asked for all tasks at once, to be free to leave once the runs start.
    for task_id in tasks:
        rep, steps = missing(task_id, passes), needs.load(task_id)["by_hand"]
        if rep is None:
            continue
        if steps and not closed(task_id) and not person_did(task_id, steps):
            wrong[task_id] = "not run, as what it needs a person for was not done"
        else:
            due[task_id] = rep
    for task_id, rep in due.items():
        if problem := one_run(tasks[task_id], rep):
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
    asked, landed = pages(task["id"], route), landing.landed(task["id"])
    due = {token: page for token, page in asked.items() if token not in landed}
    if not due:
        return None
    if route.get("first") and set(landed) - asked.keys():
        return "the route it has to begin with is not all in it; --again sets the recording aside"
    if not route.get("first") and not (manifest.RECORDINGS / task["id"]).exists():
        return "not recorded, as the task has no agent run yet"
    if met := opened_hosts([route, *needs.load(task["id"])["before"]]) & checked:
        return "%s left for the next start, as a route met a bot check on %s" % (route["open"][0], ", ".join(met))
    arm = run.ARMS[ARM]
    if why := make_ready(task) or run.prepare(everyday, task, arm, next(iter(due))):
        return why
    for token, page in due.items():
        with everyday.during(task, arm, token):
            problem = visit(page, "route of " + task["id"], lambda: walls(task, token))
        if walls(task, token):
            checked |= opened_hosts([route])
        problem = land(task, token, "%s-%s-route" % (EXP, task["id"]), problem)
        print("%s, the route's page %s: %s" % (task["id"], page["open"][0], problem or "recorded"), flush=True)
        if problem:
            return problem
    return None


@contextlib.contextmanager
def stoppable():
    # Noted, to stop before the next page or step: raising at once could leave Chrome's settings as recording has them.
    # SIGINT too, as a command that a shell started in the background ignores it.
    before = {sig: signal.signal(sig, lambda *_: stop.set()) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        yield
    finally:
        for sig, handler in before.items():
            signal.signal(sig, handler)
    end_if_stopped()


@stoppable()
def record_routes(tasks, first, checked):
    """Record the routes of tasks that come first in a recording, or the others: {task id: what went wrong}."""
    wrong = {}
    for task_id, task in tasks.items():
        problems = []
        for route in needs.load(task_id)["routes"]:
            end_if_stopped()
            if route.get("first", False) == first and (problem := record_route(task, route, checked)):
                problems.append("a route: " + problem)
        if problems:
            wrong[task_id] = "; ".join(problems)
    return wrong


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", help="comma-separated task ids (default: every task with a site to "
                                        "record, but those held)")
    parser.add_argument("--passes", type=int, default=3, help="agent runs of each task in all")
    parser.add_argument("--again", action="store_true", help="first set aside what --tasks have")
    args = parser.parse_args()
    if args.again and not args.tasks:
        parser.error("--again takes --tasks")
    tasks = {task_id: task for task_id, task in everyday.load().items() if everyday.on_recording(task)}
    if args.tasks:
        tasks = {task_id: tasks[task_id] for task_id in args.tasks.split(",")}
    else:
        tasks = {task_id: task for task_id, task in tasks.items() if not needs.load(task_id)["held"]}
    paths.RESULTS.mkdir(parents=True, exist_ok=True)
    procs.keep_awake()

    if args.again:
        for task_id in tasks:
            runs = transcript(task_id, 1).parent.glob(task_id + "-r*")
            aside = landing.set_aside("%s-%s" % (EXP, task_id), "recorded again from the start",
                                      manifest.RECORDINGS / task_id, *runs)
            print("%s: what it had is in %s" % (task_id, aside))
    # Runs this command was stopped after, before it checked them.
    for task_id, task in tasks.items():
        for rep in range(1, args.passes + 1):
            token = run.token(EXP, ARM, task_id, rep)
            if (run.finished(transcript(task_id, rep)) and token not in landing.landed(task_id)
                    and (landing.LANDINGS / token).exists()):
                land_run(task, rep)

    checked = set()  # the hosts where a route met a bot check in this start
    unbegun = record_routes(tasks, first=True, checked=checked)
    begun = {task_id: task for task_id, task in tasks.items() if task_id not in unbegun}
    left = {}
    for _ in range(args.passes):  # a task that failed is left for the next start: its site may need time or a person
        left |= agent_pass({task_id: task for task_id, task in begun.items() if task_id not in left}, args.passes)
    found = [unbegun, left, record_routes(begun, first=False, checked=checked)]
    recorded = [task_id for task_id in tasks if (manifest.RECORDINGS / task_id).exists()]
    found.append({task_id: "; ".join(problems) for task_id in recorded
                  if (problems := pagetexts.save(task_id, needs.load(task_id)["texts"]))})
    manifest.write(recorded)
    wrong = ["%s: %s" % pair for problems in found for pair in problems.items()]
    if wrong:
        raise SystemExit("Still missing:\n  " + "\n  ".join(wrong))


if __name__ == "__main__":
    main()
