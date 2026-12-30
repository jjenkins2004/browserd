# What turns the double look on and off

Nothing switched it off: the earlier "9% in everyday sessions against 81% in the benchmark" counted only `take_snapshot`
as text. With scripts counted too, Opus 5.6 paired its pictures with text in 97% of everyday requests and 95% of
benchmark ones. What does change is whether it takes a picture at all: 82% of its benchmark requests, 6% of its everyday
ones (18% with two helpers told to save pictures). Just under half of that gap goes with the kind of page and with
acting on it. The rest goes with the everyday setting, and the stored runs cannot say which part of the setting.

Words: a **request** is everything one reply of the model asked browserd for. A **pair** is a request with a picture and
text of the page. **Script** is `evaluate_script`; 8 to 9 in 10 of Opus 5.6's read the page's text. The **setting** is
everything around the task: Claude Code's prompt, its other tools, effort, the owner's instructions, the length of the
session. Everyday sessions were counted by shape only.

## What browserd can take from this

Cents a run, Sonnet 5.6 / Opus 5.6, at `double-look`'s price for a pair's picture (0.46 / 0.83). The rows overlap, so do
not add them.

| Idea | Worth at most | How sure | Smallest test |
|---|---|---|---|
| A "one look" rule must say that a script that reads the page is a look too. The present draft names only `take_snapshot` and `take_screenshot` | 0.24 / 0.51 | **Shown** that 13% and 14% of picture requests pair with a script alone. **Guess** that a rule moves it | Add the words to the draft's own test run, and count scripts as text in it |
| Aim the rule at the moment after an action, on apps, shops and maps. That is where the pairs are | 0.92 / 2.34, against 0.49 / 1.12 for pairs with no action | **Shown** where they sit. Some of these pictures are needed, after presses by pixels for one | The same run, split by acting or not |
| Leave pages of plain text alone. The models mostly skip the picture there already | 0.05 / 0.11 left to win | **Shown** | None needed |
| Find the part of the setting that stops pictures, and see if browserd's text can do the same | 1.40 / 3.46, every picture beside text | **Likely** that such a part exists on Opus. Which one is a **guess** | The 8 runs under "The test" |
| Run the benchmark once in the everyday setting before trusting its cost for daily use | No cents. It says whether the cost we are fixing is the cost people pay | **Likely** useful | The same 8 runs |

The everyday setting is not a saving to copy as it stands. Opus 5.6 took few pictures there but got back about 18,200
characters a request, against about 7,300 in the benchmark, because it opened 3.2 pages at a time instead of 1.7.

## What the runs show

### The 9% was a counting gap (shown)

The everyday sample is every session since the 5.6 models came out: 16 sessions of Opus 5.6 (8 main agents, 8 subagents,
two of them this morning's research agents), 192 requests. No everyday session of Sonnet 5.6 used browserd.

| Of requests with a picture | with a snapshot | with a snapshot or a script |
|---|---|---|
| Opus 5.6, benchmark (502) | 81% | 95% |
| Opus 5.6, everyday (35) | 9% | 97% |
| Sonnet 5.6, benchmark (454) | 64% | 77% |
| Sonnet 5.5, benchmark (294) | 5% | 14% |
| Sonnet 5.5, everyday (816) | 12% | 25% |

- 26 of the 35 everyday requests come from two helpers that saved a picture of every state. 54 of their 57 pictures were
  full-page ones, which browserd saves to a file and does not show the model. Leave those two out and 9 of 163 requests
  held a picture, 8 of them with text.
- The Sonnet 5.5 rows still say "the model, not Claude Code": 25% on a nearly new Claude Code, far below Sonnet 5.6's
  77%.

### Switch 1: the kind of page, and acting on it (shown that they go together, likely the cause)

Share of requests with a picture, in the benchmark. Page kinds are by address.

| | Opus 5.6: opens a page | Opus 5.6: acts | Sonnet 5.6: opens | Sonnet 5.6: acts |
|---|---|---|---|---|
| App, map or chart | 96% (24) | 100% (125) | 66% (44) | 85% (133) |
| Shop, travel or listing | 93% (43) | 97% (117) | 58% (74) | 84% (131) |
| Document, code or forum | 20% (35) | 77% (48) | 9% (54) | 41% (46) |

- **Both count.** Acting raises it on every kind of page, and apps and shops are high before any action.
- **It is not browserd's doing.** In the 7 tasks that mostly read (at most a fifth of Opus's requests act), pictures are
  rarer than in the rest on all three tools and all four models. Opus 5.6: browserd 30% against 74%, Playwright 2%
  against 29%, Claude in Chrome 54% against 71%. Sonnet 5.6: 8% against 55%, 1% against 21%, 43% against 62%. (These
  count requests that only start a session too, so they sit a little lower than the table.)
- **Tasks with no pairs.** Opus 5.6: `research-lookup-07`, `summarize-media-04`. Sonnet 5.6: `summarize-media-04`,
  `lead-research-01`, `lead-research-09`, `research-lookup-12`, `coursework-07`, `social-read-draft-04`. They share
  pages of text or plain lists, a question to answer, and few or no presses.
- **Tasks where Opus 5.6 paired every time:** `calendar-02`, `dashboards-02`, `docs-sheets-05`, `email-03`,
  `maps-places-02`, `price-compare-07`, `social-read-draft-04`, `web-app-records-06`. Mostly apps, maps and shops,
  mostly acting.

Everyday work is mostly the quiet kind: 12 of 163 requests acted (370 of 613 in the benchmark), and most pages were
documents or search results.

