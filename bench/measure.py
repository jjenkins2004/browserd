#!/usr/bin/env python3
"""Measure a browserd change: run the everyday suite on its commit, grade the runs and print report.py's table.

    python bench/measure.py <commit> [--k 1] [--tasks a,b] [--width 4]
    python bench/measure.py <commit> --arm everyday-playwright [--k 1] [--tasks a,b] [--width 3]

With --arm it measures another server, one of run.py's arms that names its `version`, on the same tasks: the commit's
browserd then only sets up the Chrome of the live tasks, and no run's agent is given it.

It runs one commit, into a new folder of the data folder's results/ (README.md, "Results"). The work is done by a
process of its own, which goes on when this window closes: this one only follows its log, log.txt in that folder. On
macOS and Linux `kill -- -<pid>`, with the pid printed at the start, stops it, all but a claude -p under way, which is
in a group of its own. A measurement started while another runs is refused, or waits for it to end.

The commit is checked out in TREE, a worktree of its own, and served there by nextserver.py. Every measurement uses that
one tree: its .run/ holds the profiles they all run on, and the paths of the files browserd saves, which the agent
reads, are the same in each.
"""
import argparse
import contextlib
import json
import os
import subprocess
import sys
import time

import browserd_call
import chain
import paths
import procs
import run  # before browser's imports, as it puts the repo on the import path
from browser import system
from browser.chrome import cdp
from suites import testbed
from suites.everyday.task import REPLAY, TESTBED

TREE = paths.MEASURE
ARM = "new"  # run.py's arm on the browserd served here
PORTS = (9250, 9251)  # nextserver.py's, which that arm names
MODEL = "claude-sonnet-5-5"  # run.py's default is claude-sonnet-5
everyday = run.SUITES["everyday"]
PROFILES = (TESTBED, REPLAY)
DRIVE = "drive.google.com"


def do(argv, **options):
    """Run a command; exit when it fails."""
    if subprocess.run(procs.command(argv), **options).returncode:
        raise SystemExit("this failed: %s" % " ".join(argv))


def resolve(commit):
    """The full hash of a commit, given any way git takes; exits when the repo has none such."""
    found = subprocess.run(["git", "-C", str(paths.ROOT), "rev-parse", "--verify", "--quiet", commit + "^{commit}"],
                           capture_output=True, text=True)
    if found.returncode:
        raise SystemExit("%s has no commit %s" % (paths.ROOT, commit))
    return found.stdout.strip()


