# What browserd costs before it shows a page, and what can be cut

About 2.8 of a Sonnet run's 15.6 cents, and 5.1 of an Opus run's 29.9, pay for what browserd adds around page text and
pictures: the tool list, `session_start`, ids, headings, file paths and notes. Four small changes would take off at most
0.6 / 1.2 cents and one request. browserd does not break the prompt cache, for the benchmark or for a real user. The
repeated first prompts of 12-26 came from a Claude Code plugin that is on in some runs and off in others.

Words used here. **Cents** are list price for one run, Sonnet 5.6 / Opus 5.6, 38 tasks x 3 runs. **Prompt cache**: text
Anthropic has seen in the last hour (5 minutes for a helper agent) is read again at a small part of the price of writing
it. **First prompt**: everything sent before the agent's first step. **Helper**: an agent started by another agent.
**Everyday sessions**: 560 of the owner's own sessions that used browserd since 12-10, counted by size and shape only.
Brackets are 95% ranges, from drawing the tasks again. Each claim is marked shown, likely or guess.

## What browserd can take from this

| | Idea | Worth at most, a benchmark run | In everyday sessions | How sure | Smallest test |
|---|---|---|---|---|---|
| 1 | **`tab_open` starts the session:** it takes `profile` and `label` in place of `session`, and its reply gives the session id. `session_start` stays for the other cases | 0.24 / 0.47 cents, 1 request, about 1.2 / 1.3 s | 0.7 cents a helper on Sonnet, 1.4 on Opus | The sum is shown. That agents use it: likely, 64 of Haiku's 114 runs already send `tab_open` beside `session_start`, with a made-up id that is refused | 3 tasks x 3 runs. The first request must hold the `tab_open` |
| 2 | **Say the folder of saved files once,** in the session's first reply. Each line then gives only the file's name | 0.17 / 0.35 | same kind | Shown that it is hardly ever used: no benchmark run could open one, and 1 of about 560 everyday sessions did | Unit tests |
| 3 | **No `session` argument on a call that names a tab.** The tab id already says whose it is | 0.12 / 0.19, about 85 output tokens | same kind | Count shown. 13 tokens each is an estimate. It gives up one guard against using another agent's tab | 3 tasks x 3 runs, refusals counted |
| 4 | **Say nothing twice:** the address after `navigate_page` (printed twice), "Successfully clicked on the element" under a heading that says ok, the text just typed, `tab_open`'s title and address when a page read follows | 0.11 / 0.22 | same kind | Shown | Unit tests |
| 5 | **Cut about 900 tokens of tool text** (list below) | 0.08 / 0.13 | 0.4 cents a helper on Sonnet, 1.1 on Opus, 2.6 in a main session of middling length on Opus | Price shown. That nothing gets worse: guess | The benchmark once on Sonnet, together with another text change |
| 6 | **Close a finished helper's tabs without a request of its own,** for example when its session goes quiet | 0 (the tasks close nothing) | 0.9 on Sonnet, 3.3 on Opus | Price shown, design open | None yet. Decide first who may need the tabs |

1 to 4 add up to 0.64 / 1.23 cents, about 4% of a run. Idea 2 overlaps with the short header in
[`page-reads.md`](page-reads.md) and the short picture line in [`fixes.md`](fixes.md): do not add those.

**Two faults in the benchmark, not in browserd.** They matter more than any row above:

| | What it costs browserd's runs | How sure | Smallest test |
|---|---|---|---|
| **The owner's own standing instructions for Claude Code are in every browserd and Playwright prompt** (about 2,145 tokens), and on 12-26 not in Claude in Chrome's | 0.58 / 1.02 cents that Claude in Chrome does not pay. What they do to the agents is unknown | In browserd's prompt: shown. Missing from Claude in Chrome's: likely | One run with `CLAUDE_CODE_DISABLE_CLAUDE_MDS=1`. The first prompt should shrink by about 2,145 tokens |
| **A chart plugin of Claude Code is on in 18% of runs** and changes the prompt by one line | 0.22 / 0.39 cents | Shown | Switch the plugin off for the batch, or count every first prompt as read from the cache |

If the first holds, the two are level on Sonnet (0.3 cents apart) and browserd is 1.5 cents cheaper on Opus, not proven,
on the tasks no tool was refused ([`where-the-cost-went.md`](where-the-cost-went.md)).

## What the runs show

### 1. The fixed costs, one by one

