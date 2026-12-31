# bench

## Module TL;DR

The benchmark that measures each browserd change: `everyday`, 40 real tasks on real sites, some in the Testbed profile's
test accounts. Every site but those accounts' Google and Microsoft apps is replayed from a recording, so each run meets
the same pages at the same pace. A run is one `claude -p` with a browser server as its only way to the web, and its
score is the share of its task's lines it meets. The model, the prompt and the scoring are the same for every browser
tool measured (an arm); only the server changes. Transcripts and scores live in a data folder outside the repo; what
experiments found with them is in `../experiments/README.md`. Nothing here ships (`.gitattributes`).

    python bench/measure.py --help             run it: one command, which checks all it needs by itself
    python bench/measure.py browserd a1e8839 opus-5.6               a batch on a browserd commit, branch or checkout
    python bench/measure.py playwright opus-5.6                     the same on Playwright MCP
    python bench/measure.py claude-in-chrome opus-5.6               the same on Claude in Chrome
    python bench/measure.py browserd my-branch sonnet-5.6 --quick   is a change to browserd going the right way?
    python bench/report.py <folder> [...]      show a result again, or several side by side, by their names in results/
    python bench/tools/judge.py <folder>       grade a folder's runs, as measure.py does
    python bench/tools/readcheck.py            try the prompt that reads a reply on made-up replies with known grades
    python bench/record.py [--tasks a,b]       record the tasks' sites, in a terminal
    python bench/manifest.py                   check the recordings against the repo's list of them
    python bench/tools/replaychrome.py <task> <url>    open a page of a task's recording in a headless Chrome
    python bench/nextserver.py --tree <tree>   browserd from a worktree of its own, on 9250

For a night, put a line for each batch in a script, night.sh, without `--new` or `--redo`, which the second round would
do again, and start it with

    screen -dmS night sh -c 'sh night.sh; sh night.sh'

`screen` outlives the window, and the second round does what a fault left undone in the first. `screen -r night` shows
it, and Ctrl-C there stops it.

A batch runs on macOS or Linux only. `python` is Python 3 (`python3` where `python` is not on PATH). To add a task or a
site, follow `../.claude/skills/benchmark-task/SKILL.md`.

## Directory Layout

    bench/
      measure.py      the one command: what is to run, every check before it, the server, the grades and the table
      run.py          the runs: each one's claude -p call, its cleanup, and what makes it void or aborts the batch;
                      schedule.py says which go side by side
      state.py        a results folder: its plan, its pins, and which runs are done, cut off or to do
      checks.py       whether the Mac and the connection are fit, before a batch and all through it
      abort.py        what a batch started, and the one function that closes it all
      front.js        gives a Mac's front, and so the keyboard, back to the app in use when a batch's Chrome takes it
      claude.py       which Claude Code the bench calls, its environment, the folder it starts in and what it must pass
      arms.py         ARMS, the browser tools measured, and what gets one ready, its Claude extension included
      report.py       a folder's scores.json and its table; compare.py, whether browserd got cheaper or faster
      replay.py       records the sites a run visits and replays them: watching.py catches the requests, over
                      connection.py, and matching.py finds each one's answer
      record.py       records everyday's sites, start to finish: landing.py holds what is not checked yet, manifest.py
                      keeps the list of recordings, pagetexts.py saves the text of their pages
      procs.py        process trees, keeping the machine awake and Windows' .cmd shims, on each OS
      imports.py      what the commit hook runs: only harness/, still to come, may add a file that imports browserd
      suites/
        everyday/       the tasks, one object in each <task_with_underscores>.py: what is asked, then how it is graded;
                        task.py what a task is, lines.py and evidence.py how a line is checked, reading.py the model
                        that reads a reply; shops.py, forms.py and account.py what some tasks share; files/ only the
                        made-up resume the tasks upload, as each run copies the whole folder to where its agent can read
        fakes/          what answers for a site where a recording cannot, such as a cart; __init__.py: how to write one
        needs/          <task>.json, what recording a task takes besides its runs; __init__.py says what each key is
        testbed.py      a profile's Chrome over DevTools: clears sites, resets and reads the test Google account
                        (testbed_reset.gs), reads the tabs a run left open (testbed_tabs.js)
        recordings.json  each recording's checksum, entry count and dates (manifest.py)
      tools/          judge.py, readcheck.py and replaychrome.py, which also starts the other arms' own Chromes

    <data folder>/    paths.DATA: ../../browserd-bench beside the repo, or $BROWSERD_BENCH_DATA
      results/<date>_<time>_<browser version>/  one batch:
        runs.json                               read this first: what is done, cut off and to do, and how to carry on
                                                (folders from before 2026-12-30 have none, and an arm `new`)
        config.json, scores.json                what is to run and on what (state.py), and report.py's scores
        log.txt, server.log                     what measure.py printed; browserd's own output
        <task>-r<n>.jsonl, .err                 a run's transcript (.part until all it left is saved)
        <task>-r<n>.grade.json                  judge.py's verdict on it
        <task>-r<n>.replay.json, .tabs.json, .account.json    what its replay answered, what each tab it left open
                                                held and, in the test Google account, what it left there
      _invalid/<folder>-<run>-<ms>/             a run set aside, with why in why.txt; nothing is ever deleted
      started.txt                               what the batch under way has started (abort.py)
      recordings/everyday-v2/<task>/            a task's recording: replay.py's files, landed.txt (what record.py added)
                                                and, for some tasks, texts/ (pagetexts.py)
      recordings/v2rec-everyday/                the agents' runs that record.py recorded, laid out like a batch's
      recordings/landing/<token>/               a recording record.py has not checked yet

    ../../browserd-measure/    measure.py's worktree, moved to each commit it serves, so never edit in it

