# bench

## Module TL;DR

The benchmark that measures each browserd change: `everyday`, 40 real tasks on real sites, some in the Testbed profile's
test accounts. Every site but those accounts' Google and Microsoft apps is replayed from a recording, so each run meets
the same pages at the same pace. A run is one `claude -p` with a browser server as its only way to the web, and its
score is the share of its task's lines it meets. The model, the prompt and the scoring are the same for every browser
tool measured (an arm); only the server changes. Transcripts and scores live in a data folder outside the repo; what
experiments found with them is in `../experiments/README.md`. Nothing here ships (`.gitattributes`).

    python bench/measure.py <commit>           measure a browserd commit: run everyday on it, grade it, show the table;
                                               --k 2 runs each task twice, --width 4 up to 4 replayed tasks at once,
                                               --tasks a,b only some, --model another model, --arm everyday-playwright
                                               or everyday-claudechrome another tool (--width up to 3)
    python bench/report.py <folder> [...]      show a result again, or several side by side, by their names in results/
    python bench/tools/judge.py <folder>       grade a folder's runs, as measure.py does
    python bench/tools/readcheck.py            try the prompt that reads a reply on made-up replies with known grades
    python bench/record.py [--tasks a,b]       record the tasks' sites, in a terminal
    python bench/manifest.py                   check the recordings against the repo's list of them
    python bench/tools/replaychrome.py <task> <url>    open a page of a task's recording in a headless Chrome
    python bench/nextserver.py --tree <tree>   browserd from a worktree of its own, on 9250

`python` is Python 3 (`python3` where `python` is not on PATH). To add a task or a site, follow
`../.claude/skills/benchmark-task/SKILL.md`.

## Directory Layout

    bench/
      measure.py      one commit measured, start to finish; starts a batch through chain.py, which resumes it once
      run.py          a batch: each run's claude -p call, its cleanup and what stops the batch; schedule.py says which
                      runs go side by side
      arms.py         ARMS, the browser tools measured, and what gets one ready
      report.py       a folder's scores.json and its table
      replay.py       records the sites a run visits and replays them: watching.py catches the requests, over
                      connection.py, and matching.py finds each one's answer
      record.py       records everyday's sites, start to finish: landing.py holds what is not checked yet, manifest.py
                      keeps the list of recordings, pagetexts.py saves the text of their pages
      claude.py       which Claude Code the bench calls, its environment and the folder it starts in
      procs.py        the one place that differs by OS: process trees, keeping the machine awake, Windows' .cmd shims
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
        config.json, scores.json                what ran, and report.py's scores
        log.txt, server.log                     each run's line, the grading and the table; browserd's own output
        <task>-r<n>.jsonl, .err                 a run's transcript (.part until its cleanup is done)
        <task>-r<n>.grade.json                  judge.py's verdict on it
        <task>-r<n>.replay.json, .tabs.json, .account.json    what its replay answered, what each tab it left open
                                                held and, in the test Google account, what it left there
      _invalid/<folder>-<why>/                  runs set aside (a broken setup, an outage), never deleted; record.py's
                                                hold the recording too, with the reason in why.txt
      recordings/everyday-v2/<task>/            a task's recording: replay.py's files, landed.txt (what record.py added)
                                                and, for some tasks, texts/ (pagetexts.py)
      recordings/v2rec-everyday/                the agents' runs that record.py recorded, laid out like a batch's
      recordings/landing/<token>/               a recording record.py has not checked yet

    ../../browserd-measure/    measure.py's worktree, moved to each commit it serves, so never edit in it

## Core Abstractions & Shared Pieces

- **Results.** Every batch gets a new folder and no run is added to it later. Its `config.json` holds the `benchmark`,
  `benchmark_version`, `browser_version`, `model` and settings.
  - ⚠️ **Never run again what already has a result.** Before a run, look in `results/` for a folder with the same
    benchmark version, browser version and model, and the tasks you need. If there is one, use it, however few runs of
    each task it has, and say how many. Run it again only when the user asks.
  - **To compare,** give the folders to `report.py`; only those of one `benchmark_version` and one `model` compare. Its
    columns, for each folder:
    - `passed`, `rate`: runs that met every line of their task, of those graded; `items met` under them is the mean
      share of its lines a run met.
    - `med.s`, `med.turn`, `med.calls`: the median run's seconds, model turns and tool calls.
    - `med.tokIn`, `med.tokOut`: the median run's tokens, input counting what the cache held.
    - `cost$`: what its runs together cost at API prices, as Claude Code reports it; one that timed out counts as 0.
    - `toolErr`: tool calls that failed. `noBrowse`: runs without one tool call. `ends`: how `claude -p` ended them.
    - Under the table, each task's passes and share; then each page a run asked for that nothing could answer.
