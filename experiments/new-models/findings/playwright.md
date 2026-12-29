# What Playwright MCP does cheaper than browserd, and what browserd can take from it

Playwright is cheaper where its agents take a page's words, or a few fields, with a small script, while browserd's
agents take a whole page read. On the same pages both ways hold the answer equally often, and the script costs about 40%
less on Sonnet. Sending several calls in one request is not the reason: one browserd queue already does that, and
browserd works on several sites at once more often than Playwright does.

Words used here. **Whole read**: browserd's `take_snapshot` with no option, cut at 10,000 characters. **Find**: the same
with a search pattern. **Look**: a page read, a script that only reads, or a picture. **Id**: the element number a read
gives, used to click. **Fact**: a number or name that at least half of the passing answers to a task hold. Cents are
list price for one run. Brackets are 95% ranges, from drawing the tasks again.

## What browserd can take from this

| Idea | Worth at most, a run | How sure | Smallest test |
|---|---|---|---|
| **A words-only page read**: the page's text in order, no ids, roles or addresses, cut at 6,000 characters. A named option or step beside `take_snapshot`, for pages the agent reads and does not click | Sonnet 0.75 cents (0.48 to 1.06), Opus 1.01 (0.65 to 1.40), and about 0.3 s from fewer second looks. Doing it for finds too could add 0.85 and 1.5 | That the words hold as many facts: **shown** by replay. That agents would choose it: **guess** | Sonnet, 8 fact-finding tasks x 3 runs. Keep it if those tasks get 1.5 cents cheaper and all 24 pass |
| **`fill` on a slider**: press arrow keys until the slider shows the value asked for, then say what it shows | On a price-slider task: Sonnet 6 cents and 3 requests, Opus 17 cents and 6 requests. Over all tasks 0.15 and 0.45 cents | The cost is **shown**, on one task. That the step removes it: **likely** | `shop-filter-04` on Opus, 3 runs |
| **One text look at a page state, not two**: Opus often puts a script and a page read of the same page in one queue | Opus 0.94 cents, more likely 0.3. Sonnet 0.06 | Count **shown**. 63 of 101 second looks added no fact and no id used later | Add "or a script" to the planned "one look, not two" sentence, and test both at once |
| **Let the first `tab_open` start the session** | One request: 0.24 cents on Sonnet, 0.47 on Opus ([`fixed-costs.md`](fixed-costs.md)), about 1.3 s | **Shown** that it is always a request of its own | Any 5 tasks x 3 runs, for time |
| More parallel work | Nothing worth building: under 0.05 cents | **Shown** | None |

The first idea overlaps with printing each read shorter (12-26 report, 2.5 and 3.8 cents). Do not add the two.

## What the runs show

### 1. Why Playwright was cheaper, task by task

38 tasks, 3 runs each. Playwright was cheaper on 21 with Sonnet and 17 with Opus. The table counts each task once, by
its main reason.

| Main reason | Sonnet: tasks, cents a run over all 38 | Opus | Examples |
|---|---|---|---|
| Page text by script or a narrower look, where browserd read wide | 10, 1.09 | 7, 1.72 | `catalog-to-draft-05`, `lead-research-09`, `research-lookup-01`, `grocery-cart-03` |
| Another route: the filter or the sort written into the address | 0 | 2, 0.67 | `shop-filter-04`, `job-search-12` |
| Fewer pictures | 4, 0.17 | 2, 0.24 | `maps-places-02`, `email-08` |
| browserd read the same page twice | 0 | 2, 0.33 | `price-compare-03`, `social-read-draft-05` |
| One script did all the acts, with no look between | 2, 0.12 | 1, 0.11 | `app-qa-01`, `long-forms-01` |
| browserd's Google Maps list stopped early and was tried again | 1, 0.03 | 1, 0.22 | `maps-places-01` |
| Level, or mixed | 4, 0.07 | 2, 0.02 | `research-lookup-07` (Sonnet), `lead-research-01` (Opus) |
| Several calls in one request | **0** | **0** | |
| **Sum** | **21, 1.49** | **17, 3.32** | |

- **The several-page script is not where the saving is (shown).** On the 10 Sonnet tasks in the first row both tools
  used the same number of requests, 9.1 and 9.4. browserd opens the pages side by side. The difference is text: 50,286
  characters a run against 29,789. On the 7 Opus tasks it is 6.0 requests against 4.9, and 47,551 characters against
  25,713.
