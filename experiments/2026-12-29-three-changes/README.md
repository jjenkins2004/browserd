# Three changes that should make browserd cheaper, each run alone

### 1. Question

The 5.6 models made a browserd run a third dearer, mostly by reading more page text and by looking at a page twice
(`../new-models/`). Do three changes, each alone, bring the cost down on real agents, and are the agents still as
accurate? Until now every saving was a replay of stored runs.

### 2. Verdict

- **All three came out cheaper and none lost accuracy.** A run cost 13.80 cents on today's browserd, 11.91 with one
  paragraph of new tool text ("one look is enough"), 12.25 with the shorter print of a page and 13.42 with half-size
  pictures. Each passed 30 of 30, today's browserd 29 of 30. Tested on Sonnet 5.6 only, 10 recorded tasks drawn at
  random, 3 runs each.
- **What each change does is shown; that it makes a run cheaper is likely, not proven.** Page states looked at both
  ways, as text and as a picture, fell from 2.70 to 0.43 a run with the paragraph, page text on the same reads by 34.7%,
  picture tokens by 62%. In cents the 95% ranges are -3.67 to -0.16, -3.06 to +0.03 and -1.30 to +0.60.
- **None is merged.** The one risk found is in the tool text: a call that typed something ended in a picture alone 20
  times of 39, before 2 of 37, and a picture misses the fields off screen. All 20 had filled a single box, and the one
  long form was checked as text 5 times of 5 (round 2).
- **Chosen, not measured:** 0.5 as the picture scale; in the print, a repeated name goes only if it has 20 characters or
  more and was said within 14 lines, 3 address-only matches are shown, and 20 headings under a cut.

### 3. Open

- The three together: the print and the paragraph both cut page text, so their savings do not add up.
- Opus 5.6, which looks twice more often (4.0 a run) at twice the price, and Haiku 5.5, which fails most.
- `long-forms-01` and `job-apply-07` with the paragraph. In both, a look has caught a mistake in all 3 stored runs.
- Whether the shorter print makes agents read more. They read 7% more here (range -9% to +23%), most of it in two tasks.
- Whether half size makes them read more. It cost 0.66 cents of page text (-0.31 to +1.77), all of it in two tasks.
- A small loss of accuracy would not show: these tasks are at the ceiling.

### 4. Files

The changes, each one commit on a branch of its own from `ec9178d`, none pushed:

| Change | Branch | Commit |
|---|---|---|
| Shorter print: a page said once, in a short form | `test-shorter-print` | `2086da6` |
| Half-size pictures unless `scale` says otherwise | `test-half-size` | `aab66c3` |
| "One look is enough for one state of the page" | `test-one-look` | `c3c427d` |

Raw data, in the data folder (`$BROWSERD_BENCH_DATA`, or `browserd-bench` beside the repo), not in git:

- `results/2026-12-29_12-26-35_ec9178d` (today), `2026-12-29_12-26-47_2086da6`, `2026-12-29_12-49-27_aab66c3`,
  `2026-12-29_12-50-04_c3c427d`.