## Core Abstractions & Shared Pieces

- **A batch** is one tool at one version on one model, in one folder. Its `config.json` holds the plan, `{task: runs}`,
  which only grows, and the pins, which all its runs share: tool version, model, benchmark version and Claude Code's.
  The files are the truth and `runs.json` is a view of them: a run counts once its `.part` is renamed `.jsonl`.
  - A run spoiled by anything but its agent is void: set aside and done once more. One that takes `run.TIMEOUT` (900 s)
    is a failed result and is not tried again, as a second try would favour a slow tool.
  - `report.py`'s columns, for each folder:
    - `passed`, `rate`: runs that met every line of their task, of those graded; `items met` under them is the mean
      share of its lines a run met.
    - `cents`: a run's mean at list prices, its first request priced as if cached; `billed$`: what all cost by Claude
      Code's count.
    - `med.s`, `med.turn`, `med.calls`: the median run's seconds, model turns and tool calls.
    - `med.tokIn`, `med.tokOut`: the median run's tokens, input counting what the cache held.
    - `toolErr`: tool calls that failed. `noBrowse`: runs without one tool call. `ends`: how `claude -p` ended them.
    - Under the table, each task's passes and share, and the pages it asked for that nothing could answer.
- **The quick set** (`everyday.QUICK`) is 12 replayed tasks, twice each, on two versions of browserd. They meet 42 of
  the 43 things browserd does that two or more tasks need (all but a map page), and once through them takes about two
  minutes. They were picked for that and for speed: a set picked for matching past results did no better on others than
  a random one. It finds a true change of 20% nearly always and of 10% half the time. It never compares tools, as it
  favours what browserd does fast.
