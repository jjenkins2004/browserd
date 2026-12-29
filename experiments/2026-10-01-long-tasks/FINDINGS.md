# long-tasks, round by round

Every round in full, oldest first, moved here from three pages of `../findings/` with only their paths changed. Each
says what was true when it ran. The answer as it stands is in [README.md](README.md).

# Findings: the trip deck on four browser MCP servers (prelim3)

Run 2026-10-04 on the `personal` profile with `compare.py`. This is preliminary and incomplete: one run
per arm (round 1). Round 2 never ran, because the plan's session limit cut it off. Playwright MCP beat browserd on this
task. The transcripts were then diagnosed call by call, and the gap traced to browserd's click guard in Slides, not to
the method or to Playwright. **The guard has since been removed** (7dc5101), so Next steps 1 and 2, on `guard.py`,
no longer apply; step 3 landed in d8de3f4 ([page-now](../README.md)). Code named below is as it was at 48bee1f. The
full comparison, on longer tasks with three runs an arm, is [full1](#findings-browserd-against-playwright-mcp-chrome-devtools-mcp-and-claude-in-chrome-on-the-long-tasks-full1).

Raw data lives outside the repo, on the Mac that ran it only: `../browserd-long-tasks/prelim3/`.
- Per run (`<arm>-r1/`): `transcript.jsonl`, `result.json`, `video.mp4`, `frames/`, `slides/`, `deck.pdf`.
- The judges' folders: `judging/`.
- `prelim3.log`, `gallery.html`, `gallery-blind.html`.
- `diag/`: the four diagnosis reports and their scripts:
  - `browserd.md`;
  - `playwright.md`, which tables every one of its 166 calls;
  - `metrics.md`, built by `metrics.py`;
  - `devtools-agentbrowser.md`;
  - `bd/pairs/stopNNN.jpg`, which puts the screenshot the agent last saw beside each guard capture.

browserd's own records of the run are under `.run/calls/personal/2xy9uk-*/`.

## What was run

- **Task:** `trip/prompt.md` as of 48bee1f (later versions ask for more), asked as a person would.
  - Research flights (3 cheapest non-ad nonstops from LAX per city on Google Flights), the cheapest 4-star 4.0+ hotel
    (Google Hotels), and the November high, for Seattle, Denver and Chicago.
  - Then build a 6-slide Google Slides deck by hand in the editor, with no Apps Script, and finish without asking.
- **Model:** claude-sonnet-5-5, headless `claude -p`, clean: no user settings, the arm's MCP server alone, no other
  tools, so no Read either.
- **Arms:** browserd; Playwright MCP 0.0.82 (`--cdp-endpoint`); chrome-devtools-mcp (`--browserUrl`); agent-browser
  (`agent-browser mcp`).
- **Browser:** all four drive browserd's `personal` Chrome, one run at a time, each from one fresh tab (`clean_start`).
- **Grading:** claude-opus-5-5 judges the deck through browserd against `trip/rubric.md` as of 48bee1f:
  13 correct items, 5 polish items, and looks scored 1–10.

## Results

| arm | correct | polish | looks | min | $ | API turns | calls | errors |
|---|---|---|---|---|---|---|---|---|
| browserd | 12/13 | 4/5 | 6 | 17.3 | 6.61 | 145 | 151 | 27 |
| Playwright | 12/13 | 5/5 | 7 | 11.3 | 3.31 | 107 | 166 | 4 |
| chrome-devtools-mcp | 11/13 | 5/5 | 6 | 16.8 | 10.64 | 243 | 621 | 19 |
| agent-browser | 12/13 | 5/5 | 6 | 21.4 | 21.57 | 236 | 843 | 14 |
| browserd, prelim2 (same task, earlier) | 12/13 | 5/5 | 7 | 18.3 | 8.12 | 171 | 181 | 22 |

- **Turns:** "API turns" counts unique assistant message ids. result.json's `turns`, which `compare.py report`
  prints, is Claude Code's `num_turns`, tool calls + 1. For agent-browser that is 844 against 236 real turns.
- **Failed runs:** `agentbrowser-r2-session-limit/` and `devtools-r2-stopped-*/` were cut off by the session limit and
  are not results.
- **Prices:** every run's `total_cost_usd` fits exactly at $0.20/M cache read, $4/M one-hour cache write and $10/M
  output.
- **Weather:** most runs wrote Denver's November high as 57°F, the number on Google's weather card. That fails the
  rubric's ±3°F of 52.9°F. Later versions name Wikipedia for the weather in the prompt, and the rubric takes ±2°F of
  its mean daily maximum.

## Where the gap is

Phases split at the first call that opens `presentation/create` or `slides.new`.

| | browserd research | Playwright research | browserd deck | Playwright deck |
|---|---|---|---|---|
| wall s | **170** | 212 | 858 | **458** |
| turns | **19** | 46 | 126 | **61** |
| errors | 1 | 1 | 26 | 3 |
| mean context per turn | 40k | 36k | 189k | 139k |
| $ | **0.44** | 0.67 | 6.17 | **2.64** |

- **browserd won research.** It already extracted text: `find` filters, `evaluate_script` with card text, and 3
  weather searches in one queue.
- **The deck holds the whole gap:** +$3.53 of the +$3.30 total, and +399 s of the +357 s.
- **Turn count drives both cost and time.**
  - Both start the deck with about the same context (65k vs 69k), and browserd adds less per turn (1.95k vs 2.73k).
    At Playwright's 61 turns, browserd's deck cache reads would come to $1.51, against Playwright's $1.67.
  - browserd's deck turns are faster (6.8 s vs 7.5 s).
- **Cost:** cache reads are 87% of the extra $3.30. Of that, $1.91 is more turns and $0.96 is the bigger context
  those extra turns build. Output and thinking come to $0.11.
- **Time:** the extra 357 s is 280 s of model time and 77 s of tool time.
- **Not causes:**
  - tool definitions: the first turn is 8.7k tokens for browserd against 9.9k for Playwright;
  - image tokens: browserd's scaled JPEGs came to about 60k, Playwright's 1600×1000 PNGs to about 87k;
  - thinking.

## How Playwright built the deck

It used browserd's own method: read pixels off a screenshot, then send real mouse and keyboard input.
- **Setup:** `browser_resize` to 1600×1000, and `browser_take_screenshot {scale:'css'}`, so screenshot pixels equal
  mouse coordinates.
- **Each deck turn:** one `browser_run_code_unsafe` macro, plus a `browser_take_screenshot` in the same message. That
  shape covers 47 of its 60 deck turns.
- **Typing:** a real double-click on a placeholder or cell focuses Slides' hidden text iframe
  (`textbox "Document content"`). From there `page.keyboard.type` lands, so the drawn canvas is never addressed.
- **Volume:** 48 macros hold about 411 actions, 8.6 per macro and up to 48.
  - 99 coordinate clicks, 12 double-clicks, 11 drags, 107 `keyboard.type` and 173 key presses.
  - The key presses were Escape 47, Tab 42, Meta+a 40 and Enter 23.
- **DOM-addressed actions:** only 11 of the ~415. These were `getByRole('menuitem', {name: 'Insert'})` then
  `/^Table/` or `/^Image/`, `getByText('Replace image')`, and the deck's title box. Everything else was coordinates:
  - the toolbar at y=85;
  - colour swatches;
  - filmstrip thumbnails at `(118, 280 + i*102)`;
  - table cells;
  - drag handles;
  - Stock & web tiles.
- **Loops:** 12 of the 48 loop, all over data: table cells as type + Tab, 5 slide titles, duplicates. None retries or
  polls.
- **Errors:** 3 came in the first 25 s of Slides, from trying `browser_click` on Slides targets. After it switched to
  `page.mouse`, 94 calls had no error.
- **Silent misfires:** 11, for example Meta+M added no slide and Tab appended into filled cells. Each was caught by
  the screenshot in the same turn and fixed within 1–2 turns.
- **Reuse:** it built Seattle's slide, then duplicated it for Denver and Chicago, swapping text and Replace image.
- **Research:** search URLs built directly, then `innerText` slices of a median 1.8k chars. Playwright 0.0.82 writes
  page snapshots to files rather than replies, so a navigate or click reply was about 550 chars.

```js
// fill a 6x4 table in one call: 24 types + 23 Tabs
await page.mouse.click(460, 458);
for (let i=0;i<cells.length;i++){ await page.keyboard.type(cells[i]); if(i<cells.length-1) await page.keyboard.press('Tab'); }
// header row: drag-select, then fill and text colour by pixel
await page.mouse.move(430, 470); await page.mouse.down(); await page.mouse.move(1300, 470, {steps:6}); await page.mouse.up();
await page.mouse.click(545, 85); await page.mouse.click(551, 185); await page.mouse.click(987, 85);
```

## Why browserd took twice the deck turns

126 turns against 61. Of the extra 65 turns, +27 come from more actions (419 vs 309) and +38 from fewer actions per
turn (3.3 vs 5.1). Both trace mostly to the guard.

### 1. 22 guard stops, all false alarms

Of browserd's 27 errors, 22 were guard stops: 14 spot stops and 8 focus stops. The other 5 were the agent's own slips:
2 stale uids, `click_down` before `move_at`, the key name `Ctrl+m`, and a rename that drew Slides' error dialog.
**In 14 of 14 spot stops the retry pressed the same target, and every focus stop's retry without the click worked. No
stop prevented a misclick.**

- **The focus check is blind to iframes.**
  - Code: `browser/steps/guard.py`, `_keys`, with the page-side `focusKept` and `deepActive`. `deepActive` follows
    shadow roots but not iframes.
  - Slides takes keystrokes in a same-origin `about:blank` iframe, so `document.activeElement` is the `<iframe>`, which
    never matches the canvas element the click hit.
  - So every "click the canvas, then type" queue is stopped. That was all 8 focus stops.
  - 7 retries sent the same keys without the click and worked; in the eighth the agent changed approach.
  - `paste` is not key-checked. The agent found this and pasted all text after its 53rd call.
- **The spot check's reference is stale inside a queue.**
  - Code: `guard.py`, `_press`. The reference is the last screenshot a reply gave before the queue arrived
    (`browser/tabs/worker.py`, `reference_before`); screenshots inside the queue become the reference only when the
    queue closes.
  - So any earlier step of the same queue that changes the page under a later press stops that press: open a menu,
    then pick its item; open a palette, then pick a swatch.
  - Of the 14 spot stops:
    - 12 were the agent's own menu, palette, dialog, duplicate, search-clear or typing changes;
    - 1 was a button's selected state;
    - 1 (`#097`) had pixel-identical reference and capture.
- **The effect on batching:**
  - 25 deck queues tried 2 or more presses, and 17 of them were stopped (68%). So the agent stopped chaining.
  - 50 of its 125 deck calls were one click plus a screenshot.
  - Insert > Table took 4–7 calls each time, header styling 5–7, and a photo 5–8; Playwright did each in one macro.
  - Table fills, which are paste + Tab with no press in between, did go in one queue of 34–43 steps.
- **The cost:** the 27 failed turns, and what they added to the context, came to about $2.11 of cache reads and about
  160 s of recovery. Without them the run would have cost about $4.50.

### 2. Error replies: bloated, and their screenshots lost

- **The page view:** every failed queue appends a "page now" accessibility view from `_after_stop`
  (`browser/steps/steps.py`), cut to `ERROR_MOST` = 9,000 chars.
  - That is 166k chars in all, 46% of browserd's tool text.
  - It is about 108k tokens, 35% of the final context, and carried $1.49 of cache reads.
  - A failed deck reply averaged 7.2k chars, against 820 for a good one.
- **The lost screenshots:** Claude Code flattens every `isError` result into one text string and drops its images
  (`steps.py` returns `content` + images with `isError: failed`).
  - The 22 "screenshot below" captures never reached the model, nor did 14 screenshots taken earlier in those queues.
    That is 36 images lost.
  - The agent took them again: 10 retries began with a screenshot, plus 1 screenshot-only turn.
  - The guard keeps those unseen captures as its next reference.
  - `browser/README.md`'s click-guard promise, that a stop fails "with a screenshot of the page now", does not hold
    under Claude Code.

### 3. Smaller items

- **Research text** (88.8k chars, 13.2k of it Google `aclk` ad URLs) rode through 126 deck turns: $1.55 of reads,
  against Playwright's 69k chars over 61 turns.
- **Boilerplate:** step "ok" lines came to about 48.8k chars. Screenshot result lines (about 357 chars each, holding
  the full saved path) came to about 41k.
- **Tool time** was +72 s:
  - the agent's own `wait still` steps, 146 s (96 s of that the floor its `still` values set);
  - the 0.1 s `GAP` between steps (`steps.py`), 66 s over about 659 gaps;
  - opening tabs, 34 s.

prelim2's browserd run shows the same mechanics:
- 15 guard stops (8 focus, 7 spot), with retries sending the same keys without the click, or the same coordinates;
- page-now views at 41% of tool text;
- 24 images lost.

It typed with `type_text` rather than `paste`, so it hit the focus check for longer.

## The control arms: does scripting explain it?

chrome-devtools-mcp and agent-browser can both run scripts, and both lost by more.

| deck phase | Playwright | devtools | agent-browser |
|---|---|---|---|
| turns | 61 | 153 | 173 |
| mean context per turn | 139k | 230k | 417k |
| setup / table slide / first city slide, turns | 19 / 11 / 12 | 32 / 46 / 36 | 56 / 23 / 50 |
| a duplicated city slide (Chicago), turns | 7 | 7 | 9 |

- **Turns, not calls, are the cost.** Both fire many calls per turn: devtools up to 35, agent-browser up to 19.
  devtools' 527 deck calls took 134 s of tool time in all; its wall time is 85% model time.
- **The gap sits on Slides widgets an agent had not yet worked with.** Once a slide is duplicated, all three are even.
- **No click at coordinates:**
  - The accessibility snapshot shows menus, the toolbar, the theme panel, the image picker and placeholder text.
  - It does not show colour swatches or the table-size grid. Canvas objects appear as one
    `image "Click to select borders"`, and cell uids go stale at once.
  - devtools faked clicks with synthetic events from `evaluate_script`. agent-browser tagged
    `document.elementFromPoint(x,y)` with an id, then clicked it, 35 times.
  - Synthetic input does not work everywhere in Slides: agent-browser's scripted `fill` into the image search did
    nothing until it sent real keys.
- **Context bloat:**
  - devtools' snapshots: Google Flights' results were 38.8k chars, and in Slides two thirds of a snapshot is filmstrip
    text, one word per node.
  - agent-browser wraps every result in a ~700-char JSON envelope that repeats the response, which cost about $6.50 of
    re-reading. Its context reached 692k, and Claude Code's clearing of old results re-wrote 551k tokens to cache
    ($2.20).
- **Harness artifact:** `--tools ""` leaves no Read tool. devtools lost about 12 calls saving snapshots to files it
  could not read, and Playwright's macros saved a `t.png` it never saw.

Conclusion: what wins is batched real input at screenshot coordinates. Loops mattered little, and page-side JavaScript
did not help. browserd already has that input (`move_at` / `click_down` / `click_up`, `press_key`, `paste` in one
queue). Its guard is what kept it from batching in Slides.

## Corrections to what was said before the diagnosis

- **Playwright's context:** about 95k tokens per turn on average (deck 139k), not 60k. browserd's is 170k (deck 189k).
- **Guard stops:** 22 (spot 14, focus 8), not 21.
- **Images:** not the difference. browserd's images cost fewer tokens than Playwright's; the gap is text, mostly
  error replies.
- **The fix is not "add a script tool":** browserd's queue already batches. The batching broke on false stops.

## Decision so far

Do not move browserd onto Playwright MCP. Playwright won with browserd's own method, and browserd won research
outright. Moving would give up sessions, tab isolation, profiles on the user's own Chrome, the hand-off for logins and
captchas, the records and the dashboard. In this very experiment, Playwright took over browserd's placeholder tab on
its first move. The click-guard experiment ([click-guard](../README.md)) held that a check before a click wins; these were
two blind spots in it.

## Next steps (proposed: 1 and 2 dropped with the guard, 3 done in d8de3f4)

1. **Focus check (`guard.py` `_keys`, `focusKept` / `deepActive`).**
   - Follow focus into same-origin iframes.
   - Count focus in an iframe inside the document the click landed in as kept when nothing entered the top layer
     since. That top-layer test is the keyboard check's other half.
   - When the check cannot tell, let the keys through rather than stop.
2. **Spot check (`guard.py` `_press`, `worker.reference_before`).** Planned chains stop because a press compares
   against the screenshot from before the queue. The click-guard experiment counted "a popup the previous click
   opened" as unsafe, so this is a trade-off to decide. Options:
   - skip the pixel and DOM test for a press after an earlier step of the same queue changed the page, keeping the
     top-layer and new-document tests;
   - a per-step flag the agent sets when it expects the change, for example a menu item after opening its menu;
   - accept a match against any screenshot the agent has seen of that state.
3. **Stop replies (`steps.py` `_after_stop`, `ERROR_MOST`; the `isError` return).**
   - Send a guard stop as a normal result that says the queue stopped, so its screenshot reaches the agent under
     Claude Code.
   - Cut the page-now view to a short note.
   - Fix `browser/README.md`'s click-guard paragraph to match.
4. **Smaller:**
   - shorten screenshot result lines (the full path) and step "ok" lines;
   - consider dropping ad URLs from views.
5. **Rerun:**
   - a quick Slides smoke test of 1–3 first: click a placeholder, then type, in one queue; open a menu, then click its
     item;
   - then `compare.py run prelim4 --arms browserd,playwright --k 2` (about $20), and compare with
     `diag/metrics.py`-style numbers: turns per phase, guard stops, error-reply share.
6. **Open:**
   - the weather rule (accept a value seen on a weather page, or within 6°F?);
   - whether to give arms a Read tool (devtools and Playwright both wrote files they could not read);
   - make `compare.py report` count API turns, not `num_turns`.

# Findings: the overnight loop, browserd against Playwright MCP on the long tasks

Run the night of 2026-10-04/05 on Windows with `compare.py`. A loop ran both long tasks on browserd,
changed one thing in browserd, had it reviewed and committed, and ran both again, against a Playwright MCP baseline on
the same Chrome. It follows prelim3 ([its round](#findings-the-trip-deck-on-four-browser-mcp-servers-prelim3)), where Playwright won the trip deck. prelim4 is one browserd
trip run made just before the loop's first change, its baseline ($3.76, 123 turns). The longer tasks that followed, on
four arms, are in [full1](#findings-browserd-against-playwright-mcp-chrome-devtools-mcp-and-claude-in-chrome-on-the-long-tasks-full1).

## Result

Means over the night's runs. browserd's runs span five commits on trip and four on capex (Iterations); Playwright's
are night-pw-trip r1–r3 and night-pw-capex r2–r4.

| task | arm (runs) | $ | minutes | API turns | correct / checks | rubric-adjusted | looks |
|---|---|---|---|---|---|---|---|
| trip | browserd (7) | 3.10 | 12.9 | 94 | 11.1/13 (86%) | 12.7/13 (98%) | 6.3 |
| trip | Playwright (3) | 3.74 | 15.2 | 110 | 12.7/13 (97%) | 13/13 (100%) | 7.0 |
| capex | browserd (6) | 0.55 | 3.7 | 36 | 33/33 | | |
| capex | Playwright (3) | 0.65 | 4.2 | 38 | 33/33 | | |

**browserd's means are cheaper and faster on both tasks: 17% cheaper and 15% faster on trip, 16% cheaper and 11%
faster on capex** (from the means before rounding). Capex quality is tied at 33/33. Trip correctness is 98% against
100% once two rubric issues are set aside; the misses left are one Denver hotel (bd1, bd5) read from a map pin's
card, which bd1's second judging passed (Quality). Trip looks are 6.3 against 7.0, traced to the agents' design
choices on too few decks; browserd's part in them is unproven.

Every run ("rubric-adjusted" applies the two fixes in Quality; polish was 5/5 in every trip run):

| trip run | commit | correct | rubric-adjusted | looks | $ | minutes | API turns |
|---|---|---|---|---|---|---|---|
| prelim5 | a3e0a47 | 13/13 | 13/13 | 7 | 3.21 | 10.1 | 86 |
| night-bd1-trip | a1476fd | 10/13 | 12/13 | 6 | 3.53 | 16.6 | 116 |
| night-bd2-trip | a1476fd | 11/13 | 13/13 | 6 | 3.95 | 13.4 | 102 |
| night-bd3-trip | c731a57 | 12/13 | 13/13 | 6 | 3.48 | 15.5 | 107 |
| night-bd4-trip | 439571c | 10/13 | 13/13 | 7 | 2.44 | 11.9 | 74 |
| night-bd5-trip | 50e461f | 10/13 | 12/13 | 6 | 2.82 | 14.2 | 98 |
| night-bd6-trip | 50e461f | 12/13 | 13/13 | 6 | 2.26 | 8.5 | 74 |
| night-pw-trip r1 | | 13/13 | 13/13 | 7 | 2.83 | 12.9 | 86 |
| night-pw-trip r2 | | 13/13 | 13/13 | 7 | 4.70 | 16.1 | 128 |
| night-pw-trip r3 | | 12/13 | 13/13 | 7 | 3.71 | 16.5 | 115 |

| capex run | commit | checks | $ | minutes | API turns |
|---|---|---|---|---|---|
| night-bd1-capex | a1476fd | 33/33 (30/33 as first graded) | 0.64 | 3.7 | 42 |
| night-bd2-capex | a1476fd | 33/33 (30/33 as first graded) | 0.46 | 3.9 | 31 |
| night-bd3-capex | c731a57 | 33/33 | 0.66 | 4.5 | 42 |
| night-bd4-capex | 439571c | 33/33 | 0.43 | 3.0 | 30 |
| night-bd5-capex | 50e461f | 33/33 | 0.55 | 4.0 | 36 |
| night-bd6-capex | 50e461f | 33/33 | 0.54 | 3.4 | 36 |
| night-pw-capex r2–r4 | | 33/33 (30/33 as first graded) | 0.64, 0.62, 0.70 | 3.6, 4.5, 4.5 | 39, 35, 40 |

"As first graded" is before 4b03bde. Playwright's capex r1 is left out: it ran at the same time as browserd-66's capex
run (Harness, "The Chrome lock").

## Quality

### Trip correctness: two rubric issues

| issue | runs it failed | what happened | fix |
|---|---|---|---|
| Denver's November high | bd1, bd2, bd3, bd4, bd5, bd6, Playwright r3 | the agent read Google's "Weather averages" card, 57°F, against the rubric's 52.9 ± 3°F. Runs that read WeatherSpark (55°F), currentresults.com (55°F) or a search snippet (53°F) passed | settle the source: name one in the prompt, or accept Google's card |
| fares | bd1 Seattle, bd2 Denver, bd4 Seattle and Denver, bd5 Denver | seen.txt holds the agent's own Google Flights text for its fare ("Cheapest from 114 US dollars"), but both harness scrapes saw the other fare level Google Flights switches between ($127 for $114; $103/$103/$163 for $96/$96/$152). Playwright r2 and r3 were saved only by their before-scrapes | accept a fare seen.txt shows on Google Flights |

The trip rubric was left alone: browserd-66 is rewriting trip on its own branch. The two misses left after both fixes
are bd1's and bd5's Denver hotel, Comfort Suites Highlands Ranch at $74–75, read from a map pin's card in a screenshot.
seen.txt holds only the pin's label, so the first judgings failed it as unverified (bd1) and "likely an ad" (bd5);
bd1's second judging, reading Google Hotels itself, passed it. bd5's saved page snapshot shows a 4-star hotel rated
4.2, not sponsored, but in a suburb outside the filtered list, whose cheapest was $77.

### Trip looks: the agents' design choices

The first nine decks were judged a second time (`rejudge/looks1`): every deck got the same looks, so the judge is
steady over 18 judgings, and what varies is the decks. bd6's deck, made later, was judged once. Photo share is the
city photo's share of the slide's area, from `deck.pdf`; slide width is the slide's mean width in the deck phase's
screenshots, as the agent got them.

| deck | looks (two judgings) | titles | city photo | slide width seen (px) | screenshots at scale ≤ 0.5 |
|---|---|---|---|---|---|
| prelim5 | 7, 7 | Streamline | 17% | 617 | 3 of 49 |
| bd4 | 7, 7 | Streamline | 18–21% | 639 | 2 of 43 |
| Playwright r1 | 7, 7 | Streamline | 16% | 892 | 0 of 41 |
| Playwright r2 | 7, 7 | Simple Light, bold navy by hand | 12% | 1,302 | 0 of 64 |
| Playwright r3 | 7, 7 | Simple Light, bold navy by hand | 19% | 1,237 | 0 of 52 |
| bd2 | 6, 6 | Streamline | 9% | 599 | 5 of 53 |
| bd1 | 6, 6 | Simple Light, bold teal by hand | 10–11% | 529 | 35 of 70 |
| bd5 | 6, 6 | Simple Light, default regular black | 12–18% | 521 | 40 of 48 |
| bd3 | 6, 6 | Simple Light, default regular black | 5.5% | 497 | 61 of 69 |
| bd6 | 6 (judged once) | Simple Light, default regular black | 18% | 530 | 39 of 48 |

- **Styled titles and a photo of at least 12% of the slide separate the 7s from the 6s.** Every 7 has both; every 6
  misses at least one (bd3 both). Two pairs isolate them: bd4 (7) and bd2 (6) are the same Streamline deck with
  photos of 18–21% against 9%, and Playwright r2 (7) against bd5 and bd6 (6) are all Simple Light, bd5's and bd6's
  photos at least as large (12–18% and 18% against 12%), r2's titles bold navy and theirs left at the default. Gray
  body text (9 of 10 decks) and a text-only recommendation slide (all 10) separate nothing.
- **Both arms make these choices.** Where a browserd agent laid the deck out as Playwright r1 did, it scored the same 7
  (prelim5, bd4). The 6s' flaws were in plain view: bd3 set its photo to 2 in wide, and bd5 saw each finished city
  slide at full scale, the judge's view.
- **What differs by arm is how large the agents saw their slides,** since browserd's help steers screenshots to scale
  0.5. Slide width seen puts all five 6s below all five 7s, but within browserd the split is 599 px against 617, and
  prelim5 and bd4 scored 7 looking mostly at 0.6–0.7. Low scale marks a frugal run, not a cause these runs show.
- **Between the arms the gap falls short of significance:** browserd has 2 sevens in 7 decks and Playwright 3 in 3. If
  looks were independent of the arm, all three Playwright decks would be among the five 7s with probability
  10/120 = 0.08.

## What was run

- **Tasks:** trip (`trip/prompt.md`: flights, hotels and November highs for three cities, then a
  6-slide Slides deck built by hand) and capex (`capex/prompt.md`: four 10-Ks, then a Sheet with a chart
  and a 6-slide deck).
- **Arms:** browserd, its 9230 server restarted onto each commit under test, on the `experiments` profile's Chrome; and
  Playwright MCP 0.0.82 attached over DevTools to that same Chrome.
- **Agent:** claude-sonnet-5-5, a clean headless Claude Code pinned at 2.1.289, with the arm's server alone.
- **Grading:** trip by claude-opus-5-5 through `judge.py` (13 correct items, 5 polish, looks 1–10);
  capex in code by `grade.grade_capex` (33 checks).
- **Runs:** one per task per iteration, plus night-bd6, a second sample at 50e461f; one at a time. The Chrome was
  shared with browserd-66, another Claude Code session, which ran longer variants of the tasks (`longer-*`); from 01:26
  a lock kept the two sessions' `compare.py` runs apart (Harness). It did not cover that session's probes: one, "probe
  maps pin photo", started at 01:48 during bd1-trip.
- **Turns** are API turns (unique assistant message ids), not `compare.py report`'s `num_turns`.

## The loop's rule for a change

- **General:** it fixes a pattern seen on both tasks, or across several sites or widgets, not one site's quirk.
- **Extend before adding:** an argument on an existing step before a new step, a step before a tool. No tool or step
  was added all night; STEPS_HELP grew from 4,149 to 5,315 characters (about 290 tokens).
- **Keep the safety checks:** `on` checks on presses stay, and every other tie between fits still fails.
- **Measured** by the mechanism it targets (seconds per named step, turns in the chain it aims at) as well as by the
  totals, since one run per iteration is noisy.

Each change was built in its own worktree, reviewed by review-bugs, review-design and review-prose (nits triaged),
then committed to main.

## Iterations

Each commit's message says what it changed and the evidence that prompted it: `git show <commit>`.

### a3e0a47 (0): click, fill, hover and upload_file take a name instead of a uid (kept)

- **How general:** any menu item or dialog field an earlier step opens, on any site.
- **Review caught:** `hit.fit` ranked "Comment" equal to "Comments", so exact names tied; polling stopped at the first
  weak fit, so timing, not rank, picked a toolbar button over a menu item still opening.
- **Measured** (prelim5 against prelim4): deck turns 83→64, the run's cost to $3.21 and its turns to 86, and Google
  Hotels' turns 29→13; 51 of 54 named clicks ran.

### a1476fd (1): a name prefers an open menu or dialog; a double click's later press takes `on: ""` (kept, neutral)

- **How general:** any popup open over a page, on any site.
- **Review caught:** after a modal closes, chrome-devtools-mcp renumbers the page, so the page's own menus counted as
  popups (confirmed live); the fix then let page text shaped like `uid=1000(josh)` crash every name step.
- **Measured** (bd1, bd2): one press changed, correctly (the menu's "Text box t"); the `on: ""` part was never used in
  bd1, and in bd2 it let 11 second presses of double clicks run.

### b1eacb3 (2): Tab in type_text, common key names, a combobox gives way to its text box (kept; help fixed in 439571c)

- **How general:** tab-separated typing was seen on trip (prelim5, then 50 single Tab presses) and on
  longer-capex-bd1 (110), not on the night's capex runs, which pasted; key names (Down, Esc, Del, Return, Ctrl, Cmd)
  on any site; the combobox rule is Slides' "Font size", a combobox wrapping a same-named text box.
- **Review caught:** the nesting rule made a native select ("Month" holding option "Month") act on its placeholder
  option and reset it; it was narrowed to a combobox holding a textbox or searchbox.
- **Measured** (bd3, with c731a57): 5 presses of Down and Shift+Down ran, a key name bd1 had refused; tab typing
  landed 2 of 6 times on trip (Tab adds to a filled cell, a line break stays inside a Slides cell: about 7 turns of
  rework); on capex the new help steered the agent from paste to typing, and its rows ran along row 2 (about 3 turns,
  30 s); the combobox rule never fired.

### c731a57 (3): a name that cannot resolve fails fast and says why, and may fit a text box's value (kept)

- **How general:** both tasks. Name misses waited 5 s each (47 s in bd1-trip); a disabled control (capex's Import,
  trip's INSERT IMAGE) waited out chrome-devtools-mcp's 5 s and now fails, saying so, once the page is still; capex's
  agent never saw a Sheets alertdialog (about 4 turns); the editors' titles, "Untitled spreadsheet" and "Untitled
  presentation", are the value of textbox "Rename".
- **Review caught:** the stop rule asked whether any usable control fit, not the best: a disabled "Save" beside an
  enabled "Save as copy" failed at 0.0 s, and a disabled "Import" beside "Help on Import" still waited 5.2 s. A
  stillness window of one 0.4 s poll would fail a server-opened dialog or a debounced button, so it became
  `NAME_STILL`, 1 s.
- **Measured** (bd3): misses failed in 1.2–1.4 s (7 s saved on trip, 11 s on capex); the agent used the popup note's
  uid the next turn 3 of 3 times on capex; Import refused in 1.3 s, and the linked chart took 6 turns against 11; 6
  value fits, all right; no wrong press.

### 439571c (4): type_text's help on tabs and a sheet's rows; a partial fit taken once the page is still (kept)

- **How general:** the help covers any table or sheet; the partial fits are names read off a screenshot's toolbar
  labels ("Layout" for Apply layout, "Theme", "Background"), which waited the full 5 s, 33 s on bd3-trip.
- **Review caught:** no bug; prose made the help's "tab" unambiguous (elsewhere it means a browser tab). Accepted risk:
  a better popup fit opening 1–5 s after the page went still loses to the page's partial fit.
- **Measured** (bd4): partial fits took 1.5–2.4 s against 5.3–5.7 s, with no wrong press; capex went back to paste
  (the first missed: no click on the cell, 2 turns); tab typing landed on new tables and failed once on filled cells
  (1 turn against about 7). The run's low totals are mostly the agent's route.

### 50e461f (5): views cut urls over 300 characters; `on` may name what a text box shows (kept)

- **How general:** the cut is site-agnostic but pays mainly on Google travel and search pages: about 1% of a trip run,
  up to 5% on a hotel-heavy one. The `on` rule had one case: bd1-capex's `on: "Untitled spreadsheet"`, refused, about 2
  of the 3 turns that title cost.
- **Review caught:** `on` would have passed on any word of an editor's whole text (`on: "Bold"` on a paragraph inside
  textbox "Body"); the fix to that then let a whitespace-only `on` pass anywhere, cross-site frames included.
- **Measured** (bd5, bd6): in bd5 the cut never fired, as no view held a url over 300 characters. In bd6 it cut 109 of
  the 133 urls in trip's views, and the deck began at 63k of context, the night's second lowest; the characters it
  saved were not measured. On earlier transcripts the cut would have removed 33.6k characters from prelim5's views and
  25.8k from bd2's, the two runs whose decks began above 90k of context. No worded press in either run passed by a
  text box's value.

The loop stopped changing browserd after 50e461f. The waste left was about 5 of 74 turns on trip and 6 of 30 on capex
(bd4), spread over different agent mistakes, and the best candidate left would save about a turn a run, well under the
spread between runs of one commit.

## Rejected ideas

| idea | why not |
|---|---|
| A stopped queue still takes the screenshot or snapshot it ends with | 44 stops skipped one, and 15 were followed by a turn that only looked (over the 9 browserd runs to bd4: 2.2 a run on trip, 1.0 on capex). But pagenow-1 ([page-now](../README.md)) found a note cheaper than a look for uid and wait stops, and the look would also add an image after the other 29 stops: about $0.01 a stop net |
| take_screenshot after a press waits until the page is still | it would have saved 2 capex turns ($0.03) on pickers shot while blank, but adds tool time to every screenshot of every task |
| `find` shows the lines after each match | capex's prompt allows scripts, and its agents read statements with evaluate_script: no find-then-reread happened. It pays only when scripts are banned (up to 14 turns in longer-capex-bd1) |
| A refused press says where its words are now | about 0 turns saveable over 72 refusals (these runs, the longer tasks, the bench, pagenow): the words were unreadable (canvas text, frames) or covered at the same point, and the refusal's screenshot handled the few that moved |
| Refuse a made-up step only before a queue's last step, and report a last one as not run | 13 queues in 10 of the 13 browserd runs ended in a made-up step, 12 of them named `*_placeholder*`. It is the agent's invention, worth about $0.03 a run |
| STEPS_HELP: take screenshots at no scale "to judge how something you made looks" | unproven (Quality). One full-scale screenshot per finished slide costs about $0.04 a trip run, but full scale for every screenshot while building costs $0.3–1.0, as much as browserd's lead |

## Caveats and next steps

- **One run per task per iteration.** Runs of one commit differ widely (bd1 and bd2 at a1476fd: $3.53 and $3.95, and
  capex sheets of 19 and 10 turns), and Playwright's trip runs ranged from $2.83 to $4.70, about ±$1. Each verdict rests
  on its mechanism, not its totals, and the browserd means mix five commits on trip and four on capex.
- **Looks compared 7 browserd decks with 3, one of them judged once.**
- **Next:**
  1. The trip rubric: accept a fare seen.txt shows on Google Flights, and settle the weather source, in browserd-66's
     rewrite of trip.
  2. More runs at HEAD, 50e461f (night-bd6 was the first), so the means rest on one commit.
  3. If looks matter, A/B the screenshot clause in Rejected ideas over 3–5 trip runs, or judge 5 or more decks per arm.
  4. browserd's viewport is square, 1249×1243, so a Slides slide fills 29% of a screenshot, against 60% in Playwright
     r2's 1700×1000 window: a landscape viewport would give about twice the slide pixels per image token. It changes
     every site's layout, so measure it first.

## Harness

- **capex in compare.py (164c9f0):** capex runs on every arm, its prompt made neutral for the others by `SWAPS`
  (`README.md`). Review caught that a failing check's line holding a character outside cp1252 would lose
  a run its score on Windows; stdout now escapes such characters.
- **The grader's shared formulas (4b03bde):** "growth is a formula" failed for GOOGL, AMZN and META in every run of both
  arms, as an `.xlsx` may write a column of same-shaped formulas as one shared formula whose text only its first cell
  holds; that Sheets' export does so is read from the grades (`README.md`, Files). Design review
  cut the first fix, which rebuilt each cell's formula text in about 35 lines, to recording whether a cell has an
  `<f>`. The runs graded before it lost exactly those three checks, so they count as 33/33.
- **The Chrome lock.** After browserd-66's capex run and Playwright's capex r1 ran at once at 01:26, the two sessions
  agreed on a lock directory, `.chrome-lock` in the data folder. The launcher took it, waited until no `compare.py run`
  had been seen for 3 minutes, restarted browserd and ran the batch. From night-bd3 on, it also left 90 s after each
  release (`.night-released`) so browserd-66 could take its turn.
- **The restart that silently failed.** The first launcher restarted the server with `cmd //c "browserd.cmd restart"`
  from Git Bash and did not check it. For night-bd2 nothing restarted, so bd2 ran a1476fd like bd1 rather than
  b1eacb3, which came out only after the run. The launcher then restarted through PowerShell, stopped if that failed,
  and logged the commit, and each later run's commit was checked against server.log's restart time (bd4's restart at
  04:35 came before 50e461f's commit at 04:44, so bd4 ran 439571c).
- **On Windows:** runs need `PYTHONUTF8=1`, since `compare.py`, `grade.py` and `judge.py` read `prompt.md`, `key.json`
  and `rubric.md` in the locale's encoding. `pdftoppm` is not installed, so every run's note says "no pictures" and the
  galleries have no slides; `deck.pdf` is kept and was measured directly.

## Data and reproduction

- **Runs:** `../browserd-long-tasks/` (the data folder beside the repo), one folder per experiment
  holding `<arm>-r<n>/` (transcript, `result.json`, `deck.pdf`, the recording) and, for trip, `judging/`, with
  `<exp>.log` beside it. The night's experiments are prelim4, prelim5, night-pw-trip, night-pw-capex,
  night-bd1-trip to night-bd5-trip, night-bd1-capex to night-bd5-capex, and `rejudge/looks1/` (the second judgings,
  with `rejudge-looks1.log`).
- **The journal,** `night/journal.md` in that folder, is the durable record: each iteration's tables, the chains turn
  by turn, every candidate and the looks analysis. The launchers (`batch.sh`, `batch2.sh`, `rejudge.sh` with
  `rejudge.py`) and the analysis scripts the journal names (`pw_metrics.py`, `capex_metrics.py`, `lat.py` and the
  rest) are copied, as they ran, to `night/scripts/`; paths inside them still point at the loop session's scratchpad.
- **Commands,** from the checkout the 9230 server runs, after restarting it onto the commit under test, with
  `PYTHONUTF8=1 BROWSERD_LONG_TASKS_PROFILE=experiments` and
  `BROWSERD_LONG_TASKS_CLAUDE=../browserd-pn-data/bin/claude.exe` (Claude Code 2.1.289), never
  two at once:

      python experiments/2026-10-01-long-tasks/compare.py run night-bd5-trip --arms browserd --k 1
      python experiments/2026-10-01-long-tasks/compare.py run night-bd5-capex --task capex --arms browserd --k 1
      python experiments/2026-10-01-long-tasks/compare.py run night-pw-trip --arms playwright --k 3
      python experiments/2026-10-01-long-tasks/compare.py run night-pw-capex --task capex --arms playwright --k 4
      python experiments/2026-10-01-long-tasks/compare.py report <exp>

# Findings: browserd against Playwright MCP, chrome-devtools-mcp and Claude in Chrome on the long tasks (full1)

Run 2026-10-05 on Windows with `compare.py`: three long tasks on four arms, three runs each, 36 scored
runs of 10 to 67 minutes, $324.41 for the runs and $29.64 for trip's judge. It follows the overnight loop
([the loop](#findings-the-overnight-loop-browserd-against-playwright-mcp-on-the-long-tasks)) on longer tasks, whose sizes came from the calibration runs at the end of
this file. The same four arms on the public benchmarks are in [own-profiles.md](../findings/own-profiles.md).

## Setup

- **Tasks,** `<task>/prompt.md` at 93d0a51 (browserd's prompts in the runs differ from these only in the
  profile's name, and the other arms' swap browserd's sentence for a neutral one):
  - capex: ten companies' 10-Ks found on EDGAR, a Sheet with formulas, two pivot tables and their charts, and a 13-slide
    deck with the charts linked. Graded in code, 86 checks.
  - parks: a My Maps map of 28 national parks from a pinned Wikipedia revision, a layer and pin color per state, each
    pin titled, described and given a photo, and a driving route. Graded in code from the map's KML, 107 checks.
  - trip: a team offsite across six cities, with flights, hotel, GSA M&IE, weather and 7+ underrated dinner spots per
    city, one picked and backed by sources, written into one Google Doc. Graded by claude-opus-5-5 through
    `judge.py`: 50 correct items, 6 polish items, looks 1 to 10.
- **Arms:**
  - browserd: the main server on 9230, started 05:03:47 on 50e461f, the last commit to change code in `browser/` before
    the batch; it batches steps in one `queue` call;
  - Playwright MCP 0.0.82 over `--cdp-endpoint`;
  - chrome-devtools-mcp 1.9.0 over `--browserUrl`;
  - Claude in Chrome (`claude --chrome`, with `../../bench/allow.py` answering its site prompts), which batches with
    `browser_batch`.
- **Agent:** `claude-sonnet-5-5` on Claude Code 2.1.289, as all 36 transcripts' init events say; no user settings, the
  arm's tools alone.
- **Browser:** one task per profile, on the user's own Google account: lt-capex (9226), lt-parks (9227), lt-trip (9228).
  The three tasks ran at once from 13:01; within a task, runs went one at a time, with each repeat's arms in the reverse
  order of the last.
- **Harness changes during the batch:** 5a24238 (earlier runs' titled files go to the Trash before each run) came with
  parks' rerun at 15:30, e3f1005 (a parks map found in Drive if not linked; no scored run needed it) was committed at
  15:40 during it, and e895155 (the judge answers through `--json-schema`) came with trip's restart at 16:14. capex
  ended at 15:45 on the process that began at 13:01, so its earlier "Tech capex" files stayed in Drive; every capex run
  still made its own.

Minutes are `wall` in `result.json`. API turns are unique assistant message ids in the transcript, as in
[the loop](#findings-the-overnight-loop-browserd-against-playwright-mcp-on-the-long-tasks); `result.json`'s `turns` is Claude Code's `num_turns`, here always the tool calls plus one. Tool
errors count failed tool results and browserd's stopped queues, so they include calls to tools an agent made up
(`screenshot_placeholder`) and say little about which arm's work went wrong.

## Results

| over the 9 runs an arm | browserd | Playwright | devtools | Claude in Chrome |
|---|---|---|---|---|
| passed | 8/9 | 7/9 | 9/9 | 8/9 |
| total time (min) | 192.6 | 315.4 | 285.3 | 278.1 |
| time against browserd | 1.00× | 1.64× | 1.48× | 1.44× |
| total cost ($) | 43.81 | 66.03 | 138.48 | 76.09 |
| cost against browserd | 1.00× | 1.51× | 3.16× | 1.74× |
| tool calls | 1107 | 2089 | 8320 | 3256 |
| API turns | 1115 | 1346 | 2256 | 1483 |

**Every arm finished every run, with none timed out. browserd was fastest on all three tasks' means and cheapest on
capex and trip, with parks about tied with Playwright ($4.43 and $4.50). It had no lead on correctness:** capex and
parks passed in all 24 runs, so they separate the arms only on time and cost, and on trip, the one task that separates
them, devtools alone passed all three runs.

### capex (86 checks)

| mean of 3 runs | passed | min | $ | API turns | tool calls | tool errors | cache-read | output |
|---|---|---|---|---|---|---|---|---|
| browserd | 3/3 | 10.3 | 2.52 | 95 | 94 | 3.3 | 7.67M | 38.3k |
| Playwright | 3/3 | 12.6 | 3.46 | 131 | 216 | 12.7 | 11.42M | 38.4k |
| devtools | 3/3 | 12.7 | 8.19 | 158 | 626 | 10.0 | 28.90M | 83.4k |
| Claude in Chrome | 3/3 | 18.9 | 3.81 | 104 | 275 | 5.0 | 11.21M | 69.7k |

| run | checks | min | $ | API turns | tool calls | tool errors | cache-read | output |
|---|---|---|---|---|---|---|---|---|
| browserd r1 | 86/86 | 9.8 | 2.35 | 99 | 98 | 3 | 7.12M | 35.3k |
| browserd r2 | 86/86 | 10.8 | 3.23 | 109 | 108 | 5 | 10.51M | 42.3k |
| browserd r3 | 86/86 | 10.3 | 1.98 | 78 | 77 | 2 | 5.38M | 37.4k |
| Playwright r1 | 86/86 | 12.0 | 3.70 | 123 | 271 | 18 | 11.90M | 43.8k |
| Playwright r2 | 86/86 | 12.1 | 2.90 | 103 | 181 | 7 | 8.86M | 35.0k |
| Playwright r3 | 86/86 | 13.6 | 3.79 | 168 | 197 | 13 | 13.50M | 36.5k |
| devtools r1 | 86/86 | 14.5 | 8.87 | 161 | 528 | 14 | 31.90M | 87.9k |
| devtools r2 | 86/86 | 11.9 | 7.69 | 167 | 688 | 9 | 26.79M | 82.8k |
| devtools r3 | 86/86 | 11.8 | 8.00 | 145 | 663 | 7 | 28.02M | 79.5k |
| Claude in Chrome r1 | 86/86 | 16.8 | 3.78 | 104 | 249 | 6 | 11.25M | 67.0k |
| Claude in Chrome r2 | 86/86 | 17.6 | 2.61 | 81 | 176 | 5 | 6.84M | 58.4k |
| Claude in Chrome r3 | 86/86 | 22.2 | 5.06 | 128 | 400 | 4 | 15.55M | 83.6k |

### parks (107 checks)

| mean of 3 runs | passed | min | $ | API turns | tool calls | tool errors | cache-read | output |
|---|---|---|---|---|---|---|---|---|
| browserd | 3/3 | 21.2 | 4.43 | 129 | 128 | 10.7 | 14.77M | 62.5k |
| Playwright | 3/3 | 27.5 | 4.50 | 105 | 177 | 15.7 | 13.64M | 44.2k |
| devtools | 3/3 | 32.3 | 15.57 | 234 | 761 | 10.0 | 59.48M | 126.5k |
| Claude in Chrome | 3/3 | 31.4 | 8.12 | 178 | 337 | 4.3 | 29.24M | 105.3k |

| run | checks | min | $ | API turns | tool calls | tool errors | cache-read | output |
|---|---|---|---|---|---|---|---|---|
| browserd r1 | 107/107 | 18.9 | 4.00 | 116 | 115 | 11 | 12.49M | 64.5k |
| browserd r2 | 107/107 | 20.7 | 3.82 | 110 | 110 | 9 | 11.96M | 57.9k |
| browserd r3 | 107/107 | 24.0 | 5.47 | 161 | 160 | 12 | 19.85M | 65.2k |
| Playwright r1 | 107/107 | 32.0 | 6.29 | 127 | 214 | 19 | 19.08M | 46.2k |
| Playwright r2 | 107/107 | 23.9 | 3.17 | 95 | 137 | 13 | 9.48M | 42.1k |
| Playwright r3 | 107/107 | 26.5 | 4.03 | 94 | 180 | 15 | 12.36M | 44.2k |
| devtools r1 | 107/107 | 22.5 | 8.33 | 146 | 643 | 9 | 27.79M | 114.4k |
| devtools r2 | 107/107 | 29.8 | 9.50 | 186 | 519 | 6 | 34.78M | 102.7k |
| devtools r3 | 107/107 | 44.6 | 28.87 | 370 | 1121 | 15 | 115.86M | 162.3k |
| Claude in Chrome r1 | 107/107 | 33.9 | 10.26 | 201 | 412 | 8 | 38.00M | 125.5k |
| Claude in Chrome r2 | 107/107 | 29.5 | 6.78 | 167 | 264 | 4 | 23.80M | 94.2k |
| Claude in Chrome r3 | 107/107 | 30.7 | 7.33 | 167 | 335 | 1 | 25.90M | 96.0k |

### trip (50 correct items, 6 polish items, looks 1 to 10)

`passed` means every correct item was right, so one wrong item fails a run.

| mean of 3 runs | passed | correct | polish | looks | min | $ | API turns | tool calls | tool errors | cache-read | output | judge $, total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| browserd | 2/3 | 148/150 | 17/18 | 7.3 | 32.7 | 7.65 | 147 | 146 | 7.3 | 25.70M | 111.2k | 6.47 |
| Playwright | 1/3 | 136/150 | 18/18 | 7.3 | 65.1 | 14.05 | 212 | 303 | 16.3 | 47.66M | 145.9k | 7.06 |
| devtools | 3/3 | 150/150 | 18/18 | 7.7 | 50.1 | 22.41 | 360 | 1386 | 14.3 | 84.36M | 243.4k | 7.97 |
| Claude in Chrome | 2/3 | 149/150 | 18/18 | 7.3 | 42.5 | 13.43 | 212 | 473 | 6.0 | 49.46M | 164.0k | 8.13 |

| run | passed | correct | polish | looks | min | $ | API turns | tool calls | tool errors | cache-read | output | judge $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| browserd r1 | no | 48/50 | 5/6 | 6 | 38.4 | 8.73 | 159 | 158 | 9 | 30.08M | 124.5k | 2.30 |
| browserd r2 | yes | 50/50 | 6/6 | 8 | 27.8 | 6.40 | 142 | 141 | 6 | 20.67M | 103.5k | 1.89 |
| browserd r3 | yes | 50/50 | 6/6 | 8 | 32.1 | 7.83 | 141 | 140 | 7 | 26.35M | 105.5k | 2.28 |
| Playwright r1 | no | 46/50 | 6/6 | 7 | 61.7 | 11.02 | 191 | 264 | 18 | 39.69M | 124.8k | 2.43 |
| Playwright r2 | no | 40/50 | 6/6 | 7 | 67.2 | 15.98 | 229 | 334 | 14 | 54.64M | 138.7k | 2.59 |
| Playwright r3 | yes | 50/50 | 6/6 | 8 | 66.4 | 15.15 | 216 | 311 | 17 | 48.65M | 174.2k | 2.04 |
| devtools r1 | yes | 50/50 | 6/6 | 7 | 44.2 | 25.46 | 373 | 1490 | 12 | 100.02M | 262.8k | 3.99 |
| devtools r2 | yes | 50/50 | 6/6 | 8 | 60.6 | 20.11 | 350 | 1285 | 16 | 69.78M | 218.8k | 1.95 |
| devtools r3 | yes | 50/50 | 6/6 | 8 | 45.4 | 21.66 | 358 | 1383 | 15 | 83.27M | 248.5k | 2.03 |
| Claude in Chrome r1 | yes | 50/50 | 6/6 | 7 | 35.1 | 10.86 | 182 | 467 | 7 | 38.03M | 152.2k | 2.70 |
| Claude in Chrome r2 | yes | 50/50 | 6/6 | 8 | 46.4 | 13.15 | 209 | 392 | 3 | 47.80M | 164.3k | 2.66 |
| Claude in Chrome r3 | no | 49/50 | 6/6 | 7 | 46.0 | 16.27 | 244 | 561 | 8 | 62.57M | 175.6k | 2.77 |

The runs that lost items, from `judging/<id>/verdict.json`:

| run | lost | the judge's reason |
|---|---|---|
| browserd r1 | denver_weather | the Doc gives 55.9°F against the key's 52.9°F |
| | austin_backing | a Visit Austin listing page, not a food guide, and no TikTok |
| | polish: layout | seven blank pages between sections |
| Playwright r1 | boston_spots | most rows marked unverified, one with about 4.5k Yelp reviews against the 500 limit |
| | austin_backing, nashville_backing | the linked Reddit comments do not recommend the pick |
| | vetting | the guide and "another article" are from one outlet |
| Playwright r2 | nashville and boston: spots, dinner, backing (6 items) | no dinner sections, marked not completed |
| | boston_flights | a $377 fare listed where $375 ones were cheaper |
| | chicago_spots | 6 spots, not 7 |
| | chicago_backing, austin_backing | wrong branch and a directory listing; a comment that does not name the pick |
| Claude in Chrome r3 | vetting | the TikTok link has "Food" appended to its id, so it opens "Page not available" |

### How far the runs overlap

On time, browserd's slowest run beat every other arm's fastest on capex, and Playwright's and devtools' on trip. Claude
in Chrome's fastest trip (35.1 min) beat browserd's slowest (38.4), and on parks browserd's slowest (24.0) came after
Playwright's fastest (23.9) and devtools' (22.5). On cost, every devtools run cost more than every browserd run on every
task, as did Claude in Chrome's on parks and trip and Playwright's on trip. The ranges overlap on capex against
Playwright ($2.90 to $3.79 against browserd's $1.98 to $3.23) and Claude in Chrome ($2.61 to $5.06), and on parks
against Playwright ($3.17 to $6.29 against $3.82 to $5.47).

## What explains the differences

| task | arm | API turns | calls an API turn | cache-read an API turn | images | model (min) | outside the model (min) |
|---|---|---|---|---|---|---|---|
| capex | browserd | 95 | 1.0 | 80k | 49 | 4.8 | 5.5 |
| capex | Playwright | 131 | 1.6 | 87k | 43 | 6.2 | 6.3 |
| capex | devtools | 158 | 4.0 | 183k | 71 | 10.8 | 1.9 |
| capex | Claude in Chrome | 104 | 2.6 | 107k | 77 | 8.1 | 10.8 |
| parks | browserd | 129 | 1.0 | 114k | 88 | 8.2 | 13.0 |
| parks | Playwright | 105 | 1.7 | 129k | 58 | 6.3 | 21.1 |
| parks | devtools | 234 | 3.3 | 254k | 76 | 20.2 | 12.1 |
| parks | Claude in Chrome | 178 | 1.9 | 164k | 182 | 12.5 | 18.9 |
| trip | browserd | 147 | 1.0 | 174k | 81 | 13.0 | 19.8 |
| trip | Playwright | 212 | 1.4 | 225k | 89 | 20.3 | 44.8 |
| trip | devtools | 360 | 3.8 | 234k | 93 | 37.1 | 13.0 |
| trip | Claude in Chrome | 212 | 2.2 | 234k | 163 | 18.0 | 24.5 |

"Model" is `duration_api_ms` from the transcript's result event, and "outside the model" is `wall` less that: tool calls
and the harness. The calls' own intervals in the transcripts give the same figure for browserd and within 6 minutes for
the others.

- **Cost follows cache reads, which are API turns times context.** At [page-now](../README.md)'s rates ($0.20/M for a read, $4/M
  for a 1-hour write, $10/M for output) reads, writes and output add up to each run's cost, within 0.1%, and reads are
  59% to 76% of an arm's mean. browserd had the fewest API turns on capex and trip and the least context per turn on all
  three tasks. On parks Playwright took fewer turns, 105 to browserd's 129, at more context a turn, 129k to 114k, so the
  two come out about even.
- **devtools has no batching.** It writes each action as its own tool call, 3.3 to 4.0 calls an API turn: 959 key
  presses and typed strings a trip run. So it writes the most output (243k tokens a trip run to browserd's 111k), which
  stays in context, and it spends most of its time in the model (37.1 of 50.1 minutes on trip). Its parks mean is pulled
  up by r3, $28.87 and 370 API turns against $8.33 and $9.50.
- **browserd puts its steps in queues:** 6.2, 10.4 and 8.4 steps a queue on capex, parks and trip, one call an API turn.
- **Playwright batches by writing code:** 25, 67 and 132 `browser_run_code_unsafe` calls a run. Most of the time it
  loses is outside the model (44.8 minutes on trip to browserd's 19.8). Adding up the waits written into its code and
  its `browser_wait_for` calls gives about 18 minutes a trip run and 31 in r2, which waited for Yelp's block to clear,
  and failed locators took 2.7 minutes a trip run and 4.3 a parks run. The rest of that time was not split further.
- **Claude in Chrome batches with `browser_batch`** (25.5, 12.1 and 19.2 actions a batch, on 15, 71 and 65 batches a
  run), and takes the most images on capex, parks and trip (77, 182 and 163 a run). Its time gap to browserd is largest
  on capex (1.83 times) and smallest on trip (1.30). It refused reddit.com in all three trip runs ("This site is not
  allowed due to safety restrictions"), and two of its agents quoted Reddit from Google's results instead; the judge
  passed those runs at 50/50.
- **Yelp's bot check showed up in Playwright's runs only.** All three Playwright agents reported Yelp blocks: r1 a 403
  on Boston that never cleared, r2 a 403 "after my rapid page loads" and then a "not a robot" check for the rest of the
  run, which cost it six items, and r3 a 403 on typed URLs, which it got past through the site's search form, passing
  50/50. No other arm's agent reported one. `clean_start` deletes Yelp's cookies before every run, so no run inherited a
  check. These runs do not show why: bursts of page loads from code, the DevTools attachment and chance all fit, and it
  was not tested. It also hit a browserd calibration's judge (below), so browserd's Chrome is not exempt.

## Runs set aside

`full1-parks-set-aside/`, 9 runs, $7.08 in all, not in any table above:

| run | why | min | $ | API turns |
|---|---|---|---|---|
| browserd r2 | an earlier run's map | 0.9 | 0.20 | 10 |
| browserd r3 | an earlier run's map | 0.8 | 0.25 | 9 |
| Claude in Chrome r1 | an earlier run's map | 1.7 | 0.20 | 16 |
| Claude in Chrome r2 | no map URL in the final message | 2.4 | 0.22 | 18 |
| Claude in Chrome r3 | no map URL in the final message | 30.7 | 5.17 | 144 |
| devtools r1 | an earlier run's map | 0.9 | 0.24 | 14 |
| devtools r2 | an earlier run's map | 0.6 | 0.20 | 11 |
| Playwright r1 | an earlier run's map | 0.8 | 0.25 | 13 |
| Playwright r2 | an earlier run's map | 1.2 | 0.34 | 13 |

- The seven reported a map an earlier run had made, found in My Maps, so `compare.py` graded none of them. Fixed in
  5a24238, then parks ran again: browserd r2 and r3, Playwright r1 and r2, devtools r1 and r2. browserd r1, Playwright
  r3 and devtools r3 kept their results from before the Trash step: browserd r1 started clean, and the other two saw
  earlier maps in My Maps but did not open them.
- Claude in Chrome shows the model `mid=REDACTED`, so r2 reused the earlier map and r3 built a whole map, which scored
  107/107 by hand, and could not read its link. All three Claude in Chrome runs went again from 18:18 after the Trash
  step, and got the link by printing the map's id character by character.

Also:
- `full1-trip-set-aside/claudechrome-r2-1614/` holds only a prompt: the run was stopped at the 16:14 restart before its
  agent began. The four r1 runs done by then were kept.
- Two trip runs were judged again, not run again: devtools r1, whose judge returned malformed JSON (first judge $1.95;
  its `judge_cost` of $3.99 adds both; `full1-trip-rejudge.log`), and Claude in Chrome r3, whose judge lost the network
  at 23:20 in a wifi outage (`full1-trip-rejudge2.log`).

## Minimized windows (drawn1, 2026-10-30)

`clean_start` opens each run's window minimized (`opens.window`), and Chrome does not draw a minimized window's tab,
nor reliably a background one, where Claude in Chrome works (the bench made both fixes,
[own-profiles.md](../findings/own-profiles.md), "Runs set aside"; `compare.py` has neither), while a browserd queue keeps its tab
drawn. `drawn.py` timed Playwright's and devtools' most-used calls in a window `clean_start` opened on
lt-capex: five reps minimized, five with browserd's screencast on the tab, and three on screen. Claude in Chrome was
not timed.

| median s (failed of n) | minimized | screencast | on screen |
|---|---|---|---|
| devtools take_screenshot | 4.20 (5 of 30) | 0.62 | 0.53 |
| devtools click | 2.49 | 0.34 | 0.31 |
| Playwright browser_take_screenshot | 2.65 (7 of 30) | 0.49 | 0.29 |
| Playwright browser_click | all 10 timed out | all 10 timed out | 1.00 |

Medians are over the calls that returned. devtools' 5 failed screenshots got no reply within drawn.py's 120 s limit;
Playwright's failed screenshots and clicks hit its own 5 s timeout. Other calls moved by under 0.6 s, and the
screencast matched the screen on everything but Playwright's clicks. Weighted by full1's calls, running on screen would
have taken 8.1 minutes off a devtools run and 2.5 off a Playwright run (`drawn.py report drawn1`), not counting
Playwright's clicks.

full1's transcripts don't show that much, though. Playwright's clicks failed 66 times in 268, 11 by timeout, and its
screenshots once in 573, devtools' never in 722. Screenshots alone in their API turn took a median of 0.08 to 1.83 s on
Playwright, devtools and Claude in Chrome. And split by task with the same medians, a devtools capex run would have lost
7.8 minutes to its window, yet it spent only 1.9 minutes outside the model. So full1's windows did not stay as drawn1's minimized ones,
and which were drawn when was not logged.

## Caveats

- **Three runs an arm,** with no significance test. One wrong item fails a trip run, so browserd's r1 and Claude in
  Chrome's r3 are thin evidence against either arm; Playwright's r2, 10 items, is the one large loss.
- **Windows opened minimized, unlike the bench.** In drawn1 (above) that slowed devtools' and Playwright's screenshots
  and clicks, but full1's transcripts show far less of it. The time gaps stand as measured, and devtools' and
  Playwright's may be overstated by up to 8.1 and 2.5 minutes a run. Claude in Chrome was not timed. Cost is less
  exposed than time.
- **Shared machine and account.** The three tasks ran at once for hours, so runs competed for CPU and network, and how
  much varied: capex ended at 15:45, Claude in Chrome's parks started at 18:18, and trip ran until 23:12.
- **What the grades can't see.** capex's and parks' graders read exports: they do not judge looks, and no export shows a
  capex chart is linked. `pdftoppm` is missing here, so capex's runs have no slide pictures, and no one looked at those
  decks. Both tasks have all arms at 100%, so they may simply be too easy to separate them on correctness.
- **"By hand" is checked on trip only.** The prompts ask for work by hand with no scripts. All four arms read pages with
  scripts, and Playwright's code also clicked and typed. Trip's rubric has a `by_hand` item for how the Doc was written,
  which no run lost; capex's and parks' graders can't tell.
- **The judge is one Opus run a Doc.** Its folder and request hide the arm, but `seen.txt` can show it
  (`README.md`). Looks run from 6 to 8, with arm means of 7.3 to 7.7, too close to rank the arms. Fares
  and restaurants are live, so runs did not face identical pages.

## Calibration runs (`longer-*`)

Before the batch, 2026-10-05 from 01:26 to 11:24, each task was sized to about three times the old length on browserd
(means in [the loop](#findings-the-overnight-loop-browserd-against-playwright-mcp-on-the-long-tasks): trip 12.9 minutes, capex 3.7), with a prompt about as long as the original trip's. One
run per version through `compare.py`, on the `experiments` profile, alternating with the loop's runs through a lock.
browserd's server moved through the loop's commits until 05:03 and stayed on 50e461f after, so the later runs share
full1's code. The tasks then landed as b40a4d8 and e5c8b16.

| version | arm | score | min | $ | API turns | tool calls | tool errors | cache-read | output |
|---|---|---|---|---|---|---|---|---|---|
| capex v2: 7 companies, 4 values, one pivot chart | browserd | 69/69 | 9.1 | 2.14 | 80 | 81 | 1 | 5.96M | 36.1k |
| capex v3: 10 companies, a chart per company | browserd | 96/96 | 25.2 | 8.17 | 190 | 189 | 5 | 29.36M | 95.7k |
| capex v4: 10 companies, one pivot chart | browserd | 86/86 | 9.0 | 2.27 | 96 | 95 | 3 | 6.86M | 34.2k |
| capex v5 (kept): 10 companies, two pivot charts | browserd | 86/86 | 14.8 | 3.32 | 132 | 131 | 2 | 10.96M | 45.1k |
| capex v5 (kept) | Playwright | 86/86 | 17.0 | 7.96 | 196 | 799 | 21 | 27.90M | 87.7k |
| parks (kept) | browserd | 107/107 | 21.8 | 5.22 | 142 | 141 | 17 | 18.03M | 65.9k |
| parks (kept) | Playwright | 107/107 | 39.8 | 7.72 | 132 | 232 | 12 | 19.46M | 70.2k |
| trip v3: 8 cities, Sheet, linked chart, 13-slide deck | browserd | 38/39, polish 5/5, looks 6 | 34.5 | 8.44 | 164 | 169 | 11 | 29.28M | 115.9k |
| trip v3 | Playwright | 37/39, polish 5/5, looks 7 | 59.8 | 28.58 | 334 | 517 | 32 | 99.33M | 208.6k |
| trip v4: 8 cities, Google Doc, GSA rates, Yelp and Reddit | browserd | 60/61, polish 6/6, looks 8 | 40.8 | 7.90 | 172 | 174 | 9 | 27.00M | 121.6k |
| trip v4.1 (kept): 6 cities, 7+ spots each | browserd | 49/50, polish 6/6, looks 7 | 40.2 | 10.52 | 195 | 194 | 14 | 38.15M | 133.5k |
| trip v4.1 (kept) | Playwright | 42/50, polish 6/6, looks 7 | 66.4 | 16.29 | 236 | 398 | 15 | 55.51M | 149.3k |

- **capex** needed four tries. Seven companies were too short (2.5 times). A chart on every company slide overshot (6.8
  times): against v4, which differs by those ten charts and the prompt's wording of them, it took 94 more calls, about 9
  a chart. One pivot chart was short again (2.4 times), so v5 has two, at 4.0 times, and it was kept.
- **trip** v3 kept the deck and took 2.7 times. All three of its misses across both arms were fares the agent saw on
  Google Flights mid-run that neither of the judge's snapshots held, so the rubric now takes a Google Flights list
  `seen.txt` shows the agent reading; those runs were not judged again. Then the task was redesigned on request: a
  Google Doc in place of the Sheet and deck, GSA per diems, and Yelp and Reddit research. v4 had eight cities (40.8
  minutes); v4.1 has six cities with 7+ spots each and took 40.2 minutes, 3.1 times. It was kept.
- **parks** is new and needed one try, 21.8 minutes.

With the prompts unchanged but for the profile's name, the kept versions make a fourth run of two arms next to full1:

| task | arm | min, calibration | min, full1 mean | $, calibration | $, full1 mean | calls, calibration | calls, full1 mean |
|---|---|---|---|---|---|---|---|
| capex | browserd | 14.8 | 10.3 | 3.32 | 2.52 | 131 | 94 |
| capex | Playwright | 17.0 | 12.6 | 7.96 | 3.46 | 799 | 216 |
| parks | browserd | 21.8 | 21.2 | 5.22 | 4.43 | 141 | 128 |
| parks | Playwright | 39.8 | 27.5 | 7.72 | 4.50 | 232 | 177 |
| trip | browserd | 40.2 | 32.7 | 10.52 | 7.65 | 194 | 146 |
| trip | Playwright | 66.4 | 65.1 | 16.29 | 14.05 | 398 | 303 |

The Playwright capex row shows how far one run can mislead: 799 calls and $7.96, against 181 to 271 calls and $2.90 to
$3.79 in full1. The cost gaps quoted that day between Playwright and browserd (3.4 times on trip v3, 2.4 on capex and
1.5 on parks) came from these single runs and are wider on capex and parks than full1's means (1.38 and 1.01).

The v4.1 Playwright run lost eight items: four flight tables, wrong Yelp links on Denver, and Boston's spots, dinner and
sources to a Yelp block. The v4.1 browserd run lost denver_backing, a Reddit comment that does not name the pick. The v4
browserd run lost boston_dinner: the run had only a Google snippet for its rating, and the judge met Yelp's captcha when
it checked. That run's `verdict.json` lists one more passed item than the 60/61 `result.json` counts; the table keeps
`result.json`'s.

**Options weighed.** Costed for the existing tasks: more cities, a dinner near the hotel, a Sheet with a linked chart,
restaurant photos and an itinerary slide on trip; EDGAR search, more companies, a third year and pivot tables on capex.
Left out: a second weekend, airport transit times, 10-Q figures and cloud segment revenue; a Gmail draft or Calendar
hold was rejected for writing to a real account. For the third task, scouts tried Google My Maps (chosen, for map
canvas, place search and layer state, graded from KML), Google Docs (runner-up, and later trip's output), Google
Calendar, a JupyterLite notebook and the Federal Student Aid Estimator. Forms, diagrams.net, Excalidraw, BeepBox, Sites,
Keep, Tasks and Gmail were rejected for no usable export, leaking state or being too shallow.

**Noted in browserd on that day, not rechecked since:** `pick` emptied studentaid.gov's State autocomplete instead of
choosing "(CA) CALIFORNIA"; color swatches and chart-type tiles have no names in snapshots, so `name:` cannot find them;
`wait_for "Update"` matched hidden text; and My Maps' route suggestions show only in screenshots.

## Data and reproduction

- **Runs:** `../browserd-long-tasks/` (the data folder beside the repo): `full1-capex/`,
  `full1-parks/`, `full1-trip/` (each `<arm>-r<n>/` holds `prompt.md`, `transcript.jsonl`, `result.json` and the
  recording; trip's `judging/` holds the verdicts), the set-aside folders, `full1.log`, `full1-*.log`, `longer-*/`
  with `longer-*.log`, and `drawn1/` (`<arm>-<condition>-r<n>.jsonl` beside `.windows.jsonl`) with `drawn1.log` and
  `drawn1-shown.log`.
- **Commands,** from the checkout the 9230 server runs, with `PYTHONUTF8=1`, `BROWSERD_LONG_TASKS_PROFILE=<lt profile>`
  and `BROWSERD_LONG_TASKS_CLAUDE` at Claude Code 2.1.289, one per task at a time:

      python experiments/2026-10-01-long-tasks/compare.py run full1-capex --task capex --k 3
      python experiments/2026-10-01-long-tasks/compare.py run full1-parks --task parks --k 3
      python experiments/2026-10-01-long-tasks/compare.py run full1-trip --k 3
      python experiments/2026-10-01-long-tasks/compare.py report <exp>

  drawn1, with `BROWSERD_LONG_TASKS_PROFILE=lt-capex`:

      python experiments/2026-10-01-long-tasks/drawn.py run drawn1 --arms playwright,devtools
      python experiments/2026-10-01-long-tasks/drawn.py run drawn1 --arms playwright,devtools --conditions shown --k 3
      python experiments/2026-10-01-long-tasks/drawn.py report drawn1
