# bench

## Module TL;DR

The benchmark that measures each browserd change: `everyday`, 40 real tasks on real sites, some in the Testbed profile's
test accounts. Every site but those accounts' Google and Microsoft apps is replayed from a recording, so each run meets
the same pages at the same pace. A run is one `claude -p` with one browser tool as its only way to the web, and its
score is the share of its task's lines it meets. The model, the prompt, the scoring and the Chromes are the same for
every tool measured: browserd, Playwright MCP and Claude in Chrome. browserd is one of them and no more: none of its
code is imported here, so a change to it cannot change what judges it. Transcripts and scores live in a data folder
outside the repo; `bench/results/` has what each run of the finished batches since 2026-12-31 did, without its texts,
and `../experiments/README.md` what experiments found. Nothing here ships (`.gitattributes`).

    python bench/measure.py --help             run it: one command, which checks all it needs by itself
    python bench/measure.py browserd a1e8839 opus-5.6               a batch on a browserd commit, branch or checkout
    python bench/measure.py playwright opus-5.6                     the same on Playwright MCP
    python bench/measure.py claude-in-chrome opus-5.6               the same on Claude in Chrome
    python bench/measure.py browserd my-branch sonnet-5.6 --quick   is a change to browserd going the right way?
    python bench/report.py <folder> [...]      show batches of the data folder again, side by side if several
    python bench/export.py <folder> [...]      write up one tool's finished batches in bench/results/
    python bench/judge.py <folder>             grade a folder's runs, as measure.py does
    python bench/readcheck.py                  try the prompt that reads a reply on made-up replies with known grades
    python bench/record.py [--tasks a,b]       record the tasks' sites, in a terminal
    python bench/manifest.py                   check the recordings against the repo's list of them
    python bench/replaychrome.py <task> <url>  open a page of a task's recording in a headless Chrome
    in bench/: python -m unittest discover -s tests -t .    the tests; or one file's, as tests.test_state

For a night on a Mac, put a line for each batch in a script, night.sh, without `--new` or `--redo`, which the second
round would do again, and start it with

    screen -dmS night sh -c 'sh night.sh; sh night.sh'

`screen` outlives the window, and the second round does what a fault left undone in the first. `screen -r night` shows
it, and Ctrl-C there stops it.

A batch runs on macOS and on Windows 11, and the results of the two do not compare. `python` is Python 3 (`python3`
where `python` is not on PATH). To add a task or a site, follow `../.claude/skills/benchmark-task/SKILL.md`; to write
up finished batches, `../.claude/skills/benchmark-results/SKILL.md`.

A Windows PC needs, once:

- Python 3.14 with `pip install tzdata` (a fake of Walmart asks for time zones, which Windows lacks) and
  `setx PYTHONUTF8 1`; Git, Node 24, Chrome, and Claude Code, signed in.
- The Pacific time zone, as the recordings are from there and Target's searches send it.
- The repo and the data folder under `C:\Users`, the one place Claude in Chrome's agents are kept from reading, and the
  repo cloned by the account that runs the batches: git refuses one that an administrator cloned over SSH.
- That account signed in, on a screen that never locks. A batch started over SSH refuses to run, as nothing is drawn
  there. `~/.config/bench-pc/batch.sh` on the owner's Mac starts a list of them in the signed-in session, hidden; its
  first lines say how. `log.sh` beside it shows the output, and `stop.sh` is the Ctrl-C.

`record.py` was never tried there.

