# The findings that were parked: what caused each, and what it is worth

Most of them have a cause now. The Google Maps list stops because the agent's own scroll script scrolls again while Maps
is still redrawing the list. Opening a tab is slower than in Playwright MCP because each tab starts a helper process of
its own, not because browserd waits longer for the page. The waits that cannot succeed are worth about 1.1 to 1.6
seconds a run together, with three small changes.

Nothing here was run again. Everything comes from stored runs, browserd's session logs and its code at ec9178d.
**Shown** means seen in those, **likely** means they fit it and nothing speaks against it, **guess** is neither. "A run"
is the mean over a batch of 117 runs. Savings are for Sonnet 5.6 / Opus 5.6 unless a row says otherwise.

## What browserd can take from this

| Idea | Worth at most, a run | How sure | Smallest test |
|---|---|---|---|
| **Start the tab's helper process while the page loads**, not after (`Worker.ensure`, called from `tab_open` once the tab exists) | 1.25 / 1.47 s | Cause shown. That all of it can overlap is a guess | Open 20 recorded pages both ways, no model needed |
| **Let one `tab_open` open several pages at once**, as `tab_close` closes several | 0.71 / 1.19 s, partly the same seconds as the row above | Seconds shown. That models would use it is a guess | `research-lookup-07` and `lead-research-09`, 3 runs a model |
| **Do not wait for one-time animations longer than 1 s** (`settle.Settling.animated`, beside `LOOPS`) | 0.63 / 0.37 s | Likely: browserd's rule replayed on every stored wait | Replay, then `price-compare-07` and `job-search-12` |
| **`expect` with `gone` passes at once** if an earlier snapshot of the tab held the text (`checked._gone`) | 0.4 / 0.7 s and 0.03 / 0.07 requests | Shown: true in 11 of its 12 failures | A check in browserd's own tests |
| **Give up on a click or fill after 2 s, not 5** (`DEFAULT_TIMEOUT` in chrome-devtools-mcp, which browserd already patches) | 0.35 / 0.47 s | Shown: no click or fill by uid that worked needed 2 s | The same |
| **Tell agents how to load a list that grows: one scroll per step** | 0.9 / 1.4 s, all from `maps-places-01` (35 and 56 s a run there) | Cause likely, cure seen in one Opus run | `maps-places-01`, 3 runs a model |
| **Name the dialog that lies over the page** in a `find` that does not show it. The line exists already (`_popups_note`) | No pass on Sonnet or Opus; 1 Haiku pass in 120 | Likely | `job-search-06` on Haiku, 3 runs |
| **`pick` must not press Escape** when no list is open | No time, but it can lose what was typed | Shown | A page that asks before it closes |

## What the runs show

### 1. The Google Maps list that stops at 34 of 43

- **No place was missing (shown).** The recording holds 22, 20 and 1 rows. A stopped list shows 22 + 12: the 20 rows of
  page 2 had arrived and Maps had drawn 12. No request went unanswered.
- **How Maps draws (shown).** It adds six rows each time the list is scrolled to its end. The one browserd run that got
  all 43 saw 6, 12, 18, 22, 28, 34, 40, 42, 43.
- **What goes wrong (likely).** After page 2 arrives, Maps redraws the whole first list, 850 changed elements. If the
  script scrolls again during that, the next rows never come, whatever the agent does after.

| First list, 58 browserd searches that reached page 2, 12-22 to 12-26 (12 of them, not shown, were not scrolled long enough) | Page 3 came | Never came |
|---|---|---|
| Redraw of 0.8 s or more, the script kept scrolling | 1 (it moved in small steps) | 30, and 12 of them were scrolled again later |
| Redraw under 0.8 s, the script kept scrolling | 1 | 0 |
| The script stopped within 2.4 s, and the agent scrolled again later | 9 | 5 |

- **It is not new.** Over those batches 43 of 53 browserd runs that reached page 2 never got page 3, against 1 of 11 on
  Playwright and 1 of 8 on Claude in Chrome.
