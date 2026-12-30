#!/usr/bin/env python3
"""The benchmark's one command: a batch of everyday on one browser tool and one model, from its checks to its table.
HELP says how to use it, and README.md why each check is there."""
import argparse
import contextlib
import os
import re
import shlex
import subprocess
import sys
import time
import typing
from pathlib import Path

import abort
import arms
import browserd_call
import checks
import claude
import paths
import procs
import report
import run
import state
from browser import system
from browser.chrome import cdp
from browser.protocol.ws import WebSocketError
from suites import everyday, testbed
from suites.everyday.task import REPLAY, TESTBED
from tools import judge

HELP = """usage: measure.py browserd VERSION MODEL [options]    VERSION: a commit, a branch, or a checkout's path, which
                                                    stands for what is committed there
       measure.py playwright MODEL [options]
       measure.py claude-in-chrome MODEL [options]
       measure.py FOLDER [options]                  carry on that batch
       measure.py status [FOLDER]                   what is done and what is left; runs nothing

Runs 40 browser tasks 3 times each, grades them and prints the table, in 40 to 90 minutes. MODEL is sonnet-5.6,
sonnet-5.5, opus-5.6 or haiku-5.5. Closing the terminal or the session it runs in stops it.

A batch is one tool at one version on one model. The same three again carry on its newest folder and do only what
is missing: nothing that has a result runs again without --redo or --new. A second call waits for the first.
It checks everything it needs by itself, before and all the way through, the Mac and the sign-ins included. If
something is wrong it closes all it opened, says why and exits 1; a lost connection it waits out, and carries on.

  --only A,B     only these tasks, in this call
  --skip A,B     all but these tasks, in this call
  --redo A,B     only these tasks, again: their old runs are set aside; one run of a task is email-03-r2
  --runs N       how many runs each task is to have in all (3)
  --quick        browserd only: 12 fast tasks twice each, on VERSION and on the commit of main it started from,
                 then what changed (10 minutes)
  --against V    for --quick, the version to compare with in place of that commit
  --new          start over in a new folder, although there is one; without it, the same call carries that on

  measure.py browserd ../browserd-fixes sonnet-5.6 --quick
  measure.py playwright opus-5.6 --skip email-03,email-08
  measure.py 2026-12-30_02-14-00_24c095f --redo email-03
  report.py FOLDER FOLDER                         compares two batches
"""
TREE = paths.MEASURE
PORTS = (9250, 9251)
WIDTH = 4
PROFILES = (TESTBED, REPLAY)
FAULTS = (OSError, RuntimeError, cdp.CdpError, WebSocketError)
WAITS = "MEASURE_WAITS"


class Batch(typing.NamedTuple):
    arm: str
    commit: str
    model: str
    plan: dict[str, int]
    quick: bool = False

    @property
    def about(self):
        return {"arm": self.arm, "browser_version": self.commit[:7] if self.arm == "browserd" else
                arms.version(self.arm), "model": self.model, "benchmark_version": everyday.VERSION,
                "quick": self.quick, "set_up_by": self.commit[:7]}

    def pins(self):
        about = self.about
        return {"claude_code": claude.version(),
                **{pin: about[pin] for pin in ("browser_version", "model", "benchmark_version")}}


def git(*argv, tree=str(paths.ROOT)):
    return subprocess.run(["git", "-C", tree, *argv], capture_output=True, text=True, encoding="utf-8")


def resolve(version):
    if os.sep in version and os.path.isdir(version) or version == ".":
        if changed := git("status", "--porcelain", "--untracked-files=no", tree=version).stdout.strip():
            raise SystemExit("%s has changes that are not committed, and a result is filed under a commit. Commit them "
                             "first:\n%s" % (version, changed))
        version = git("rev-parse", "HEAD", tree=version).stdout.strip()
    found = git("rev-parse", "--verify", "--quiet", version + "^{commit}")
    if found.returncode:
        raise SystemExit("%s is no commit, branch or checkout of browserd" % version)
    return found.stdout.strip()


