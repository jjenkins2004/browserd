# What to change in browserd

Every idea the findings point to, with what it could save at most and how to test it. Nothing here is built or tested.
Savings come from replaying stored runs with the agents' actions held fixed, so treat them as ceilings. Cents and
seconds are a run, on Sonnet 5.6 / Opus 5.6.

## Cheaper runs

| | Change | At most, cents | How sure | Page |
|---|---|---|---|---|
| 1 | **Print page reads shorter:** five steps that say everything once, in a short form, and hide nothing. They take in the eleven rules found first | 3.1 / 5.0 | The size was counted three times. Whether agents then read more is unknown | the design is in [`first-look.md`](first-look.md), the rules one by one in [`page-reads.md`](page-reads.md) |
| 2 | **One look for one page state,** as a rule in the tool text (below) | 1.1 / 3.4 | Whether a 5.6 model follows it is unknown | [`the-habit.md`](the-habit.md) |
| 3 | **Half size when a picture's `scale` is left out,** and `scale: 1` for full | 0.7 to 1.0 / 1.4 to 1.9 | 40 full pictures looked at again at half size: half held everything the agent took. Presses off half and full pictures are refused equally often | [`pictures-and-thinking.md`](pictures-and-thinking.md) |
| 4 | **A words-only page read** for pages the agent reads and does not press: the main part as plain lines, no uids, roles or addresses | 0.7 / 1.3 on top of 1 | Two studies came to it separately. On 85 pages it shows 93% of the graded facts in 398,000 characters, today's read 76% in 723,000 (checked). Whether agents pick it is unknown | [`claude-in-chrome.md`](claude-in-chrome.md), [`playwright.md`](playwright.md) |
| 5 | **A budget for broad searches:** 3,000 characters, five lines of a kind, rarest matches first. A plain stop at 20 lines is the simpler form | 0.4 / 0.65 on top of 1 | It hides something used in 20 and 14 of 114 runs | [`first-look.md`](first-look.md), [`claude-in-chrome.md`](claude-in-chrome.md) |
| 6 | **`tab_open` starts the session,** so `session_start` is no request of its own | 0.24 / 0.47 | Likely | [`fixed-costs.md`](fixed-costs.md) |
| 7 | **A shorter line beside each picture,** and the folder of saved files named once | 0.25 / 0.65 | High: no agent named a saved picture in 342 runs | [`pictures-and-thinking.md`](pictures-and-thinking.md) |
| 8 | **`fill` sets a slider** by arrow keys and says what it shows | 0.15 / 0.45, all from one task (6 and 17 there) | Seen in the runs: Opus dragged Walmart's price slider 3 or 4 times in every run and never hit 80 dollars | [`playwright.md`](playwright.md) |
| 9 | **Say nothing twice; no `session` argument on calls that name a tab** | 0.2 / 0.4 | Likely | [`fixed-costs.md`](fixed-costs.md) |
| 10 | **Cut about 900 tokens of tool text** nobody follows or needs | 0.08 / 0.13 here, but 0.4 to 2.6 in an everyday session | Price shown, harm unknown | [`fixed-costs.md`](fixed-costs.md) |

**Together:** with the eleven rules in place of the five steps, 1 and 2 give about 12.1 / 23.8 cents, and with 4 about
11.5 / 23, against 15.6 / 31.0 now. The five steps should take off a little more; all of them together were not priced.
3 is the way to get part of 2 without asking the model for anything, not something to add to it.

**Against the other tools,** on the fair tasks and with the owner's instructions taken out
([`where-the-cost-went.md`](where-the-cost-went.md)), from replay only:

| Cents a run | browserd now | with change 1 | Playwright MCP | Claude in Chrome |
|---|---|---|---|---|
| Sonnet 5.6, 32 tasks | 14.5 | 11.5 | 14.1 | 14.2 |
| Opus 5.6, 27 tasks | 25.6 | 21.2 | 27.2 | 27.1 |
| Haiku 5.5, 33 tasks | 1.12 | 0.91 | 1.68 | 1.33 |

## Faster runs

| | Change | At most, seconds | How sure |
|---|---|---|---|
| 11 | **Start a tab's helper process while its page loads,** not after | 1.25 / 1.47 | The cause is shown: 0.72 s a tab, most of the gap of about 1 s to Playwright MCP |
| 12 | **One scroll per step on lists that grow,** said in the tool text | 0.9 / 1.4, all from one task | Likely: the agent's own script scrolls again while Google Maps redraws, and the next rows never come |
| 13 | **`expect` with `gone` passes** when the text was seen earlier and is not there | 0.4 / 0.7 | Shown: true in 11 of its 12 failures |
| 14 | **Do not wait for one-time animations over 1 s** | 0.6 / 0.4 | Likely, by replaying the wait on every stored step |
| 15 | **Give up on a click after 2 s,** not 5 | 0.35 / 0.47 | Shown: no click by uid that worked needed 2 s |
| 16 | **Several pages in one `tab_open`** | 0.7 / 1.2, partly the same as 11 | That agents would use it is a guess |

The causes are in [`loose-ends.md`](loose-ends.md) and [`time-and-waits.md`](time-and-waits.md).

## More passes, mostly on Haiku 5.5

