# Where the extra cost went

On 2026-12-24 a run of the everyday benchmark on browserd cost 11.7 cents with Sonnet 5.5. On 2026-12-26, with Sonnet
5.6, it cost 15.6: 3.9 cents, or a third, more. browserd's tool text and replies were the same. The averages of the
other two tools did not rise: Playwright MCP went from 16.2 to 15.8 cents, Claude in Chrome from 17.3 to 14.5.

All figures are list prices, a run, over the 38 tasks that all three tools ran three times on both nights. "Agent" marks
a count that one analysis agent made and nobody repeated. Everything else was counted at least twice.

## The split

Every token is charged once: its write to the prompt cache and each later re-read. The parts add up to the total.

| browserd, Sonnet 5.5 to 5.6 | Cents |
|---|---|
| The text of more page states: 5.8 a run where it was 4.8 | +1.16 |
| More text at each of them: whole pages and broad searches where the old model used a small script or a narrow search | +1.04 |
| Pictures of more page states: 3.7 a run where it was 2.2 | +0.71 |
| The model's own output, nearly all of it thinking | +0.37 |
| Full-size pictures where the old model took half size | +0.32 |
| A first request written to the cache again, 0.22 of it because of a Claude Code plugin's line ([`fixed-costs.md`](fixed-costs.md)) | +0.26 |
| Everything else | +0.04 |
| **Total** | **+3.90** (95% range 2.7 to 5.2) |

By kind of token the same 3.90 is page text +2.20 (1.4 to 3.0), pictures +1.03 (0.6 to 1.5), output +0.37 (0.1 to 0.6),
first request +0.26 (0.1 to 0.4) and other +0.04.

- **Most of the extra looks are second ones.** A page state is a page between two acting steps. The agent looks at few
  more of them, 6.8 a run where it was 6.4 (0.1 fewer to 0.9 more), but at 2.7 of them both ways, as text and as a
  picture, where it was 0.6. Counting a script as an act makes that 7.8 and 7.6 states.
- **It is spread wide.** 32 of 38 tasks got dearer, the median one by 3.8 cents (agent).
- **It is not luck.** On the 76 runs that an earlier batch also held, two Sonnet 5.5 batches with this step list cost
  11.93 and 11.94 cents, and Sonnet 5.6 cost 15.56.
- **It is not the tokenizer or the prices.** 14 identical page reads came to 69,574 tokens on the old model and 69,555
  on the new (agent). A picture of a given size costs the same on both.
- **It is not browserd's code.** 34 lines differ between the two builds, nearly all in how a wait ends, and pages read
  at the same address were the same length (agent).

## The other two tools were hit too

| Change in cents a run | browserd | Playwright MCP | Claude in Chrome |
|---|---|---|---|
| Page text | +2.24 | +1.49 | -1.53 |
| Pictures | +0.85 | +0.37 | +1.89 |
| Re-reading the conversation on each request | +0.11 | -1.45 | -0.70 |
| First request | +0.24 | -0.56 | -1.81 |
| Output | +0.37 | +0.15 | -0.31 |
| Other | +0.09 | -0.39 | -0.35 |
| **Total** | **+3.90** | **-0.38** | **-2.81** |

(One agent's split, made the same way for all three tools, so browserd's rows differ a little from the first table.)

- **Playwright MCP** paid about 2 cents more for its looks as well. It got that back because the new model sends several
  calls in one request, so its requests fell from 16.0 to 10.0. browserd's queue already did that: 9.7 requests before,
  9.1 now.
- **Claude in Chrome's** agent also looks more: 1.15 cents more a run against browserd's 3.00 (agent). Two things hid
  it. The new model packs actions into batches, which removed 3,188 tokens of notes the tool adds to each call (1.28
  cents). And a change to the benchmark made its first request cheaper: until 2026-12-26 a line of its prompt named a
  new folder on every run, so the prompt cache missed. That is 1.7 to 1.8 of its 2.8 cents, and 0.6 for Playwright.
- What is left of Claude in Chrome's fall after that change is 0.9 to 1.1 cents on these 38 tasks. Its parts are large
  and mostly solid: less text and fewer own words against dearer pictures. On the fair tasks further down it is 1.6.

## Where the old lead went

browserd was 4.47 cents cheaper than Playwright MCP and is now 0.19 cheaper (agent):

| | Moved, cents |
|---|---|
| browserd's searches and part reads | 1.57 |
| Playwright re-reads its first prompt on fewer requests | 0.66 |
| browserd's pictures | 0.63 |
| Playwright's first request, after the benchmark change | 0.62 |
| 6 old Playwright runs that lost their cache, none now | 0.43 |
| browserd's whole reads (Playwright's rose nearly as much) | 0.32 |
| The rest | 0.05 |

One look is still cheaper on browserd than on Playwright, 1,761 tokens against 2,130 (agent). browserd's agents take
12.8 of them a run, Playwright's 8.3 (each read or picture counted).

## The three tools on the same fair tasks

A run that a tool was refused is cheap, and a page that breaks for one tool makes it dear, so those tasks are out for
all three tools. Every other failure stays in, with its cost.