def named(given, runs=False):
    names = given.split(",") if given else []
    if unknown := [name for name in names if (re.sub(r"-r\d+$", "", name) if runs else name) not in everyday.TASKS]:
        raise SystemExit("there is no task named %s. The tasks: %s" % (", ".join(unknown), ", ".join(everyday.TASKS)))
    return names


def refuse_if_taken(arm):
    """Exit when a port of the server's or of the arm's own Chromes, or a Chrome of its profiles', is in use."""
    for port in PORTS + arms.ARMS[arm].get("chromes", ()):
        pid = cdp.listener(port)
        if pid is not None:
            raise SystemExit("port %d is in use by pid %d, which no batch started: %s" % (port, pid, cdp.command(pid)))
    for profile in (*PROFILES, *arms.ARMS[arm].get("folders", {}).values()):
        pid = cdp.owner(testbed.chrome_folder(profile))
        if pid is not None:
            raise SystemExit("the %s Chrome is open (pid %d), and no batch started it: quit it first" % (profile, pid))


def serve(commit, log):
    def do(kind, argv, **options):
        if abort.start(kind, procs.command(argv), **options).wait():
            raise RuntimeError("this failed, and %s says why: %s" % (log, " ".join(argv)))

    with log.open("a", encoding="utf-8") as out:
        both = {"stdout": out, "stderr": subprocess.STDOUT}
        if TREE.exists():
            do("git", ["git", "-C", str(TREE), "switch", "--quiet", "--detach", "--discard-changes", commit], **both)
        else:
            do("git", ["git", "-C", str(paths.ROOT), "worktree", "add", "--quiet", "--detach", str(TREE), commit],
               **both)
        # The commit's own chrome-devtools-mcp: its package.json pins one, and its postinstall patches it.
        do("npm", ["npm", "ci", "--no-audit", "--no-fund"], cwd=TREE, **both)
        nextserver = [sys.executable, str(paths.BENCH / "nextserver.py"), "--tree", str(TREE)]
        for profile in PROFILES:
            do("profile", nextserver + ["--profile", profile], **both)
        server = abort.start(abort.SERVER, nextserver, **both)
    deadline = time.time() + 60
    while cdp.listener(PORTS[0]) != server.pid:
        if server.poll() is not None or time.time() > deadline:
            raise RuntimeError("browserd at %s did not start: %s says why" % (commit[:7], log))
        time.sleep(0.5)


def check_google(arm):
    session = browserd_call.start(arm["url"], TESTBED, "the benchmark's sign-in check")
    try:
        testbed.start(arm["url"], session, TESTBED)
        with testbed.devtools(TESTBED) as call:
            testbed.check_google(call)
    finally:
        run.close_sessions([session], arm["page"])


class Shown:
    def __init__(self, screen, log):
        self._screen, self._log = screen, log

    def write(self, text):
        self._log.write(text)
        return self._screen.write(text)

    def flush(self):
        self._log.flush()
        self._screen.flush()


@contextlib.contextmanager
def logged(folder):
    with (folder / "log.txt").open("a", encoding="utf-8") as log:
        screen, sys.stdout = sys.stdout, Shown(sys.stdout, log)
        try:
            yield
        finally:
            sys.stdout = screen


def fit(batch):
    if problems := checks.before():
        raise SystemExit("not started:\n  " + "\n  ".join(problems))
    refuse_if_taken(batch.arm)
    everyday.check(batch.plan)
    try:
        testbed.check_replay()
        claude.check(batch.model)
    except RuntimeError as exc:
        raise SystemExit("not started: %s" % exc)
    if batch.quick:
        return
    try:
        arms.check_extensions()
    except FAULTS as exc:
        if batch.arm == "claude-in-chrome":
            raise SystemExit("not started: %s" % exc)
        print("THE CLAUDE IN CHROME BATCHES WILL NOT START until you see to this: %s" % exc, flush=True)


def words(batch):
    return [batch.arm, *([batch.commit[:7]] if batch.arm == "browserd" else []), batch.model]


def refuse_if_changed(folder, batch):
    if folder and (changed := state.differs(folder, batch.pins())):
        raise SystemExit("%s cannot be carried on, as its runs would be of two kinds: %s. To start over in a new "
                         "folder, all its runs again: measure.py %s --new" % (
                             folder.name, "; ".join(changed), " ".join(words(batch) + ["--quick"] * batch.quick)))