| Cents a run | Sonnet 5.6 | Opus 5.6 | Haiku 5.5 |
|---|---|---|---|
| Tool list, about 6,200 tokens, as paid in the batch (nearly always read from the cache) | 0.61 (0.52 to 0.69) | 1.04 (0.88 to 1.22) | 0.09 |
| `session_start`: the prompt read once more, the call, its reply | 0.26 | 0.52 | 0.02 |
| `session` argument, 8.3 / 6.9 / 13.6 calls | 0.16 (0.13 to 0.18) | 0.26 (0.22 to 0.30) | 0.01 |
| `tab` argument | 0.09 | 0.14 | 0.01 |
| Lines around the page text, all | 1.72 (1.25 to 2.28) | 3.21 (2.33 to 4.29) | 0.13 |
| of it: note under a cut read, with its headings | 0.36 (0.14 to 0.64) | 0.58 (0.19 to 1.12) | 0.03 |
| of it: "(12 lines left out by find)" | 0.35 (0.21 to 0.50) | 0.54 (0.33 to 0.77) | 0.03 |
| of it: folder of the saved file | 0.19 (0.15 to 0.23) | 0.40 (0.30 to 0.49) | 0.01 |
| of it: rest of the line beside a picture | 0.14 (0.10 to 0.18) | 0.34 (0.25 to 0.43) | 0.01 |
| of it: where a step went, and `tab_open`'s line | 0.15 (0.11 to 0.20) | 0.28 (0.21 to 0.37) | 0.01 |
| of it: "--- 1 click ok 0.9s" headings | 0.14 (0.11 to 0.16) | 0.29 (0.24 to 0.35) | 0.01 |
| of it: rest of a page read's header | 0.12 | 0.22 | 0.01 |
| of it: "Successfully ...", pointer lines, typed text said back | 0.11 | 0.24 | 0.01 |
| of it: the page's own title and address line | 0.09 | 0.15 | 0.01 |
| of it: stop notes, script wrapper, `session_start`'s reply | 0.08 | 0.16 | 0.01 |
| **All of these, nothing counted twice** | **2.8 (18%)** | **5.1 (17%)** | **0.27 (21%)** |

- All of these are clear of zero. They are many small things: only the tool list and the two notes about left-out text
  pass 0.3 cents on Sonnet.
- browserd sends no `instructions` of its own to the client, so the tool list is all it puts in the first prompt.
- The tool list's size was checked two ways (likely): 18,127 characters at the measured 0.342 tokens a character make
  6,200, and in everyday sessions the prompt grows by 6,116 when seven of the ten tools are loaded.

**In the benchmark the tool list looks almost free. For a real user it is not** (shown). Every run there finds it in the
cache. In an everyday session Claude Code loads browserd's tools on demand, into that conversation, so each session
writes them again:

| Everyday sessions, mean cents | Helper, Sonnet 5.5 (301) | Helper, Opus 5.5 (33) | Main session, Opus 5.5 (151) |
|---|---|---|---|
| Input side of the whole session | 33.8 | 221 | 2,213 |
| The tool list, written once and read by each later request | 2.5 | 7.5 | 31.8 (median 17.9) |
| Requests that hold only `session_start` | 0.7 | 1.4 | 3.3 |
| Requests that hold only `tab_close` | 0.9 | 3.3 | 5.4 |
| Requests that only load tools (of any kind) | 0.6 | 1.4 | 8.8 |
| 1,000 tokens of tool text | 0.42 | 1.2 | 5.2 (median 2.9) |

(The 5.5 models are priced at the 5.6 list prices.) A request of its own is dear there because 60,000 to 110,000 tokens
are read again with it, against 13,000 in the benchmark.

### 2. The prompt cache

**What browserd sends does not vary** (shown, from `tools.py`, `server.py` and `mcp.py`). The tool list holds no profile
name, port, session id or date. It holds the folder for saved files, which is the same on one machine, and the name of
the Command or Control key. Ids first appear in replies, after the cached part.

**Nor does it break the cache later** (shown). Requests that found less than half of the last prompt in the cache, in
everyday sessions, while the cache was still alive:

| After | Requests | Cache lost |
|---|---|---|
| a browserd call | 14,527 | **0** |
| loading tools | 1,316 | 5 |
| any other tool, or the user's turn | 50,549 | 26 |

Losses come from waiting too long: 543 of 611 waits past the cache's life. Only 6 of 14,533 browserd calls led to such a
wait. The 50 second limit after which a queue answers "still running" keeps them inside a helper's 5 minutes. Keep that
limit.

**The 40 tokens of 12-26** (shown). They are one system line about drawing charts, from a plugin that comes with Claude
Code 2.1.352. It is listed in 183 of 1,024 runs on 12-26 and in none on 12-24. It came and went at about the same rate
all night, on every tool and model, so nothing browserd does sets it off. If it were the cause, exactly the repeats
whose line differed from every earlier run of their task should have written their prompt again. That is what happened:

| Repeat runs of browserd, 12-26 | Line differs: wrote again | Line the same: wrote again | Cost, cents a run |
|---|---|---|---|
| Sonnet 5.6 | 15 of 15 | 0 of 61 | 0.22 |
| Opus 5.6 | 10 of 10 | 0 of 66 | 0.39 |
| Haiku 5.5 | 14 of 14 | 0 of 62 | 0.01 |

So 0.22 of browserd's rise of 3.90 cents, nearly all of its "larger first request", is not browserd and not the model.
How Claude Code picks the runs is not known.