| | Tasks | browserd | Playwright MCP | Claude in Chrome |
|---|---|---|---|---|
| Sonnet 5.5, cents | 32 | **11.7** | 16.2 | 17.6 |
| seconds | | **37** | 48 | 71 |
| Sonnet 5.6, cents | 32 | 15.1 | 15.0 | 14.2 |
| seconds | | **39** | 59 | 62 |
| Opus 5.6, cents | 27 | 26.6 | 28.7 | 27.1 |
| seconds | | **36** | 51 | 59 |
| Haiku 5.5, cents | 33 | **1.17** | 1.75 | 1.33 |
| seconds | | **44** | 56 | 51 |

Bold is better beyond luck (sign-flip test over tasks, p below 0.05) than both others, or for Haiku than Playwright. The
other gaps in cents are not proven either way: Claude in Chrome's lead on Sonnet 5.6 is 0.9 cents with a range from -0.7
to 2.4.

Left out: `shop-filter-07` (Claude in Chrome refuses amazon.com), `research-lookup-01` and, on Sonnet and Opus,
`research-lookup-07` (refused a second site and gave up), `price-compare-03` (Best Buy's page breaks for Playwright),
`docs-sheets-06` (the form's preview freezes under Claude in Chrome) and `account-chores-02` (it has no allowed way to
see the file). On Opus also `job-search-12`, `maps-places-02`, `price-compare-07`, `social-read-draft-05` and
`catalog-to-draft-05`, for a refused second site.

23 of the Opus runs, Claude in Chrome's 21 with a Google account and 2 of Playwright's, were made on 2026-12-29 beside
other work on the same computer, so their seconds are softer.

### One more thing that tilts it: the owner's own instructions

browserd's and Playwright's prompts of 2026-12-26 very likely held the computer owner's own standing instructions for
Claude Code, about 2,145 tokens, and Claude in Chrome's did not. The benchmark means to leave them out. The evidence:
the text written at the start of a run is 3,152 tokens on the first two and 1,007 on the third, where on 2026-12-24 all
three had about 3,000 to 3,100; its length fits those instructions; and one browserd run followed a rule that stands
only there. Taken out:

| Cents a run | browserd | Playwright MCP | Claude in Chrome |
|---|---|---|---|
| Sonnet 5.6, 32 tasks | 14.5 | 14.1 | 14.2 |
| Opus 5.6, 27 tasks | 25.6 | 27.2 | 27.1 |
| Haiku 5.5, 33 tasks | **1.12** | 1.68 | 1.33 |

So on Sonnet the three are level, and on Opus browserd's average is the lowest by 1.5 cents, which is not proven.
Whether those instructions also change how the agents browse is not known. [`fixed-costs.md`](fixed-costs.md) has the
details.

### Why browserd rose and Claude in Chrome fell, on the same 32 tasks

| Cents a run, Sonnet 5.5 to 5.6 | browserd | Playwright MCP | Claude in Chrome |
|---|---|---|---|
| Page text | +1.91 | +0.56 | -1.08 |
| Pictures and the line beside them | +0.94 | +0.35 | +2.07 |
| Thinking | +0.39 | +0.31 | +0.31 |
| Its own words and calls | -0.03 | -0.38 | -1.05 |
| Notes the tool adds to each call | -0.07 | -0.33 | -1.26 |
| First prompt, read again on each request | -0.01 | -0.67 | -0.60 |
| First prompt, written (the benchmark's setup change; for browserd mostly a Claude Code plugin's line, [`fixed-costs.md`](fixed-costs.md)) | +0.27 | -0.58 | -1.77 |
| Cache lost mid-run | +0.01 | -0.50 | -0.01 |
| **Total** | **+3.42** | **-1.24** | **-3.40** |
| from and to | 11.66 to 15.08 | 16.19 to 14.95 | 17.55 to 14.16 |

- **Claude in Chrome paid for the new habit too:** pictures and thinking cost it 2.4 cents more.
- **The new model halved its calls,** 24 to 12 a run, by packing actions into batches. That took away 2.9 cents of
  notes, own words and re-reading. browserd's calls were lists already (9.5 to 8.9), so it had nothing to win there.
- **It reads less page text now,** where browserd reads more: it can press from a picture, and browserd's agents mostly
  press by uid. How far that explains it is in [`claude-in-chrome.md`](claude-in-chrome.md).
- **The benchmark's setup change is about half of its fall.** The other 1.6 cents are the tool and the model.

## Where the numbers come from

Result folders in `<data folder>/results/`: `2026-12-24_19-35-03_86adc34`, `2026-12-24_21-17-54_playwright-mcp-0.0.82`,
`2026-12-24_23-27-47_claude-in-chrome-1.0.124`, and the nine of 2026-12-26. The split is `../looks.py`. The agents' own
scripts and longer notes are in `<data folder>/analysis-2026-12-26/` (`tokens-cost`) and `analysis-2026-12-29/`
(`ledger`, `skeptic`, `playwright-why`, `chrome-why`).