def measure(batch, carry_on, folder=None, redo=(), new=False):
    folder = folder or (None if new else state.find(batch.about))
    if redo:
        if folder is None:
            raise SystemExit("there is no batch like that yet, so nothing to do again")
        held = state.plan(folder)
        batch = batch._replace(plan={task: held.get(task, runs) for task, runs in batch.plan.items()})
        if not batch.quick:  # by its folder, whose plan says how many runs each task has
            carry_on = [sys.executable, os.path.abspath(__file__), folder.name, "--only", ",".join(batch.plan)]
        else:
            carry_on = [*carry_on, "--runs", str(max(batch.plan.values()))]
    if work := folder is None or redo or state.left(folder, batch.plan):
        refuse_if_changed(folder, batch)
        if checks.MAC:  # here, as abort.close() ends it after each of --quick's two sides
            abort.start("front.js", ["/usr/bin/osascript", "-l", "JavaScript", str(paths.BENCH / "front.js"),
                                     str(abort.LEDGER)], stdin=subprocess.DEVNULL)
        fit(batch)
        refuse_if_changed(folder, batch)  # the Claude extension may have updated itself meanwhile
    if folder is None:
        folder = state.create(batch.about, batch.pins(), batch.plan)
    elif work:
        state.add(folder, batch.plan)
        state.redo(folder, redo)
    with logged(folder):
        print("%s on %s, in %s: %s" % (batch.about["browser_version"], batch.model, folder, state.summary(folder)),
              flush=True)
        if work:
            run_missing(batch, folder, carry_on)
        ungraded = judge.grade(folder)
        state.write(folder)
        report.show([folder])
        problems = []
        if left := state.left(folder, batch.plan):
            problems.append("%d runs have no result: %s" % (len(left), ", ".join("%s-r%d" % pair for pair in left)))
        if ungraded:
            problems.append("%d runs could not be graded: %s" % (len(ungraded), ", ".join(ungraded)))
        if problems:
            print("NOT FINISHED: %s. %s has the reasons. Carry on with: %s" % (
                "; ".join(problems), folder / "runs.json", shlex.join(carry_on)), flush=True)
    return folder, bool(problems)


def run_missing(batch, folder, carry_on):
    def offline(why):
        os.environ[WAITS] = "1"
        abort.abort(why, again=carry_on)

    live = {name for name, task in everyday.load().items() if task.account == "google"}
    abort.armed(folder, carry_on)
    over = checks.watch(abort.abort, offline, lambda: list(run.ports.values()))
    try:
        state.start(folder, git("describe", "--always", "--abbrev=7", "--dirty", "--exclude=*").stdout.strip())
        left = state.left(folder, batch.plan)
        serve(batch.commit, folder / "server.log")
        if any(task in live for task, _ in left):
            try:
                check_google(arms.ARMS[batch.arm])
            except FAULTS as exc:  # the others need no account, and may as well be done meanwhile
                print("NO LIVE TASKS THIS TIME, as Google's account needs you: %s" % exc, flush=True)
                left = [pair for pair in left if pair[0] not in live]
                # Still in the ledger, it would lose the front to front.js while someone signs in.
                if pid := cdp.owner(testbed.chrome_folder(TESTBED)):
                    system.kill_chrome(pid)
        run.batch(folder, batch.arm, left, batch.model, len(arms.ARMS[batch.arm].get("chromes", ())) or WIDTH)
    except (Exception, SystemExit) as exc:  # whatever it is, all that the batch opened has to be closed
        abort.abort("%s: %s" % (type(exc).__name__, exc))
    over.set()
    abort.close()


def compare_quick(batch, against, carry_on, redo, new):
    older = resolve(against) if against else git("merge-base", "main", batch.commit).stdout.strip()
    if older == batch.commit:
        raise SystemExit("this version is on main already, so there is nothing to compare it with: name an older one "
                         "with --against")
    sides = ((batch._replace(commit=older), ()), (batch, redo))
    if new:  # both at once, so that the same call without --new carries both on
        for side, _ in sides:
            state.create(side.about, side.pins(), side.plan)
    folders = []
    for side, again in sides:
        found = state.find(side.about)
        # A side from before Claude Code changed is run again: the change would pass for browserd's.
        changed = found is not None and bool(state.differs(found, side.pins()))
        folder, unfinished = measure(side, carry_on, redo=again, new=changed)
        if unfinished:
            raise SystemExit(1)
        folders.append(folder)
    report.show(folders)