- `analysis-2026-12-29/three-tests/`: `setup.py` makes four checkouts of the benchmark, each with its own ports, served
  worktree and signed-out profile, so batches run side by side. `start.py` runs them two at a time and stops one when
  memory runs low. `grader.py` lets the grader read both prints of a page. `compare.py` prints the first table below,
  `draw.py` drew the tasks. `rule/why.py` woke the agents of round 2, with `ask.py` and `stub.py` from
  `../ask-the-agents/` (`../new-models/`'s); their answers are in `rule/why/`. `print/`, `half/` and `rule/` hold each
  change's `findings.md` and scripts.

To rerun: `python3 setup.py`, then `python3 start.py claude-sonnet-5-6 3 <tasks> A=ec9178d B=<commit> ...`, then
`python3 compare.py <folders>`. Batches compare only at the same benchmark commit (here `8898746`, V5): from `6cc1cda`
on, a run's prompt names another folder.

### 5. Process

**Round 1, 2026-12-29: each change alone against today's browserd.** browserd's owner asked for it that day: 10 recorded
tasks at random, one test a change.

- **Compared with** `ec9178d`, run in the same hour, as V5 of the benchmark had no result of it yet. Two versions ran at
  a time, one agent each: today and the print from 12:26, half size and the paragraph from 12:49.
- **Tasks,** drawn once from the 33 recorded ones with a fixed seed (`draw.py`): `app-qa-01`, `coursework-03`,
  `job-apply-08`, `job-search-06`, `job-search-13`, `listings-filter-07`, `maps-places-02`, `social-read-draft-05`,
  `travel-search-04`, `web-app-records-06`.
- **What would settle it,** worked out before (`power.py`): 30 runs against 30 show a gap of 1.9 cents four times in
  five. The print should have saved 2.3 on these tasks by replay, the others about 1, so for those the looks and picture
  tokens were to be the measure.
- **Judged by** the benchmark's own grader, which had to learn the new print first: on the 351 stored runs it sees the
  same clicks in today's print, and in the new one all but 2 runs'. Three analysis agents then read every run of their
  change against today's.

| A run's mean | Today | Shorter print | Half size | One look |
|---|---|---|---|---|
| Cents | 13.80 | 12.25 | 13.42 | 11.91 |
| Change, 95% range over tasks | | -1.56 (-3.06 to +0.03) | -0.38 (-1.30 to +0.60) | -1.89 (-3.67 to -0.16) |
| Sign-flip p | | 0.09 | 0.46 | 0.09 |
| Passed | 29 of 30 | 30 of 30 | 30 of 30 | 30 of 30 |
| Characters of page reads | 31,448 | 22,097 | 34,700 | 22,538 |
| Page reads | 5.8 | 5.9 | 6.6 | 3.9 |
| Pictures, of them full size | 4.3, 2.4 | 4.3, 3.1 | 4.1, 0 | 3.2, 2.7 |
| Page states looked at both ways | 2.70 | 2.50 | 2.93 | 0.43 |
| Requests | 8.5 | 8.7 | 8.7 | 9.2 |

What the change in cents is made of (rows are rounded):

| | Shorter print | Half size | One look |
|---|---|---|---|
| Page text, scripts' answers included | -1.93 | +0.66 | -1.94 |
| Pictures | +0.31 | -1.04 | -0.03 |
| Output | -0.01 | +0.01 | -0.03 |
| First prompt and tool text | +0.03 | +0.01 | +0.08 |
| Everything else | +0.04 | -0.03 | +0.03 |
| **All** | **-1.56** | **-0.38** | **-1.89** |

- **One look.** Replay had put its ceiling at 1.1 cents, taking for granted that agents would drop the picture. They
  dropped the text, which costs more. The rule did not fade in runs of up to 21 requests. Agents press by pixels more,
  92 presses against 32, with 8 refused against 2. Two dearer tasks are one run each: a gap in the recording and a
  sign-in dialog.
- **Shorter print.** Nobody misread a mark: all 15 addresses built from a "/path" had the site put in front. The one
  stumble was `under` with a heading's uid, 5 times: it gives the heading alone. No answer lost or gained a fact.
- **Half size.** Nobody asked for full size. All 31 points aimed off a picture were multiplied, and 13 graded values
  that only a half picture showed were read right.
- **Today's one failure** is `job-apply-08` r1, which pressed Submit by mistake.
- **Cost:** 15.41 dollars at list prices.

**Round 2, 2026-12-29: why did agents check what they typed with a picture?** The owner asked, and asked for the agents
themselves to be asked. The 18 agents of the "one look" batch that had typed or filled something were woken from their
transcripts and asked about each of their 39 checks.

| Check after typing | Today | One look |
|---|---|---|
| Text and a picture | 25 | 0 |
| Text alone | 9 | 19 |
| A picture alone | 2 | 20 |
| None | 1 | 0 |

All 20 calls that ended in a picture alone had filled one box. The 5 checks in `job-apply-08`, the one long form, were
all text.

- **They had both before and kept one.** The rule did not bring the picture in, it took the other look away.
- **They were already working from pictures.** In 15 of the 20 the last look before was a picture too, and in 10 the
  same call pressed by pixels. Most say they carried on that way, often to get a point for the next press. For 13 of the
  20 they add that they do not know for certain.
- **In 8 of the 20, page text had let them down first,** which the transcripts confirm: on LinkedIn it came back almost
  empty (25 lines) or a click by uid had failed on a hidden element, and on MapQuest it lacked the list of suggestions.
- **Would text have been better?** They say the same for 10, worse for 7, better for 3. The 3 are address boxes with a
  list of suggestions, where the picture was taken before the new list came.
- **All 18 would read a long form back as text,** since it holds every field, those off screen too. 12 of the 18 see no
  need for another sentence in the tool text; 4 of the other 6 wrote one that sends them to page text after typing.
- **What it means.** The wording stays. Before 8 of the 20 pictures came one of two other faults, which the agents name
  as the likely reason: page text read before a page or a list had finished drawing, and clicks by uid on hidden
  elements. An agent also named `pick`, which chooses a suggestion and confirms it in one step, for the address boxes
  where it had typed and looked.
- **Judged by** the agents' answers, given after the fact, and by their transcripts where these can show it. **Cost:**
  1.67 dollars at list prices.