### Switch 2: something in the everyday setting (shown that it is there, not which part)

Give each everyday request the picture rate the benchmark has for the same kind of page and act:

| | Benchmark, all requests | Expected on the everyday mix | Everyday, seen | Left over |
|---|---|---|---|---|
| Opus 5.6 | 82% | 48% (30 to 64) | 6% (1 to 12) | 24 to 60 points |

(95% ranges, from redrawing tasks and sessions.) So page and act explain about 34 of the 76 points. The rest cannot be
luck in the draw, though it rests on 14 sessions. Where the two overlap: document pages just opened, 20% in the
benchmark and 4% everyday (2 of 56); shops and apps just opened, 94% and 0 of 9; acting, 93% and 4 of 12.

What goes with it is reading by script: 93% of everyday requests that open a page use one, against 42% in the benchmark.

| Suspect | What the data says | Verdict |
|---|---|---|
| Effort | All but one session ran at `xhigh`, the benchmark very probably at `medium`. The one at `medium`: 18 requests, no picture, 15 with a script | **Likely** not the switch, on one session |
| Main agent or subagent | Page openings with a picture: 0 of 58 and 4 of 63 | **Shown** not the switch |
| Length of the run | None in the first three requests of any session (0 of 31), 4 of 90 later | **Shown** not the length of the browsing |
| Tokens already in the session | Everyday browsing began at 71,000 to 291,000 tokens. Benchmark runs begin at about 13,000, and 7 of 114 ever passed 71,000 | Open |
| Several pages at once | In Opus's reading tasks a picture came with 18 of 29 openings of one page and 1 of 15 of two or more. But everyday openings of one page had 0 of 30 | A part at most, **guess** |
| Owner's instructions | They say nothing on how to look | **Likely** not the switch |
| Prompt and tools | Benchmark: one added line ("You are an agent for browser automation ...") and no other tools. Everyday: a coding agent with all its tools | Open, my first **guess** |
| browserd's older text | See below | **Likely** not the switch |

### The older browserd text

Everyday sessions used the installed browserd 1.1.2. Only the `steps` description differs from ec9178d. Every sentence
about pictures is the same in both, word for word:

- "end the queue with take_snapshot, and use its uids in the next queue"
- "and end the queue with take_screenshot to see what they did"
- "take_screenshot with scale 0.5 costs a quarter of the tokens: use it to see what is where"

What differs about looking:

| Only in 1.1.2 | Only in ec9178d |
|---|---|
| "fill, click and the other steps report success once they act, not once the page takes it: use expect after one whose result matters" | "So what you read next shows its result: add nothing to wait for it. To check a step did what you meant, expect what it should have done, or read take_snapshot." |
| `wait` "for a page still at work" | "An editor may change text as it is typed ...: read it back" |
| | "evaluate_script when it is more efficient, like reading a whole list or table at once" |

- The new text invites one more text look. It says nothing new about pictures, and pictures are what changed.
- It is also the new text that recommends scripts, yet scripts are far more common under the old one. That is the wrong
  way round for the text to be the cause.
- The benchmark batch a1e8839 has the installed text word for word. Sonnet 5.5 took a picture in 30% of requests on it
  and 33% on today's text, and paired 6% and 5%.
- **The evidence is weak on one point:** Sonnet 5.5 never had the habit, and no 5.6 model has run the benchmark on the
  old text.

### The test

**Opus 5.6, browserd ec9178d, 8 tasks once each, in the everyday setting:** Claude Code's own prompt and tools, `xhigh`,
no added line. About $2.65 at the stored runs' cost, more at `xhigh`. Rerun nothing else.

| Tasks | Pictures in the stored runs | If the setting is the switch | If only page and act matter |
|---|---|---|---|
| `maps-places-02`, `web-app-records-06`, `shop-filter-04`, `price-compare-07` | 105 of 107 requests | under half | above 90% |
| `research-lookup-12`, `lead-research-01`, `social-read-draft-05`, `job-search-06` | 15 of 31 | near none | about half |

If pictures fall, put back one thing at a time, 8 runs each: effort first, then prompt and tools. Only then try the old
text.

**Best candidate:** page and act are one switch (about 90% sure, my judgment) and cover just under half of the gap. For
the rest, Claude Code's full prompt with its tools (about 50% sure).

## What did not hold up

- "Opus 5.6 did not pair in everyday sessions." It did. Text came by script.
- "Something switches the double look off, and that may be the fix." The pair never went away. Pictures did, mostly
  where there was little to see or press.
- "Opus 5.5 does not pair either" is weaker than it looked. In everyday requests that showed it a picture, about 20% had
  a snapshot too, but about 44% a snapshot or a script. Some of those scripts act instead of read.

## Still open

- Which part of the setting stops the pictures, and whether it does so on apps and shops. Everyday sessions hold only 12
  requests that act.
- Whether fewer pictures would cost passes. Everyday sessions have no grade.
- Sonnet 5.6 in everyday use: no session yet.

## Where the numbers come from

Results: `2026-12-26_07-17-13_ec9178d`, `2026-12-26_00-59-18_ec9178d`, `2026-12-24_19-35-03_86adc34`,
`2026-12-24_16-22-39_a1e8839`, without `account-chores-04` and `listings-filter-07`. Scripts in
`analysis-2026-12-29/habit-switch/`: `extract.py`, `persession.py`, `images.py`, `flags.py` (everyday shapes),
`benchreq.py`, `bytask.py`, `split.py`, `acting.py`, `expect.py`, `more.py`, `tools.py`, `s55.py`, `where_money.py`.