- **Not the cause (shown):** browserd's wait (8 of 10 runs from before it was built in stopped too), the pointer (same
  place in runs that stopped and finished), other runs beside it (it stops alone too), the script (Playwright's agents
  sent the same loop with the same 1.2 s pause), the minimized window alone (two stopped lists were in a normal one).
- **Why browserd is hit and Playwright is not: not settled.** The redraw took 0.9 to 3.0 s in the lists that stopped,
  the extra scroll included, and 0.2 to 0.35 s in the two clean ones. How long it takes in Playwright was never
  recorded. Two suspects are left, both guesses: the script browserd runs in each page to log changes, and how a
  minimized window is drawn.
- **What to do.** The Opus run that finished put each scroll in a step of its own, so browserd waited for the redraw
  each time: 40 rows in 5 s, where the others spent 10 to 38 s a script. The tool text forbids `setTimeout` but does not
  say what to do with such a list instead. A user with a stopped list gets a short answer: these passed only because
  none of the missing rows mattered.

### 2. Opening a tab

90 addresses that both tools opened, medians in seconds:

| browserd, whole call | to the load event | starting and pairing the helper | its steps | Playwright's call |
|---|---|---|---|---|
| 2.26 | 1.19 | 0.72 | 0.09 | 1.21 |

- **The page wait is the same (shown).** Playwright's `browser_navigate` waits for the load event too, for up to 5 s.
  browserd waits up to 10, which only Bring a Trailer reached (8 tabs in 351 runs).
- **Most of the gap is the helper (shown).** Each tab gets its own chrome-devtools-mcp. It starts only once the page has
  loaded and never took under 0.45 s. It costs 1.46 / 1.77 / 1.19 s a run on Sonnet, Opus and Haiku.
- **A shorter page wait is no gain.** `tab_open` returns at the load event, but after `navigate_page` browserd goes on
  until the page is still, a median 0.7 s longer. So `tab_open` is already the hastier one: in at least 20 of 489 first
  reads the page was far from finished (`job-search-12` showed 3 or 10 lines of 1,126, `maps-places-02` 7 of 58,
  `travel-search-07` 148 of 590), and the agent looked again. Waiting on every tab would cost more than those looks.

### 3. Waits that cannot succeed

| | Sonnet | Opus | Haiku |
|---|---|---|---|
| Clicks and fills that gave up after 5 s (41 hidden, 4 disabled, 3 not a field) | 13 | 17 | 18 |
| Saved by giving up after 2 s, seconds a run | 0.35 | 0.47 | 0.48 |
| Saved by looking first and failing at once | 0.56 | 0.75 | 0.77 |
| `expect` with `gone` that failed | 4 | 8 | 0 |
| Saved with the retry, seconds a run | 0.4 | 0.7 | 0 |
| Saved by not waiting for one-time animations over 1 s, seconds a run | 0.63 to 0.68 | 0.37 to 0.42 | 0.62 to 0.63 |

- **Hidden elements (shown).** The wait is chrome-devtools-mcp's own. Of 2,178 clicks and fills by uid that worked, 3
  took over 1 s and none over 1.7 s, so the last 3 of the 5 seconds have never helped. browserd's script that says why
  (`NOT_INTERACTIVE_JS`) runs only after the wait. In 13 cases it then gave the point to press.
- **Animations (likely).** Replaying `settle.py`'s rule on 4,311 stored waits lands within 60 ms of the real end in 87
  to 89%. The pages are Walmart (4.5 and 5 s animations) and Naukri (6 and 8 s). In the time cut there was always a
  stretch with nothing else to wait for.

### 4. Pop-ups and unfinished pages

- **`find` and dialogs (shown).** 128 of 1,223 finds ran with a dialog open and 87 did not show it. That mattered in the
  6 that matched nothing, two on each model. Haiku's two were both in the run that failed.
- 30 of 75 whole reads did not show it either: it lay below the cut at 10,000 characters, or it had no name and so got
  no line.
- **Failed presses under a dialog:** 14 of 138. In most the thing pressed was inside the dialog, so it was not in the
  way. Worth close to nothing.
- **A new fault (shown).** When `pick` fails it clears the field and presses Escape. In Google Calendar's editor that
  opened "Discard unsaved changes?" in both Haiku runs it happened in, and neither the reply nor the next `find` said
  so.
