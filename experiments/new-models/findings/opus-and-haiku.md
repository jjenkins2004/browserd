# What Opus 5.6 and Haiku 5.5 cost on browserd, and what would make it clearly the cheapest

On Opus, 38% of browserd's cost is page states looked at twice, as text and as a picture. By estimate, printing page
reads shorter would make browserd clearly cheaper than Playwright MCP. Adding one more change, one look instead of two,
would make it clearly cheaper than Claude in Chrome too. Haiku keeps the older model's habits and brings back browserd's
old lead. Five of its 15 failures here would very likely be cured by two small fixes.

- **Pair**: page text and a picture of the same page state in one reply. **Whole read**: `take_snapshot` with no option.
  **Search**: one with `find`, `under` or `after`; broad if over 5,000 characters.
- **Replay**: the stored runs priced again with one thing changed and the agent's actions kept as they were. It is an
  estimate, not a test. **Clear**: the 95% range, from drawing the tasks again, does not reach zero.

Costs are US cents a run at list price. Savings in cents are replays, passes come from reading the failed runs. Nothing
here has been tried in a new run.

Costs here include runs that Claude in Chrome was refused, which are cheap. On the tasks no tool was refused, browserd
is 0.5 cents cheaper than it on Opus, not 1.9 dearer ([`where-the-cost-went.md`](where-the-cost-went.md)).

## What browserd can take from this

| Idea | Worth at most a run | How sure | Smallest test |
|---|---|---|---|
| **B. Print page reads shorter** (the eleven rules of the 12-26 report) | Opus 4.1, Sonnet 2.5, Haiku 0.18 cents: 12 to 16% on every model | likely | the ten tasks that hold half the saving, 3 runs each, new side only: up to about $15 on Opus, $8 on Sonnet |
| **A. One look, not two** (words in the steps text) | Opus 3.3, Sonnet 1.1, Haiku 0 | the saving likely, that the models obey a guess | the same runs, with the rule added |
| **D. A picture beside text comes back at half size** (browserd does it, nothing to obey) | Opus 1.4, Sonnet 0.6; instead of A, not on top | likely | the same runs |
| **File size in the "downloaded" line** | 3 Haiku passes; spares Sonnet and Opus the extra steps they take to measure the file | likely, close to sure | `account-chores-02`, 3 Haiku runs |
| **Save the last cell of a typed table**, or say it is still open | 2 Haiku passes, and half of a third | likely, close to sure | `email-08` and `catalog-to-draft-05`, 6 Haiku runs |
| **A search with no match says what covers the page** (a pop-up, an error heading) | 1 Haiku pass | likely | `job-search-06`, 3 Haiku runs |
| **A step that scrolls a list to its end** and says how many items it holds | up to 2 Haiku passes; replaces scripts that take about 2.8 s a run on Sonnet and 2.2 on Opus | guess | `maps-places-01`, 3 runs a model |
| C. Cut a script's reply at 5,000 characters | Opus 0.6 (-0.1 to +1.5), Sonnet 0.05 | weak, see below | not worth one of its own |

**The order I would take:** B first, since it helps all three models and needs no obedience. Then A or D. Then the two
Haiku fixes, which cost almost nothing.

## What the runs show

### Opus: where browserd's 31.0 cents go (32 shared tasks; every token charged once, parts add up)

| Part | browserd | of it, in pairs | Playwright | Claude in Chrome |
|---|---|---|---|---|
| Whole reads | 6.24 | 3.64 | 3.20 | 3.42 |
| Broad searches | 4.38 | 2.13 | 1.76 | 0 |
| Narrow searches | 1.87 | 1.37 | 1.31 | 0.76 |
| Scripts that return over 5,000 characters | 2.79 | 0.94 | 7.15 | 0 |
| Other scripts | 0.88 | 0.55 | 1.94 | 0.23 |
| Pictures, with the line beside them | 3.88 | 3.27 | 2.08 | 8.98 |
| Thinking, as output and read again | 0.45 | | 0.38 | 0.44 |
| The model's own words and calls, both ways | 5.83 | | 5.73 | 8.05 |
| First prompt, written and re-read | 3.24 | | 4.11 | 4.31 |
| Replies of actions, tab lists | 1.11 | | 3.55 | 2.11 |
| Left over | 0.28 | | 0.94 | 0.77 |
| **Total** | **30.95** | **11.91** | **32.16** | **29.06** |

- **Wide reads (the first two lines) are 10.6 cents, a third of the run.** More than half of that sits in pairs, so
  "pairs" and "wide reads" overlap by 5.8 cents. Do not add them. Thinking is 1.5%. (shown)
