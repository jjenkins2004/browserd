# wait

## Module TL;DR

A benchmark of wait rules: after an action (click, type, Enter, hover, scroll, navigation, upload), does a rule decide
the page is ready at the right moment, for every kind of interaction? A local site (`server.ts`, `pages/`) plays each
kind of interaction, with its timings as query parameters, and each page records when the action's effect finished
(`window.__waitDone`, set by `mark()`): the ground truth. A headless Chrome for Testing, driven through Playwright, runs
each case in a foreground and a background tab, with one rule waiting live, and records everything around the action.
Every rule is then scored against the ground truth by replaying the recordings: in about a second, with no browser. The
rules in `rules/` model browserd's current wait (`today`: chrome-devtools-mcp's wait, then the `wait` step with still
2000), its alternatives, and `design1`, the wait browserd's next build is to have. A real-site mode runs 18 cases on
public sites, checking each case's expected result the moment the live rule ends. Recordings and results are run data
and go in a data folder outside the repo.

    npm install                        playwright-core, pinned to the Chrome for Testing build Playwright has installed
    npx playwright-core install chromium   that build, on a machine that lacks it
    node run.ts live|replay|real|bgcheck [options]   the four modes; the head of run.ts lists their options and --check
    node server.ts [port]              the local site alone, to look at a page in a browser

The same modes are npm scripts (`npm run live -- --cases c06`).

`use/` holds research into what people have browser agents do and the 178 flows built from it, across 23 categories,
for agents to run through browserd on a profile signed in to test accounts, so that browserd's session logs, which
stay local, record what each page did after each action. Runs take their upload files from /tmp/browserd-wait/: copy
`use/files/` there first. `../findings/wait-flow-run.md` writes up their first run.

## Directory Layout

    wait/
      run.ts        the command line and the four modes; runOne (one run: set up, act, record, stop, close), the
                    ground truth, the stop rule, the reports
      cases.ts      CASES: each case's page, action and variations, over the timing grids GAPS, DURATIONS and CHURN
      pages/        one page per kind of interaction; common.js holds mark(), ready() and the noise modifiers
      server.ts     the local site: pages/, the slow, streaming, redirecting, failing and pushing endpoints, a minimal
                    websocket; one port per job slot
      browser.ts    Chrome in new headless, attached with connectOverCDP; foreground and background tabs; the
                    frontmost-app check
      recorder.ts   Recorder: what a run records, and the isolated-world probe that records it inside the page
      recording.ts  the Recording, Ev, Verdict and Rule shapes, and the helpers rules share
      actions.ts    the actions, as CDP mouse and keyboard input
      rules/        one file per rule, each exporting `rule`; index.ts loads every file
      score.ts      classify (pass, early, slow, hung, no-gt) and the local reports
      real.ts       REAL, the real-site cases, and their report
      use/          what people have browser agents do, and the flows built from it
        research/       three research reports (developers, everyday users, benchmarks) and the author's own use
        categories.md   23 categories of agent use, with their evidence and how many flows each gets
        category/       one report per category: its sites, workflows and the page behaviour seen
        flows/          one JSON list of flows per category
        briefs/         the brief every research agent got, and flow-run.md, the template each flow's agent gets
        brief.py        prints one flow's brief, or with no argument the order to run every flow in
        measure.py      prints what pages did after each action step of a run's logs, in the terms of cases.ts's grids
        after_end.py    estimates where design1 would have ended on click, typing and key steps, and what came after
        files/          the made-up resume the flows upload

    <data folder>/wait/    $BROWSERD_BENCH_DATA/wait, or ../../../browserd-bench/wait beside the repo
      <time>-live-<rule>/  recordings/<case>-<variation>-<tab>.json, results.txt, results.json
      <time>-real-<rule>/  recordings/<case>-<tab>-r<n>.json, results.txt
      <date>-use-run/      logs/<session>-<flow id>.jsonl (session logs, copied), notes.md (one entry per flow)

## Core Abstractions & Shared Pieces

