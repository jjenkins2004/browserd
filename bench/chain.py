#!/usr/bin/env python3
"""Run suites one after another on one browser MCP server, detached from the shell that starts it, so closing that shell
or a Claude Code window does not stop it:

    python bench/chain.py <browser version> <arm> "<suite>[:<run.py arguments>]"...
    python bench/chain.py playwright-0.0.82 playwright "mcpuniverse:--k 2" formfactory

Each suite gets a new folder in results/, its runs' lines in log.txt there; the chain's own go to chain.log in the data
folder. A suite whose batch stopped is resumed once, 2 minutes later, since Playwright's server can fail to start a few
times in a row; if it stops again the chain halts.
"""
import os
import shlex
import subprocess
import sys
import time

import paths
import procs
import run

RESUME_AFTER = 120  # seconds before a stopped suite is resumed, once


def log(text):
    print("%s %s" % (time.strftime("%Y-%m-%d %H:%M"), text), flush=True)


def suite(folder, given):
    out = folder / "log.txt"
    for attempt in (1, 2):
        before = out.stat().st_size if out.exists() else 0
        with out.open("a", encoding="utf-8") as handle:
            code = subprocess.run([sys.executable, str(paths.BENCH / "run.py"), str(folder)] + shlex.split(given),
                                  stdout=handle, stderr=subprocess.STDOUT).returncode
        with out.open("rb") as handle:
            handle.seek(before)
            added = handle.read().decode("utf-8", errors="replace")
        if code == 0 and "the batch stops" not in added:
            log("%s done" % folder.name)
            return True
        log("%s stopped (try %d)" % (folder.name, attempt))
        if attempt == 1:
            time.sleep(RESUME_AFTER)
            with out.open("a", encoding="utf-8") as handle:
                handle.write("--- resumed\n")
    return False


def main():
    if len(sys.argv) < 4:
        raise SystemExit('usage: python bench/chain.py <browser version> <arm> "<suite>[:<run.py arguments>]"...')
    version, arm, specs = sys.argv[1], sys.argv[2], [spec.partition(":") for spec in sys.argv[3:]]
    if "/" in version:
        raise SystemExit("a browser version names a folder, so it takes no /: %s" % version)
    if unknown := [which for which, _, _ in specs if which not in run.SUITES]:
        raise SystemExit("no such suite: %s" % ", ".join(unknown))
    if arm not in run.ARMS:
        raise SystemExit("no such arm: %s" % arm)
    if not os.environ.get("CHAIN_DETACHED"):
        progress = paths.DATA / "chain.log"
        with progress.open("a", encoding="utf-8") as out:
            subprocess.Popen([sys.executable, os.path.abspath(__file__)] + sys.argv[1:], stdin=subprocess.DEVNULL,
                             stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, CHAIN_DETACHED="1"),
                             **procs.DETACHED)
        print("chain started; progress in %s" % progress)
        return
    procs.keep_awake()
    for which, _, given in specs:
        # The retired suites have no VERSION, as they never change.
        folder = paths.new_folder(which, getattr(run.SUITES[which], "VERSION", "V1"), version, arm=arm)
        log("%s starts: %s on %s %s" % (folder.name, which, arm, given))
        if not suite(folder, given):
            log("the chain halts")
            raise SystemExit(1)
    log("the chain is done")


if __name__ == "__main__":
    main()