- **The level totals hide clear differences.** Against Playwright, browserd pays more for whole reads (+3.1), searches
  (+3.2) and pictures (+1.8), and less for scripts (-5.4), action replies (-2.4) and the first prompt (-0.9). Against
  Claude in Chrome it pays 11.8 more for page text and 5.1 less for pictures. Each is clear. (shown)

### Which changes make browserd clearly the cheapest on Opus

| Set | Cost | Against Playwright (32.16) | Against Claude in Chrome (29.06) |
|---|---|---|---|
| Now | 30.95 | -1.2 (-5.2 to +2.6) | +1.9 (-1.7 to +6.1) |
| A alone | 27.7 | **-4.5** (-9.0 to -0.4) | -1.4 (-4.7 to +2.5) |
| B alone | 26.8 | **-5.3** (-9.5 to -1.6) | -2.2 (-5.4 to +1.9) |
| B and D | 25.5 | **-6.7** (-11.0 to -2.7) | -3.6 (-6.8 to +0.5) |
| **A and B** | **23.8** | **-8.4** (-13.1 to -4.3) | **-5.3** (-8.6 to -1.3) |

- Bold is clear. Against Playwright, B only needs 65% of its estimate to come true. Against Claude in Chrome, A and B
  together need 85%.
- One task blurs the last column: Claude in Chrome refuses the shop in `shop-filter-07`, fails it 3 of 3 and pays 3
  cents where the others pay about 50. Without it, B alone is clear: -3.7 (-6.0 to -1.3).
- On Sonnet the same holds: B alone gives 13.1 against 15.8 and 14.5, clear against Playwright only. A and B give 12.1,
  clear against both.

### Haiku: browserd 1.26 cents, Playwright 2.09, Claude in Chrome 1.39

**It shows what the old habits cost, not what a frugal agent costs.** Pairs are 1% of its cost. But it takes 12.2 looks
a run (Opus 8.0) and reads as much text as the others, 38,600 characters. At Sonnet's prices its tokens would cost 20.7
cents, more than Sonnet 5.6's own 15.6. Haiku is cheap because its tokens are. (shown)

**The lead over Playwright comes back whenever the agent has the old habits.** The same tokens at one price list,
without Haiku's price step:

| Tokens of | Playwright's cost over browserd's |
|---|---|
| Sonnet 5.5 (old habits) | 1.38 |
| Haiku 5.5 (old habits, new Claude Code) | 1.36 |
| Sonnet 5.6 (new habits) | 1.01 |

So the price list is not the reason; what the agents do is. What the 0.83 cent gap on Haiku is made of (all four are
clear, the rest adds up to 0.09):

| Part | Cents | Why |
|---|---|---|
| Haiku's price step (5 times the price once a prompt passes 100,000 tokens) | 0.31 | 7 long Playwright runs; browserd never got there. Wide range: 0.02 to 0.73 |
| Page text | 0.25 | 61,900 characters of tool text a run against 38,600 |
| Replies of actions | 0.09 | browserd answers an action in a line or two |
| First prompt | 0.09 | read again by 19.6 requests, not 14.7; part of it is how the benchmark starts runs |

**Where browserd's design wins:**

- **The 10,000-character cut on a page read.** 23% of Playwright's text lies past 10,000 characters in a single reply
  (longest 48,800). Cut there, its Haiku runs would cost 1.70, which closes 45% of the gap. (estimate)
- **The queue, when the agent does not batch by itself.** Both tools did the same work on Haiku, 26 and 25 acts and
  looks a run, but browserd fitted it into 5 fewer requests. (shown)
- **Short action replies and a cheaper first prompt.** Both are clear against Playwright on all three models. (shown)
- On the 5.6 models the second one is gone, because they batch on any tool. On browserd they fill the queue with more
  looks instead: 22 acts and looks a run on Sonnet against Playwright's 15. (shown)

### Haiku's failures, and what would have saved each

