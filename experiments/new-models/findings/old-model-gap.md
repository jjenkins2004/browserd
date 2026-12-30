# With cheaper reads, why is Sonnet 5.6 hardly cheaper than Sonnet 5.5 was?

**It reads more. By replay, on equal terms, a run on Sonnet 5.6 costs about 15% more than on Sonnet 5.5. Whole-page
reads are the largest part: nearly all of it on these 12 tasks, about half on 39 tasks without the changes.** The three
changes ([`three-changes`](../../2026-12-29-three-changes/README.md)) made each read about a third shorter. The new
model takes 3.6 whole reads a run where the old one took 2.0, so page text fell only from 5.4 cents to 4.9, where the
shorter print alone would have made it 3.8.

Twelve recorded tasks, three runs each: "new" is Sonnet 5.6 with the three changes, "old" three batches of Sonnet 5.5
from 2026-12-24, before them. Nine analysis agents worked on it on 2026-12-29 from stored runs. Cents are list prices, a
run.

## The gap on equal terms

"Equal terms" is the old runs priced as if they had had the shorter print, half-size pictures and no owner's
instructions in the prompt, with the agents' actions held fixed.

| | Old, as run | Old, equal terms | New | Gap, 95% range over tasks |
|---|---|---|---|---|
| 12 tasks | 11.18 | 8.91 | 10.23 | +1.31 (+0.01 to +2.53) |
| Without `social-read-draft-05` | 11.09 | 8.84 | 10.60 | +1.77 (+0.82 to +2.76) |

- The old batches cost 10.67, 11.82 and 11.05 as run. The first comparison (`three-changes`, round 3) took the cheapest
  and called it about the same, which it is only as run. Two agents call that batch the only fair one, as select-all was
  broken in the other two; against it the gap is +1.63 (+0.16 to +2.94).
- `social-read-draft-05` was reworded between the two benchmark versions, which flatters the new model.
- A second agent's own replay gave +1.19 (-0.07 to +2.31) on the 12 tasks. A control that should have given nothing gave
  -0.30 on the 12 tasks and +0.49 on the 11, so half a cent between two evenings means nothing.

| The 1.31 by part | Cents |
|---|---|
| Whole reads | +1.28 |
| Searches, reads of a part and scripts | -0.14 |
| Pictures | +0.06 |
| Output (thinking +0.24, the rest -0.11) | +0.13 |
| First prompt and its re-reads | +0.09 |
| The rest | -0.11 |
| **All** | **+1.31** |

## What the extra whole reads are

| Whole reads a run | New | Old | Extra cents | Share of the text the agent had not seen |
|---|---|---|---|---|
| First look at a page | 2.00 | 1.45 | +0.55 | 93% |
| After an action, on a page already read | 1.36 | 0.42 | +0.70 | 26% |
| Again, as the page had not drawn | 0.17 | 0.05 | +0.14 | 76% |
| After a search or script that missed | 0.03 | 0.04 | 0 | 70% |
| **All** | **3.56** | **1.96** | **+1.39** | |

- **At the same moments the old model mostly searched** (`find`), ran a small script, or did not look.
- **A look was needed, a whole one mostly not.** Of 61 extra reads, 51 fed a later step or the answer, through 2 to 5%
  of their characters. Passes on the 12 tasks are level: 36 of 36, and 106 of 108 for the old model. On 39 tasks the new
  one failed less, 0 of 117 against 12 of 351, so the extra reading may buy something.
- **Apart from whole reads, it goes on after it has the answer:** asking a hotel page about taxes, checking which
  exercise is first, reading auctions again. One agent put that at 1.2 cents a run on six of the tasks (0.7 without one
  odd run), by reading the runs.
- Whole reads rise in ten of the twelve tasks, but the run is dearer in only eight. One task's cents say little: three
  runs against three can show only a gap of about 1.7 cents or more over all twelve, and 6 to 10 on one.
- The total is a little above the 1.28 by part because this agent counted more tokens a character (0.484 against about
  0.46).

## Why

- **Most likely the model.** Anthropic's guide says Sonnet 5.6 "works more thoroughly than Claude Sonnet 5.5 and can use
  more tokens on the same task", and that it cost "around 10 percent more at default levels in Claude Code"
  ([guide](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-sonnet-5-6)).
- **Not proven:** Claude Code changed too, from 2.1.285 to 2.1.352, and could explain some of the rise in whole reads:
  one agent's guess is 0 to 26%, 48% at the very most. Twelve runs of Sonnet 5.5 on 2.1.352 would tell, for about 1.50
  dollars. If it is Claude Code, measure on its newest version before changing browserd more.
- **Not browserd's replies:** 121 of the 128 whole reads were asked for in the same call as the action or page load
  before them.
- **The paragraph of tool text (change 2 in [`fixes.md`](fixes.md), the owner's wording) did not cut them** (3.58 to
  3.56). "With find for only what you need" moved little.

## What to do

- **Reword the paragraph,** worth 0.63 cents at most by replay (0.20 to 1.20) for a wording that also kept whole reads
  for a filled form; 0.31 of it is pictures, not page reads. One agent's guess is 0.3 to 0.4. "Never both in one call"
  is followed in `tab_open` (0 of 58 calls took both) and only in part after an action (1.23 a run, before 1.81). The
  older wording ("One look is enough") said "End a queue ... with at most one of" and was followed everywhere (0.03
  calls with both a run). Its fall in whole reads mostly cannot be had this way: agents had checked by picture instead.
  Run since as idea 1 of [`five-ideas`](../../2026-12-29-five-ideas/README.md):

  > End a queue, or tab_open's steps, with at most one look. take_snapshot is the default, with find for only what you
  > need; whole only on a page you haven't read. take_screenshot only for what text can't show (a map, a canvas, layout,
  > colour) or missed.

  Watch the two form tasks when it runs: in `job-apply-07` a whole read of the filled form caught an empty box in 3 of 3
  runs.
- **A `find` in `tab_open`'s example,** at most 0.69 (0.29 to 1.14), run since as part of idea 4 there. 55 of 58 calls
  copy the example word for word. It would narrow the first look at an unknown page, where 93% is new, so it comes
  second.
- **Not worth building:** a second whole read that prints only what changed (0.21 at most, and one extra look every four
  runs eats it), one stretch from first to last change (0.14), a limit of 5,000 characters (0.02, and it hides something
  used in 18 of 36 runs).

Scripts and each agent's page: `analysis-2026-12-29/old-model-gap/` in the data folder.
