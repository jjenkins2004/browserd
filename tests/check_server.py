"""Runs the checks: python3 tests/check_server.py [--headed] [--list] [NAME ...] (py -3 on Windows). README.md says what a
NAME picks, and what the live groups need."""

import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import popups
import throwaway
from browser.chrome import cdp, chromes
from browser.protocol import mcp
from harness import check, chosen, run_group, skipped, stand_in_state, totals
from checks import (checked, chrome, cli, connection, dashboard, dialogs, live, live_queue, names, plan, pointer, protocol,
                    records, screenshot, steps, tabs, tools, view)

FILES = (connection, protocol, tabs, chrome, plan, view, names, checked, steps, pointer, screenshot, dialogs, records, tools,
         dashboard, cli, live, live_queue)


def named(file, kind):
    return {group.__name__.removesuffix("_offline"): group for group in getattr(file, kind, ())}


OFFLINE = {name: group for file in FILES for name, group in named(file, "GROUPS").items()}
LIVE = {name: group for file in FILES for name, group in named(file, "LIVE").items()}
BY_FILE = {file.__name__.removeprefix("checks.") + ".py": [*named(file, "GROUPS"), *named(file, "LIVE")] for file in FILES}
assert all(BY_FILE.values()), "a file of checks/ names no group"
assert sum(map(len, BY_FILE.values())) == len({**OFFLINE, **LIVE}), "two groups have one name, so one would never run"


def spelled_out(arg):
    begun = [] if arg in OFFLINE else [name for name in OFFLINE if name.startswith(arg + "_")]
    return begun or [arg]


def live_groups(names, headed):
    # Before the Chrome starts, so its start and quit are watched too.
    watch = popups.watch()
    try:
        with throwaway.chrome(headed) as profile:
            if profile is None:
                skipped.append("live")
                print("skipped the live checks: Chrome is not installed at %s" % cdp.CHROME)
                return
            if watch is not None:
                check("the pop-up watch counts the throwaway Chrome's windows",
                      watch.watches(cdp.owner(profile.folder)))
            workdir = tempfile.mkdtemp(prefix="browser-live-")
            state = stand_in_state(workdir, profile)
            chromes.Chromes().adopt([profile])  # as the server does, so what each page opens is put back
            try:
                for index, name in enumerate(names):
                    if index:
                        print()
                    if name == "windows_live" and not headed:
                        skipped.append("headed")
                        print("skipped the checks of windows and the focus: they need --headed, and put windows on "
                              "screen")
                    else:
                        run_group(name, LIVE[name], profile, state)
            finally:
                state.close()
                shutil.rmtree(workdir, ignore_errors=True)
    finally:
        if watch is not None:
            popups.checked(watch, check)


if __name__ == "__main__":
    mcp.log = lambda line: None  # the server's own log lines would bury the results
    names = chosen([name for arg in sys.argv[1:] for name in spelled_out(arg)], [*OFFLINE, *LIVE],
                   {"offline": list(OFFLINE), "live:all": list(LIVE), **BY_FILE}, ("--headed",))
    for index, name in enumerate(names):
        if name in OFFLINE:
            if index:
                print()
            run_group(name, OFFLINE[name])
    if any(name in LIVE for name in names):
        if names[0] in OFFLINE:
            print()
        run_group("the throwaway Chrome", live_groups, [name for name in names if name in LIVE], "--headed" in sys.argv[1:])
    sys.exit(totals())
