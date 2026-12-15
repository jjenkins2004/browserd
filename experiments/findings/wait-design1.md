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

Of its 189 early local runs:

- **85 came after a pause of more than 50 ms before the effect:** a delay timer, a debounce, a render after a timer,
  the gap between a chain's requests, or a page that sends the browser on after a timer: a gap Design 1 was known to
  have. 49 of them were in a background tab, where Chrome runs timers only at its once-a-second wake-ups, so even a
  30 ms timer leaves a quiet spell of up to a second.
- **71 were effects it does not count by design:** a late image, a web font, media, a websocket message, an event
  stream, a new tab's page, a Web Animation, and an upload's status polls, which repeat one url and so count as
  polling.
- **33 were a request with no response for 5 s,** which it gives up: the 10 s variations, and three of 5 s.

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