- **Fewer requests** saved Playwright nothing on Sonnet in these tasks, and 0.19 of the 3.32 cents on Opus.
- **Part of the gap is luck in picking.** Tasks picked on one run and measured on the other two are 1.2 cents cheaper on
  Playwright, not 2.7 (Sonnet), and 5.3, not 7.4 (Opus). All 3 runs beat all 3 on 7 tasks (Sonnet) and 8 (Opus).
  `catalog-to-draft-05`, `lead-research-09` and `research-lookup-01` are on both lists.

**Where browserd was cheaper** (17 and 21 tasks, 1.67 and 4.58 cents a run over all 38):

- **Reads with no limit.** Playwright's page reads are not cut. LinkedIn's job search came back as 36,000 to 42,000
  characters, Google Calendar as 22,000 to 25,000. Text past the first 10,000 characters cost Playwright 1.84 cents a
  run on Sonnet and 3.75 on Opus, browserd 0.54 and 1.63.
- **Lines after every act and wait.** 1.26 cents a run on Sonnet and 2.82 on Opus, against 0.44 and 0.83. They hold an
  address and a link to a file the agent cannot open.
- **Forms by script.** In `job-apply-08` (12 cents dearer on Sonnet) scripts failed half way and the form was read again
  several times.

### 2. Several calls in one request

| A run | browserd Sonnet | Playwright Sonnet | browserd Opus | Playwright Opus |
|---|---|---|---|---|
| Requests that hold several calls | 1.12 | 4.66 | 1.36 | 4.89 |
| of Playwright's, those on one page only | | 93% | | 76% |
| **Requests that work on several tabs or pages** | **1.11** | 0.48 | **1.36** | 1.31 |
| A second site opened together with the first | 32 of 49 | 0 of 53 | 45 of 49 | 42 of 49 |

- **browserd's design does not stop it (shown).** Playwright's extra calls are "click, wait, look" on one page, which is
  one browserd queue. If "one tab per queue" held the models back, browserd would trail on work across tabs. It leads.
- **What sending two calls at once saved browserd:** 1.18 requests a run on Sonnet (0.31 cents, about 2.0 s) and 1.56 on
  Opus (0.83 cents, about 2.9 s).

**Requests browserd could still lose, at the very most:**

| | Sonnet: requests, cents, s | Opus |
|---|---|---|
| `session_start` alone | 1.0, 0.13, 1.3 | 1.0, 0.26, 1.4 |
| Acts the model could have put in the queue before (from 48 requests read on Sonnet; the Opus figure is scaled, a **guess**) | 1.0, 0.27, 1.3 | 0.7, 0.36, 1.0 |
| Only looking again | 1.0, 0.28, 1.4 | 0.5, 0.23, 0.6 |
| After a failed step | 0.6, 0.17, 0.9 | 0.5, 0.26, 0.7 |
| Another tab or site that was free to go along | 0.2, 0.05, 0.3 | 0.1, 0.04, 0.1 |
| **Sum** | **3.8 of 9.1, 0.9, 5.2** | **2.8 of 7.4, 1.2, 3.8** |

Seconds are 1.33 a request; another fit gives 0.5 to 0.9, so they may be half of this. Requests are worth little next to
text.

### 3. A script against a page read, same page and same task

Pages both tools opened by address, where browserd looked by whole read or find and Playwright by script:

| | Characters | Facts in it | Further looks | Cents, later looks in |
|---|---|---|---|---|
| Sonnet, 37 pages: browserd / Playwright | 8,466 / 5,352 | 63% / 62% | 0.49 / 0.27 | 2.49 / 1.49 |
| Opus, 28 pages | 8,663 / 5,447 | 66% / 66% | 0.49 / 0.26 | 5.31 / 3.66 |

The gap is 1.01 cents a page on Sonnet (0.70 to 1.30, **shown**) and 1.65 on Opus (-0.29 to 2.93, **likely**).

| Example, Sonnet (browserd / Playwright) | Characters | Facts | Cents |
|---|---|---|---|
| Yellow Pages results, rows of fields | 10,851 / 5,280 | 52% / 98% | 3.14 / 1.17 |
| Reed job list, rows | 11,017 / 6,023 | 15% / 99% | 2.84 / 1.25 |
| LinkedIn company page, the page's words | 10,369 / 3,279 | 83% / 42% | 2.26 / 0.74 |
| GitHub search, words | 10,622 / 2,354 | 90% / 33% | 2.28 / 0.52 |
| Hugging Face models, rows | 11,796 / 12,443 | 100% / 92% | 2.59 / 3.22 |

- **A script is the cheaper look** for lists with repeating rows and for pages where a few lines are the answer. It
  gains nothing where the whole text is wanted, and it cannot replace a read whose ids are used next: 64% of browserd's
  whole reads gave an id or address to a later step, on both models.
