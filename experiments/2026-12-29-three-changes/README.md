# Three changes that should make browserd cheaper, run alone and together

### 1. Question

The 5.6 models made a browserd run a third dearer, mostly by reading more page text and by looking at a page twice
(`../new-models/`). Do three changes, alone and then together, bring the cost down on real agents, and are the agents
still as accurate? Until now every saving was a replay of stored runs.

### 2. Verdict

- **Together they make a run 24% cheaper on Sonnet 5.6, on all 33 recorded tasks,** 15.65 to 11.96 cents (95% range of
  the change -4.90 to -2.58), and 18% cheaper on Opus 5.6, on 12 of them, 25.19 to 20.72 (-7.38 to -1.58). Passes are
  level: 98 of 99 on Sonnet with and without them, 36 of 36 on Opus. On the 12 tasks a Sonnet run cost 10.23 cents,
  about what it did with Sonnet 5.5, which had none of the three; by replay, with the shorter print, half-size pictures
  and today's prompt, it would have cost about 13% less than this
  ([`old-model-gap.md`](../new-models/findings/old-model-gap.md)). Three runs a task. The 12 are 10 drawn at random and
  two forms picked because a look had caught mistakes there. **On the 7 live tasks** the three passed 21 of 21, as
  today's browserd had on 2026-12-26. On the six whose cost was read they cost about 18% less, an estimate across two
  versions of the benchmark (round 5).
- **Alone, on Sonnet and the 10 random tasks,** each came out cheaper, though none for certain: 13.80 cents today, 11.91
  with a paragraph of tool text ("one look is enough"), 12.25 with the shorter print of a page, and 13.42 with half-size
  pictures. All three together cost 10.60 there.
- **The paragraph that went into the three is the owner's:** text is the default look, a picture only for what text
  cannot show or missed, never both in one call. It has run only with the other two changes. Agents seldom checked what
  they typed with a picture alone (2 of 49 calls on Sonnet, today 2 of 54; none of 51 on Opus, today 5 of 51), where
  "one look is enough" brought 20 of 39. They still take both in one call 1.6 and 2.3 times a run, before 2.6 and 3.2.
- **Chosen, not measured:** 0.5 as the picture scale; in the print, a repeated name goes only if it has 20 characters or
  more and was said within 14 lines, 3 address-only matches are shown, and 20 headings under a cut. The owner called the
  three final on 2026-12-29. Nothing is merged.

### 3. Open

- Speed. On round 4's 21 tasks, run side by side, both took 49.5 seconds a run (change 0.0, -6.7 to +7.2). The Mac was
  overloaded in most of round 3, so those times say nothing. The two forms on Sonnet ran before that: 37 seconds today,
  30 with the three.
- Haiku 5.5, which fails most, has run none of this, and Opus 5.6 none of the live tasks.
- `maps-places-01`, the one task of 33 that got dearer (16.5 to 22.9 cents) and failed once (round 4).
- Whole-page reads, which five ideas tried to bring down: `../2026-12-29-five-ideas/`.
- Why agents still take both looks in one call, and whether another wording stops it without bringing back checks by
  picture alone.
- Why Opus reads pages more often with the three: 6.4 times a run, before 5.3.
- A small loss of accuracy would not show: these tasks are at the ceiling.

### 4. Files

Everything is on the branch `new-model-fixes`, from main at `f6fd6e2`: `24c095f` is the three together, as run, and
`d1d533a` teaches the benchmark's grader to read the shorter print, so merge both or neither. Each change alone is one
commit on a branch of its own from `ec9178d`. None is pushed.

| Change | Branch | Commit |
|---|---|---|
| Shorter print: a page said once, in a short form | `test-shorter-print` | `2086da6` |
| Half-size pictures unless `scale` says otherwise | `test-half-size` | `aab66c3` |
| "One look is enough for one state of the page" | `test-one-look` | `c3c427d` |

Raw data, in the data folder (`$BROWSERD_BENCH_DATA`, or `browserd-bench` beside the repo), not in git:

