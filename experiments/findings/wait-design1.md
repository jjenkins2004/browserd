# Findings: Design 1 against the other waits

Run on 2026-12-14 (PST). Design 1 is the wait browserd's next build is to have; its header comment in
[`../wait/rules/design1.ts`](../wait/rules/design1.ts) says what it waits on, and it was scored as locked, with no
number tuned. It was scored beside every other rule in `../wait/rules/` on the local benchmark (542 runs, half in a
background tab), with the grids calibrated in [`wait-flow-run.md`](wait-flow-run.md), and on the 18 real-site cases in
a background tab, three runs each. The rule has a replay and no live form, so the runs were recorded with `today`
waiting live, and Design 1's replay of them has not been checked against a live run of it.

## The result

On the local benchmark, of the 522 runs with a ground truth, at a tolerance of 100 ms:

| Rule | Pass | Early | Slow | Hung | Over the ground truth, median (p90), pass and slow runs |
|---|---|---|---|---|---|
| design1 | 317 | 189 | 10 | 6 | 50 ms (57 ms) |
| agent-browser | 131 | 317 | 8 | 66 | 0 ms (100 ms) |
| signals | 108 | 162 | 1 | 251 | 24 ms (32 ms) |
| playwright-mcp | 68 | 121 | 293 | 40 | 501 ms (1,477 ms) |
| cdp-mcp-only | 36 | 286 | 180 | 20 | 206 ms (1,091 ms) |
| today | 0 | 78 | 350 | 94 | 2,217 ms (2,896 ms) |

On the real sites, of the 51 runs with a ground truth:

| Rule | Pass | Early | Slow | Hung |
|---|---|---|---|---|
| design1 | 14 | 18 | 19 | 0 |
| agent-browser | 26 | 24 | 1 | 0 |
| playwright-mcp | 13 | 16 | 22 | 0 |
| cdp-mcp-only | 8 | 20 | 23 | 0 |
| today | 0 | 12 | 39 | 0 |
| signals | 0 | 0 | 0 | 51 |

- **Locally, Design 1 passes the most runs and ends a median of 50 ms after the effect, its own quiet spell; on the
  real sites agent-browser passes more, 26 to 14.** Its slow local runs include four long polls the action starts,
  held to the 5 s give-up (3.0 to 5.1 s over). On the real sites its slow runs were 0.1 to 0.9 s over (Allrecipes,
  Verizon, the IRS form, Built In, GitHub, CBS, the upload demo).
- **`today`, browserd's current wait, passes none:** it ends a median of 2.2 s after the effect locally, and 2.1 to
  11.2 s after it on the real sites.
- **But Design 1 ends early more often than `today`:** 189 local runs against 78, and 18 real-site runs against 12.
  `today` was early too in 56 of Design 1's 189.
- **Signals hangs in every background-tab run,** locally and on every real site: it waits for an animation frame,
  which a hidden tab never draws.

## Why Design 1 ended early

The local benchmark is built to find where a wait breaks, not to sample the web: each case runs every timing of its
grid in both tabs, and many cases were written around the gaps Design 1 was known to have. So its 189 early runs
count the variations it misses, not how often it would miss on real pages. The same runs are hard for every rule that
ends fast: agent-browser was early in 165 of them, cdp-mcp-only in 161, playwright-mcp in 77, and `today`, which waits
2 s or more, in 56.

| Cause | Runs | Cases (runs) | Ended before the effect, median (p90) |
|---|---|---|---|
| A pause before the effect | 99 | autocomplete's debounce (21), a re-render on a timer after a fetch (14), a counter or filter updated after a gap (14), an upload's status polls, the first sent after a sleep (14), the gap between chained requests (12), a hover's delay timer (10), a page that sends the browser on after a timer (10), autocomplete in a frame (4) | 0.96 s (4.2 s) |
| An effect it does not count | 57 | a late image (10), a web font (10), a websocket message (10), an event stream (10), a new tab's page (9), media (5), an upload's later status polls, which repeat one url (2), a Web Animation (1) | 1.0 s (9.95 s) |
| A request 5 s without a response | 33 | the 10 s variations, and three of 5 s | 5.0 s (5.3 s) |

- **Pauses: a pause longer than its 50 ms before the effect ends it, and a background tab stretches a short pause
  past that.** 57 of the 99 were in a background tab, where Chrome runs timers only at its once-a-second wake-ups, so
  a 30 ms debounce left a quiet spell of 1.2 s. 6 of the 99 were ties of 1 to 3 ms: the effect came just after its
  50 ms of quiet ran out.
- **Effects it does not count: some are the action's own work.** Images, fonts and media it skips on purpose. But
  nothing waits on a websocket or an event stream, so it ends 50 ms after the click, before the answer's first
  message. In the 9 new-tab runs the tab came after it had ended, so its reply did not name the tab.
- **Requests given up: a choice it makes, and names.** Each reply said "1 requests given up", so the agent knows the
  page may not be done.

On real pages, [`../wait/use/after_end.py`](../wait/use/after_end.py) estimates from the flow run's page records
where Design 1 would have ended on each click, typing and key step, and whether new work began after that: a counted
request that a change followed, or a navigation. Of the steps where that end came before the record closed (459 of
538 clicks, 227 of 254 typing steps other than `pick` and `paste`, and 118 of 128 key steps), new work began after
73 clicks (16%), 26 typing steps (11%) and 10 key steps (8%); for clicks a median of 0.12 s after that end, 90% within
1.2 s. The figures are rough: the records count changes per 50 ms, and some of that work is the page's own. The page
changed at all after that end in 42% of clicks, which the records cannot split into the action's effect and the page's
own noise.

On the real sites, its 18 early runs were Amtrak's and Lever's suggestions, which come after a debounce; it ended 0.7
to 1.4 s before them. The rest were four demo pages whose effect comes on a 3 to 6 s timer, which every rule but the
hung signals ended before.

Its 6 hung runs, each case in both tabs: a navigation that never reaches DOMContentLoaded (`/hang`), a streamed answer
of 10 s, and two redirect hops of 5 s each, where each hop's request goes 5 s without a response.

## What is where

The run data is in the wait benchmark's data folder ([`../wait/README.md`](../wait/README.md)):
`2026-12-15T06-29-36-live-today/` (local) and `2026-12-15T06-39-15-real-today/` (real sites), each with its recordings
and `results.txt`. `node run.ts replay --dir <run>`, run in `../wait/`, scores every rule on a local run again in
about a second; the real-site figures come from `../wait/real.ts`'s `realReport` over that run's recordings.