- **Ground truth.** A page's latest `mark()` is at the action's final change (Gotchas: The final change marks last),
  and noise never calls it. `Recorder.readMark` takes the latest mark of every frame of the page and its
  new tabs; `run.ts`'s `groundTruth` takes it from the action's start on. A variation with `mark: false` changes
  nothing, so its truth is the action's own end; `gt: 'download'` is when the server sent the download, and
  `gt: 'errorpage'` when Chrome's error page loaded. No ground truth within the recording is `no-gt`, not scored.
- **A case** (`cases.ts`) is a page and its variations. `grid()` builds most, each changing one setting from the case's
  defaults, never every combination: gaps between the changes one action causes over `GAPS` (0, 30, 50, 100, 500 ms),
  request and page waits over `DURATIONS` (0.2, 1, 2, 5, 10 s), noise over `CHURN` (16 ms to 3 s) and `CELLS` (many
  slow cells staggered into fast change). Every page also takes the noise modifiers in `common.js`: `noise=1` and
  `poll=1` from before the action, and `churn=<kinds>` from when `from` says (`ready`, before the action; `action`, the
  default; or `load`, for a page a navigation goes to).
- **A recording** (`recording.ts`) is one run: its action's start and end, the ground truth, the end of the recording,
  every event as it reached the recorder (all epoch ms: the page's `Date.now()` and Node's are the same clock), and the
  live rule's verdict. That is not time order: a snapshot's `t` is when it began and a request's comes from Chrome's own
  timing, so sort by `t` where order matters, as `requests()` does. The recorder's probe runs in an isolated world
  (`waitrec`) through a CDP binding only that world sees; it records DOM mutations per element in every frame
  (cross-site frames through their own CDP sessions), field and animation events, visibility, and in the main frame a 50
  ms timer chain, `requestIdleCallback` and `requestAnimationFrame`. Requests come from Playwright's events, navigations
  from CDP's, and accessibility snapshots are polled from Node every 100 ms, as browserd's still wait polls
  `take_snapshot`.