| | Change | Of browserd's 18 failures |
|---|---|---|
| 17 | **Say a downloaded file's size** | 3 |
| 18 | **Finish the last cell of a typed table,** or say it is still open | 2, and half of a third |
| 19 | **A search with no match names the dialog over the page** or its heading | 1, likely |
| 20 | **`pick` must not press Escape** when no list is open: it opened "Discard unsaved changes?" in Google Calendar without saying so | 0, but it can lose what was typed |

## The order

1 first: it helps all three models and nobody has to obey anything. 3, 7, 17, 18 and 20 are small and safe. 2 costs one
paragraph and one test. 4 is the largest idea that is new, and needs a test of whether agents choose it. 11 and 13 to 15
are the speed fixes with a known cause. Each goes on its own branch and is tested alone.

## The rule to test first

One paragraph for `STEPS_HELP` in `browser/tools.py`, after "Waiting is built in", about 190 tokens. It costs at most
0.09 / 0.18 cents a run.

> One look is enough for one state of the page. End a queue, or tab_open's steps, with take_snapshot or with
> take_screenshot, not with both: they show the same page, so you pay for it twice, and the second seldom adds anything.
> take_snapshot for words, values, what is ticked and the uids to act on: it covers the whole page, where a picture
> holds only the part on screen. take_screenshot for what only a picture shows: a canvas, a map, a slide, a sheet's
> cells, layout, colour. If the look you took leaves a question open, take the other in the next queue.

Before testing, add scripts to it. It names only two of the three looks, and 13 to 14% of the pictures that come with
text come with a script's text, not a snapshot's ([`habit-switch.md`](habit-switch.md)).

**The test:** 8 tasks, 3 runs each, Sonnet 5.6, on this text only, against the stored runs of 2026-12-26. About 4.30
dollars at list price and 18 minutes one run at a time. Tasks: `shop-filter-04`, `maps-places-02`, `web-app-records-05`,
`travel-search-07`, `long-forms-01`, `job-apply-08`, `job-apply-07`, `research-lookup-01`. In three of them a look
caught a mistake.

| "Both ways" in `../looks.py`, a run on these tasks, now 4.17 | Means |
|---|---|
| 2.1 or fewer, all 24 passed, less than 1.1 more requests | Words fix it. Then the same on Opus 5.6 |
| 3.1 or more | Words do not fix it. Go to half-size pictures |
| Between | Compare the first and second half of the runs: advice fades within a run on the 5.6 models |

Count looks first. Cents cannot settle it: 24 runs against 24 show only a gap of 1.7 cents or more.

## Do words in a tool description work?

- **Ours have moved agents before** (Sonnet 5.5). Eight words, "with find for only the lines that matter", raised
  searches from 22% to 40% of page reads. The characters read did not fall.
- **Ours have also been ignored.** "expect after a step whose result matters" was followed after 0 to 5% of ordinary
  actions. "scale 0.5 costs a quarter of the tokens" held on Sonnet 5.5 and fades during a run on the 5.6 models, from
  60% to 42% of pictures on Opus.
- **Words work best when they name the step to use at the place where the agent chooses one.** They do little when they
  ask it to hold back.
- **Outside evidence is thin.** Anthropic's "keep each tool output small" text for Opus 5.6 cut cost by 10 to 33% on
  document and research tasks, from the system prompt, with slightly lower scores on web research ([its
  guide](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-6)). No
  published test of such text in a tool description was found.
- **A reminder in the reply beats one in the prompt:** 15% less time against 8% for Anthropic's note about slow
  commands.
- browserd sends no MCP `instructions`, a text Claude Code shows the model before the tools load.

## How other tools deal with looking

| Tool | After an action it returns | Steers toward |
|---|---|---|
| Playwright MCP 0.0.82 | a link to a file | text: "this is better than screenshot" |
| Playwright MCP 0.0.87 | what changed, when that is little | text |
| chrome-devtools-mcp 1.9.0 | nothing, unless asked | text |
| agent-browser | nothing, or with a flag the changes or "unchanged" | text, pictures only for what the page cannot say |
| browser-use | nothing | text, a small check by script |
| Stagehand | nothing | both, in its longer text |
| Claude in Chrome | nothing | pictures: its batch example ends in "screenshot" |

Page history kept as changes did as well as whole pages for a third of the tokens in one paper, on GPT-5.1
([paper](https://arxiv.org/abs/2604.01535)).

## Designs beyond the list

- **One look a queue, chosen by a fixed choice.** It ends double looks whatever the model wants. A real need costs one
  more request. No tool was found that does this.
- **After a click or typing, return what changed** instead of waiting to be asked for the page.
- **"Not again" is not enough:** the repeats are a different look at the same page, so answering "unchanged" would catch
  few of them.

## Rules for testing any of them

- One change at a time, on its own branch, on Sonnet 5.6 first.
- Stored runs are the "before". Do not run them again. Keep Claude Code's version the same as theirs, 2.1.352.
- `../looks.py <before> <after> --skip account-chores-04 listings-filter-07` prints looks, double looks and where the
  cents went.
- A saving counts only if the passes hold. The benchmark is at its ceiling on passes for Sonnet and Opus, so read any
  failed run.