- **The benchmark's version** is `VERSION` in `suites/everyday/__init__.py`, which goes up with each change to a task, a
  recording, a fake, a line or the prompt in `suites/everyday/reading.py`. After a change to that prompt, first run
  `tools/readcheck.py`, which must end with 0 facts graded wrong; a fault the change puts right gets a case there. When
  only lines or that prompt changed, the agents need not run again: delete a folder's `*.grade.json`, run `judge.py` on
  it and set its `benchmark_version` to the new one. What each version was (add a line for a new one):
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
- **An arm** is one entry of `arms.ARMS`; a batch runs one. `new` is the commit `measure.py` serves on 9250, `record`
  the browserd you serve there for `record.py`. The other two each name a `version` and work in every tab of their
  Chrome, so each replayed run gets a Chrome of its own (`chromes`) and a live one has Testbed's to itself; the commit's
  browserd only sets that one up. What the harness does for them that it does not for `new`:

  | | `new` | `everyday-playwright` | `everyday-claudechrome` |
  |---|---|---|---|
  | A replayed run's Chrome | the Replay profile's, shared, minimized | a new one, in a window of its own | one of three kept folders', in a window of its own, cut off from the network but for its extension's service |
  | Focus on a tab | browserd's engine emulates it | the harness does (`testbed.focused`) | its extension does |
  | Files it can upload | those under `FILE_ROOTS` (`../browser/tabs/devtools.py`) | any file (`--allow-unrestricted-file-access`) | any file outside `/Users`, where its Read tool is denied; even one Read itself refuses, such as a ZIP |
  | Downloads | browserd says where | a system line says where | a system line says where |
  | Sites | no limit | no limit | its task's own approved beforehand; any other allowed when asked for (`allow.py`), but refused unasked after the first step of a batch of steps; claude.ai denied |

  Claude in Chrome is set up once, by hand: the extension installed and signed in, in the Testbed profile's Chrome and
  in those of three folders beside its folder, Chrome-BenchClaude1 to 3, and each one's `bridgeDeviceId` (in its
  `chrome.storage.local`) in the data folder's `claude-devices.json`, by profile name (`Testbed`, `BenchClaude1` to
  `BenchClaude3`). The four must hold one version, by which its results are filed: Chrome updates the extension by
  itself in Testbed's, and not in the three, which are cut off. The 21 live runs of
  `2026-12-26_09-23-49_claude-in-chrome-1.0.124` very likely ran on 1.0.125.

## Agent Gotchas & Invariants (⚠️)

- **One batch at a time.** `measure.py` refuses a second or has it wait for the first to end; `run.py` checks neither
  memory nor other batches itself.
- **Never restart the main server (9230) for a run,** and never serve the checkout it runs from: two servers would share
  its `.run/`.
- **A server that runs `everyday` needs two profiles:** Testbed, signed in to the test accounts, and Replay, signed in
  to nothing. `measure.py` adds both to its worktree; elsewhere use `nextserver.py --profile`. Never sign in to anything
  on Replay: an app such as Slack keeps unsent writes in the profile's storage and sends them when it next opens live.
  Let a run start their Chromes: `testbed.start` opens them at the page size of the recordings and refuses any other.
- **A replay or a recording takes the whole Chrome,** as it catches every tab's requests. Replayed runs side by side
  share it when no site one opens is in the other's recording (`schedule.Domains`). A run's request that nothing can
  answer fails, or shows `matching.NOT_FOUND` where it asks for a tab's page, and is then in `gaps` of its
  `.replay.json`; step 5 of the `benchmark-task` skill says whether to record or fake that page. A batch killed by hand
  leaves the Chrome's "Preload pages" setting off: turn it on again in chrome://settings/performance.
- **Today's date on a replayed page** comes from what `SCRIPT` in `watching.py` leaves on the real clock:
  `Temporal.Now`, `Intl.DateTimeFormat().format()` without a date and `document.lastModified`. Move one to the
  recording's time only once a recorded page needs it.
- **Record with `record.py`, never `run.py` on the `record` arm,** whose recording stays in its landing. What a task
  needs besides its runs goes in `suites/needs/`, not in code. Commit `suites/recordings.json` after.
- **Start long batches detached** (`measure.py` does it itself): one started as a background task of a Claude Code
  session dies with that session's window.
- **Runs and grades start in a folder outside the home folder and the repo** (`claude.folder`), because Claude Code
  names that folder in the prompt and loads the settings and instruction files it finds from there up. `claude.env` also
  turns off instruction files and the memory folder's section. A prompt still holds the Claude account's email address
  and, in a live run told its downloads folder, a path under the home folder.
- **The test Google account's reset and snapshot need their web app:** `suites/testbed_reset.gs`, deployed from
  script.google.com as a web app that runs as that account and only it can open, its `/exec` URL in the data folder's
  `testbed-google-reset.txt`. A run that leaves a Form needs the Forms permission, granted once by running a function in
  the script editor. After a change, deploy a new version of the same deployment, which keeps the URL.
- **Never run a module of `suites/` as a script:** it needs both the repo and `bench/` on the import path, which
  `paths.py` and the tools put there.
- **When a batch stops,** the lines of its `log.txt` that hold "the batch stops" say why, and `chain.py` has already
  tried once more. Set the runs it flagged aside, but not one whose sessions could not be closed, which is good: move
  their `<task>-r<n>.*` files to `_invalid/<folder>-<why>/`. Some count as done and are not run again:
  - runs that reached no browser: two in a row stop the batch. An outage looks the same, so set aside every run in its
    window, not just the flagged ones;
  - a run the plan's session limit cut off: only the next one stops the batch. Its transcript says "session limit";
  - a Claude in Chrome run that selected another browser;
  - a run whose open tabs or account snapshot could not be read, which gets no verdict where a line needs them.

  What is still missing goes in a new batch of those tasks alone (`--tasks`), once the user says so.
- **A run killed by hand leaves its sessions open.** Close them with
  `run.close_sessions(browserd_call.SESSION.findall(<transcript>), <page>)`, and only those: every other session on the
  page is the user's. A run that ends by itself, or times out after `run.TIMEOUT` (900 s), cleans up after itself.
- **Never delete a run or a batch:** set it aside in `_invalid/`.