- **A rule** (`recording.ts`'s `Rule`) is `{ name, replay(rec), live?(tab, act) }`. `replay` says when the rule would
  have ended, from the recording alone; `live` wraps the action (calling `act` once) and resolves when it judges the
  page ready. A live run prints how far its live ends are from its own replays ("live against replay"): the test that
  the replay models the rule, so a rule without `live`, as `design1` is, has an untested replay and cannot be the live
  rule. A new rule is a new file in `rules/`.
- **A run** (`run.ts`'s `runOne`) opens a tab, loads the case's page, waits for the page's `ready()`, checks the tab's
  visibility, acts with the live rule wrapped round the action, and records on until the ground truth is in and every
  rule's replay has ended (`AFTER_GT`, `LATEST`, `HARD`), then closes all it opened. Runs go `--jobs` at a time, each
  job on its own port of the site.
- **A real-site case** (`real.ts`'s `RealCase`) names its page, an optional setup, the action, the area the action
  changes (a CSS selector) and `ok`, the expected result. The runner reads the area every 100 ms from the action's end
  on and the moment the live rule ends: missing then is early. The first read that saw the result stands in for the
  ground truth when the report replays every rule, and changes to the area in the 5 s after the live rule's end are late
  ones. Each case runs `--repeat` times, and the report gives the spread between runs.
- **A flow** (`use/flows/<category>.json`) is one agent task on real sites: `id`, `category`, `start`, `sites`, `goal`,
  `gets`, `done_when`, `never`, `account` (a key of `brief.py`'s `ACCOUNTS`), `minutes`, `wait_cases` (`cases.ts` ids,
  so a case keeps its id and meaning) and `who` (`tech`, `everyday` or `author`: what it was modelled on). `brief.py`
  fills all but `wait_cases` and `who` into `use/briefs/flow-run.md`.

## Agent Gotchas & Invariants (⚠️)

- **Never start Chrome with Playwright's `launch()`.** It turns on focus emulation for every page, which makes a
  background tab report itself visible. `browser.ts` starts Chrome for Testing itself in new headless mode and attaches
  with `connectOverCDP(..., { noDefaults: true })`; a foreground tab gets focus emulation back by hand. No window may
  appear: `Chrome.start` checks the frontmost app before and after the launch (with `osascript`, so the bench runs on
  macOS only) and refuses if it changed. Only
  Playwright's own browser and a temporary profile, never a profile of the user's or a browserd Chrome. The window is
  1280x900: new headless's default 800x600 gets sites' narrow layouts.
- **A background tab must share its holder's window.** `Target.createTarget({ background: true })` opens it in Chrome's
  last active window, which can be another run's; it would come to the front when that run closed its own tab, so
  `Chrome.open` makes it again until it shares its holder's.
- **A background tab is hidden for real:** timers wake at most once a second, `requestAnimationFrame` never runs, and
  no CSS transition, `IntersectionObserver` or media load happens. So a page's effect that needs one of them never
  happens in a background tab (case c09's scroll loads, c31's media, the real `heroku-scroll`): its runs are `no-gt`,
  a finding rather than a bug. The runner refuses a run whose tab's visibility is not what its mode says.
- **Actions never wait on the page.** Playwright's own `click()` and `fill()` wait for animation frames, which a
  background tab never draws; `actions.ts` sends CDP mouse and keyboard input at the element's centre. The mouse wheel
  waits on a compositor frame too, so scroll uses `DOM.scrollIntoViewIfNeeded`. A click into a cross-site frame never
  lands in a background tab (c24's clicks there are `no-gt`); typing into a focused one does.
- **Nothing here replaces the page's own functions** (`setTimeout`, `fetch`, ...), and nothing the recorder adds is
  visible in the page's world: sites detect both.
- **The final change marks last.** `readMark` keeps the latest mark, so a page may also mark steps on the way
  (stream.html each chunk; anim.html the class going on, which is final in a background tab, where no transition
  runs), but each next mark must follow within `AFTER_GT`, or the recording can stop on a step. Noise never marks, and
  a page listening for events that bubble (`anim.html`'s `transitionend`) must filter to its own elements, or noise
  sets its mark.
- **Each job slot has its own port** (`server.ts` listens on `port` to `port + jobs - 1`): Chrome allows 6 connections
  per host and port across all its tabs, so runs sharing one queue behind each other's long-open requests. The
  `refused` origin is `port + 99`, which must stay closed.
- **The rule models are reimplementations** of chrome-devtools-mcp 1.9.0 (`WaitForHelper.js`), Playwright MCP's
  `waitForCompletion` (playwright-core 1.64) and browserd's `browser/steps/checked.py`, read from their source;
  `agent-browser` is modelled from a summary of its source, not the code itself. After an upgrade, read the source again
  and check the live-against-replay agreement. `today`'s replay places its 400 ms snapshot polls where its own clock
  puts them, so it can differ from a live run by one poll. A snapshot taken while a navigation is pending blocks until
  it commits; the replay reads that off the recorder's own long snapshot. In a background tab, when the page's change
  and a rule's timer fall due in the same 1 s wake-up, the recording cannot say which ran first, so a replay can be off
  by one wake-up.
- **The full local live run is 542 runs** (271 variations, each in both tabs), 6 at a time, about 10 minutes; `--cases`
  runs a part. Keep `--jobs` low: a batch that ran many tabs at once ran a Mac out of memory. Real-site runs go at most
  3 at a time, in a background tab unless `--tabs` says otherwise.
- **Real-site cases only do what changes nothing on the site:** search, filters, autocomplete, navigation, and the
  practice sites' own demos. No sign-in, password, real form sent, purchase, terms accepted or bot check answered;
  cookie banners are left alone. A site that blocks the headless browser is left out of `REAL`, with its reason in
  the comment above it.
- **Run data never goes in the repo:** it lands in the data folder outside it.
- `font.html`'s icon font is the one in Playwright's trace viewer (`node_modules/playwright-core/lib/vite/traceViewer`),
  so the bench carries no font file of its own.
