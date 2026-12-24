# bench

## Module TL;DR

The benchmark that measures each browserd change: the `everyday` suite, real everyday tasks on real sites, some in the
Testbed profile's test accounts, drawn by usage and by `coverage.md` from the task pool in `tasks/` (40 tasks, each run
scored by the share of its task's lines it meets: `tools/judge.py`). Each site but the test accounts' Google and
Microsoft apps (Docs, Gmail, Calendar, Drive, Outlook) is replayed from a recording (`replay.py`). Every run is
`claude -p` with every built-in tool off (`--tools ""`), so the browser MCP server is the only way to the web. The
model, prompt and scoring stay the same across arms; only the server changes. The data (every run's transcript, the
scores, the retired suites' benchmark repos) lives in a data folder outside the repo (`paths.DATA`, below); what
experiments found with it is written up in `../experiments/findings/`. Nothing here ships: `.gitattributes` leaves
`/bench` out of release archives.

`retired/` holds the suites measured before `everyday` (the public benchmarks against other browser MCP servers, and
browserd's own one-experiment suites), runnable for their write-ups but never for measuring a change
(`retired/README.md`); `../.claude/skills/benchmark/SKILL.md` walks an agent through a rerun of them, and
`../.claude/skills/benchmark-task/SKILL.md` through adding a task or a site to `everyday`.

    python bench/measure.py <name> <commit>    measure a change: everyday on its commit, graded; --width 4 runs up to 4
                                               replayed tasks at once
    python bench/measure.py <name>             show a finished measurement again
    python bench/nextserver.py --tree <tree>   browserd from a worktree of its own, on 9250, for the next arm
    python bench/chain.py <name> <arms> "<suite>[:<run.py args>]"...     suites one after another, detached
    python bench/run.py --exp <name> --suite <suite> --arms <arms>    one suite, in the foreground
    python bench/tools/judge.py <exp>          grade an everyday experiment's runs, before report.py
    python bench/report.py <exp>               score an experiment, compare its arms
    python bench/record.py [--tasks a,b]       record everyday's sites, in a terminal: what is missing of 3 passes
    python bench/manifest.py                   check everyday's recordings against the repo's list of them
    python bench/tools/replaychrome.py <task> <url>    open a page of a task's recording in a headless Chrome

Everything runs the same on macOS, Linux and Windows; `procs.py` is the one place that differs by OS (how a process
tree is started and stopped, keeping the machine awake, where a venv keeps its Python, and Windows' `.cmd` shims).
`python` is Python 3: `python3` where `python` is not on PATH.

⚠️ **Never run again what already has results.** `measure.py` runs one commit. To compare it with another, find that
one's experiment: a `results/<name>-everyday/` with its hash under `commits` in `config.json` and its runs of the tasks
you need in that side's folder, `new/` or, in an older experiment, `old/`. Show it with `measure.py <name>` and read the
two tables side by side. Fewer runs of each task there is no reason to run it again: say with the result how many each
has.

Run a commit again only when the user asks for it, or when the tasks or the agents' model have changed since its runs.
When only the checks have, grade its runs again instead: move their verdicts (`results/everyday-verdicts/<token>.json`,
not the `.replay.json`, `.tabs.json` or `.account.json` beside them; `run.token` gives the token) to
`results/_invalid/everyday-verdicts/`, then run `tools/judge.py <name>-everyday`, which grades each run without one.

When the user asks for more runs of each task, give the same command with a higher `--k`: it keeps the runs it has and
adds the rest. Only an older experiment's `old` side takes no more: use a new name, with `--k` the number of runs to
add.

## Directory Layout

    bench/
      measure.py      one change measured, start to finish: serves its commit, runs everyday, grades, shows the result
      run.py          ARMS and SUITES, a Run (the claude -p call, its cleanup, the stops), the order runs go in
      schedule.py     which runs go side by side, by the sites each uses
      chain.py        several suites as one detached batch, each resumed once if it stops
      report.py       results/<exp>/scores.json, the per-arm summary, the task-by-arm table
      nextserver.py   browserd from a worktree on 9250/9251, beside the main server
      paths.py        where the code (BENCH, ROOT) and the data (DATA, RESULTS) are
      manifest.py     keeps suites/recordings.json: write(tasks) puts recordings in it, problems(tasks) checks them
      replay.py       records the sites a run visits, inside its Chrome, and replays them on later runs
      record.py       records everyday's sites from start to end: agent passes, routes, checks, manifest.py's list
      landing.py      where a run's recording is kept until record.py has checked it: added to the task's, or set aside
      pagetexts.py    saves the visible text of a recording's pages, for the checks no stored answer serves
      claude.py       which Claude Code the bench calls, and the environment it gets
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
        recordings.json  the recordings v2 is made of, each with its checksum, entry count and dates (manifest.py)
        needs/          <task>.json, what recording a task takes besides its runs: cookies kept, routes, what a person
                        undoes by hand; __init__.py says what each key is
        fakes/          modules that each fake one site, or two of a task (a store's search has its own, as
                        target_search.py), for the part that depends on what the run did or asks for (github.py: the
                        bio it saves). __init__.py has what they share and says how to write one
      tasks/          the task pool everyday draws from
        categories.md   23 categories of task, with their evidence and how many flows each gets
        selection.md    the rules that draw everyday's v2 tasks from the pool
        tag.py          tags each flow with the coverage.md lines it hits, from its fields and its runs, into tags.json
        pick.py         the draw by selection.md over tags.json: the count curve, or the pick at a count
        flows/          one JSON list of flows per category, 181 in all
        research/       three research reports (developers, everyday users, benchmarks) and the author's own use
        category/       one report per category: its sites, workflows and the page behaviour seen
        briefs/         the prompts the research agents got
        files/          the made-up resume the flows upload
      tools/          judge.py (everyday's grader, run before report.py), analyze.py (tool use by arm), paired.py
                      (sign tests), replaychrome.py (a recording replayed in a headless Chrome of its own: the command
                      opens a page to look at, the replayed() context tries a fake or a task's lines on it)
      retired/        the retired suites, their local sites and the scripts only they use (retired/README.md)

    <data folder>/    paths.DATA: ../../browserd-bench beside the repo, or $BROWSERD_BENCH_DATA
      results/<exp>/  config.json, one <arm>/<task>-r<n>.jsonl transcript and .err per run (.part until its
                      collect and cleanup are done), scores.json
      results/<exp>.log, results/chain.log      each run's line, and a measurement's grading and result; each
                                                chain's starts, stops and ends
      results/chain-<name>.out                  a detached chain's own output
      results/<name>-everyday-server.log        the output of browserd as measure.py served it
      results/_invalid/<exp>-<why>/             runs set aside (a broken setup, an outage), never deleted;
                                                record.py's folders end in a time instead, and hold the recording too,
                                                with the reason in why.txt
      results/everyday-verdicts/                tools/judge.py's verdict on each everyday run, <token>.json;
                                                its replay's or recording's tally, <token>.replay.json; what
                                                each tab it left open held, <token>.tabs.json; and, for a run in
                                                the test Google account, the snapshot of the account after it,
                                                <token>.account.json
      recordings/everyday-v2/<task>/            a task's recording: replay.py's files, landed.txt (what record.py
                                                added to it) and, for some tasks, texts/ (pagetexts.py)
      recordings/landing/<token>/               what a run or a page of a route recorded, until record.py has checked it
      wait/2026-12-14-use-run/                  logs/ and notes.md of the 2026-12-14 flow run, which tasks/tag.py reads
      bench/2026-12-17-trials/                  logs/ and outputs/ of the trial runs tasks/tag.py reads

    ../../browserd-measure/    measure.py's worktree, moved to each commit it serves, so never edit in it

## Core Abstractions & Shared Pieces

- **A suite** is a module of `suites/` (or `retired/`) giving `SYSTEM`, `MAX_TURNS`, `load()` ({task name: task}),
  `score(task, answer, token)` and, but for `everyday`, `prompt(task, token)`, and optionally `check()`, which refuses
  to start while its site is down (or, for `everyday`, a recording is not the one in the repo's list; an arm that
  records skips it), and `RECORDS`, the folder of `<token>.*` files its score reads, left by each run or, for
  `everyday`, by `tools/judge.py` after the batch. On an arm with a `profile`, a suite may also give `prepare(task, arm,
  session, token)`, which sets its page up before the run in a browserd session of the runner's own, and `collect(task,
  token, transcript, mcp_url)`, which reads what the run left on its tabs before the runner closes its sessions, both
  through `browserd_call.py`. `run.SuiteTask` makes a task of these functions; `everyday`'s tasks are objects of their
  own, whose `collect(arm, token, transcript, owns)` reads and closes the tabs over DevTools. `token` (`run.token`)
  names one run, so a suite whose scoring reads what the run did on a page (the retired formfactory, miniwob, clicks,
  traps, canvas, popups, slides) finds that run's own record. `run.SUITES` lists them.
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
  leaves the line unmet; a model only reads whether the reply reports one, in one call per run for all its facts. A
  state's or a never's returns `(met, why)`. A `PAGE` line of a run that left no tab open at `page` is unmet. A check
  that raises leaves the run ungraded.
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
  `run.ready` reads from browserd's records as a batch starts. The lineup is `browserd`, `playwright`, `devtools` and
  `claudechrome`, each on a Chrome of its own, so `--jobs 4` runs a round at once. The current arms:
  - `new`: the commit `measure.py` measures, for `everyday`, served by `nextserver.py` on 9250 from
    `../../browserd-measure` (its docstring says why one worktree), its hash in the experiment's config.json.
  - `next`: browserd from a worktree you make and serve yourself (`nextserver.py`, on 9250 with profile Bench). The
    worktree needs `node_modules/` (`npm ci`) and its own Bench profile (`--profile Bench`, which takes over the
    Chrome-Bench folder an earlier worktree made); restart `nextserver.py` after moving it to another commit. A server
    beside another takes ports of its own (`--port`, and `--from` for its profile's Chrome).
  - `playwright`: `npx @playwright/mcp@0.0.82 --cdp-endpoint`, pinned so a release mid-batch cannot change the arm,
    on profile lt-capex's Chrome.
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
    the other on the same Chrome folders, its Testbed and Replay profiles': the main server, then a worktree with
    Design 1, given both profiles by `nextserver.py --profile` and served by `nextserver.py` on 9250 once the main
    server's Chromes on those folders have quit.
  - `record`: `wait-new`'s server with `record=True`, by which `everyday` records the live sites; `record.py` runs it.
- **A run** is a `run.Run`: `claude -p` (PATH's, or `$BROWSERD_BENCH_CLAUDE`) with the arm's servers only
  (`--strict-mcp-config`), the model (`--model`, default `claude-sonnet-5`), the suite's max turns, and its transcript
  streamed to `results/<exp>/<arm>/<task>-r<n>.part`, each line stamped `_t` (when it arrived), renamed `.jsonl` once
  its collect and cleanup are done. `everyday`'s replayed tasks go first, up to `--width` at once (1 unless given), and
  its live ones after them, one at a time. Another suite goes in rounds: a round is one task on every arm (up to
  `--jobs` at once), and the next starts when all are done, so the arms see a live site at about the same time and no
  arm has two runs at once. A run whose `.jsonl` ends in a result is done, so running an experiment again runs only what
  is missing, a run cut off before its cleanup included.
- **Scoring** is `report.py`, through each suite's `score`: `passed` (`None` for a run not graded, which is counted
  apart) and, for `everyday`, `share`, the share of its task's lines the run met.
  `everyday`'s reads the verdict `tools/judge.py` wrote for the run, so run the judge first. How the retired suites
  score is in `retired/README.md`. `tools/paired.py` gives sign tests between arms.

## Agent Gotchas & Invariants (⚠️)

- **One batch at a time; `--jobs 2`, or one per arm when each arm has a browser of its own.** A batch of 6 at a time
  that cleaned nothing up ran a Mac out of memory, and several agents opening heavy pages at once crashed a profile's
  Chrome out of memory on Windows (2026-10-04); `run.py` checks neither memory nor other batches itself.
- **Never restart the main server (9230) for a run.** Measure a commit with `measure.py`; its worktree, like
  any that `nextserver.py --tree` serves, has a `.run/` (state, profiles, records) of its own. Never serve the checkout
  9230 runs from: the two servers would share its `.run/`. A bench profile takes a Chrome port from
  `nextserver.BENCH_PORT` (9240) up, since the main server gives its own profiles the first free ports from 9223, and
  a profile it made later once took the Bench Chrome's port. A bench server beside another gives its profile a range
  of its own: `--profile <name> --from <port>`.
- **A replay or a recording takes the whole Chrome:** `replay.py` catches every tab's requests through the browser's own
  DevTools target, so only one batch at a time uses that Chrome, and a recording has it alone. Replayed runs of one
  batch share it, each in browserd sessions and tabs of its own, when no site one opens in a tab is in the other's
  recording (`schedule.Domains`): they share its cookies and storage, and each clears its own sites' as it starts. A
  request of a tab that is no run's fails, and is in `strays` in the `<token>.replay.json` of the runs then under way. A
  batch killed by hand leaves that Chrome's "Preload pages" setting off: turn it on again in
  chrome://settings/performance.
- **Today's date on a replayed page** comes from what `SCRIPT` in `replay.py` leaves on the real clock: `Temporal.Now`,
  `Intl.DateTimeFormat().format()` without a date and `document.lastModified`. Move one to the recording's time only
  once a recorded page needs it.
- **Record with `record.py`, never `run.py --arms record`,** whose recording stays in its landing. What a task needs
  besides its runs goes in `suites/needs/`, not in code. Commit `suites/recordings.json` after.
- **A server that runs `everyday` needs two profiles:** Testbed, signed in to the test accounts, and Replay, signed in
  to nothing; `Task.profile` says which runs use each. `measure.py` adds both to its worktree; add them to the main
  server on its page (New profile), and to another worktree's with `nextserver.py --profile`. Never sign in to anything
  on Replay: an app such as Slack keeps unsent writes in the profile's storage and sends them the next time it opens
  live. Let a run start their Chromes: `testbed.start` opens them at the page size the recordings were made at, and
  refuses a run at any other.
- **Start long batches detached** (`measure.py` and `chain.py` do it themselves): a batch started as a background task
  of a Claude Code session dies with that session's window, as one did on 2026-09-28.
- **Runs start in the data folder** (`cwd=paths.DATA`): `claude -p --setting-sources project` loads the settings of
  the folder it runs in, so a run started in the repo would load the repo's.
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
  claudechrome run that selected another arm's browser, which counts as done: set it aside. It also stops after
  `run.DEAD_AFTER` (2) runs in a row of one arm that reached no browser (its server did not connect, or every call
  needing a Chrome failed): those count as done, so move their `.jsonl` and `.err` to
  `results/_invalid/<exp>-<why>/<arm>/` to rerun them. A rerun keeps the run's token (`run.token`), so before it starts
  the runner moves what an earlier attempt left in the suite's `RECORDS` to the folder of the same name in
  `results/_invalid/`. A wifi outage looks the same: set aside the runs of every arm in the outage's window, not just
  the flagged ones, and resume. A run the plan's session limit cuts off part way counts as done, and only the next run
  stops the batch: set aside each run whose transcript says "session limit", as well as the flagged ones. A run whose
  snapshot of the test Google account failed stops the batch too, and does not count as done.
  A run whose open tabs could not be read counts as done, its line in the log saying so: set it aside, as it gets no
  verdict where a line needs them.
- **Cleanup is the runner's.** After each run it stops the run's process tree (`procs.stop_tree`), saves and closes the
  tabs an `everyday` run left open (on an arm whose `state.db` is not known, every tab opened since the run began), and
  closes each browserd session the run started on the browserd page (Close session), only those; before and after each
  run of a `chrome` arm, `run.clear_chrome` clears that Chrome, leaving a new window. A run killed by hand leaves its
  sessions open: close them with `run.close_sessions(browserd_call.SESSION.findall(<transcript>), <page>)`. Close only a
  run's own sessions: every other session on the page is the user's.
- **The lineup's profiles are the long-tasks batch's too** (lt-capex, lt-parks, lt-trip;
  `../experiments/long-tasks/README.md`): never run the two at once, since each clears those Chromes' tabs and drives
  lt-trip's extension. They stay signed in to Google, and the runner resets no site's cookies or storage. Their windows
  are normal and cascaded (`run.WINDOW`), since Chrome draws no tab in a minimized or fully covered one: they come to
  the front as runs open them, and an app covering them all stops their screenshots, so run the lineup while no one uses
  the machine. `pub3` restarted the three Chromes by hand with `--disable-features=CalculateNativeWinOcclusion
  --disable-backgrounding-occluded-windows`, which keeps a covered window's screenshots working but not its wheel input.
- **A run times out after `run.TIMEOUT` (900s)** and has no result, so it runs again when the experiment is resumed.
- **An experiment's name is its identity:** running a name again resumes it, keeping its done runs from whatever
  commit made them, so a new measurement needs a new name (`measure.py` refuses a name with another commit).
- **Never delete a run or an experiment:** set it aside in `results/_invalid/`.
- **A new benchmark, or a new draw of `everyday`'s tasks, picks them against `coverage.md`,** the areas a benchmark
  here must cover.