18 failed. Two are `account-chores-04`, never opened, and one is `listings-filter-07`, left out here (the 12-26 failure
report puts it down to the model's own script). I went back to the other 15:

| Runs | What went wrong | Smallest change | Passes |
|---|---|---|---|
| `account-chores-02` r1, r2, r3 | everything right but the file's size, which browserd never says | size in the "downloaded" line | 3 |
| `catalog-to-draft-05` r1, `email-08` r3 | the last cell was typed and never saved | finish or flag the open cell | 2 |
| `email-08` r2 | the same, and it left the rows out of its answer | the same, not enough alone | 0 |
| `job-search-06` r1 | two searches said "0 of 10" while a pop-up hid the list | say what covers the page | 1 (likely) |
| `maps-places-01` r1, r2 | one stopped while the list still grew, one scrolled the wrong box | a scroll-to-the-end step | up to 2 (guess) |
| `price-compare-07` r1, r3 | kept using a store pop-up the recording cannot answer | none; a benchmark gap | 0 |
| `collect-rows-03` r2, `job-apply-08` r3, `price-compare-03` r2, `travel-search-07` r2 | miscounts, a missed tie, a script that filtered a hotel out | none found (a row count would have said 17 too) | 0 |

That is 99 of 114 now, 104 very likely, 105 likely, 107 at best. Both named fixes held up: all 3 size runs got the
download line, had no size in it and gave none, and none of the 5 Haiku tables typed without a last line break was safe
by itself (2 were saved by a later key or click). Sonnet and Opus always ended the table with a line break or Enter.

### The three models on browserd (38 tasks)

| | Sonnet 5.6 | Opus 5.6 | Haiku 5.5 |
|---|---|---|---|
| Requests, looks a run | 9.1, 8.5 | 7.4, 8.0 | 14.7, 12.2 |
| Looks that are pairs | 32% | 54% | 3% |
| Characters of tool text | 38,001 | 39,447 | 38,568 |
| Whole reads and broad searches, share of cost | 39% | 32% | 29% |
| Scripts over 5,000 characters | 2% | 8% | 3% |
| Pictures | 12% | 14% | 4% |
| Thinking | 5% | 1.5% | 12% |
| Full-size pictures | 57% | 46% | 27% |

- **Same on all three:** the amount of text, and wide reads as the largest single part. That is why B helps all of them.
- **Different:** pairs, picture size and thinking. A and D do nothing for Haiku. The file size and last-cell fixes add
  passes only on Haiku.

### Cost per passed run, for someone on a $20 plan

Shared tasks. A grading fault (`job-apply-07`) is corrected for Playwright and Claude in Chrome. **The last two columns
are estimates from replays.**

| Model | browserd now | Playwright | Claude in Chrome | browserd with B and D | browserd with A and B |
|---|---|---|---|---|---|
| Haiku 5.5 | **1.45** | 2.48 | 1.80 | 1.18 (with the 5 passes) | 1.18 (with the 5 passes) |
| Sonnet 5.6 | 15.6 | 15.8 | 16.6 | 12.5 | 12.1 |
| Opus 5.6 | 31.0 | 32.2 | 34.9 | 25.5 | 23.8 |

At list price a dollar buys 69 passed browserd runs on Haiku, 6.4 on Sonnet and 3.2 on Opus; with B and D about 84, 8.0
and 3.9. Only Haiku's lead over Playwright is clear today. How a plan counts its own limits is not in these files, so
this is list price, not "runs per plan".

## What did not hold up

- **"Scripts that return a lot are a big saving."** They cost 2.8 cents on Opus, and browserd lets a script return
  40,000 characters where a page read stops at 10,000. But 22 of the 54 replies over 5,000 held something past the cut
  that the agent used, so a cut nets 0.6 and is not clear of zero. The waste is in lists dumped whole, such as 40,000
  and 28,700 characters of filter links in `shop-filter-07`.
- **"Haiku shows browserd with an agent that looks once."** Half true: no pairs, but more looks and as much text.
- **"Haiku's price list makes Playwright dear."** The price step is 37% of the gap. The rest is there at any price.
- **"The Maps failures were not browserd's doing"** (12-26). The models erred, but browserd has no step for scrolling a
  list, so each agent writes its own script: 38 in Opus's three `maps-places-01` runs.

## Still open

- Whether shorter reads make agents read more often (it decides B), and whether a 5.6 model follows "one look is enough"
  (it decides A). Only runs can tell.
- The Opus rows leave out six Google-account tasks, which Claude in Chrome had not run by 12-26.

## Where the numbers come from

- Result folders: browserd `2026-12-26_00-59-18_ec9178d` (Sonnet), `2026-12-26_07-17-13_ec9178d` (Opus),
  `2026-12-26_04-10-08_ec9178d` (Haiku), `2026-12-24_19-35-03_86adc34` (Sonnet 5.5), and the Playwright MCP and Claude
  in Chrome folders of the same two days. Only files from before 12-27. `account-chores-04` and `listings-filter-07` are
  left out.
- Scripts, in `analysis-2026-12-29/opus-and-haiku/` of the data folder: `split.py` and `table.py` (the cost split),
  `replay.py`, `versus.py` and `clear.py` (the changes), `haiku.py`, `beside.py`, `bigscripts.py`, `scrolls.py`,
  `checks3.py`.
- Built on `double-look`, `reading-cuts`, `browserd-failures` and `tokens-cost` in the same data folder. Tokens a
  character are fitted, about 0.4 to 0.6. Totals, picture sizes and request counts are exact.
