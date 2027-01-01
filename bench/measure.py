#!/usr/bin/env python3
"""The benchmark's one command: a batch of everyday on one browser tool and one model, from its checks to its table.
HELP says how to use it, and README.md why each check is there."""
import argparse
import contextlib
import os
import re
import subprocess
import sys
import typing
from pathlib import Path

import abort
import checks
import claude
import judge
import machine
import paths
import report
import run
import state
from chrome import browsers
from harness import TOOLS
from suites import everyday, testbed

HELP = """usage: measure.py browserd VERSION MODEL [options]    VERSION: a commit, a branch, or a checkout's path, which
                                                    stands for what is committed there
       measure.py playwright MODEL [options]
       measure.py claude-in-chrome MODEL [options]
       measure.py FOLDER [options]                  carry on that batch
       measure.py status [FOLDER]                   what is done and what is left; runs nothing

Runs 40 browser tasks 3 times each, grades them and prints the table, in about half an hour. MODEL is sonnet-5.6,
sonnet-5.5, opus-5.6 or haiku-5.5. Closing the terminal or the session it runs in stops it.

A batch is one tool at one version on one model. The same three again carry on its newest folder and do only what
is missing: nothing that has a result runs again without --redo or --new. A second call waits for the first.
It checks everything it needs by itself, before and all the way through, the machine and the sign-ins included. If
something is wrong it closes all it opened, says why and exits 1; a lost connection it waits out, and carries on, and
a signed-out test account ends the live tasks alone.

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
WIDTH = 4  # Chromes for recorded tasks, each with one run at a time: as many for every tool
WAITS = "MEASURE_WAITS"


class Batch(typing.NamedTuple):
    arm: str
    version: tuple[str, ...]  # as the command names it, if the tool has versions to name
    model: str
    plan: dict[str, int]
    quick: bool = False

    @property
    def about(self):
        return {"arm": self.arm, "browser_version": TOOLS[self.arm].version(*self.version), "model": self.model,
                "benchmark_version": everyday.VERSION, "quick": self.quick}

    def pins(self):
        about = self.about
        return {"claude_code": claude.version(),
                **{pin: about[pin] for pin in ("browser_version", "model", "benchmark_version")}}


def has_versions(arm):
    return hasattr(TOOLS[arm], "base")


def named(given, runs=False):
    names = given.split(",") if given else []
    if unknown := [name for name in names if (re.sub(r"-r\d+$", "", name) if runs else name) not in everyday.TASKS]:
        raise SystemExit("there is no task named %s. The tasks: %s" % (", ".join(unknown), ", ".join(everyday.TASKS)))
    return names


def slots(tool):
    kind = tool.kept.name if tool.kept else "BenchRun"
    return [browsers.Chrome(kind + str(number), 9346 + number, paths.FILES / (kind + str(number)))
            for number in range(1, WIDTH + 1)]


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
    try:
        for chrome in (*slots(TOOLS[batch.arm]), testbed.CHROME):
            browsers.refuse_taken(chrome.port, browsers.folder(chrome.name))
        everyday.check(batch.plan)
        claude.check(batch.model)
    except RuntimeError as exc:
        raise SystemExit("not started: %s" % exc)
    for name in [batch.arm] if batch.quick else TOOLS:
        try:
            TOOLS[name].check([chrome.name for chrome in (*slots(TOOLS[name]), testbed.CHROME)], abort.opened)
        except run.FAULTS as exc:
            # A Chrome that did not answer is still in the ledger: the next start would close one a person has opened
            # on its folder since.
            abort.close()
            if name == batch.arm:
                raise SystemExit("not started: %s" % exc)
            print("THE %s BATCHES WILL NOT START until you see to this: %s" % (name.replace("-", " ").upper(), exc),
                  flush=True)


def words(batch):
    return [batch.arm, *batch.version, batch.model]


def refuse_if_changed(folder, batch):
    if folder and (changed := state.differs(folder, batch.pins())):
        raise SystemExit("%s cannot be carried on, as its runs would be of two kinds: %s. To start over in a new "
                         "folder, all its runs again: measure.py %s --new" % (
                             folder.name, "; ".join(changed), " ".join(words(batch) + ["--quick"] * batch.quick)))


def to_redo(folder):
    if folder is None:
        raise SystemExit("there is no batch like that yet, so nothing to do again")
    return folder


def measure(batch, carry_on, folder=None, redo=(), new=False):
    folder = folder or (None if new else state.find(batch.about))
    if redo:
        folder = to_redo(folder)
        held = state.plan(folder)
        batch = batch._replace(plan={task: held.get(task, runs) for task, runs in batch.plan.items()})
        if not batch.quick:  # by its folder, whose plan says how many runs each task has
            carry_on = [sys.executable, os.path.abspath(__file__), folder.name, "--only", ",".join(batch.plan)]
        else:
            carry_on = [*carry_on, "--runs", str(max(batch.plan.values()))]
    if work := folder is None or redo or state.left(folder, batch.plan):
        refuse_if_changed(folder, batch)
        fit(batch)
        refuse_if_changed(folder, batch)  # the Claude extension may have updated itself meanwhile
    elif judge.ungraded(folder) and (held := state.read(folder)["benchmark_version"]) != everyday.VERSION:
        raise SystemExit("%s has runs without a grade, and its others were graded on the lines of %s, not %s. "
                         "report.py shows it as it is" % (folder, held, everyday.VERSION))
    if folder is None:
        folder = state.create(batch.about, batch.pins(), batch.plan)
    elif work:
        state.redo(folder, redo)  # first, as it refuses a task that is not in the plan
        state.add(folder, batch.plan)
    with logged(folder):
        abort.armed(folder, carry_on)
        print("%s on %s, in %s: %s" % (batch.about["browser_version"], batch.model, folder, state.summary(folder)),
              flush=True)
        if work:
            run_missing(batch, folder, carry_on)
        ungraded = judge.grade(folder)
        abort.close()  # the graders, which are in the ledger too
        state.write(folder)
        report.show([folder])
        problems = []
        if left := state.left(folder, batch.plan):
            problems.append("%d runs have no result: %s" % (len(left), ", ".join("%s-r%d" % pair for pair in left)))
        if ungraded:
            problems.append("%d runs could not be graded: %s" % (len(ungraded), ", ".join(ungraded)))
        if problems:
            print("NOT FINISHED: %s. %s has the reasons. Carry on with: %s" % (
                "; ".join(problems), folder / "log.txt", machine.typed(carry_on)), flush=True)
    return folder, bool(problems)


def own_commit():
    describe = ["git", "-C", str(paths.ROOT), "describe", "--always", "--abbrev=7", "--dirty", "--exclude=*"]
    done = subprocess.run(describe, capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise RuntimeError(done.stderr.strip())
    return done.stdout.strip()


def run_missing(batch, folder, carry_on):
    def offline(why):
        os.environ[WAITS] = "1"
        abort.abort(why, again=carry_on)

    tool, tasks, ports = TOOLS[batch.arm], everyday.load(), []
    over = checks.watch(abort.abort, offline, lambda: list(ports))
    with contextlib.ExitStack() as opened, contextlib.ExitStack() as signed_in:
        try:
            state.start(folder, own_commit(), machine.chrome_version())
            left, chromes = state.left(folder, batch.plan), slots(tool)
            live = any(tasks[task].signed_in for task, _ in left)
            for chrome in chromes:
                opened.enter_context(abort.opened(chrome.port, browsers.folder(chrome.name),
                                                  tool.kept.hosts if tool.kept else (), kept=bool(tool.kept)))
                ports.append(chrome.port)
            if live:
                signed_in.enter_context(abort.opened(testbed.CHROME.port, browsers.folder(testbed.CHROME.name)))
                ports.append(testbed.CHROME.port)
            tool.start(batch.about["browser_version"], [*chromes, testbed.CHROME] if live else chromes,
                       folder / "server.log", abort.start)
            if live:
                try:
                    testbed.check_google(testbed.CHROME.port)
                except run.FAULTS as exc:  # the others need no account, and may as well be done meanwhile
                    print("NO LIVE TASKS THIS TIME, as Google's account needs you: %s" % exc, flush=True)
                    live, left = False, [pair for pair in left if not tasks[pair[0]].signed_in]
                    ports.remove(testbed.CHROME.port)
                    signed_in.close()  # so that someone can sign in there meanwhile
            with (folder / "judge.log").open("ab") as said:
                # A process of its own: in this one it would keep the replays' answers waiting.
                abort.start("judge", [sys.executable, str(paths.BENCH / "judge.py"), folder.name, "--follow"],
                            stdin=subprocess.DEVNULL, stdout=said, stderr=said)
            run.batch(folder, tool, chromes, testbed.CHROME if live else None, left, batch.model)
        except (Exception, SystemExit) as exc:
            # Before the Chromes close: an agent still at work could have its tool open another, on the real network.
            abort.abort("%s: %s" % (type(exc).__name__, exc))
        over.set()
    abort.close()  # not left until the grades are done: a tool still served could open a Chrome anew


def compare_quick(batch, against, carry_on, redo, new):
    tool, [version] = TOOLS[batch.arm], batch.version
    older = tool.version(against) if against else getattr(tool, "base")(version)
    if older == version:
        raise SystemExit("this version is on main already, so there is nothing to compare it with: name an older one "
                         "with --against")
    if redo:  # here, not once the other side has run
        held = to_redo(None if new else state.find(batch.about))
        refuse_if_changed(held, batch)
        if unknown := sorted(batch.plan.keys() - state.plan(held).keys()):
            raise SystemExit("%s has no %s to do again" % (held.name, ", ".join(unknown)))
    sides = ((batch._replace(version=(older,)), ()), (batch, redo))
    if new:  # both at once, so that the same call without --new carries both on
        fit(batch)  # else each try on an unfit machine would leave two empty folders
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
    if redo and args.runs:
        raise SystemExit("--redo leaves each task as many runs as it has: give --runs in a call without it")
    folder = paths.RESULTS / Path(first).name
    if not rest and folder.is_dir():
        about, held = state.read(folder), state.plan(folder)
        arm, model, quick = about["arm"], about["model"], about["quick"]
        given = [about["browser_version"]] if has_versions(arm) else []
        tasks, called = list(held), [folder.name]
        if args.new or args.quick or args.against:
            raise SystemExit("--new, --quick and --against go with a tool and a model, not with a folder")
    elif first in TOOLS and len(rest) == 1 + has_versions(first):
        folder, held = None, {}
        arm, given, quick = first, rest[:-1], args.quick
        model = rest[-1] if rest[-1].startswith("claude-") else "claude-" + rest[-1].replace(".", "-")
        tasks = everyday.QUICK if quick else everyday.TASKS
        called = None
    else:
        raise SystemExit("this is none of the command's forms: %s\n\n%s" % (" ".join(args.words), HELP))
    if model not in report.PRICES:
        raise SystemExit("report.py has no prices for %s, so there would be no table" % model)
    if args.against and not args.quick:
        raise SystemExit("--against names what --quick compares with, and goes with it")
    if args.quick and not has_versions(arm):
        raise SystemExit("--quick is for a change to browserd: its tasks favour what browserd does fast")
    redone = {re.sub(r"-r\d+$", "", name) for name in redo}
    tool = TOOLS[arm]
    out = {*skip, *tool.without}
    plan = {task: args.runs or held.get(task) or (2 if quick else 3)
            for task in only or redone or tasks if task not in out}
    if not plan:
        raise SystemExit("%s runs none of those tasks" % arm)
    if left_out := sorted({*tasks} & {*tool.without}):
        print("%s never runs %s: bench/README.md says why" % (arm, ", ".join(left_out)))
    # --new stays out: the folder it begins is then the newest, which the same call without it carries on.
    batch = Batch(arm, tuple(map(tool.version, given)), model, plan, quick)
    carry_on = [sys.executable, os.path.abspath(__file__), *(called or words(batch)), *(
        word for option, given in (("--only", args.only or ",".join(sorted(redone))), ("--skip", args.skip),
                                   ("--against", args.against), ("--runs", args.runs and str(args.runs)))
        if given for word in (option, given)), *(["--quick"] if args.quick else [])]

    machine.hold(abort.LEDGER)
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
