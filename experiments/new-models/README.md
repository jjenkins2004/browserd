# new-models

## Module TL;DR

Why a browserd run got a third dearer from Sonnet 5.5 to Sonnet 5.6, what it costs on Opus 5.6 and Haiku 5.5, what the
other two browser tools did in the same runs, and what to change in browserd. Everything here comes from stored runs of
the everyday benchmark, and in `agents-say.md` from asking their agents: no Chrome. The findings are in `findings/`, one
page a question, each led by its answer. Three of the changes were then built and run on 2026-12-29:
`../2026-12-29-three-changes/`.

## Directory Layout

    new-models/
      looks.py    one batch of browserd's runs against another: how its agents looked at pages, and which looks the
                  cents went to
      findings/
        where-the-cost-went.md      the 3.9 cents, split so the parts add up; the same for the other two tools
        the-habit.md                text and a picture of the same page at once: whose habit it is and whether it helps
        habit-switch.md             what turns the habit on and off
        page-reads.md               what a page read holds, and eleven rules that print it shorter
        first-look.md               the design: five steps that print a read in half the text
        pictures-and-thinking.md    the price of pictures and of the model's own words
        claude-in-chrome.md         how Claude in Chrome gets by on a quarter of the page text
        playwright.md               what Playwright MCP's agents do that browserd's could
        fixed-costs.md              what a run pays before it looks at anything, and the prompt cache
        opus-and-haiku.md           the same questions on the other two models
        time-and-waits.md           where the seconds go
        loose-ends.md               causes that were left open, traced
        passes.md                   passes, why runs fail, and the benchmark's own faults
        agents-say.md               what 351 woken agents said about three of the changes
        old-model-gap.md            why Sonnet 5.6 with cheaper reads is hardly cheaper than Sonnet 5.5 was
        fixes.md                    every change worth trying, in order

    <data folder>/results/              $BROWSERD_BENCH_DATA/results, or ../../../browserd-bench/results beside the
                                        repo: a folder a batch
    <data folder>/analysis-2026-12-26/  the agents' longer notes and scripts, which the pages name; they stay outside
    <data folder>/analysis-2026-12-29/  the repo, as some print pages from the test account

## Core Abstractions & Shared Pieces

- **`looks.py <folder A> <folder B> --skip <task> ...`** compares the tasks that both batches hold. It prints each
  measure's mean in A and B, the change and its 95% range (bootstrap over tasks), then the change in cents by what
  changed. The rows under `cents` add up to it. Cost comparisons in the findings leave out `account-chores-04` and
  `listings-filter-07`. Pages that count 117 runs a batch leave out only the first, and `passes.md` neither.
- **A page state** is a tab's page between two acting steps, over as many replies as that takes. Text and a picture of
  one state count as looked at both ways. A script counts as a look, not as an act.
- **A token is charged once,** to the reply that brought it: its write to the cache and a re-read for each later
  request.
- The pages mark who counted what. "Agent" means one analysis agent found it and nobody repeated the count.

## Agent Gotchas & Invariants (⚠️)

- `looks.py` reads browserd's replies only. The other tools' replies have no step sections.
- Tokens a character (0.484) and tokens a picture (its size in squares of 28 pixels, plus 32) are fits on these runs,
  good to a few percent over a batch. A single task can be off by 20% or more, which can turn its "everything else"
  negative. Fit them again if browserd prints its reads differently, or the saving comes out wrong.
- Its cents compare like with like only between models at the same price. Sonnet 5.5 and 5.6 are; the others are not.
- On Sonnet 5.5 it prints about 2 cents a run less than `../sixteen-steps/compare.py`: Claude Code's own total, which
  that one uses, charges twice the list price for a cache read.
- Haiku 5.5 costs five times as much for a prompt over 100,000 tokens, which `looks.py` leaves out. browserd's never got
  there.
- The old and new batches differ in the model and in Claude Code's version (2.1.285 and 2.1.352).
- Figures from different pages can count the same cents. Only the tables in `where-the-cost-went.md` are made to be
  added up. Each page also defines its own words (look, pair, fact) and its own set of tasks.
- browserd's and Playwright's prompts in these runs very likely held the computer owner's own Claude Code instructions,
  and Claude in Chrome's of 2026-12-26 did not (`findings/fixed-costs.md`). Compare costs across tools with that taken
  out.
- Compare tools only on tasks that none of them was refused and no page was broken in, and keep every other failed run
  in: `findings/where-the-cost-went.md` lists the tasks left out.
- Result folders from before 2026-12-24 16:22 were deleted on 2026-12-29. Pages that name one cannot be checked against
  it.
- Never commit an address, name or document of the test account, or any text from the owner's own sessions. Counts are
  fine.
