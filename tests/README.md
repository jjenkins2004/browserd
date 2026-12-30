# tests

## Module TL;DR

The checks for `../browser/`, run by `python3 tests/check_server.py [--headed] [--list] [NAME ...]` (`py -3` on
Windows). Each component is checked against stand-ins, offline, and only what needs a real Chrome or
chrome-devtools-mcp is checked live, once, on the throwaway Chrome. Measured on Windows, the offline groups take about
3s and `connection.py`'s 0.6s more, and 21s with the live groups but `recorder_live` and `wait_live`, whose waits add at
least 15s and 5s.

## Directory Layout

    tests/
      check_server.py   the one runner: every offline group, then the live ones on the throwaway Chrome
      checks/           a file per area of ../browser/; live_queue.py, the queue's live checks, live.py, the others'
      harness.py        what the files of checks/ share: check and its tallies, run_group, timing, chosen, parallel,
                        Clock, the stand-ins
      throwaway.py      the throwaway Chrome, on a new folder and a free port
      popups.py         on Windows, fails the checks when a window comes on screen or takes the focus; also a
                        command of its own (its docstring)

## Core Abstractions & Shared Pieces

- **A group** is a function that runs the checks of one topic, making its own stand-ins, so it runs and reads alone.
  Each file of checks/ ends with `GROUPS`, its offline groups, or `LIVE`, its live ones, in the order they run;
  `check_server.py` runs the files in the order of its `FILES`, so a new file goes there. A live group is given the
  throwaway Chrome's profile and a state.db holding it, and stays whole where its checks follow one page through several
  states.
- **A NAME on the command line** picks a group (its function's name, less `_offline`), every group of a file
  (`records.py`; `records` is one group), every offline group whose name begins with it and an underscore (`focus`), `offline` or
  `live:all`. With none, every group runs. The throwaway Chrome starts only for a live group.
- **Offline groups run one after another in one process**, so one that stands in for a module's globals (its clock,
  its connection, the OS) puts them back as it ends, in a `finally` or through `mock.patch`. A stand-in more than one file
  of checks/ uses lives in `harness.py`, or, for a queue's run, in `checks/steps.py` (`run_queue`); the rest live beside
  their groups.
- **`queue_live` runs its blocks at once** (`harness.parallel`): each opens and closes what it uses, and a module's
  global it changes must be one no other block reads.
- **The live groups** run on `throwaway.chrome()`, which `check_server.py` adopts as the server would
  (`Chromes.adopt`), so what its pages open is put back.

## Agent Gotchas & Invariants (⚠️)

- **The throwaway Chrome is headless** unless `check_server.py --headed`, which adds `windows_live`, puts windows on
  screen and moves the user's focus; never run it unasked.
- **Live checks work only in what they open**: scratch tabs and a throwaway browser context, closed after, and a
  downloads folder of their own. Every window and tab they open comes from `opens.window` or `opens.tab`
  (`../browser/chrome/README.md`).
- **No offline check waits more than a moment on a real clock**: a wait or a retry runs on `harness.Clock`, or a
  module's waits are cut for the check.
- **The speed limits a busy machine has made a live check miss go through `harness.timing`**, which prints SLOW and
  fails nothing; the other limits are still `check`s.
- **What a live group needs**: an installed Chrome, else every live group skips; for `queue_live`, `runtime_live`,
  `recorder_live` and `wait_live`, `npm ci` done and Node at `devtools.NODE_LEAST` or later, else each skips
  (`harness.cannot_run`).
- **Never against the real browserd**: `browserd start`, `stop`, `restart`, `status` and `version` are checked against
  stand-ins and a records folder of the checks' own, and `mcp` against a stand-in server with its start stood in;
  `setup` and `uninstall` are not checked.
