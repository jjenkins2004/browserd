# Findings: Design 1 against the other waits

Run on 2026-12-14 (PST). Design 1 is the wait browserd has since been given; its header comment in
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
- **`today`, browserd's wait at the time, passes none:** it ends a median of 2.2 s after the effect locally, and 2.1 to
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

The same records set how long `expect` waits for its condition by default. `after_end.py` also takes when each piece of
that new work's effect landed, leaving out the page's own background work (analytics, ads, logging, consent, bot checks
and web fonts) by a list of urls written by hand from these records, which some ad traffic still passes; like the
counts above, it takes each url once, so a late repeat of a request is missed. 98 of the 804 steps with an end had such
work; of those whose effect landed in their record, it landed a median of 0.95 s after the end, 90% within 2.2 s. A
wait of 2 s covers 98.1% of the steps, 3 s 99.1%, 5 s 99.6% and 10 s 99.8%. Read by hand, the effects past 2 s were
Google Flights' results after a filter (2.35 s) and a re-sort (6.05 s) and a Lever filter's new page (3.15 s); two
Google Classroom clicks began pages that had not loaded when their records ended. The rest were ads, code loaded
late and a sign-in token request. 5 s is the default chosen for `expect`: it returns once its condition holds, so the
wait is spent only on a check that fails.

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

## Design 1 in browserd, on agent runs

Design 1 went into browserd in twelve commits to `browser/`, from `3a471a1` (2026-12-15) to `3ea32bc` (12-17), and was
run on the everyday benchmark as it was then: 30 tasks on live sites, one agent run a task a round, on
claude-sonnet-5-5. The old side is the browserd installed before those commits, run for two rounds on 12-15; the new
side is `3ea32bc`, run for two rounds on 12-17. Two tasks upload a file, and until `2dfa921` (12-17) the benchmark kept
that file in the repo's folder, which browserd's `upload_file` refuses: the four runs on the old side and two on the
new that met the refusal were made again after it. Each figure is the sum over a round's 30 runs, old to new:

| | Round 1 | Round 2 | Both rounds (a round's mean; passes and steps are totals) |
|---|---|---|---|
| Run time | 1,226 to 1,069 s (-13%) | 1,129 to 1,194 s (+6%) | 1,177 to 1,131 s (-4%) |
| Tasks faster on the new side | 21 of 30 (p 0.04) | 15 of 30 (p 1.00) | 17 of 30 (p 0.58) |
| Time in browserd's steps | 357 to 261 s (-27%) | 335 to 309 s (-8%) | 346 to 285 s (-18%) |
| Tokens | 6.05 M to 6.58 M (+9%) | 6.19 M to 6.65 M (+8%) | 6.12 M to 6.61 M (+8%) |
| Cost | $4.00 to $4.22 (+5%) | $3.86 to $4.37 (+13%) | $3.93 to $4.30 (+9%) |
| Turns | 305 to 317 | 308 to 315 | 306.5 to 316 |
| Runs passed | 19 to 22 | 17 to 20 | 36 to 42 of 60 |
| `wait` steps the agents wrote | 57 to 0 | 62 to 0 | 119 to 0 |
| `expect` steps the agents wrote | 0 to 10 | 0 to 13 | 0 to 23 |

- **Round 1 was 13% faster on the new side, with 96 of the 157 s saved in browserd's steps; round 2 did not repeat
  it.** Over both rounds the new side was 4% faster, with the tasks split 17 to 13, which a sign test does not tell
  from chance.
- **Each side differed more between its own two rounds than the two sides did over both.** The old side's second
  round was 8% faster than its first, and the new side's 12% slower. The sites were live and the sides ran two days
  apart, so these runs cannot say how much of any difference is the wait.
- **The `wait` step was gone on the new side.** `f9994a3`, one of the twelve commits, replaced it with `expect`. The
  old side's agents wrote 119 `wait` steps in 60 runs; the new side's wrote 23 `expect` steps.
- **By task, the new side passed more runs in 11 and fewer in 7** (p 0.48).

An earlier build, `68647f3`, ran one round on 12-16: 1,320 s against the old side's 1,226 (+8%), and 18 passes
against 19. Its two upload runs failed on the refused file and were not made again; without those two tasks it took
1,210 s against 1,121 (+8%) and passed 18 against 17. The four wait commits after it, `97e3620` to `3ea32bc`, came
from reading that run.

### On the benchmark's present 40 tasks

Measured twice on 2026-12-24, again on claude-sonnet-5-5. The tasks' sites, but for Google's and Microsoft's apps, are
now replayed from recordings at the pace they loaded live. The old side is `a1e8839`, main without the wait. The new
side is `28e2615`, the same with the twelve commits put back, and in the second measurement `781f012`, which adds two
fixes: web workers' scripts (`95c1546`) and the requests of a replaced page (`781f012`) no longer hold the wait. Old to
new, the times and turns as means a run:

| | Benchmark V2, two rounds, `28e2615` | Benchmark V3, three rounds, `781f012` |
|---|---|---|
| Runs passed | 79 to 77 of 80 | 116 to 115 of 120 |
| Run time | 42.0 to 41.5 s (-1%) | 45.8 to 40.9 s (-11%) |
| Run time, median | 32.6 to 31.2 s | 35.0 to 32.1 s |
| Saved by task, mean (95% bootstrap interval) | 0.5 s (-3.0 to 4.0) | 4.9 s (1.0 to 8.8) |
| Tasks faster on the new side | 24 of 40 (p 0.27) | 25 of 40 (p 0.15) |
| Model time | 19.8 to 21.1 s | 21.9 to 22.8 s |
| Everything else | 22.2 to 20.4 s | 23.9 to 18.1 s |
| Turns | 11.1 to 11.7 | 11.7 to 12.0 |
| Cost, all runs | $11.67 to $12.65 (+8%) | $18.47 to $18.84 (+2%) |
| `wait` steps the agents wrote | 191 to 0 | 334 to 0 |
| `expect` steps the agents wrote | 0 to 10 | 1 to 28 |

- **With both fixes, runs were 4.9 s faster on average, none of it model time.** The new side was faster in each of the
  three rounds, but not evenly: 15 of the 40 tasks were slower, and the sign test alone does not tell 25 to 15 from
  chance.
- **The two fixes are the likely reason the second measurement gained and the first did not, but no direct comparison
  shows it.** V3 changed what the replayed sites answer, so one column cannot be subtracted from the other. What the
  replaced pages' requests cost a wait is in [`adaptive-wait.md`](adaptive-wait.md).
- **The new side has no `wait` step, and its agents wrote only 28 `expect` steps.** In V3, 301 of the old side's 334
  `wait` steps ran, for 974 s in all. The new side's 1,637 built-in waits averaged 0.48 s, and 35 of them reached the 5
  s limit: 15 on pages that kept changing, mostly Walmart, 17 with a request still open, mostly Notion, and 3
  unexplained. The logs list a request as open for more than 10 s when a step began 1,905 times, over 432 steps; none
  was a replaced page's.
- **The passes do not tell the sides apart.** Four of the new side's five failures in V3 do not come from the wait: a
  ZIP's size not found, since browserd's line about a download gives none (account-chores-02); a subject written out
  that Gmail shows cut short (email-08); a sum one cent off, as in one run of the old side (grocery-cart-03); and "Out
  of stock" for pickup read as the listing being out of stock (price-compare-07). V2's failures were not traced.
- **The fifth comes with the wait: a download that begins after the click has returned** (account-chores-04). The click
  took 0.13 s and the download began 0.48 s after it started. On the old side the click returned first as well, but the
  agents then wrote a `wait` step, and the new side has none. browserd reports a download only with a later step on the
  same tab, and the agent went on in other tabs, so it never learned the file's name. A second run missed the line too
  and passed only by looking through folders; in both, the agent also opened the computer's own Downloads folder. The
  old side's three runs all got the line, but failed the task all the same, because they estimated the file's size.
  Known, and left as it is for now.

## What is where

The agent runs are in the benchmark's results folder (`RESULTS` in `bench/paths.py`, on the branch `everyday-bench`), a
folder for each batch. Of the 30 tasks: `2026-12-15_18-52-20_wait-old/` (the old side's two rounds),
`2026-12-16_17-27-01_68647f3/` (that build's round, and one run of a second that is not counted) and
`2026-12-17_09-26-05_3ea32bc/` (the new side's two). Of the 40 tasks, old then new: `2026-12-24_01-44-56_a1e8839/` and
`2026-12-24_02-17-01_28e2615/` on V2, `2026-12-24_16-22-39_a1e8839/` and `2026-12-24_17-41-03_781f012/` on V3.

Run time, tokens, cost, turns and passes come from the rows of each folder's `scores.json`, and why a run failed from
its `.grade.json`. The time in browserd's steps is the sum of the step times browserd prints in its replies, and the
steps the agents wrote are counted from their calls, both read from each run's transcript (`.jsonl`). Model time is
`duration_api_ms` in the transcript's result event, and everything else is `duration_ms` less that. Each p is an exact
two-sided sign test over the tasks, and the interval resamples the 40 tasks' differences. The figures on the new side's
own waits in V3, and when the download began, are from browserd's logs of those runs (`.run/logs/` in the checkout that
ran them), which are not in the results folder.

The run data is in the wait benchmark's data folder ([`../wait/README.md`](../wait/README.md)):
`2026-12-15T06-29-36-live-today/` (local) and `2026-12-15T06-39-15-real-today/` (real sites), each with its recordings
and `results.txt`. `node run.ts replay --dir <run>`, run in `../wait/`, scores every rule on a local run again in about
a second; the real-site figures come from `../wait/real.ts`'s `realReport` over that run's recordings. The flow run's
page records are in `2026-12-14-use-run/logs/`; `python3 after_end.py <logs>`, run in `../wait/use/`, prints the
figures on real pages from them. The timer tests' recordings, with the timer and dispatch events read from their traces,
are in `2026-12-16T01-24-01-live-today-trace2/` (`part1` to `part3` local, `real`), and the earlier Allrecipes recording
in `2026-12-15T19-32-14-live-today-trace/real/`.