def title(commit):
    return subprocess.run(["git", "-C", str(paths.ROOT), "show", "--no-patch", "--format=%s", commit],
                          capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()


def refuse_if_taken(arm):
    """Exit when a port of the server's or of the arm's own Chromes, or a Chrome of its profiles', is in use."""
    for port in PORTS + run.ARMS[arm].get("chromes", ()):
        pid = cdp.listener(port)
        if pid is not None:
            raise SystemExit("port %d is in use by pid %d: %s" % (port, pid, cdp.command(pid)))
    for profile in (*PROFILES, *run.ARMS[arm].get("folders", {}).values()):
        pid = cdp.owner(testbed.chrome_folder(profile))
        if pid is not None:
            raise SystemExit("the %s Chrome is open (pid %d), and a run needs it whole: quit it first" % (profile, pid))


@contextlib.contextmanager
def serving(commit, log):
    """browserd at commit, served from TREE on PORTS until the block ends, when its Chromes quit with it."""
    if TREE.exists():
        do(["git", "-C", str(TREE), "switch", "--quiet", "--detach", "--discard-changes", commit])
    else:
        do(["git", "-C", str(paths.ROOT), "worktree", "add", "--quiet", "--detach", str(TREE), commit])
    # The commit's own chrome-devtools-mcp: its package.json pins one, and its postinstall patches it.
    do(["npm", "ci", "--no-audit", "--no-fund"], cwd=TREE, stdout=subprocess.DEVNULL)
    nextserver = [sys.executable, str(paths.BENCH / "nextserver.py"), "--tree", str(TREE)]
    for profile in PROFILES:
        do(nextserver + ["--profile", profile])
    with log.open("a", encoding="utf-8") as out:
        server = subprocess.Popen(nextserver, stdout=out, stderr=subprocess.STDOUT)
    try:
        deadline = time.time() + 60
        while cdp.listener(PORTS[0]) != server.pid:
            if server.poll() is not None or time.time() > deadline:
                raise SystemExit("browserd at %s did not start: %s says why" % (commit[:7], log))
            time.sleep(0.5)
        yield
    finally:
        if server.poll() is None:
            system.request_stop(server.pid, str(TREE / ".run"), restart=False)
        server.wait(timeout=60)


def check_google(arm):
    """Start the Testbed Chrome, and exit unless it is signed in to Google and the Google reset's web app answers."""
    endpoint = arm["url"]
    session = browserd_call.start(endpoint, TESTBED, "measure.py's sign-in check")
    try:
        testbed.start(endpoint, session, TESTBED)
        with testbed.devtools(TESTBED) as call:
            with testbed.page(call, "https://%s/drive/my-drive" % DRIVE) as evaluate:
                host = testbed.until(evaluate, "document.readyState === 'complete' && location.host", 60)
            if host != DRIVE:
                raise SystemExit("the %s Chrome opened %s in place of Google Drive: if it is signed out of google.com, "
                                 "open it, sign in, quit it and run this again" % (TESTBED, host))
            try:
                testbed.snapshot_google(call)
            except (OSError, RuntimeError) as exc:
                raise SystemExit("the Google reset's web app does not answer (bench/README.md): %s" % exc)
    finally:
        run.close_sessions([session], arm["page"])


def moved(arm, filed):
    """What to say when an arm that names its version (run.version) is not at the one its folder is filed under, or
    None."""
    if arm == ARM:
        return None
    try:
        now = run.version(arm)
    except SystemExit as exc:
        return "%s is filed under %s, but %s" % (arm, filed, exc)
    return None if now == filed else "%s is filed under %s, but is at %s" % (arm, filed, now)


def measure(folder, commit, k, tasks, width, model):
    procs.keep_awake()
    lock = (paths.DATA / "measure.lock").open("w")  # held until this process ends: two at once would share TREE
    system.lock(lock)
    chosen = run.chosen(everyday, tasks)
    about = json.loads((folder / "config.json").read_text(encoding="utf-8"))
    arm, filed = about["arm"], about["browser_version"]
    if problem := moved(arm, filed):
        raise SystemExit(problem)
    with serving(commit, folder / "server.log"):
        if any(task.flow.get("account") == "google" for task in chosen.values()):
            check_google(run.ARMS[arm])
            # Chrome looks for an extension's update as it starts, as Testbed's just has.
            if problem := moved(arm, filed):
                raise SystemExit(problem)
        finished = chain.suite(folder, "--k %d --model %s --width %d --tasks %s" % (
            k, model, width, ",".join(chosen)))
    do([sys.executable, str(paths.BENCH / "tools" / "judge.py"), str(folder)])
    do([sys.executable, str(paths.BENCH / "report.py"), str(folder)])
    names = ["%s-r%d" % (task, rep) for task in chosen for rep in range(1, k + 1)]
    missing = [name for name in names if not run.finished(folder / (name + ".jsonl"))]
    problems = []
    if missing:
        problems.append("%d runs have no result (not started, or timed out): %s" % (len(missing), ", ".join(missing)))
    elif not finished:
        problems.append("the batch stopped, and again when resumed: its lines above say why")
    if problem := moved(arm, filed):
        problems.append("some runs may have run on another version than the folder names: " + problem)
    if problems:
        raise SystemExit("\n".join(problems))


def follow(process, log):
    """Print what is written to log until process ends."""
    with log.open(encoding="utf-8", errors="replace") as lines:
        while process.poll() is None:
            print(lines.read(), end="", flush=True)
            time.sleep(1)
        print(lines.read(), end="", flush=True)  # what it wrote after the last look


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("commit")
    parser.add_argument("--k", type=int, default=1, help="runs of each task")
    parser.add_argument("--tasks", default="", help="comma-separated substrings of task names; all when empty")
    parser.add_argument("--width", type=int, default=1, help="replayed tasks run at once")
    parser.add_argument("--model", default=MODEL, help="the model the agents run on")
    others = [name for name, arm in run.ARMS.items() if "version" in arm]
    parser.add_argument("--arm", default=ARM, choices=[ARM, *others],
                        help="another server to measure; the commit's browserd then only sets up live tasks' Chrome")
    args = parser.parse_args()
    if problem := run.unfit(args.arm, run.chosen(everyday, args.tasks), args.width):
        parser.error(problem)
    commit = resolve(args.commit)
    if folder := os.environ.get("MEASURE_FOLDER"):
        measure(paths.RESULTS / folder, commit, args.k, args.tasks, args.width, args.model)
        return
    if not run.chosen(everyday, args.tasks):
        raise SystemExit("no everyday task's name holds any of: %s" % args.tasks)
    everyday.check()
    refuse_if_taken(args.arm)
    if args.arm == ARM:
        folder = paths.new_folder("everyday", everyday.VERSION, commit[:7], arm=ARM, commit_title=title(commit))
    else:
        folder = paths.new_folder("everyday", everyday.VERSION, run.version(args.arm), arm=args.arm,
                                  set_up_by=commit[:7])
    log = folder / "log.txt"
    with log.open("a", encoding="utf-8") as out:  # "a", as chain.suite adds run.py's lines to it meanwhile
        process = subprocess.Popen(
            [sys.executable, os.path.abspath(__file__), commit, "--k", str(args.k), "--tasks", args.tasks,
             "--width", str(args.width), "--arm", args.arm, "--model", args.model],
            stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
            env=dict(os.environ, MEASURE_FOLDER=folder.name, PYTHONUTF8="1"), **procs.DETACHED)
    print("measuring as pid %d, which goes on if this window closes, in %s" % (process.pid, folder), flush=True)
    follow(process, log)
    raise SystemExit(process.returncode)


if __name__ == "__main__":
    main()