- **A picture only because the page was loading:** 2 of the 96 pictures an earlier agent read. Under 0.05 cents a run.

### 5. Pages the recording lacks, and the "web-search rule"

- **`travel-search-04` (shown).** The old and new model typed the same Booking address. The new one added
  `group_children=0`, and the replay server took it for another page. It hit all 3 runs on browserd and on Playwright
  and 1 of 3 on Claude in Chrome. The fix belongs to the benchmark: ignore that part.
- **`social-read-draft-05` (shown).** The new model opened the posting account's own page, which was not recorded, in
  all 3 browserd runs. One Playwright run opened a post that was missing too.
- **Cost:** these two tasks rose by 4 to 7 cents a run each on browserd, at most 0.3 of its 3.9 cent rise. Together they
  rose more on Playwright (14.9 cents against 12.7), so the comparison between the two does not lean on it.
- **The "web-search rule" comes from the computer owner's own instructions (likely).** That run opened a Google address
  in the exact form they prescribe. Its first request was as long as in the task's other two runs, which fits: every
  browserd run seems to hold those instructions ([`fixed-costs.md`](fixed-costs.md)). No other run on any tool acted on
  them.

### 6. Three more open items, the largest left in the 23 findings files

1. **Tabs opened one after another (shown).** 35 Sonnet and 55 Opus replies asked for two or more tabs at once, and
   Claude Code ran them in turn. Side by side they would save up to 0.71 / 1.19 s a run, and 1.49 / 2.72 s if steps on
   different tabs also ran together. Claude Code runs Playwright's read-only tools side by side. browserd's tool list
   carries no such mark, and marking `tab_open` read-only would be untrue, so a list of pages in one call is the clean
   way.
2. **Requests that are never answered** hold 43 waits to the 5 s limit. **Leave this one.** Giving up on a request after
   2 s saves only 0.27 / 0.30 s, and in 19 of the 45 waits it shortens the page still changed in the time cut.
3. **Steps that come back 2 to 3 s after their wait ended** (20, nearly all on Target and TED). Likely cause: the
   recorder reads a page's frames one by one and gives each up to 3 s (`READ_WAIT`). All but one had 14 to 27 frames,
   and no step was more than 3.02 s late. A shorter limit during the wait is worth 0.14 s a run.

Below the bar or not traced: open lists shown without their options (12 views on Sonnet and Opus), `click_at` refused on
icons, a snapshot asked for by an old uid.

## What did not hold up

- "browserd's `tab_open` is slow because it waits for the full load." Playwright waits for the same event.
- "Google Maps stops because of browserd's wait, the minimized window or busy neighbours." See part 1.
- "A search that hides a pop-up costs a lot." It cost one Haiku run and a few looks.
- My first idea that the Naukri waits would run to 5 s anyway, because of a small animation every 2 s. The rule ends at
  the first quiet 50 ms, long before that.

## Still open

- Why the Maps redraw is slow on browserd. Test: one recorded list, the same 1.2 s loop, with and without browserd's
  change log and with the window normal or minimized, 10 tries each. No model needed, about 10 minutes.
- Whether the list also stops on the live site. The recording runs stopped scrolling too early to say.
- How much of the helper's 0.7 s is starting and how much is finding its tab.

## Where the numbers come from

Result folders `2026-12-26_00-59-18_ec9178d` (Sonnet), `2026-12-26_07-17-13_ec9178d` (Opus),
`2026-12-26_04-10-08_ec9178d` (Haiku), the Playwright MCP and Claude in Chrome folders of the same night, and for Maps
every browserd batch from 12-22 on. `account-chores-04` was left out. Scripts, in `<data
folder>/analysis-2026-12-29/loose-ends/`: `maps_fate.py`, `maps_later.py`, `maps_all.py`, `maps_neighbours.py` (part 1);
`opens.py`, `same_address.py`, `navgap.py`, `grew.py` (2); `hidden.py`, `slowacts.py`, `gone.py`, `anim2.py` (3);
`popups.py`, `under.py` (4); `addresses.py`, `websearch.py` (5); `together.py`, `openreq.py` (6).