### 3. What Anthropic cut from Claude in Chrome

The first prompt can be split where the cache splits it. Tokens, Sonnet, 12-24 to 12-26:

| Part of the first prompt | Playwright MCP | Claude in Chrome | Difference |
|---|---|---|---|
| Up to the end of the tool list | 7,415 to 7,621 (+206) | 12,015 to 13,572 (**+1,557**) | **+1,351** |
| System text | 1,678 to 2,375 (+697) | 3,169 to 2,442 (-727) | **-1,424** |
| First message | 3,121 to 3,269 (+148) | 3,144 to 1,125 (-2,019) | **-2,167** |

- **Its tool text grew** (likely, from the splits), although two tools for saved shortcuts left the list. The sentences
  of 2.1.193 are nearly all still in 2.1.341 and 2.1.352. New ones say what an argument does in odd cases and who closes
  a tab.
- **A guide left the system text** (likely, by its size: about 1,280 tokens). It is still inside the program: record a
  GIF, filter console logs, avoid dialogs, stop after 2 or 3 failed tries, ask for the open tabs first. General advice
  went out of every prompt; exact facts moved into the tools.
- **The first message lost the owner's instructions** (likely). The benchmark forbids that arm to read the owner's
  folders, and the new version seems to apply this to instruction files as well. Their length fits: about 2,000 tokens
  plus wrapping.
- **That they are in browserd's prompt is shown.** They were edited between two batches on 12-22. The first prompt of
  all 28 shared tasks grew by exactly 49 tokens there, and by 0 between the batches before (27 tasks) and after (10 and
  17).

### 4. browserd's own tool text

Sentences that are not followed, or cover something that hardly happens. Nothing here takes a step away.

| Text | What the runs show | Tokens |
|---|---|---|
| `profile_new` and `profile_delete`, two tools | 13 calls in 560 everyday sessions, none in 456 benchmark runs | 301 |
| "Dialogs", a paragraph | `handle_dialog`: 40 steps in 560 sessions, none in 456 runs. The reply could say it when a dialog opens | 233 |
| "Views": what a number box, an unset list and a run of one-word lines look like | No use could be measured. The read could say it when it shows one | 162 |
| "Give expect a timeout only for work you have seen still going ..." | `expect` is 0.1 to 0.9 steps a run, 102 of 189 with a timeout. One clause would do | 94 |
| Options never or hardly sent: `includeSnapshot` of `click`, `fill` and `upload_file`, `wait` of `pick`, `button` and `hold` of `click_at`, `dialogAction`, three of `list_console_messages` | 0 to 6 uses each in 456 runs, 0 to 3 in everyday sessions. Keep `includeSnapshot` of `press_key`: 54 uses there | 84 |
| "expect after a step whose result matters" | Followed after 0 to 6% of ordinary actions | 26 |
| **All** | | **900, a seventh of the list** |

In the benchmark 100 tokens are worth 0.009 / 0.015 cents, so no wording can pay for itself there by being shorter.
Shorter text pays in everyday sessions, and most in long ones.

## What did not hold up

- **"Claude in Chrome's tool text shrank by about 2,244 tokens."** The number is right, the place is wrong: the tool
  list grew. Do not use it as proof that models need shorter tool text.
- **"What the 40 tokens are is not in the transcripts."** The plugin is in each run's first row.
- **"A setup change is not about the tools, so skip it."** The same check found the two faults above, and a cost real
  users pay and the benchmark hides.
- **My own guess that ids or paths break the cache.** They do not.

## Still open

- Whether the owner's instructions change how the benchmark's agents browse. They are about writing code and where to
  browse, so perhaps little (guess).
- Why the plugin is on in some runs only.
- The 13 and 10 tokens for the `session` and `tab` arguments come from a fit over all calls, not from a direct count.
- What Claude in Chrome's prompt really held on 12-24: version 2.1.285 is no longer on this Mac.

## Where the numbers come from

- Results: `2026-12-26_00-59-18_ec9178d` (Sonnet), `2026-12-26_07-17-13_ec9178d` (Opus), `2026-12-26_04-10-08_ec9178d`
  (Haiku), `2026-12-24_19-35-03_86adc34`, the Playwright and Claude in Chrome folders of both nights, and the five
  `3ea32bc` batches from the evening of 12-22 to the night of 12-23. `account-chores-04` and `listings-filter-07` are
  left out.
- Scripts, in `analysis-2026-12-29/fixed-costs/` of the data folder: `first.py` and `easel_cost.py` (first prompts, the
  plugin), `history.py` (first message by date), `pieces.py`, `price.py` and `sums.py` (lines around the page text),
  `fixed.py` (tool list, `session_start`, arguments), `toollist.py`, `density.py`, `used.py` and `text_price.py` (tool
  text), `everyday.py`, `everyday_read.py`, `everyday_cost.py` and `losses.py` (everyday sessions, numbers only).