- `results/2026-12-29_12-26-35_ec9178d` (today), `2026-12-29_12-26-47_2086da6`, `2026-12-29_12-49-27_aab66c3`,
  `2026-12-29_12-50-04_c3c427d`; for the three together `2026-12-29_14-36-24_24c095f`, `14-41-13` and `14-41-56`
  (Sonnet), `17-00-18` (Sonnet, round 4's 21 tasks), `14-59-01` (Opus), and today's browserd beside them
  `14-36-10_ec9178d` (the two forms, Sonnet), `17-00-02` (round 4's 21 tasks) and `14-58-10` (Opus). Round 5's 7 live
  tasks are `2026-12-29_21-17-19_24c095f`, compared with `2026-12-26_00-59-18_ec9178d`.
- `analysis-2026-12-29/three-tests/`: `setup.py` makes four checkouts of the benchmark, each with its own ports, served
  worktree and signed-out profile, so batches run side by side. `start.py` runs them two at a time and stops one when
  memory runs low. `grader.py` lets the grader read both prints of a page. `compare.py` prints the first table below,
  `draw.py` drew the tasks. `rule/why.py` woke the agents of round 2, with `ask.py` and `stub.py` from
  `../ask-the-agents/` (`../new-models/`'s); their answers are in `rule/why/`. `print/`, `half/` and `rule/` hold each
  change's `findings.md` and scripts, `all/` the tables of round 3 and its checks (`checks.py`, `doubles.py`).
  `live_parts.py` prints round 5's cents by part.

To rerun: `python3 setup.py`, then `python3 start.py claude-sonnet-5-6 3 <tasks> A=ec9178d B=<commit> ...`, then
`python3 compare.py <folders>`. Run the live tasks one version at a time (`A=` alone), as all checkouts share the one
Chrome signed in to the test accounts. Batches compare only at the same benchmark commit (here `8898746`, V5): from
`6cc1cda` on, a run's prompt names another folder.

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

**Round 3, 2026-12-29: the three together, on Sonnet 5.6 and Opus 5.6.** Round 2 had kept the paragraph's wording; the
owner then rewrote it, as text is the better check: "take_snapshot is the default way to look, with find for only what
you need. take_screenshot only for what text can't show (a map, a canvas, layout, colour) or missed. Never both in one
call."

- **Tasks:** the ten of round 1, and `long-forms-01` and `job-apply-07`, where a look had caught a wrong date and an
  empty box in stored runs. 114 runs, two agents at a time.
- **Compared with** today's browserd at the same benchmark commit. The forms on Sonnet and everything on Opus ran side
  by side with it; its other ten tasks on Sonnet are round 1's runs, two hours older.

| A run's mean, 12 tasks | Sonnet, today | Sonnet, all three | Opus, today | Opus, all three |
|---|---|---|---|---|
| Cents | 13.57 | 10.23 | 25.19 | 20.72 |
| Change, 95% range over tasks | | -3.34 (-4.08 to -2.57) | | -4.47 (-7.38 to -1.58) |
| Sign-flip p | | under 0.001 | | 0.01 |
| Passed | 35 of 36 | 36 of 36 | 36 of 36 | 36 of 36 |
| Characters of page reads | 30,773 | 21,637 | 23,763 | 21,341 |
| Page reads | 5.7 | 5.9 | 5.3 | 6.4 |
| Pictures, of them full size | 3.7, 2.2 | 2.7, 0.1 | 4.3, 2.3 | 2.8, 0 |
| Picture tokens | 3,427 | 1,039 | 3,755 | 1,032 |
| Text and a picture in one call | 2.6 | 1.6 | 3.2 | 2.3 |
| Requests | 8.6 | 8.4 | 7.5 | 7.8 |

- **Every task got cheaper on Sonnet, 10 of 12 on Opus.** The two dearer there are `social-read-draft-05` (19.4 to 21.1
  cents) and `travel-search-04` (12.6 to 17.9). The second is one run of 31 cents (the others 12 and 11): the agent went
  on to the hotels' own pages, two of which the recording does not hold.
- **The forms passed 12 of 12,** on today's browserd too.
- **"Never both in one call" is only partly followed.** Over 36 runs it cut both looks at a page just opened from 15 to
  3 on Sonnet and from 24 to 8 on Opus, and did less after typing or a press. "One look is enough" had brought it to
  0.03 a run, but with pictures alone after typing. A picture kept beside text at half size costs about 0.3 cents a run
  on Sonnet and 1 on Opus, an estimate.
- **The busy Mac.** From 14:42 to 15:47 other sessions' tests kept its load at 50 to 60. Times from then are not used.
  It probably did not move the cost: the two forms ran side by side before it and still fell from 12.4 to 8.4 cents,
  steps where browserd stopped waiting for a page came as often in both versions (0.14 a run on Sonnet, 0.61 and 0.64 on
  Opus), and as much of the first prompt came from the cache.
- **Against Sonnet 5.5** on the same 12 tasks: 10.67 cents on 2026-12-24, 10.23 now, a change of -0.44 (-2.02 to +0.95).
  The older prompts very likely held the owner's own instructions, worth about 0.6 cents; without them it is 10.09
  against 10.23. The benchmark's pages were also repaired in between, so this says "about the same" and no more. No run
  of an older Opus exists. `all/old_model.py`.
- **Judged by** the benchmark's grader; the cents agree with Claude Code's own figure. **Cost:** 20.95 dollars at list
  prices.

**Round 4, 2026-12-29: the other 21 recorded tasks, Sonnet 5.6.** The owner asked for the baseline and the three
together on every recorded task, and for the live ones to wait until the changes are final, as they need a Google
account's reset each time. Between past batches of browserd on Sonnet 5.5 and 5.6, the change in cost on the recorded
tasks alone was within 2 points of the change on all of them.

- **Compared with** today's browserd side by side on the 21, 126 runs from 17:00 to 17:59, at the same benchmark commit;
  the other 12 tasks are the runs of rounds 1 and 3.

| A run's mean, 33 tasks | Today | All three | Change, 95% range over tasks |
|---|---|---|---|
| Cents | 15.65 | 11.96 | -3.69 (-4.90 to -2.58) |
| Passed, of 99 | 98 | 98 | |
| Characters of page reads | 33,737 | 22,300 | -11,437 (-15,299 to -7,889) |
| Page reads | 6.0 | 6.8 | +0.72 (+0.14 to +1.34) |
| Whole reads | 2.4 | 2.6 | +0.24 (+0.04 to +0.46) |
| Picture tokens | 3,265 | 1,128 | -2,137 (-2,998 to -1,315) |
| Page states looked at both ways | 2.8 | 2.2 | -0.59 (-1.14 to -0.07) |
| Requests | 8.9 | 8.9 | +0.04 (-0.48 to +0.63) |

- **32 of the 33 tasks got cheaper.**
- **The one that did not is `maps-places-01`,** in all 3 runs (22.3, 22.4 and 24.0 cents against 17.0, 14.6 and 17.9).
  All six runs fight a results list that stops loading. With the three changes the agents then ran the search again, two
  to be sure of the first list and one of the wider list, 16 to 19 turns against 11 or 12. The last had to zoom out
  again to do so, and the task allows one zoom. Nothing in the transcripts ties this to the print or the pictures,
  though three runs cannot rule it out.
- **Judged by** the benchmark's grader. **Cost:** 18.77 dollars at list prices.

**Round 5, 2026-12-29: the 7 live tasks, Sonnet 5.6, the three together only.** The owner had kept the live tasks for
the end, to run once the changes were final, and wanted today's browserd not run again, as it has a stored batch of them
from 2026-12-26. All seven work in the test Google account: Sheets, Forms, Gmail, Calendar and Drive.

- **21 of 21 passed,** every line of every task met, as in the stored batch.
- **Cost,** over the six tasks whose transcripts are read (`account-chores-04`'s are not, only its grades), 18 runs a
  side:

| A run's mean, 6 tasks | Today, 2026-12-26 | All three | Change |
|---|---|---|---|
| Cents | 13.09 | 9.94 | -3.15 |
| of it: page text | 4.61 | 3.62 | -0.99 |
| pictures | 2.33 | 1.16 | -1.18 |
| output | 2.61 | 2.56 | -0.05 |
| first request, read again each turn | 2.08 | 1.23 | -0.85 |
| everything else | 1.47 | 1.38 | -0.09 |

- **The two batches are of two versions of the benchmark,** V4 and V5, which are not meant to be compared. V5 took the
  owner's own instructions out of every prompt, so the first request is 2,752 tokens shorter, though the three add about
  315 to it. With the first request left out the change is -2.30 (95% range over tasks -4.32 to -0.51, sign-flip p
  0.09). The three's own tokens there cost about 0.07 cents (round 4's tasks), so their saving is about 2.2 of the 12.2
  cents today's browserd would have cost on V5, or 18%.
- **Five of the six tasks got cheaper.** `email-03` did not (14.2 to 14.4, or 0.8 dearer without the first request).
- **Half-size pictures did no harm in Google's apps,** Sheets among them, which draws its cells on a canvas: agents took
  0.3 full-size pictures a run, before 3.1, and fewer steps failed (0.39 a run, before 0.67). They read the page's text
  more often, 5.7 times against 4.4, in shorter reads.
- **Left out:** two finished runs of today's browserd and part of a third, started by mistake and set aside in
  `results/_invalid/`.
- **Judged by** the benchmark's grader. **Cost:** 1.79 dollars at list prices for the 18 runs above.