def options():
    parser = argparse.ArgumentParser(usage="see --help", add_help=False)
    parser.add_argument("words", nargs="*")
    for option in ("--only", "--skip", "--redo", "--against"):
        parser.add_argument(option, default="")
    for option in ("--quick", "--new", "--help", "-h"):
        parser.add_argument(option, action="store_true")
    parser.add_argument("--runs", type=int)
    return parser.parse_args()


def main():
    args = options()
    if args.help or args.h or not args.words:
        print(HELP, end="")
        return
    first, *rest = args.words
    if first == "status":
        print(state.status([paths.RESULTS / Path(word).name for word in rest]))
        return
    only, skip, redo = named(args.only), named(args.skip), named(args.redo, runs=True)
    if sum(map(bool, (only, skip, redo))) > 1:
        raise SystemExit("--only, --skip and --redo each choose this call's tasks: give one of them")
    folder = paths.RESULTS / Path(first).name
    if not rest and folder.is_dir():
        about, held = state.read(folder), state.plan(folder)
        arm, commit, model, quick = about["arm"], resolve(about["set_up_by"]), about["model"], about["quick"]
        tasks, called = list(held), [folder.name]
        if args.new or args.quick or args.against:
            raise SystemExit("--new, --quick and --against go with a tool and a model, not with a folder")
    elif first in arms.ARMS and first != "record" and len(rest) == (2 if first == "browserd" else 1):
        folder, held = None, {}
        arm, commit, quick = first, resolve(rest[0] if first == "browserd" else "HEAD"), args.quick
        model = rest[-1] if rest[-1].startswith("claude-") else "claude-" + rest[-1].replace(".", "-")
        tasks = everyday.QUICK if quick else everyday.TASKS
        called = None
    else:
        raise SystemExit("this is none of the command's forms: %s\n\n%s" % (" ".join(args.words), HELP))
    if model not in report.PRICES:
        raise SystemExit("report.py has no prices for %s, so there would be no table" % model)
    if args.against and not args.quick:
        raise SystemExit("--against names what --quick compares with, and goes with it")
    if args.quick and arm != "browserd":
        raise SystemExit("--quick is for a change to browserd: its tasks favour what browserd does fast")
    redone = {re.sub(r"-r\d+$", "", name) for name in redo}
    out = {*skip, *arms.ARMS[arm].get("without", ())}
    plan = {task: args.runs or held.get(task) or (2 if quick else 3)
            for task in only or redone or tasks if task not in out}
    if not plan:
        raise SystemExit("%s runs none of those tasks" % arm)
    if left_out := sorted({*tasks} & {*arms.ARMS[arm].get("without", ())}):
        print("%s never runs %s: bench/README.md says why" % (arm, ", ".join(left_out)))
    # --new stays out: the folder it begins is then the newest, which the same call without it carries on.
    batch = Batch(arm, commit, model, plan, quick)
    carry_on = [sys.executable, os.path.abspath(__file__), *(called or words(batch)), *(
        word for option, given in (("--only", args.only or ",".join(sorted(redone))), ("--skip", args.skip),
                                   ("--against", args.against), ("--runs", args.runs and str(args.runs)))
        if given for word in (option, given)), *(["--quick"] if args.quick else [])]

    procs.keep_awake()
    print("starting once no other batch is under way", flush=True)
    abort.alone()
    if os.environ.pop(WAITS, None) or checks.connection():
        print("waiting until the internet is back", flush=True)
        checks.wait_online()

    if not args.quick:
        _, unfinished = measure(batch, carry_on, folder, redo, args.new)
        raise SystemExit(unfinished)
    compare_quick(batch, args.against, carry_on, redo, args.new)


if __name__ == "__main__":
    main()
