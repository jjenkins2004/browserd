# bench

## Module TL;DR

The benchmark that measures each browserd change: the `everyday` suite, real everyday tasks on real sites, some in the
Testbed profile's test accounts, drawn by usage and by `coverage.md` from the task pool in `tasks/` (40 tasks, each run
scored by the share of its task's lines it meets: `tools/judge.py`). Each site but the test accounts' Google and
Microsoft apps (Docs, Gmail, Calendar, Drive, Outlook) is replayed from a recording (`replay.py`). Every run is
`claude -p` with every built-in tool off (`--tools ""`; `everyday-claudechrome` alone has Read), so the browser MCP
server is the only way to the web. The
model, prompt and scoring stay the same across arms; only the server changes. The data (every run's transcript, the
scores, the retired suites' benchmark repos) lives in a data folder outside the repo (`paths.DATA`, below); what
experiments found with it is written up in `../experiments/findings/`. Nothing here ships: `.gitattributes` leaves
`/bench` out of release archives.

`retired/` holds the suites measured before `everyday` (the public benchmarks against other browser MCP servers, and
browserd's own one-experiment suites), runnable for their write-ups but never for measuring a change
(`retired/README.md`); `../.claude/skills/benchmark/SKILL.md` walks an agent through a rerun of them, and
`../.claude/skills/benchmark-task/SKILL.md` through adding a task or a site to `everyday`.

    python bench/measure.py <commit>           measure one browserd commit: everyday on it, graded; --k 2 runs each task
                                               twice, --width 4 up to 4 replayed tasks at once; --arm
                                               everyday-playwright measures Playwright MCP instead (--width up
                                               to 3); --model names the agents' model (claude-sonnet-5-5 if left out)
    python bench/report.py <folder> [...]      show a result again, or several side by side; <folder> is its name in
                                               results/
    python bench/nextserver.py --tree <tree>   browserd from a worktree of its own, on 9250, for the next arm
    python bench/chain.py <browser version> <arm> "<suite>[:<run.py args>]"...     suites one after another, detached
    python bench/tools/judge.py <folder>       grade a folder's everyday runs, as measure.py does
    python bench/tools/readcheck.py            try the prompt that reads a reply on made-up replies with known grades
    python bench/record.py [--tasks a,b]       record everyday's sites, in a terminal: what is missing of 3 passes
    python bench/manifest.py                   check everyday's recordings against the repo's list of them
    python bench/tools/replaychrome.py <task> <url>    open a page of a task's recording in a headless Chrome

Everything runs the same on macOS, Linux and Windows; `procs.py` is the one place that differs by OS (how a process
tree is started and stopped, keeping the machine awake, where a venv keeps its Python, and Windows' `.cmd` shims).
`python` is Python 3: `python3` where `python` is not on PATH.

## Directory Layout

    bench/
      measure.py      one change measured, start to finish: serves its commit, runs everyday, grades, shows the result
      run.py          ARMS and SUITES, a Run (the claude -p call, its cleanup, the stops), the order runs go in
      schedule.py     which runs go side by side, by the sites each uses
      chain.py        several suites one after another, detached, each resumed once if it stops
      report.py       a folder's scores.json, a summary and a table of its tasks, or several folders' side by side
      nextserver.py   browserd from a worktree on 9250/9251, beside the main server
      paths.py        where the code (BENCH, ROOT) and the data (DATA, RESULTS) are
      manifest.py     keeps suites/recordings.json: write(tasks) puts recordings in it, problems(tasks) checks them
      replay.py       records the sites a run visits, inside its Chrome, and replays them on later runs
      record.py       records everyday's sites from start to end: agent passes, routes, checks, manifest.py's list
      landing.py      where a run's recording is kept until record.py has checked it: added to the task's, or set aside
      pagetexts.py    saves the visible text of a recording's pages, for the checks no stored answer serves
      claude.py       which Claude Code the bench calls, and the environment and start folder it gets
      procs.py        a process tree started and stopped the same way on every OS; Windows' .cmd shims
      browserd_call.py  browserd tool calls from the bench's own code: a suite's prepare and collect
      transcripts.py  what a run did, read off its transcript: its events and content blocks, and what its presses did
      allow.py        the claudechrome arms' --permission-prompt-tool, here and in ../experiments/long-tasks/compare.py:
                      allows every permission prompt
      coverage.md     what a benchmark here must cover (kinds of task, of action and of page behaviour) and how it picks
                      its tasks, each line with its source
      checklist-audit.md  the audit of 2026-12-23 behind everyday's first lines, since rewritten: every line of the
                      checklists they replaced, marked kept or cut and why
      suites/
        everyday/       the benchmark's suite: its tasks, one object in each <task_with_underscores>.py; task.py is what
                        a task is, Recorded or Live, and how it grades a run; lines.py the kinds of line a task
                        declares; evidence.py and pages.py what a line is checked against (pages.py: what the run
                        clicked); reading.py the model that reads a reply; shops.py what the shopping tasks share,
                        forms.py what the form tasks share, account.py what the tasks in the test Google account
                        share
        testbed.py      a profile's Chrome over DevTools, for everyday's prepare, during and collect: clears sites and
                        resets the test accounts, Google through testbed_reset.gs, which also gives the snapshot of
                        what a run left there, and Outlook through testbed_outlook.js; reads the tabs a run left
                        open, through testbed_tabs.js
        recordings.json  the recordings everyday runs on, each with its checksum, entry count and dates (manifest.py)
        needs/          <task>.json, what recording a task takes besides its runs: cookies kept, routes, what a person
                        undoes by hand; __init__.py says what each key is
        fakes/          modules that each fake one site, or the sites of a task (a store's search has its own, as
                        target_search.py), for the part that depends on what the run did or asks for (github.py: the
                        bio it saves); addresses.py is shared by tasks that only lack other addresses of their
                        recorded pages. __init__.py has what they share and says how to write one
      tasks/          the task pool everyday draws from
        categories.md   23 categories of task, with their evidence and how many flows each gets
        selection.md    the rules that draw everyday's tasks from the pool
        tag.py          tags each flow with the coverage.md lines it hits, from its fields and its runs, into tags.json
        pick.py         the draw by selection.md over tags.json: the count curve, or the pick at a count
        flows/          one JSON list of flows per category, 181 in all
        research/       three research reports (developers, everyday users, benchmarks) and the author's own use
        category/       one report per category: its sites, workflows and the page behaviour seen
        briefs/         the prompts the research agents got
        files/          the made-up resume the flows upload
      tools/          judge.py (everyday's grader, run before report.py), readcheck.py (tries the prompt that reads a
                      reply), analyze.py (tool use by arm), paired.py
                      (sign tests), replaychrome.py (a recording replayed in a headless Chrome of its own: the command
                      opens a page to look at, the replayed() context tries a fake or a task's lines on it, and
                      chrome() also starts the Chrome, in a real window, of each replayed run of a `chromes` arm)
      retired/        the retired suites, their local sites and the scripts only they use (retired/README.md)

    <data folder>/    paths.DATA: ../../browserd-bench beside the repo, or $BROWSERD_BENCH_DATA
      results/<date>_<time>_<browser version>/  one batch ("Results", below):
        config.json, scores.json                what ran, and report.py's scores
        log.txt, server.log                     each run's line, the grading and the table; browserd's own output
        <task>-r<n>.jsonl, .err                 a run's transcript (.part until its collect and cleanup are done)
        <task>-r<n>.grade.json                  tools/judge.py's verdict on an everyday run
        <task>-r<n>.replay.json, .tabs.json, .account.json    its replay's tally; what each tab it left open held;
                                                and, for a run in the test Google account, a snapshot of that after it
      _invalid/<folder>-<why>/                  runs set aside (a broken setup, an outage), never deleted;
                                                record.py's folders end in a time instead, and hold the recording too,
                                                with the reason in why.txt
      chain.log                                 each chain's starts, stops and ends
      recordings/everyday-v2/<task>/            a task's recording: replay.py's files, landed.txt (what record.py
                                                added to it) and, for some tasks, texts/ (pagetexts.py)
      recordings/v2rec-everyday/                the agents' runs that record.py recorded, laid out like a batch's
      recordings/landing/<token>/               what a run or a page of a route recorded, until record.py has checked it
      wait/2026-12-14-use-run/                  logs/ and notes.md of the 2026-12-14 flow run, which tasks/tag.py reads
      bench/2026-12-17-trials/                  logs/ and outputs/ of the trial runs tasks/tag.py reads

    ../../browserd-measure/    measure.py's worktree, moved to each commit it serves, so never edit in it

## Core Abstractions & Shared Pieces

- **Results.** Every batch gets a new folder, `results/<date>_<time>_<browser version>/` in the data folder, such as
  `2026-12-23_20-10-11_54712ec`. It is one benchmark on one browser version, and no run is ever added to it later. Its
  `config.json` says what ran: `benchmark` (`everyday`, `range`, ...), `benchmark_version`, `browser_version` and
  `started`, then the settings.
  - ⚠️ **Never run again what already has a result.** Before a run, look in `results/` for a folder with the same
    benchmark, benchmark version, browser version and `model`, and the tasks you need. If there is one, use it, however
    few runs of each task it has, and say how many. Run it again only when the user asks.
  - **To compare two versions,** give their folders to `report.py` (`range`'s own `run.py` prints its table). Compare
    only folders of the same `benchmark_version` and `model`.
  - **The benchmark's version** is `VERSION` in `suites/everyday/__init__.py`, which goes up with each change to a task,
    a recording, a fake, a line or the prompt in `suites/everyday/reading.py`. After a change to that prompt, first run
    `tools/readcheck.py`, which must end with 0 facts graded wrong; a fault the change puts right gets a case there.
    When only lines or that prompt changed, the agents need not run again: delete a folder's `*.grade.json`, run
    `tools/judge.py` on it and set its `benchmark_version` to the new one.
  - **A result that a write-up calls by another name,** such as `v2-full-everyday`, is the folder whose `config.json` has
    that name in `was`.
- **A suite** is a module of `suites/` (or `retired/`) giving `SYSTEM`, `MAX_TURNS` (`None` for no limit, as in
  `everyday`), `load()` ({task name: task}),
  `score(task, answer, token)` and `prompt(task, token)`, and optionally `check()`, which refuses to start while its
  site is down (or, for `everyday`, a recording is not the one in the repo's list; an arm that records skips it), and
  `RECORDS`, the folder of `<token>.*` files its score reads, left by each run. `everyday` has no `prompt` or `RECORDS`:
  its `score(path)` takes a run's transcript and reads the verdict beside it. On an arm with a `profile`, a suite may
  also give `prepare(task, arm, session, token)`, which sets its page up before the run in a browserd session of the
  runner's own, and `collect(task, token, transcript, mcp_url)`, which reads what the run left on its tabs before the
  runner closes its sessions, both through `browserd_call.py`. `run.SuiteTask` makes a task of these functions;
  `everyday`'s tasks are objects of their own, whose `collect(arm, token, path, transcript, owns)` reads and closes the
  tabs over DevTools. `token` (`run.token`) names one run, so a suite whose scoring reads what the run did on a page
  (the retired formfactory, miniwob, clicks, traps, canvas, popups, slides) finds that run's own record. `run.SUITES`
  lists them.
- **An `everyday` task** is a `Recorded` (every site replayed) or a `Live` (in a test account's live apps; it may have a
  replayed site too). It names its fake, if it has one, and holds its flow, its needs and its lines. The parent, `Task`,
  has what both do, the replay included, and `grade`, the one call that turns a run into its verdict; a task with a line
  on the page gives a regex for that page's address (`page`). Each kind has its own profile, what it clears before a run
  and its `domains`, by which `schedule.py` tells which runs may go side by side. `Live` adds the test account's reset
  and snapshot.
- **A line** (`suites/everyday/lines.py`) is one thing a run is graded on: a `fact` the reply must report, a `state` the
  run must leave behind or a `never`. It declares its sources (`REQUESTS`, `ACCOUNT`, `PAGE`, the tabs left open at the
  task's `page`, and `CALLS`, the run's browser calls, which no task declares now), and its check gets the recording and
  those alone; `Task._evidence` is the one place that says where each source comes from. A fact's check returns its
  right values as text, any one of which the reply may report (a page may be recorded in several versions, and a pick
  may be any of several, each a row with its values), or an empty list when the run did nothing it could report, which
  leaves the line unmet; a model only reads whether the reply reports one, in one call per run for all its facts, and
  goes by the value the reply gives, not by how sure the reply is of it. A state's or a never's returns `(met, why)`.
  A `PAGE` line of a run that left no tab open at `page` is unmet. A check that raises leaves the run ungraded.
- **A flow** (`tasks/flows/<category>.json`) is one task of the pool: `id`, `category`, `start`, `sites` (every site its
  tabs open: the scheduler goes by them), `goal`, `gets`, `done_when`, `never` (all the prompt forbids it but passwords
  and bot checks; `""` for nothing more), `account` (the test account it works in: google, microsoft, github, slack,
  notion, reddit, amazon, linkedin, or `null`), `minutes`, `wait_cases` (ids of
  `../experiments/wait/cases.ts`'s cases, so a case keeps its id and meaning) and `who` (`tech`, `everyday` or `author`:
  what it was modelled on). `suites/everyday/task.py` turns one into a run's prompt.
- **An arm** is one entry of `run.ARMS`: its MCP config, a system line, and for a browserd arm (`run._browserd`) its MCP
  URL, the page URL whose Close session the run's cleanup uses, its runs' default profile and, where it is known, its
  server's `state.db`, which says whose each tab is and without which `run.py` refuses a `--width` above 1, or for an
  arm on a Chrome profile of its own (`chrome`, a main-server browserd profile's name) that profile, whose DevTools port
  `run.ready` reads from browserd's records as a batch starts. An arm that measures another server on `everyday` names
  its `version`, for the batch's folder, and the ports of its `chromes`: its server works in every tab of the Chrome it
  attaches to, so each replayed run gets a Chrome of its own on one of them (`run.own_chrome`: started for the run,
  or kept running for the batch where the arm has `folders`), every tab of which is the run's, and `--width` goes up
  to their number; a live task's run has Testbed's Chrome to itself
  (`testbed.shown`). A batch runs one arm. The lineup is `browserd`, `playwright`, `devtools` and `claudechrome`. The
  current arms:
  - `new`: the commit `measure.py` measures, for `everyday`, served by `nextserver.py` on 9250 from
    `../../browserd-measure` (its docstring says why one worktree).
  - `next`: browserd from a worktree you make and serve yourself (`nextserver.py`, on 9250 with profile Bench). The
    worktree needs `node_modules/` (`npm ci`) and its own Bench profile (`--profile Bench`, which takes over the
    Chrome-Bench folder an earlier worktree made); restart `nextserver.py` after moving it to another commit. A server
    beside another takes ports of its own (`--port`, and `--from` for its profile's Chrome).
  - `playwright`: `npx @playwright/mcp@0.0.82 --cdp-endpoint`, pinned so a release mid-batch cannot change the arm,
    on profile lt-capex's Chrome.
  - `everyday-playwright`: the same Playwright MCP on `everyday` (`measure.py --arm everyday-playwright`), run by node
    from the copy npx keeps. The commit's browserd sets a live task's Chrome up and is not the agent's. The harness
    also makes these differ from a browserd run:
    - A replayed run's Chrome is new, with one blank tab in a normal window of its own, cut off from the network
      and given the user agent of the Chrome that made the recordings (`tools/replaychrome.py`), where browserd's
      runs share the Replay profile's, in a minimized window.
    - A live run begins on one blank tab in a normal window of Testbed's Chrome. At its end the harness opens
      another blank tab before it closes the run's, so the window stays open (`testbed.shown`).
    - The harness, not the server, emulates focus on every tab of a run's Chrome (`testbed.focused`), as Playwright
      does itself in a browser it starts and browserd's engine does in every tab it works in: Playwright's clicks
      otherwise time out in a covered window or on a locked screen.
    - The server has `--allow-unrestricted-file-access`.
    - A system line says where a page's downloads are saved: its Chrome's folder of `/tmp/browserd-everyday-runs`,
      or for a live run browserd's folder for Testbed (`run.DOWNLOADS`). The run first empties either. The folder is
      the same for every run on a Chrome: a path that changed with each run would keep the prompt out of the cache.
  - `everyday-claudechrome`: Claude in Chrome on `everyday` (`measure.py --arm everyday-claudechrome`), Claude Code's
    own `--chrome` tools as in `claudechrome` below: the device id in the system line, `allow.py`, claude.ai denied.
    The commit's browserd sets a live task's Chrome up and is not the agent's. Set up once, by hand: the Claude
    extension installed and signed in, in the Testbed profile's Chrome and in the Chromes of three folders beside
    its folder, Chrome-BenchClaude1 to 3, and each extension's device id (`bridgeDeviceId` in its
    `chrome.storage.local`) in the data folder's `claude-devices.json`, by profile name (`Testbed`, `BenchClaude1` to
    `BenchClaude3`). Its results are filed under the extension's version (`run.version`). A `measure.py` batch
    refuses to start unless those four folders hold one version, and ends with an error, its runs graded, if they no
    longer hold the version it was filed under: Chrome updates an extension by itself where it reaches the network, as
    Testbed's does and the three kept Chromes, cut off, do not. The harness also makes these differ from a browserd
    run:
    - A replayed run's Chrome is one of three the batch starts on those folders and keeps running
      (`run.keep_chromes`), each in a normal window of its own. An extension signs itself in again as its Chrome
      starts, through a page of its service that a replay would answer in the service's place, so the batch waits for
      each sign-in before its first run. These Chromes are cut off from the network like any replayed run's but for
      the extension's own service (the arm's `reach`), have the recordings' user agent, and are started with
      `--silent-debugger-extension-api`: the bar Chrome shows while an extension debugs a tab would make the
      window's other tabs shorter. The folder keeps what earlier runs left, so a run first clears its task's site data (`Task.prepare`).
    - The recording player lets every request of an extension's own pages and workers through, in no tally
      (`replay.py`).
    - A live run has Testbed's Chrome as an `everyday-playwright` run does. Browserd starts that Chrome, so the
      debugging bar shows there, on every tab but the run's own, whose page stays `testbed.PAGE` (measured). The bar
      leaves about 6 s after the run's tabs close, and `testbed.shown` waits for that before it sizes the window.
    - The extension opens a tab of its own beside the blank one a run begins on; both are saved with the run's tabs.
    - The harness holds no focus connection (`testbed.focused`) beside the extension, which debugs each tab itself and
      emulates focus there: with both, the click on `docs-sheets-06`'s Preview button, which opens a tab, hung 30 s and
      both tabs then froze, in all 9 runs stored under 2026-12-26 (178 to 323 s). Without it 3 of 3 runs were clean, in
      62 to 71 s (measured 2026-12-29 on a locked screen, its display on; no replayed task is measured without it).
    - The agent has the Read tool: the extension's upload tool takes only a file Read may read (measured: refused
      without the tool, whatever `--add-dir` or a Read rule allowed). Read is denied under `/Users`, where a live
      run's downloads folder is. A replayed run may read what it downloaded, in `/tmp/browserd-everyday-runs`, as
      Playwright's server may read any file. Read itself refuses a ZIP, such as `account-chores-02`'s, as binary, but
      the upload tool takes it: one run read the ZIP's size from a file field it added to the page (2026-12-29).
    - A system line says where downloads are saved, as for `everyday-playwright`.
    - A run's settings approve its task's own sites, one `ClaudeInChromeDomain(<host>)` rule for each of
      `Task.page_hosts` and for its `www.` form (`Run._command`), as a person who uses a site has approved it. Without
      a rule the extension refuses, without asking, a site that a batch of steps reaches after its first step
      ("Navigation to this domain is not allowed"), and about half the runs that met this on 2026-12-26 never asked
      again and failed. A site no rule names is still refused there (measured 2026-12-29).
  - `devtools`: this checkout's chrome-devtools-mcp (`../node_modules`), stock, `--browserUrl`, on profile
    lt-parks's Chrome: browserd's engine without browserd's layer.
  - `claudechrome`: Claude in Chrome, Claude Code's own `--chrome` tools, through the Claude extension signed in on
    profile lt-trip. Every profile's extension connects to every `claude --chrome`, and a run acts in none until it
    selects one, so its system line names lt-trip's device id, from the long-tasks batch's `claude-devices.json`
    (`../experiments/long-tasks/README.md`); a run that selects another stops the batch. It works in a tab of its own,
    opened behind the blank one `run.clear_chrome` leaves, so the runner closes that blank tab once the run's own
    appears (`own_tab`): Chrome draws only a window's front tab. Claude Code asks before each action on a site no
    `ClaudeInChromeDomain` rule names, whatever the permission mode, so `allow.py`, its `--permission-prompt-tool`,
    allows every ask; claude.ai, where the extension is signed in, is denied.
  - `experiments`: the main server (9230) on the profile signed in to Google, for `slides`.
  - `trap-on`, `trap-none`, `trap-guard`: the text-check experiment's arms (`../experiments/findings/text-check.md`),
    worktrees of their own served by `nextserver.py` on 9250, 9260 and 9270.
  - `browserd`: the main server (9230) on profile research: the lineup's, and `canvas` and `popups`.
  - `wait-old`, `wait-new`: Design 1's arms (`../experiments/findings/wait-design1.md`) for `everyday`, run one after
    the other on the same Chrome folders, its Testbed and Replay profiles': the main server, which ran main as it was
    before Design 1, then a worktree with Design 1, given both profiles by `nextserver.py --profile` and served by
    `nextserver.py` on 9250 once the main server's Chromes on those folders have quit.
  - `record`: `wait-new`'s server with `record=True`, by which `everyday` records the live sites; `record.py` runs it.
- **A run** is a `run.Run`: `claude -p` (PATH's, or `$BROWSERD_BENCH_CLAUDE`) with the arm's servers only
  (`--strict-mcp-config`), the model (`--model`, default `claude-sonnet-5`), the suite's max turns, where it
  has a limit, and its transcript streamed to `<task>-r<n>.part` in its batch's folder, each line stamped `_t` (when it
  arrived), renamed `.jsonl` once its collect and cleanup are done. `everyday`'s replayed tasks go first, up to
  `--width` at once (1 unless given), and its live ones after them, one at a time, as another suite's all do. A run
  whose `.jsonl` ends in a result is done, so when `chain.py` starts a stopped batch once more, only what is missing
  runs, a run cut off before its cleanup included.
- **Scoring** is `report.py`, through each suite's `score`: `passed` (`None` for a run not graded, which is counted
  apart) and, for `everyday`, `share`, the share of its task's lines the run met, and `gaps` (Gotchas, below).
  `everyday`'s reads the verdict `tools/judge.py` wrote for the run, so run the judge first. How the retired suites
  score is in `retired/README.md`. `tools/paired.py` gives sign tests between folders.

## Agent Gotchas & Invariants (⚠️)

- **One batch at a time.** Several agents opening heavy pages at once crashed a profile's Chrome out of memory on
  Windows (2026-10-04); `run.py` checks neither memory nor other batches itself.
- **Never restart the main server (9230) for a run.** Measure a commit with `measure.py`; its worktree, like
  any that `nextserver.py --tree` serves, has a `.run/` (state, profiles, records) of its own. Never serve the checkout
  9230 runs from: the two servers would share its `.run/`. A bench profile takes a Chrome port from
  `nextserver.BENCH_PORT` (9240) up, since the main server gives its own profiles the first free ports from 9223, and
  a profile it made later once took the Bench Chrome's port. A bench server beside another gives its profile a range
  of its own: `--profile <name> --from <port>`.
- **A replay or a recording takes the whole Chrome:** `replay.py` catches every tab's requests through the browser's own
  DevTools target, so only one batch at a time uses that Chrome, and a recording has it alone. Replayed runs of one
  batch share it (on a `chromes` arm each has a Chrome of its own instead), each in browserd sessions and tabs of its
  own, when no site one opens in a tab is in the other's recording (`schedule.Domains`): they share its cookies and
  storage, and each clears its own sites' as it starts. A
  request of a tab that is no run's fails, and is in `strays` in the `.replay.json` of the runs then under way. A
  run's own request that its recording and its fake have no answer to fails too, unless it asks for a tab's page: that
  shows `replay.NOT_FOUND`, and its URL is in `gaps` there, which `report.py` lists under its table. For a page the
  task needs, step 5 of `../.claude/skills/benchmark-task/SKILL.md` says whether to record it or fake it. A
  batch killed by hand leaves that Chrome's "Preload pages" setting off: turn it on again in
  chrome://settings/performance.
- **Today's date on a replayed page** comes from what `SCRIPT` in `replay.py` leaves on the real clock: `Temporal.Now`,
  `Intl.DateTimeFormat().format()` without a date and `document.lastModified`. Move one to the recording's time only
  once a recorded page needs it.
- **Record with `record.py`, never `chain.py` on the `record` arm,** whose recording stays in its landing. What a task needs
  besides its runs goes in `suites/needs/`, not in code. Commit `suites/recordings.json` after.
- **A server that runs `everyday` needs two profiles:** Testbed, signed in to the test accounts, and Replay, signed in
  to nothing; `Task.profile` says which runs use each. `measure.py` adds both to its worktree; add them to the main
  server on its page (New profile), and to another worktree's with `nextserver.py --profile`. Never sign in to anything
  on Replay: an app such as Slack keeps unsent writes in the profile's storage and sends them the next time it opens
  live. Let a run start their Chromes: `testbed.start` opens them at the page size the recordings were made at, and
  refuses a run at any other.
- **Start long batches detached** (`measure.py` and `chain.py` do it themselves): a batch started as a background task
  of a Claude Code session dies with that session's window, as one did on 2026-09-28.
- **Runs of everyday start in a folder outside the home folder** (`claude.folder`), and so do its grades. Claude Code
  names the start folder in the prompt, loads its settings (`--setting-sources project`) and reads the instruction
  files of every folder above it. A run started in the repo would load the repo's settings. One started under the home
  folder would load its owner's `~/.claude/CLAUDE.md` and rules, and its prompt would hold that person's user name: so
  it was until 2026-12-29, when runs started in the data folder. `claude.env` also turns off the instruction files, and
  the section on the memory folder Claude Code keeps for the start folder (`CLAUDE_CODE_DISABLE_CLAUDE_MDS`,
  `CLAUDE_CODE_DISABLE_AUTO_MEMORY`). A prompt still holds the email address of the signed-in Claude account and, in a
  live run of an arm that is told its downloads folder, that folder's path under the home folder (`run.DOWNLOADS`).
  The start folder is shared and never emptied: it holds what agents saved there, as Playwright MCP saves a file
  named without a folder. A retired suite's runs still start in the data folder (`retired/formfactory.py`).
- **The Google reset and snapshot run only once their web app is deployed in the test Google account:**
  `suites/testbed_reset.gs`, deployed from script.google.com as a web app that runs as that account and only it can
  open, its `/exec` URL in the data folder's `testbed-google-reset.txt`. The snapshot of a run that leaves a Form needs
  the Forms permission, granted once by running a function in the script editor. After a change to the script, deploy a
  new version of the same deployment (Manage deployments), which keeps the URL.
- **The Outlook reset clicks through Outlook's own pages** (`suites/testbed_outlook.js`), so it fails when they change.
  The five inbox messages email-07 reads were sent once from the test Gmail.
- **A suite or local site in `suites/` or `retired/` runs only with `bench/` on the import path, and one in `suites/`
  with the repo too, for browserd's DevTools connection:** run.py and `tools/replaychrome.py` put both there, the other
  tools `bench/`, and `retired/sites.py` starts each local site as `python -m retired.<server>` from `bench/`, so never
  run one as a script. `retired/`'s own scripts (`setup.py`, `sites.py`, `cheats.py`, `represses.py`, `trapcheck.py`)
  put it there themselves.
- **The stops.** A batch stops at the first run that `claude -p` ended in an error before its first tool call (logged
  out, a used-up plan) or whose transcript says a browserd profile's Chrome stopped answering; such a run does not count
  as done and runs again. It stops too at a run whose sessions could not be closed, which does count as done. It stops
  too at a `chrome` arm's run whose Chrome could not be cleared (before it: not run; after it: done), and after a
  Claude in Chrome run that selected another browser, which counts as done: set it aside. It stops too when a run's
  reset finds the test Google account signed out: that run is not run. It also stops after
  `run.DEAD_AFTER` (2) runs in a row that reached no browser (its server did not connect, or every call
  needing a Chrome failed): those count as done, so move their `<task>-r<n>.*` files to `_invalid/<folder>-<why>/`. A
  wifi outage looks the same: set aside every run in the outage's window, not just the flagged ones. A run the plan's
  session limit cuts off part way counts as done, and only the next run stops the batch: set aside each run whose
  transcript says "session limit", as well as the flagged ones. What a batch that stopped for good is missing goes in a
  new batch of those tasks alone (`--tasks`), once the user says so.
  A run whose open tabs could not be read, or whose snapshot of the test Google account failed twice, counts as done,
  its line in the log saying so: set it aside, as it gets no verdict where a line needs them. A snapshot that failed
  because its Chrome or its tab did not answer is not tried again: it ends the batch with a traceback, and the run does
  not count as done.
- **Cleanup is the runner's.** After each run it stops the run's process tree (`procs.stop_tree`), saves and closes the
  tabs an `everyday` run left open (on an arm whose `state.db` is not known, every tab opened since the run began; on
  a `chromes` arm, every tab), and closes each browserd session the run started on the browserd page (Close session),
  only those; before and after each run of a `chrome` arm, `run.clear_chrome` clears that Chrome, leaving a new window,
  and a `chromes` arm's run stops the Chrome it started, or leaves the batch's (`run.keep_chromes`) or Testbed's
  holding one blank tab, and removes its
  folder of files. A run killed by hand leaves its
  sessions open: close them with `run.close_sessions(browserd_call.SESSION.findall(<transcript>), <page>)`. Close only a
  run's own sessions: every other session on the page is the user's.
- **The lineup's profiles are the long-tasks batch's too** (lt-capex, lt-parks, lt-trip;
  `../experiments/long-tasks/README.md`): never run the two at once, since each clears those Chromes' tabs and drives
  lt-trip's extension. They stay signed in to Google, and the runner resets no site's cookies or storage. Their windows
  are normal (`run.WINDOW`), since Chrome draws no tab in a minimized or fully covered one: they come to
  the front as runs open them, and an app covering them all stops their screenshots, so run the lineup while no one uses
  the machine. `pub3` restarted the three Chromes by hand with `--disable-features=CalculateNativeWinOcclusion
  --disable-backgrounding-occluded-windows`, which keeps a covered window's screenshots working but not its wheel input.
- **A run times out after `run.TIMEOUT` (900s)** and has no result.
- **Never delete a run or a batch:** set it aside in `_invalid/`.
- **A new benchmark, or a new draw of `everyday`'s tasks, picks them against `coverage.md`,** the areas a benchmark
  here must cover.