- **The checks** need no one to remember them. The reason for each:

  | Checked | Where | Because |
  |---|---|---|
  | The Mac's lid, and sleep | `checks.py`, all through | A closed lid puts it to sleep in 5 s, plugged in or not. In the night after 2026-12-26 it did so in two runs, which had to go, and 23 runs waited 55 hours. |
  | On power | `checks.py`, all through | On battery the Mac turns its speed down, and times are measured. |
  | Memory pressure, critical for 10 s | `checks.py`, all through | The first batches of September 2026 ran the Mac out of memory with nobody there. |
  | The CPU, 10% idle or less for 10 s, and slow starts | `checks.py`, all through | A CPU that busy for longer could slow a run a lot. On 2026-12-29 other agents' work made browser calls take 43% longer in two batches, and the times of about 100 runs were useless. |
  | The connection | `checks.py`, all through | Every run needs Anthropic's service. A lost connection aborts too, but the call then waits until it is steadily back and carries on by itself, as trying again at once only spends runs. A run whose `claude -p` had to ask the service again is void. |
  | The batch's Chromes answer | `checks.py`, all through | On 2026-12-24 Testbed's froze, and 18 runs never ran while the batch called itself done. |
  | Google's sign-in, before each live run and after it | `testbed.py` | Google signed the test account out 8 times in December, about every two hours on the 26th. Its tile brings it back with no password. On 2026-12-15 four signed-out runs were graded as the agent's failures, so a run that ends signed out is void. |
  | The deployed Google script is this repo's | `testbed.py` | On 2026-12-26 Google's daily Gmail limit ran out after 160 live runs, as each read all the mail; now only the email tasks do. A fix that is not deployed changes nothing, unseen. |
  | `claude -p` answers | `claude.py` | On 2026-12-26 its sign-in had run out, and the first agent died in 3 s. |
  | No instruction files in a run's prompt | `claude.py` | The machine owner's were in browserd's and Playwright's prompts until 2026-12-29: 2,170 tokens in every request. A prompt still holds the Claude account's email address and, in a live run of another tool, a path under the home folder. |
  | The Claude extension, signed in and at one version in four Chromes | `arms.py`, before every full batch | On 2026-12-26 the first batch that needed it began two hours into the night, too late to ask for a sign-in. On the 29th three Chromes lagged a version, and the 21 live runs of `2026-12-26_09-23-49_claude-in-chrome-1.0.124` very likely ran on 1.0.125. The code updates them. |
  | Replay is signed in to nothing, and "Preload pages" is on | `testbed.py` | An app such as Slack sends what it kept unsent when it is next opened live. A killed batch left the setting off, in four of five Chromes on 2026-12-29. |
  | The recordings are the listed ones | `manifest.py` | Two measurements must not run on different pages unnoticed. |
  | What an earlier batch left open | `abort.py`, at every start | A batch stopped by hand left its agents running about nine times; with its replay gone, one acts on real sites. |
  | The folder's pins | `state.py` | A continued batch would hold two kinds of runs. Claude Code went from 2.1.285 to 2.1.352 between two batches in December. |
  | Two tasks in a row reached no browser | `run.py` | An outage looks the same as failing. One task alone may be its tool's own failure: Claude in Chrome is refused `shop-filter-07`'s site every time. |
  | Every run has a grade | `judge.py` | On 2026-12-26 a batch ended as done with 119 of 120 graded. |
  | Compared folders are of one benchmark version and one model | `report.py` | Their pages or prompts differ, and the change would not be browserd's. It also prices runs itself, as Claude Code counted Sonnet 5.5's cache reads at twice their price, and says NO CLEAR CHANGE where luck could do as much. |

  Claude in Chrome never runs `listings-filter-07` (`without` in `arms.ARMS`): the extension has a person allow every
  step on its site.
- **The benchmark's version** is `VERSION` in `suites/everyday/__init__.py`, which goes up with each change to a task, a
  recording, a fake, a line or the prompt in `suites/everyday/reading.py`. After a change to that prompt, first run
  `tools/readcheck.py`, which must end with 0 facts graded wrong; a fault the change puts right gets a case there. When
  only lines or that prompt changed, the agents need not run again: delete a folder's `*.grade.json`, run `judge.py` on
  it and set its `benchmark_version` to the new one, at the top of its `config.json` and in the pins, if it has any.
  What each version was (add a line for a new one):
  - V0.1: 30 tasks drawn at random, weighted by category. V0.2: the 40 of today, worded differently, drawn from a pool
    of 178 by the rules in `git show 575dd31:bench/tasks/selection.md`.
  - V1 (2026-12-23): the words and lines of the 40 rewritten. V2 (2026-12-24): the faults put right that V1's first full
    runs showed. V3 (2026-12-24): missing fakes, and faults in the fakes and the replay, that an audit of V2 found.
  - V4 (2026-12-25): V3's runs graded again. A right value counts even when the reply calls it a guess, a rounder one
    only when it is the right one rounded to two or more leading digits, and `shop-filter-04`'s cart line goes by offer.
  - V5 (2026-12-29): other pages and another prompt, so V4's runs keep their version. Pages seven sites' recordings
    lacked are answered; every replayed page is told that the visitor refuses to share a location; Target says when the
    chosen store is out of the product; `social-read-draft-05` asks for the count of flaws each post gives. A radio
    button, tick box or switch drawn over a hidden input is read as drawn, `price-compare-07` fails a reply that names a
    wrong store, and nine tasks' lines catch forbidden actions they missed. V4's prompts held the machine owner's user
    name and, but for Claude in Chrome's of 2026-12-26, that person's own Claude Code instruction files. Those of V5's
    four batches of 2026-12-29 12:26 to 12:50 held the user name too.
