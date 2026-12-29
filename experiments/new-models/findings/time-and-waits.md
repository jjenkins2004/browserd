# Where the time goes

browserd is the fastest of the three tools on Sonnet 5.6 and Opus 5.6, and the new model made that lead larger: 10.5
seconds ahead of Playwright MCP a run with Sonnet 5.5, 20.3 with Sonnet 5.6. The whole gap is time inside the tools. The
seconds browserd can still win are in opening tabs, waits that run to the 5 second limit and steps that cannot succeed.

One agent measured this from the stored runs and browserd's own session logs. The failed clicks and the `expect`
failures were counted again.

## The seconds of a run

Means over the shared tasks (38 on Sonnet and Haiku, 32 on Opus):

| | All | Model | Waits the agent asked for | Scripts with a sleep in them | browserd's built-in wait | Rest of the tools |
|---|---|---|---|---|---|---|
| Sonnet 5.6, browserd | **40.2** | 22.0 | 0 | 2.7 | 6.1 | 9.3 |
| Playwright MCP | 60.4 | 21.1 | 10.2 | 19.8 | | 9.4 |
| Claude in Chrome | 67.3 | 28.5 | 24.0 | 2.2 | | 12.6 |
| Opus 5.6, browserd | **40.0** | 22.2 | 0 | 2.4 | 6.0 | 9.4 |
| Playwright MCP | 60.8 | 23.6 | 7.1 | 21.9 | | 8.2 |
| Claude in Chrome | 61.9 | 29.5 | 22.9 | 1.0 | | 8.4 |
| Haiku 5.5, browserd | **47.1** | 27.9 | 0 | 2.2 | 7.5 | 9.6 |
| Playwright MCP | 60.9 | 31.1 | 3.6 | 10.5 | | 15.8 |
| Claude in Chrome | 55.0 | 32.7 | 7.0 | 2.1 | | 13.2 |

- **The new model made the others wait more.** With Sonnet 5.5, Playwright's agents asked for 1.4 seconds of waits a run
  and Claude in Chrome's for 2.4. Now it is 10.2 and 24.0. browserd waits for the page by itself and has no wait step,
  so its agents ask for none.
- Many of Playwright's waits did nothing: sent beside a picture or a snapshot, they run at the same time, and the look
  comes back about 3 seconds early (186 of 187 times on Sonnet).
- A Playwright script that names the wrong element sits out a 30 second limit. That happened 34 times, about 17 minutes
  in all.
- The model's time is the same on browserd and Playwright. Running four agents at once moved nothing that could be
  measured.
- browserd has the fastest median on 24 of 39 tasks on Sonnet, 21 on Haiku and 28 on Opus.

## Seconds browserd could still win

| What | How often | Cost |
|---|---|---|
| Opening a tab | 1.7 a run | 2.24 s at the median against Playwright's 1.21 on the same addresses; 4.6 s a run. `tab_open` waits for the full load event, up to 10 s, and the first call on a new tab takes 0.7 s more |
| A built-in wait that ran to its 5 s limit | 85 in 351 runs | 506 s in all. An animation that plays once held 42 (naukri.com, walmart.com), an open request 43 (LinkedIn, Notion) |
| A click or fill on something hidden or covered | 41 on hidden elements, 48 to 50 of all kinds | 5 s each, 8 to 10 s once the agent has recovered; 0.8 to 1.2 s a run |
| `expect` with `gone` on text that is already gone | 12 of 17 uses failed | over 5 s each and a request, and the rest of the queue is dropped |
| Scripts in which the agent scrolls and sleeps | 56 steps over 5 s | 647 s in all, mostly the Google Maps list |

- **Hidden elements:** the page draws its own control and hides the real one, and browserd's view lists the hidden one
  like any other. In 13 of the 41 cases browserd's own refusal already named the exact point that worked next.
- **Animations:** the reply does not name them. It says "46 churning elements" or "quiet", and neither is what held the
  wait.
- **`expect` with `gone`:** agents use it to check that a deleted thing is gone. browserd says its going "proves
  nothing" because it never saw it.
- **Google Maps:** in 5 of 6 Sonnet and Opus runs the list stopped at 34 of 43 places, in none of Playwright's. It makes
  that task 1.6 to 1.8 times slower. Likely cause: [`loose-ends.md`](loose-ends.md).
- After some waits a step still takes 2 to 3 s to come back (20 steps, mostly target.com and ted.com). Likely cause:
  [`loose-ends.md`](loose-ends.md).

[`loose-ends.md`](loose-ends.md) traces several of these.

## Steps that failed

289 calls in 351 runs held an error: 154 on Haiku, 76 on Sonnet, 59 on Opus. All kinds but the first cost about 4
seconds a run on every model, a tenth of its time.

| Kind | Haiku / Sonnet / Opus | Note |
|---|---|---|
| A made-up session id | 68 / 0 / 0 | Haiku sends `session_start` and `tab_open` together. It costs 0.2 s and no request |
| Hidden element | 14 / 11 / 16 | above |
| `click_at` refused, the words do not match | 14 / 13 / 3 | at least 7 of 21 "nothing browserd could name" refusals were right presses, on icons and grey hint text |
| A uid that is gone | 7 / 17 / 4 | 20 of 28 are a snapshot `after` or `under` an old uid, right after a page load in the same queue |
| No control has that name | 9 / 5 / 9 | often the words were there, on something that is not a control |
| `expect` did not come true | 2 / 7 / 13 | above |
| The name fits several controls | 7 / 7 / 6 | |
| All others | 33 / 16 / 8 | `scale` given with a uid or a whole-page picture is refused before any step runs, and the whole queue is sent again |

Two more things agents ran into: an open list on Best Buy and Google Maps is shown without its options, and "Add a
comment" in Notion is on the page but not in browserd's text.

## Where the numbers come from

`<data folder>/analysis-2026-12-26/time`, `browserd-failures` and `task-by-task`.