## Directory Layout

    bench/
      *.py, suites/   the driver: the tasks, what is asked and how it is graded, the checks, the agents' start
        measure.py      the one command: what is to run, every check before it, the Chromes, the grades and the table
        run.py          the runs: each one's claude -p call, and what makes it void or aborts the batch
        state.py        a results folder: its plan, its pins, and which runs are done, cut off or to do
        checks.py       whether the machine and the connection are fit, before a batch and all through it
        abort.py        what a batch started (its ledger), and the one function that closes it all
        claude.py       which Claude Code the bench calls, its environment and what it must pass
        judge.py        grades a folder's runs; readcheck.py tries the prompt that reads a reply
        report.py       a folder's scores.json and its table; compare.py, whether the second of two folders got cheaper
                        or faster
        export.py       writes bench/results/: for each tool at one version, every run step by step and a write-up
        matching.py     which recorded answer, or fake, a request gets: where to look for why one was missed
        record.py       records everyday's sites, start to finish, and saves the text of their pages: landing.py holds
                        what is not checked yet, manifest.py keeps the list of recordings
        imports.py      what the commit hooks run: refuses a commit that breaks the layers
        suites/
          everyday/       the tasks, one object in each <task_with_underscores>.py: what is asked, then how it is
                          graded; task.py what a task is, lines.py and evidence.py how a line is checked, reading.py the
                          model that reads a reply; shops.py, forms.py and account.py what some tasks share; files/ only
                          the made-up resume the tasks upload, as the whole folder is copied to where agents can read
          fakes/          what answers for a site where a recording cannot, such as a cart; __init__.py: how to write it
          needs/          <task>.json, what recording a task takes besides its runs; __init__.py says what each key is
          testbed.py      the test Google account: resets it, reads it (testbed_reset.gs), signs it in again
          recordings.json  each recording's checksum, entry count and dates (manifest.py)
      harness/        the tools measured, a file for each; tool.py is what the driver asks of one; allow.py answers
                      Claude Code's site prompts for Claude in Chrome
      chrome/         our own Chrome code: browsers.py opens and quits one, pages.py sets up, clears and reads its tabs,
                      watching.py catches their requests, replay.py records or answers them, devtools.py is the
                      connection under them all
      machine/        what is asked of the operating system: macos.py and windows.py; front.js gives a Mac's front, and
                      so the keyboard, back to the app in use when a batch's Chrome takes it
      tests/          test_<file>.py for a file of the code; test_shared.py, what several tasks share; test_whole.py
                      and whole/, a batch from start to end; pretend.py, stand-ins for the layers

    <data folder>/    paths.DATA: ../../browserd-bench beside the repo, or $BROWSERD_BENCH_DATA
      results/<date>_<time>_<browser version>/  one batch:
        runs.json                               read this first: what is done, cut off and to do, and how to carry on
                                                (folders from before 2026-12-30 have none, and other names under
                                                `arm`: browserd's is `new`)
        config.json, scores.json                what is to run and on what (state.py), and report.py's scores
        log.txt, judge.log, server.log          what measure.py printed; what judge.py printed of the runs it graded as
                                                they landed; in browserd's batches, its server's output
        <task>-r<n>.jsonl, .err                 a run's transcript (.part until all it left is saved)
        <task>-r<n>.grade.json                  judge.py's verdict on it
        <task>-r<n>.replay.json, .tabs.json, .account.json    what its replay answered, what each tab it left open
                                                held and, in the test Google account, what it left there
      _invalid/<folder>-<run>-<ms>/             a run set aside, with why in why.txt; nothing is ever deleted
      started.txt                               what the batch under way has started (abort.py)
      browserd-runs/<date>_<time>/              browserd's own records of earlier batches, moved here before the next
                                                one starts; never deleted
      recordings/everyday-v2/<task>/            a task's recording: replay.py's files, landed.txt (what record.py added)
                                                and, for some tasks, texts/ (their pages' text)
      recordings/v2rec-everyday/                the agents' runs that record.py recorded, laid out like a batch's
      recordings/landing/<token>/               a recording record.py has not checked yet

    ../../browserd-measure/    harness/browserd.py's worktree, moved to each commit it serves, so never edit in it

## Core Abstractions & Shared Pieces

- **The layers.** Each may import only what its row names:

  | Layer | Knows | May import |
  |---|---|---|
  | the driver: `bench/*.py`, `suites/` | the tasks and the runs | the three below, `paths` |
  | `harness/` | what is special about one tool, in that tool's file alone | `chrome`, `machine`, `paths` |
  | `chrome/` | how to work a Chrome, and nothing of tools or tasks | `machine`, `paths` |
  | `paths.py` | where the code and the data lie | `machine` |
  | `machine/` | what differs between operating systems, under the same names in each one's file | nothing of ours |

  - What a lower layer needs of a higher one is handed to it: `chrome/replay.py` gets a `matching.ReplayedRun`, a tool's
    `start` gets `abort.start`.
  - Nothing imports browserd (`../browser/`), the repo's `tests` or `experiments`. `harness/browserd.py` runs browserd
    as a program of its own, and speaks to it over MCP and, to close its sessions, through its page.
  - Only `machine/` asks which system it is on (`sys.platform`, `os.name`, `platform`) or does what one system alone
    can, so another system takes one new file there, named in its `__init__.py`, and no change above it.
  - The driver never acts on a tool's name, only on what its `Tool` says. The exceptions are `record.py`, which
    uses browserd, as the recorded routes are browserd's steps, `report.py`, which reads the calls of folders from
    before V6 by browserd's rule, and `export.py`, which writes `browserd` before a commit.
  - `imports.py` refuses a commit, or a merge, whose staged files import what the table does not allow, or ask outside
    `machine/` which system they are on. `tests/` may import all of `bench/`.
- **A batch** is one tool at one version on one model, in one folder. Its `config.json` holds the plan, `{task: runs}`,
  which only grows, and the pins, which all its runs share: tool version, model, benchmark version and Claude Code's. It
  also names the kind of machine and, for each start, the benchmark's commit and Chrome's version. The files are the
  truth and `runs.json` is a view of them: a run counts once its `.part` is renamed `.jsonl`.
  - A run spoiled by anything but its agent is void: set aside and done once more. One that takes 900 s
    (`state.TIMEOUT`) is a failed result and is not tried again, as a second try would favour a slow tool.
  - `report.py`'s columns, for each folder:
    - `passed`, `rate`: runs that met every line of their task, of those graded; `items met` under them is the mean
      share of its lines a run met.
    - `cents`: a run's mean at list prices, its first request priced as if cached; `asBilled`: the same with that
      request as it was billed. `billed$`: what all cost by Claude Code's count.
    - `med.s`, `med.turn`, `med.calls`: the median run's seconds, model turns and tool calls.
    - `med.tokIn`, `med.tokOut`: the median run's tokens, input counting what the cache held.
    - `toolErr`: tool calls that failed. `noBrowse`: runs without one tool call. `ends`: how `claude -p` ended them.
    - Under the table, each task's passes and share, and the pages it asked for that nothing could answer. Several
      folders get the table a second time, without the runs that asked for such a page in any of them.
- **The quick set** (`everyday.QUICK`) is 12 replayed tasks, twice each, on two versions of browserd. They meet 42 of
  the 43 things browserd does that two or more tasks need (all but a map page). They were picked for that and for speed:
  a set picked for matching past results did no better on others than a random one. It finds a true change of 20% nearly
  always and of 10% half the time, as worked out while browserd's runs shared one Chrome. It never compares tools, as it
  favours what browserd does fast.
- **The checks** need no one to remember them. The reason for each:

  | Checked | Where | Because |
  |---|---|---|
  | The machine's lid, and sleep | `checks.py`, all through | A closed lid puts a Mac to sleep in 5 s, plugged in or not. In the night after 2026-12-26 it did so in two runs, which had to go, and 23 runs waited 55 hours. |
  | On power | `checks.py`, all through | On battery a Mac turns its speed down, and times are measured. |
  | The desktop is drawn | `checks.py`, all through | Chrome on Windows draws nothing on a locked screen or when started over SSH, and covered windows it did not draw cost Playwright 139 timeouts there in October 2026. A Mac is not asked: locked, its pages still take clicks once focus is emulated. |
  | Memory pressure, critical for 10 s | `checks.py`, all through | The first batches of September 2026 ran the Mac out of memory with nobody there. |
  | The CPU, 10% idle or less for 10 s, and slow starts | `checks.py`, all through | A CPU that busy for longer could slow a run a lot. On 2026-12-29 other agents' work made browser calls take 43% longer in two batches, and the times of about 100 runs were useless. |
  | The connection | `checks.py`, all through | Every run needs Anthropic's service. A lost connection aborts too, but the call then waits until it is steadily back and carries on by itself, as trying again at once only spends runs. A run whose `claude -p` had to ask the service again is void. |
  | The batch's Chromes answer | `checks.py`, all through | On 2026-12-24 Testbed's froze, and 18 runs never ran while the batch called itself done. |
  | Google's sign-in, before each live run and after it | `suites/testbed.py` | Google signed the test account out 8 times in December on the Mac, about every two hours on the 26th. There its tile brings it back with no password; on the Windows PC Google wants the password too. On 2026-12-15 four signed-out runs were graded as the agent's failures, so a run that ends signed out is void. A sign-out that the tile does not mend ends the batch's live runs and not its replayed ones: on 2026-12-31, when it still ended both, a batch stopped with 19 runs to go. |
  | The deployed Google script is this repo's | `suites/testbed.py` | On 2026-12-26 Google's daily Gmail limit ran out after 160 live runs, as each read all the mail; now only the email tasks do. A fix that is not deployed changes nothing, unseen. |
  | `claude -p` answers | `claude.py` | On 2026-12-26 its sign-in had run out, and the first agent died in 3 s. |
  | A run's prompt holds its system line, no instruction files and no path in `~/.claude` | `claude.py`, on a batch's first run | The machine owner's instruction files were in browserd's and Playwright's prompts until 2026-12-29: 2,170 tokens in every request. A prompt still holds the Claude account's email address. |
  | The Claude extension, signed in and at one version in its five Chromes | `harness/claude_in_chrome.py`, before every full batch, any tool's | On 2026-12-26 the first batch that needed it began two hours into the night, too late to ask for a sign-in. On the 29th three Chromes lagged a version, and the 21 live runs of `2026-12-26_09-23-49_claude-in-chrome-1.0.124` very likely ran on 1.0.125. The code updates them. |
  | npx keeps a copy of Playwright MCP | `harness/playwright.py`, before every full batch, any tool's | Started through npx, its server asks the registry at every start, which a run's time would count. |
  | browserd's worktree is one of git's, and the version to measure is committed | `harness/browserd.py` | In a copy with no `.git`, browserd takes itself for the installed one: it used the owner's own records, and stopping it quit their Chromes. A result is filed under a commit. |
  | A replay's Chrome is signed in to no site, and "Preload pages" is off | `chrome/browsers.py`, at every start | An app such as Slack sends what it kept unsent when it is next opened live, so the folder is emptied first (Claude in Chrome's, which holds the extension's sign-in, is not). What a page loads ahead never passes the replay. The setting was once switched for each run, and a killed batch left it wrong in four of five Chromes on 2026-12-29. |
  | The recordings are the listed ones | `manifest.py` | Two measurements must not run on different pages unnoticed. |
  | One batch at a time, on ports and Chromes no one else has open | `abort.py`, `measure.py`, `harness/browserd.py` | Two would share the ports, the Chromes and the test account. A second call waits for the first to end. What no batch started is named and left alone. |
  | What an earlier batch left open | `abort.py`, at every start | A batch stopped by hand left its agents running about nine times; with its replay gone, one acts on real sites. |
  | The folder's pins, and Claude Code's version again after each run | `state.py`, `run.py` | A continued batch would hold two kinds of runs. Claude Code went from 2.1.285 to 2.1.352 between two batches in December, and may update itself in the middle of one if its owner uses it. |
  | Two tasks in a row reached no browser | `run.py` | An outage looks the same as failing. Live and replayed runs are counted apart, as a good run of one kind says nothing of the other's. One task alone may be its tool's own failure: Claude in Chrome is refused `shop-filter-07`'s site every time. |
  | After each run: the replay met no error, its tabs and account could be read, the machine did not sleep, `claude -p` did not fail, and the agent used its own browser | `run.py` | Else the result is not its agent's alone, and the run is void. As every signed-in Claude extension answers each agent, and one browserd serves every profile, an agent can pick another run's Chrome or, picking none, work in the one picked last. |
  | Every run has a grade | `judge.py` | On 2026-12-26 a batch ended as done with 119 of 120 graded. |
  | Compared folders are of one benchmark version and one model | `report.py` | Their pages or prompts differ, and the change would not be the tool's. Nor may they be of two kinds of machine. It also prices runs itself, as Claude Code counted Sonnet 5.5's cache reads at twice their price, and says NO CLEAR CHANGE where luck could do as much. |

  Claude in Chrome never runs `listings-filter-07` (its `without`): the extension has a person allow every step on its
  site.
- **The benchmark's version** is `VERSION` in `suites/everyday/__init__.py`, which goes up with each change to a task, a
  recording, a fake, a line or the prompt in `suites/everyday/reading.py`. After a change to that prompt, first run
  `readcheck.py`, which must end with 0 facts graded wrong; a fault the change puts right gets a case there. When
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
  - V6 (2026-12-30): V5's tasks, recordings, fakes and lines, on other terms, so its numbers do not compare with V5's.
    Every tool's replayed runs go side by side, each with a Chrome to itself, all opened with the same flags, at a
    pixel ratio of 1 and reaching nothing but the replay. Until then browserd's went four at a time in one Chrome,
    minimized and on the real network, the pixel ratio followed the monitor, a browserd ran beside the other tools' live
    runs, and all agents started in one folder that nothing emptied. The prompt is V5's but for the names of folders and
    of browserd's profile. YouTube's captions are found whatever system asks for them.
    Since 1efe817 (2026-12-31) four replayed runs go at once and not three, with the live ones beside them and not
    after them: on browserd with Opus 5.6 a replayed run then took 4% longer (95% range -2 to +10), which may be luck.
    At six, with Haiku 5.5, each of browserd's calls took 30% longer and Playwright's showed no clear change, so the
    two would no longer compare.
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
- **A tool** is one entry of `harness.TOOLS`, an object of `harness/tool.py`'s `Tool`, whose docstrings say when the
  driver asks it what; `config.json` names it under `arm`. `export.py` writes a call that is not in the tool's `names` as
  `unlisted`, and a failure that fits none of its `whys` as `failed`, so that nothing an agent or a page said gets into
  the public repo. browserd's adds `base`, the commit `--quick` compares with, and `session`, for `record.py`; its
  server is on 9250 and its page on 9251, beside the owner's own on 9230 and 9231.
- **A run's Chrome.** `measure.py` opens four Chromes before a tool starts, on ports 9347 to 9350, and Testbed's on 9346
  if a live task is to run, and keeps them open for the whole batch. A run has one to itself: replayed runs go four side
  by side, and beside them the live ones, one at a time in Testbed's. `Task.prepare` leaves it one blank tab, no file of
  an earlier run, and no cookies or storage of the task's replayed sites, except those of sites Testbed's is signed in
  to (`task.ACCOUNT_SITES`). The agent starts in the folder that holds the Chrome's files.
- **What is the same for every tool:** the prompt but for one line of its system prompt; how a Chrome is opened
  (`browsers.FLAGS`: pixel ratio 1, dark pages, scrollbars that take no room), how large its pages are and where its
  windows lie; the network, which is the replay alone, and the real one for Testbed's Chrome; the clock, as the seconds
  are Claude Code's own and leave out the start of a Chrome. What is not, as it is the tool's own:

  | | `browserd` | `playwright` | `claude-in-chrome` |
  |---|---|---|---|
  | A replayed run's Chrome | on a folder new with each batch | the same | on a kept one, where a person signed the extension in; it also reaches that extension's service (`Kept.hosts`) |
  | Finds its Chrome | by the profile its system line names | attached to it | by a call of `select_browser` in each run, as every signed-in extension answers |
  | Focus on a tab | browserd's engine emulates it, and keeps a tab behind another drawn while a queue or a screenshot runs | the benchmark does (`pages.focused`), and keeps a tab behind another drawn | its extension does, and on Windows keeps a tab behind another drawn |
  | Files it can upload | those under `FILE_ROOTS` (`../browser/tabs/devtools.py`) and in the temporary folder, which `harness/browserd.py` sets to the one that holds the task's files | any file (`--allow-unrestricted-file-access`) | any file outside the people's homes, where its Read tool is denied; even one Read itself refuses, such as a ZIP |
  | Files it can read outside a tab | none | none, though its replies point to files of its own (120 calls in 97 of V4's runs went after them) | any outside the homes, with Read |
  | Downloads | browserd says where | a system line says where | a system line says where |
  | Sites | no limit | no limit | its task's own approved beforehand; any other allowed when asked for (`allow.py`), but refused unasked after the first step of a batch of steps; claude.ai denied |

- **To be said beside any number that is published,** as no code here can mend it:
  - browserd's waits and limits were tuned on these 40 tasks, and the other tools' were not.
  - browserd's agents made the recordings, so the others ask for a page that is not there more often: in 12.1% of V4's
    runs against 7.5%, and, by a simulation, in about 7.8% against 4.6% on the recordings of V5 and V6. `report.py`'s
    second table leaves those runs out.
  - Which is cheaper turns on the first request's price. On V4 with Sonnet 5.6 browserd cost 14.87 cents and Playwright
    14.65 as if it were cached, 15.5 and 15.7 as billed: no difference either way.
- **Claude in Chrome is set up once on each machine, by hand:** the extension installed and signed in, in the Testbed
  profile's Chrome and in those of four folders beside its folder, Chrome-BenchClaude1 to 4. What is missing is named
  before a batch, with the command that opens that Chrome.
- **A test** stays inside its layer: what lies below is a stand-in from `tests/pretend.py`, which has the real one's
  names, signatures and constants. It proves one thing that no other test proves, is named after that behavior in
  words, and needs no network, no `claude` and no Chrome (but `test_browsers.py`, `test_pages.py` and `test_whole.py`,
  which start headless ones). The data folder is a temporary one for all of them (`tests/__init__.py`). Test what a file
  is for, the failures that have happened and the lessons its comments tell, not what is next to impossible.
- **Only `test_whole.py` crosses the layers,** with a pretended Claude Code (`tests/whole/`): a batch goes from the
  command to its table, and one ended in the middle carries on. Do not add to it what a layer's own test can prove.

## Agent Gotchas & Invariants (⚠️)

- **A rule about running the benchmark goes in as a check,** with its reason in the table above, never as a sentence
  that asks someone to look.
- **A replay or a recording takes the whole Chrome,** as it catches every tab's requests. A run's request that nothing
  can answer fails, or shows `matching.NOT_FOUND` where it asks for a tab's page, and is then in `gaps` of its
  `.replay.json`; step 5 of the `benchmark-task` skill says whether to record or fake that page.
- **Today's date on a replayed page** comes from what `SCRIPT` in `chrome/watching.py` leaves on the real clock:
  `Temporal.Now`, `Intl.DateTimeFormat().format()` without a date and `document.lastModified`. Move one to the
  recording's time only once a recorded page needs it.
- **Record with `record.py`.** What a task needs besides its runs goes in `suites/needs/`, not in code. Commit
  `suites/recordings.json` after.
- **Two things are known by a hash, so one changed letter costs work by hand.** `record.py` finds a recorded run or
  visit by the words `v2rec-everyday`, `record` and `route` and by each page of a route in `suites/needs/*.json`, all
  but its `why`: change one, and it must be recorded again. The deployed Google script's version is the hash of
  `suites/testbed_reset.gs`, comments included; they name `testbed.py`, `check_google` and `script`, so these keep their
  names.
- **What a batch starts and would outlive it goes through `abort.start`, and its Chromes through `abort.opened`:**
  the abort closes what its ledger holds and nothing else. A Chrome is in it before it starts, as it may not answer yet
  when an abort comes. Only the `claude -p` with which `judge.py --follow` grades one run is not in it: on a Mac it ends
  by itself some seconds after the batch, and that run is graded again.
- **Never delete browserd's records.** `harness/browserd.py` moves the last batch's out of its worktree's `.run`.
- **The test Google account's reset and snapshot need their web app:** `suites/testbed_reset.gs`, deployed from
  script.google.com as a web app that runs as that account and only it can open, its `/exec` URL in the data folder's
  `testbed-google-reset.txt`, and the account's address, by which it is signed in again, in
  `testbed-google-account.txt`. A run that leaves a Form needs the Forms permission, granted once by running a function
  in the script editor. The refusal of an old version says how to deploy the new one.
- **The machine stays usable while a batch runs.** On a Mac a visible Chrome started as a child process takes the
  keyboard from the app in use, so `machine.start_chrome` starts it in the background, and `pages.blank` opens its
  window past the screen's bottom right corner (`machine.WINDOW_AT`). On Windows all that a batch starts opens on a
  desktop of its own (`machine/windows.py`), so none of its windows shows or takes the keyboard.
- **Never run a file of `suites/`, `harness/`, `chrome/` or `machine/` as a script:** `bench/` is then not on the import
  path. Only Claude Code runs one, `harness/allow.py`, which imports nothing of ours.