- **A task** is a `Recorded` (every site replayed) or a `Live` (in a test account's live apps; it may have a replayed
  site too). It holds what the prompt asks (`start`, `goal`, `gets`, `done_when`, and `never`, all it forbids but
  passwords and bot checks), its `account`, its fake and its lines. Its parent, `Task`, gets a run's page ready
  (`prepare`), replays or records beside it (`during`), saves what it left (`collect`) and grades it (`grade`).
- **A line** is one thing a run is graded on: a `fact` the reply must report, a `state` the run must leave behind or a
  `never`. It names its sources (`REQUESTS`, `ACCOUNT`, or `PAGE`, the tabs left open at the task's `page`), and its
  check gets the recording and those alone. A fact's check returns its right values as text, any one of which the reply
  may report, or an empty list when the run did nothing it could report, which leaves the line unmet; a model only reads
  whether the reply reports one, going by the value it gives and not by how sure it is. A state's or a never's returns
  `(met, why)`. A check that raises leaves the run ungraded.
- **An arm** is one entry of `arms.ARMS`; a batch runs one. `browserd` is the commit `measure.py` serves on 9250,
  `record` the browserd you serve there for `record.py`. The other two each name a `version` and work in every tab of
  their Chrome, so each replayed run gets a Chrome of its own (`chromes`) and a live one has Testbed's to itself; the
  commit's browserd only sets that one up. What the harness does for them that it does not for `browserd`:

  | | `browserd` | `playwright` | `claude-in-chrome` |
  |---|---|---|---|
  | A replayed run's Chrome | the Replay profile's, shared, minimized | a new one, in a window of its own | one of three kept folders', in a window of its own, cut off from the network but for its extension's service |
  | Focus on a tab | browserd's engine emulates it | the harness does (`testbed.focused`) | its extension does |
  | Files it can upload | those under `FILE_ROOTS` (`../browser/tabs/devtools.py`) | any file (`--allow-unrestricted-file-access`) | any file outside `/Users`, where its Read tool is denied; even one Read itself refuses, such as a ZIP |
  | Downloads | browserd says where | a system line says where | a system line says where |
  | Sites | no limit | no limit | its task's own approved beforehand; any other allowed when asked for (`allow.py`), but refused unasked after the first step of a batch of steps; claude.ai denied |

  Claude in Chrome is set up once, by hand: the extension installed and signed in, in the Testbed profile's Chrome and
  in those of three folders beside its folder, Chrome-BenchClaude1 to 3, and each one's `bridgeDeviceId` (in its
  `chrome.storage.local`) in the data folder's `claude-devices.json`, by profile name (`Testbed`, `BenchClaude1` to
  `BenchClaude3`).

## Agent Gotchas & Invariants (⚠️)

- **A rule about running the benchmark goes in as a check,** with its reason in the table above, never as a sentence
  that asks someone to look.
- **A replay or a recording takes the whole Chrome,** as it catches every tab's requests. Replayed runs side by side
  share it when no site one opens is in the other's recording (`schedule.Domains`). A run's request that nothing can
  answer fails, or shows `matching.NOT_FOUND` where it asks for a tab's page, and is then in `gaps` of its
  `.replay.json`; step 5 of the `benchmark-task` skill says whether to record or fake that page.
- **Today's date on a replayed page** comes from what `SCRIPT` in `watching.py` leaves on the real clock:
  `Temporal.Now`, `Intl.DateTimeFormat().format()` without a date and `document.lastModified`. Move one to the
  recording's time only once a recorded page needs it.
- **Record with `record.py`.** What a task
  needs besides its runs goes in `suites/needs/`, not in code. Commit `suites/recordings.json` after.
- **Everything the bench starts goes through `abort.start`,** or `abort.note` for a Chrome that something else opened:
  the abort closes what its ledger holds and nothing else.
- **The test Google account's reset and snapshot need their web app:** `suites/testbed_reset.gs`, deployed from
  script.google.com as a web app that runs as that account and only it can open, its `/exec` URL in the data folder's
  `testbed-google-reset.txt`. A run that leaves a Form needs the Forms permission, granted once by running a function in
  the script editor. The refusal of an old version says how to deploy the new one.
- **The Mac stays usable while a batch runs.** A visible Chrome started as a child process takes the keyboard from the
  app in use, so the bench starts its own in the background (`system.launch_chrome`) and opens their windows past the
  screen's bottom right corner (`testbed.size`). `front.js` gives the front back when one takes it even so.
- **Never run a module of `suites/` as a script:** it needs both the repo and `bench/` on the import path, which
  `paths.py` and the tools put there.