- **It does not fail more often.** Read scripts came back empty in about 4% of Playwright's first looks. 24% were
  followed by another look, against 29% of browserd's whole reads.
- **Why Sonnet 5.6 gave scripts up as a first look.** It gave up one kind:

| First look at a page opened by address | browserd 5.5 to 5.6 | Playwright 5.5 to 5.6 |
|---|---|---|
| Script that returns the page's words | 17% to 1% (-27 to -7 points) | 27% to 14% (-22 to -4) |
| Script that returns rows of fields | 16% to 10% (not proven) | 34% to 35% |
| Whole read | 34% to 48% | 14% to 30% |

- To get a page's words the new Sonnet now uses the tool's own read, on both tools, so browserd's wording is not the
  cause (**shown** that it is both, **likely** that this is why). Opus and Haiku still write word scripts for 14% and
  23% of first looks. So a words read should be a read the tool offers by name; a hint to write scripts would do less
  (**guess**).
- **Replay of the idea.** 0.84 whole reads a run on Sonnet and 0.72 on Opus gave no id or address to any later step.
  Those are the reads priced in the table at the top. On 139 first whole reads (Sonnet) the words of the same page, cut
  at 6,000, held 73% of the facts against 74%, in 3,813 characters instead of 8,877. On Opus 66% against 68%, in 3,546
  instead of 8,738.

### 4. What not to copy

- **No built-in wait.** Playwright's agents ask for about 10 s of waits a run and sleep inside scripts that take about
  20 s. browserd's own wait costs 6 s. A look sent beside a wait comes back before the wait ends.
- **Acting by script.** 11% of such scripts failed on Sonnet and 8% on Opus, some after 30 s. `app-qa-01` cost 3 cents
  less but took 60 s against 22 s on Sonnet.
- **Reads without a limit, links instead of a result, and sending the script back.** The script and page lines repeated
  in each script reply cost 0.47 cents a run on Sonnet and 0.99 on Opus.
- **On Haiku it is dearer, 2.09 cents against 1.26:** 19.6 requests against 14.7, 82% of the selectors Haiku wrote
  itself failed, and 51 requests in 7 runs passed the 100,000-token mark where Haiku costs five times as much. browserd
  never passed it.

## What did not hold up

- **"Playwright caught up by a kind of batching browserd lacks."** It caught up to what a queue does.
- **"One script over several tabs is the trick."** The number of pages is not the saving, the text per page is.
- **"browserd's reads are smaller than Playwright's" (0.73 of the tokens).** True of page read against page read.
  Playwright's agents mostly used scripts on these pages.
- **"Playwright's agents read 2.36 cents more by script."** 0.47 of it is the script sent back to them.
- **Cutting browserd's script replies at 10,000 characters** would save 0.82 cents on Opus, but 4 of the 19 long replies
  held a fact found nowhere else.

## Still open

- Whether agents would pick a words read by themselves, and whether they would then ask for ids in a second look.
- Whether arrow keys would hit the asked price on browserd. One point of a drag is worth more than a dollar there, so
  all 11 drags that moved the filter landed on $78 or $81, never $80. All 3 Opus runs tried again; one kept $81 and two
  wrote the price into the address. One of Playwright's Sonnet scripts pressed the arrow key until the price was right.
- Facts are matched by script, so the shares compare the two ways and are not exact. I read the median run of each side
  for all but one of the 38 cases where Playwright was cheaper, and for 20 of the 38 where browserd was. The main reason
  per task is my judgement, the cents are counted.

## Where the numbers come from

- Runs: browserd `2026-12-26_00-59-18_ec9178d` (Sonnet 5.6), `2026-12-26_07-17-13_ec9178d` (Opus 5.6),
  `2026-12-26_04-10-08_ec9178d` (Haiku 5.5); Playwright MCP 0.0.82 `2026-12-26_01-41-50`, `2026-12-26_08-04-42`,
  `2026-12-26_04-56-44`; Sonnet 5.5 `2026-12-24_19-35-03_86adc34` and `2026-12-24_21-17-54`. `account-chores-04` and
  `listings-filter-07` are left out, and so are two Playwright runs on Opus made after 12-26.
- Scripts in `analysis-2026-12-29/playwright/` of the data folder: `extract.py` first, then `groups.py` (part 1),
  `twice.py` and `second.py` (double looks), `slider.py`, `parallel.py` and `saved.py` (part 2), `samepage.py`,
  `firstkind.py`, `scripts.py`, `words.py`, `wordsfacts.py`, `caps.py` and `ranges.py` (part 3), `losses.py` and
  `blind.py` (part 4).
- Waits, seconds a request and the kinds of request on Sonnet come from the earlier `time` and `playwright-why`
  findings.
