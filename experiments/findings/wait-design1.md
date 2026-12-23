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
request that a change followed, or a navigation. A request still open with no response at 5 s is left out, since its
only end is the 5 s cap. Of the steps where that end came before the record closed (459 of 538 clicks, 227 of 254
typing steps other than `pick` and `paste`, and 118 of 128 key steps), new work began after 73 clicks (16%), 26 typing
steps (11%) and 10 key steps (8%); for clicks a median of 0.12 s after that end, 90% within 1.2 s. The figures are
rough: the records count changes per 50 ms, and some of that work is the page's own. The page changed at all after that
end in 42% of clicks, which the records cannot split into the action's effect and the page's own noise.

The same records set how long the `wait` branch's `expect` waits for its condition by default. `after_end.py` also takes
when each piece of that new work's effect landed, leaving out the page's own background work (analytics, ads, logging,
consent, bot checks and web fonts) by a list of urls written by hand from these records, which some ad traffic still
passes; like the counts above, it takes each url once, so a late repeat of a request is missed. 98 of the 804 steps with
an end had such work; of those whose effect landed in their record, it landed a median of 0.95 s after the end, 90%
within 2.2 s. A wait of 2 s covers 98.1% of the steps, 3 s 99.1%, 5 s 99.6% and 10 s 99.8%. Read by hand, the effects
past 2 s were Google Flights' results after a filter (2.35 s) and a re-sort (6.05 s) and a Lever filter's new page (3.15
s); two Google Classroom clicks began pages that had not loaded when their records ended. The rest were ads, code loaded
late and a sign-in token request. 5 s is the default chosen for that `expect`: it returns once its condition holds, so
the wait is spent only on a check that fails.

On the real sites, its 18 early runs were Amtrak's and Lever's suggestions, which come after a debounce; it ended 0.7
to 1.4 s before them. The rest were four demo pages whose effect comes on a 3 to 6 s timer, which every rule but the
hung signals ended before.

Its 6 hung runs, each case in both tabs: a navigation that never reaches DOMContentLoaded (`/hang`), a streamed answer
of 10 s, and two redirect hops of 5 s each, where each hop's request goes 5 s without a response.

## Waiting on the page's timers: tested and dropped

In the benchmark, every pause before an effect is a timer the page set (`setTimeout`). Chrome's trace records each timer
a page sets, with its delay and the line of code that set it, and when the page ran its code for each event. So on
2026-12-15 (PST) the recorder also took a trace, and three versions of Design 1 held the wait until a one-shot timer of
at most 5 s went off, each counting different timers:

- **every timer:** any the page set from the action on;
- **handler timers:** those set while the page ran its code for one of the action's own input events (a click,
  keydown, mouseenter), and those such a timer set when it went off, unless it set itself again (a loop);
- **middle:** handler timers, plus those a page script set within 50 ms after a counted request finished.

They were scored by replay on runs recorded with `today` waiting live, on the installed Google Chrome 159: 282 local
runs of 15 cases (`c01` to `c08`, `c11`, `c16`, `c21` to `c23`, `c25`, `c26`), half in a background tab, and the 18
real-site cases once each in a background tab. The local figures count the 141 in the foreground, the kind of tab
browserd makes (the last point below); the real-site ones count the 17 with a ground truth.

| Rule | Local pass | Early | Slow | Hung | Real pass | Early | Slow | Hung |
|---|---|---|---|---|---|---|---|---|
| design1 | 91 | 44 | 5 | 1 | 4 | 6 | 7 | 0 |
| every timer | 109 | 15 | 14 | 3 | 7 | 2 | 6 | 2 |
| handler timers | 102 | 30 | 7 | 2 | 8 | 2 | 7 | 0 |
| middle | 95 | 15 | 28 | 3 | 7 | 1 | 7 | 2 |

- **Every timer and middle end early least locally, and hang on ad-heavy real sites.** The local pages set no timers but
  their own; real pages' ads and analytics set them all the time (Allrecipes set 316 short ones after one navigation in
  an earlier trace). Every timer held CBS and Verizon to Design 1's 10 s cap and ended at 6.4 s on the IRS form, whose
  result showed at 0.1 s; middle held Allrecipes and Verizon to the cap, and ended at 3.4 s and 3.6 s on the upload and
  redirect demos, whose results showed at 0.3 s.
- **Handler timers passed more than Design 1 locally and on the real sites, without slowing an ad-heavy site,** catching
  Lever's debounce and three of the four demo pages whose effect comes on a 3 to 6 s timer. It misses a timer set after
  a response comes back or by the next page (a page that sends the browser on after a timer), and a ticker the action
  starts holds it to the first tick.
- **Dropped, because browserd can't read the trace live.** Chrome runs one trace per browser, not per tab, and ending
  the trace to read it took 1.7 to 6.1 s on 6 of the 18 sites (Allrecipes, Amtrak, CBS, the IRS form, Verizon, a demo
  page), against under 0.2 s on the rest. That trace ran from each page's load with every timeline event recorded.
- **A background tab's slowdown is not browserd's to fix.** chrome-devtools-mcp turns on focus emulation for every tab
  it drives, so browserd's tabs report themselves visible and run timers and animation frames at full speed, even with
  the screen locked; the installed Chrome did the same with focus emulation in a minimized window. This benchmark's
  background tab is a tab with no focus emulation, which browserd never makes; 57 of the 99 pauses above were in one.

The tracing recorder and the three rules were not kept.

## What is where

The run data is in the wait benchmark's data folder ([`../wait/README.md`](../wait/README.md)):
`2026-12-15T06-29-36-live-today/` (local) and `2026-12-15T06-39-15-real-today/` (real sites), each with its recordings
and `results.txt`. `node run.ts replay --dir <run>`, run in `../wait/`, scores every rule on a local run again in about
a second; the real-site figures come from `../wait/real.ts`'s `realReport` over that run's recordings. The flow run's
page records are in `2026-12-14-use-run/logs/`; `python3 after_end.py <logs>`, run in `../wait/use/`, prints the
figures on real pages from them. The timer tests' recordings, with the timer and dispatch events read from their traces,
are in `2026-12-16T01-24-01-live-today-trace2/` (`part1` to `part3` local, `real`), and the earlier Allrecipes recording
in `2026-12-15T19-32-14-live-today-trace/real/`.
