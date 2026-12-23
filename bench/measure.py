#!/usr/bin/env python3
"""Measure a browserd change: run the everyday suite on the old commit, then on the new one, grade both and print
report.py's comparison.

    python bench/measure.py <name> <old commit> <new commit> [--k 1] [--tasks a,b] [--width 4]
    python bench/measure.py <name>                                       only show the result again

The runs are those of experiment <name>-everyday. The work is done by a process of its own, which goes on when this
window closes: this one only follows its log, results/<name>-everyday.log in the data folder. On macOS and Linux
`kill -- -<pid>`, with the pid printed at the start, stops it, all but a claude -p under way, which is in a group of its
own. The same command again runs what has no result yet, grades what has no verdict and compares; a name keeps the two
commits it was first given. A measurement started while another runs is refused, or waits for it to end.

Each commit in turn is checked out in TREE, a worktree of its own, and served there by nextserver.py. One tree for both:
its .run/ holds the profiles both sides run on, so they share each profile's one Chrome in turn, and the paths of the
files browserd saves, which the agent reads, are the same on both sides.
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

TREE = paths.MEASURE
PORTS = (9250, 9251)  # nextserver.py's, which run.py's old and new arms name
MODEL = "claude-sonnet-5-5"  # wait1-everyday's and wait2-everyday's; run.py's default is claude-sonnet-5
everyday = run.SUITES["everyday"]
PROFILES = (everyday.TESTBED, everyday.REPLAY)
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


def measured(exp):
    """{"old": hash, "new": hash}, the commits an experiment compares, or None when it is not one of this script's."""
    config = paths.RESULTS / exp / "config.json"
    return json.loads(config.read_text(encoding="utf-8")).get("commits") if config.exists() else None


def refuse_if_taken():
    """Exit when a port of the server's, or a Chrome of its profiles', is in use."""
    for port in PORTS:
        pid = cdp.listener(port)
        if pid is not None:
            raise SystemExit("port %d is in use by pid %d: %s" % (port, pid, cdp.command(pid)))
    for profile in PROFILES:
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
    session = browserd_call.start(endpoint, everyday.TESTBED, "measure.py's sign-in check")
    try:
        testbed.start(endpoint, session, everyday.TESTBED)
        with testbed.devtools(everyday.TESTBED) as call:
            with testbed.page(call, "https://%s/drive/my-drive" % DRIVE) as evaluate:
                host = testbed.until(evaluate, "document.readyState === 'complete' && location.host", 60)
            if host != DRIVE:
                raise SystemExit("the %s Chrome opened %s in place of Google Drive: if it is signed out of google.com, "
                                 "open it, sign in, quit it and run this again" % (everyday.TESTBED, host))
            try:
                testbed.snapshot_google(call)
            except (OSError, RuntimeError) as exc:
                raise SystemExit("the Google reset's web app does not answer (bench/README.md): %s" % exc)
    finally:
        run.close_sessions([session], arm["page"])


def show(exp, commits):
    """Print which commits an experiment compares, and report.py's comparison of its runs so far."""
    for side, commit in commits.items():
        print("%s: " % side, end="", flush=True)
        do(["git", "-C", str(paths.ROOT), "show", "--no-patch", "--format=%h %s", commit])
    do([sys.executable, str(paths.BENCH / "report.py"), exp])


def measure(name, commits, k, tasks, width):
    """Run, grade and compare; exits with the reason when a side cannot be run to its end."""
    procs.keep_awake()
    lock = (paths.RESULTS / "measure.lock").open("w")  # held until this process ends: two at once would share TREE
    system.lock(lock)
    exp, chosen = name + "-everyday", run.chosen(everyday, tasks)
    for side, commit in commits.items():
        print("--- %s: %s" % (side, commit), flush=True)
        with serving(commit, paths.RESULTS / (exp + "-server.log")):
            if any(task.flow.get("account") == "google" for task in chosen.values()):
                check_google(run.ARMS[side])
            if not chain.suite(name, side, "everyday", "--k %d --model %s --width %d --tasks %s" % (
                    k, MODEL, width, ",".join(chosen))):
                raise SystemExit("the %s side stopped, as said above: the same command again goes on from there" % side)
    do([sys.executable, str(paths.BENCH / "tools" / "judge.py"), exp])
    show(exp, commits)
    names = ["%s/%s-r%d" % (side, task, rep) for side in commits for task in chosen for rep in range(1, k + 1)]
    missing = [name for name in names if not run.finished(paths.RESULTS / exp / (name + ".jsonl"))]
    if missing:
        raise SystemExit("%d runs have no result (not started, or timed out): %s. The same command again runs them"
                         % (len(missing), ", ".join(missing)))


def follow(process, log, start):
    """Print what is added to log from byte start on, until process ends."""
    with log.open(encoding="utf-8", errors="replace") as lines:
        lines.seek(start)
        while process.poll() is None:
            print(lines.read(), end="", flush=True)
            time.sleep(1)
        print(lines.read(), end="", flush=True)  # what it wrote after the last look


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("commits", nargs="*", metavar="commit", help="the old one, then the new one")
    parser.add_argument("--k", type=int, default=1, help="runs of each task on each side")
    parser.add_argument("--tasks", default="", help="comma-separated substrings of task names; all when empty")
    parser.add_argument("--width", type=int, default=1, help="replayed tasks run at once, in one Chrome")
    args = parser.parse_args()
    # chain.suite's own names for the experiment and its log, so run.py's lines land in the log followed here.
    exp = args.name + "-everyday"
    known, log = measured(exp), paths.RESULTS / (exp + ".log")
    if not args.commits:
        if known is None:
            raise SystemExit("no measurement is called %s" % args.name)
        print("log: %s" % log)
        show(exp, known)
        return
    if len(args.commits) != 2:
        parser.error("give the old commit and the new one, or neither to show the result again")
    commits = dict(zip(("old", "new"), map(resolve, args.commits)))
    if os.environ.get("MEASURE_DETACHED"):
        measure(args.name, commits, args.k, args.tasks, args.width)
        return
    folder = paths.RESULTS / exp
    if folder.exists() and known != commits:
        raise SystemExit("%s holds the runs of %s: a new measurement needs a new name" % (
            folder, " and ".join(commit[:7] for commit in known.values()) if known else "another experiment"))
    if not run.chosen(everyday, args.tasks):
        raise SystemExit("no everyday task's name holds any of: %s" % args.tasks)
    everyday.check()
    refuse_if_taken()
    folder.mkdir(parents=True, exist_ok=True)
    if known is None:
        (folder / "config.json").write_text(json.dumps({"commits": commits}, indent=2), encoding="utf-8")
    start = log.stat().st_size if log.exists() else 0
    with log.open("a", encoding="utf-8") as out:
        process = subprocess.Popen(
            [sys.executable, os.path.abspath(__file__), args.name, *commits.values(), "--k", str(args.k),
             "--tasks", args.tasks, "--width", str(args.width)],
            stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
            env=dict(os.environ, MEASURE_DETACHED="1", PYTHONUTF8="1"), **procs.DETACHED)
    print("measuring as pid %d, which goes on if this window closes; log: %s" % (process.pid, log), flush=True)
    follow(process, log, start)
    raise SystemExit(process.returncode)


if __name__ == "__main__":
    main()
