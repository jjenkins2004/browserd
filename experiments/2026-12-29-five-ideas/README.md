# Five ideas to stop Sonnet 5.6 reading whole pages so often

### 1. Question

With three changes that make each look cheaper (`../2026-12-29-three-changes/`), a run on Sonnet 5.6 still costs about
15% more than Sonnet 5.5 would have with the same cheaper looks, mostly because it reads whole pages more often
(`../new-models/findings/old-model-gap.md`). Which of five ideas brings that down without losing an answer?

### 2. Verdict

- **None is taken.** The best two, "tighter paragraph" (at most one look at the end of a call, whole reads only of a
  page not yet read) and "search first" (start with `find`), cost 9.83 and 9.80 cents a run against 10.23 without them,
  about 4% less (95% ranges -1.29 to +0.47 and -1.35 to +0.31). All of that comes from two of the 12 tasks, where most
  of the other ideas were cheaper too, so the runs they are compared with may just have been dear ones. The owner thinks
  it likely luck and chose not to tune further. Tested on Sonnet 5.6 only, 3 runs each. Every run of every idea passed.
- **Both cut page text, so together they may save little more than one alone.** Their habits differ: the tighter
  paragraph cut text and a picture in one call by a third (1.6 to 1.1 a run). Search first cut the characters of page
  reads by 21% and first reads of a page made whole from 2.4 to 1.8, but agents took 0.7 more pictures a run.
- **The other three did worse on average;** 3 runs a task can't tell ideas 3 and 4 from the best two. Better examples
  cut as much page text as search first, and more requests and pictures ate it (10.16 cents). Telling the agent to stop
  once it has the answer showed no saving (10.21, range -1.24 to +1.32). Printing only what changed came out dearer
  (11.04, -0.31 to +2.02): agents read whole pages more often, not less.
- **Chosen, not measured:** five ideas out of many, and one wording of each.

### 3. Open

- The two together, in one paragraph, if this is taken up again.
- Whether either saving is real. The best of five looks better than it is, and 3 runs a task can show only a gap of
  about 1 cent or more, even over all 33 recorded tasks.
- The gap to Sonnet 5.5: 8.9 cents on equal terms, against 10.2. Either of the two best ideas, if its saving is real,
  closes about a third of it.
- Opus 5.6 and Haiku 5.5 have run none of these.

### 4. Files

One commit an idea on the branch `new-model-ideas`, each the three changes of `new-model-fixes` and that idea alone. Not
pushed, not merged.

| Idea | Commit | What it changes |
|---|---|---|
| 1. Tighter paragraph | `3fc8cdb` | "End a queue, or tab_open's steps, with at most one look. take_snapshot is the default, with find for only what you need; whole only on a page you haven't read." |
| 2. Search first | `d6b2b4a` | "take_snapshot is the default way to look. Start with find, for only the few lines you need, and read more of the page only if that misses." |
| 3. Stop when answered | `1ddf9a1` | adds "Once what you have read answers the task, answer without another look." |
| 4. Better examples | `9741d73` | the tool text's one example of `take_snapshot` gains a `find`, and two more like it are added; no new rule |
| 5. Only what changed | `28d3c23` | code (`browser/steps/again.py`) and two sentences of tool text that announce it: a second whole read of a page prints the lines that changed |

- Runs: `results/2026-12-29_17-59-38_3fc8cdb` and the five after it (idea 5 has two), at benchmark commit `8898746`.
- `analysis-2026-12-29/three-tests/ideas/`: `compare5.py` prints the table below, `behaviour.py` the ranges of each
  habit and what agents did with idea 5, `two_tasks.py` round 2's cents. They import `compare.py` from `three-tests/`,
  `base.py` from `analysis-2026-12-29/old-model-gap/` and `looks.py` from `../new-models/`.
- Both are in the data folder; it and the rerun steps are in `../2026-12-29-three-changes/`, section 4.

### 5. Process

**Round 1, 2026-12-29: each idea alone.** browserd's owner asked for five ideas on the 12 tasks before any of them goes
on all recorded ones.

- **Compared with** the three changes alone (`24c095f`), run on the same tasks 3 to 4 hours earlier. Two agents at a
  time.

| A run's mean | Today | Three changes | 1 Paragraph | 2 Search | 3 Stop | 4 Examples | 5 Changed |
|---|---|---|---|---|---|---|---|
| Cents | 13.57 | 10.23 | 9.83 | 9.80 | 10.21 | 10.16 | 11.04 |
| Against the three changes | | | -0.40 | -0.43 | -0.02 | -0.07 | +0.81 |
| 95% range over tasks | | | -1.29 to +0.47 | -1.35 to +0.31 | -1.24 to +1.32 | -1.00 to +0.72 | -0.31 to +2.02 |
| Cheaper in, of 12 tasks | | | 7 | 6 | 6 | 5 | 4 |
| Passed, of 36 | 35 | 36 | 36 | 36 | 36 | 36 | 36 |
| Characters of page reads | 30,773 | 21,637 | 18,868 | 17,027 | 19,985 | 17,230 | 22,640 |
| Whole reads, page not read yet | 2.56 | 2.42 | 2.17 | 1.83 | 2.36 | 1.83 | 2.83 |
| Whole reads, page known | 1.03 | 1.14 | 0.94 | 0.94 | 1.33 | 0.86 | 1.58 |
| Text and a picture in one call | 2.56 | 1.61 | 1.11 | 2.17 | 1.75 | 2.25 | 2.22 |
| Pictures | 3.72 | 2.72 | 2.50 | 3.42 | 2.67 | 3.33 | 3.28 |
| Requests | 8.56 | 8.36 | 9.08 | 8.69 | 8.56 | 9.33 | 8.97 |

- **What stands out from chance** (sign-flip p under 0.05): idea 1's fewer double looks; idea 2's fewer characters,
  fewer first reads made whole and more pictures; idea 4's more pictures and requests; idea 5's more first reads made
  whole. With five ideas and six habits looked at, one or two of these can be luck.
- **Drawn again,** tasks and runs, idea 1 comes out cheapest in 37% of draws, idea 2 in 32%, the three changes alone in
  10%.
- **Forms.** With no idea did an agent check a filled form by picture alone. A single box typed into was, in 8 calls
  with idea 1 and 6 with idea 2, where the three changes alone had 2.
- **Idea 5** printed 51 short reads in 36 runs, and agents asked for the whole page after one of them once. They read
  more pages whole than before. The idea's own tool text, which says a second whole read comes back short, may have
  invited that, or it may be chance.
- **Left out on the owner's word:** a sentence telling agents to read a filled form whole. A reviewer had asked for it
  in each idea.
- **Judged by** the benchmark's grader. **Cost:** 18.38 dollars at list prices.

**Round 2, 2026-12-29: where the savings came from.** The same runs, read again when the owner asked how idea 1 could
save anything.

- **Two tasks hold all of it.** Without `job-apply-08` and `listings-filter-07`, idea 1's change is 0.00 cents (95%
  range -0.86 to +0.77) and idea 2's +0.13 (-0.37 to +0.62).
- **Most ideas were cheaper on those two,** all five on `listings-filter-07` and four of five on `job-apply-08`, idea 3
  among them, which saved nothing overall. So the three changes' own runs there may just have been dear ones.
- **Idea 1's text** fell by 2,769 characters a run, 1,407 of them in whole reads of a page already read (3,572 to
  2,165), which is what its "whole only on a page you haven't read" is about.
- **The owner's call:** most of this is likely luck, and going on might be over-optimizing. All five stay on
  `new-model-ideas`.
- **Cost:** none, no new runs.
