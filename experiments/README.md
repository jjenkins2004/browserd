# experiments

## Module TL;DR

Everything that measures browserd rather than being it: nothing here ships (`.gitattributes` leaves `/experiments` out
of release archives), and nothing in `browser/` imports from here. Each folder but `findings/` (the write-ups) holds its
own code and README; the data their runs make (transcripts, scores, recordings) lives outside the repo, since it holds
the user's own browsing.

## Directory Layout

    experiments/
      2026-12-29-three-changes/
                  a shorter print of a page, half-size pictures and one paragraph of tool text, each run alone on the
                  everyday benchmark: cost and passes against today's browserd
      adaptive-wait/
                  limits on browserd's wait that fit the connection: recorded waits rewritten as on slower internet and
                  an overloaded computer, and formulas scored on them
      bench/      the runner, its suites, arms and scoring: browserd against other browser MCP servers, and against
                  variants of itself
      findings/   what each experiment found, one write-up per experiment
      long-tasks/ long, bounded tasks on real sites in the user's own Chrome, for a demo video, with answer keys
      new-models/ why browserd got dearer from Sonnet 5.5 to 5.6, what it costs on Opus 5.6 and Haiku 5.5, how the
                  other tools fared, and what to change; its write-ups are in its own findings/
      range/      which queue steps an agent needs: agents given different steps and instructions, on local pages
      request-ends/
                  which requests Chrome never tells a tab the end of, on local pages: web workers' own scripts
                  and a replaced page's, and what browserd makes of the latter
      sixteen-steps/
                  what changed on the everyday benchmark when the kinds of step a queue can hold went from 22 to 16:
                  two batches' runs compared, and how agents first pressed a thing that no name picks out
      steps/      how agents read the step interface: blind agents plan a scenario's calls against a checkout's tools,
                  with none run
      wait/       when a page is ready after an action: wait rules scored against pages that record when their effect
                  finished, in a headless Chrome's foreground and background tabs, and on real sites

## Core Abstractions & Shared Pieces

- Code here that imports browserd's own modules puts the checkout root on the import path itself (long-tasks'
  scripts, range's `serve.py`; `nextserver.py` takes a worktree's); `bench/paths.py`'s `ROOT` is that root for the
  bench's own use.
- Write-ups in `findings/` name the code they measured by path, from the repo root or relative to `findings/`.

## Agent Gotchas & Invariants (⚠️)

- A path to the repo root from a file here is one level deeper than it looks: `experiments/<folder>/` sits two below
  the root.
- Never commit run data (transcripts, records, screenshots, videos): it holds the user's accounts and browsing.
- The root README repeats two findings (`findings/long-tasks-full1.md`, `findings/own-profiles.md`). A rerun that
  replaces one also changes its table in `../assets/` (the numbers and which cells are `best`), that image's alt text,
  and the README text around it; the long tasks also set the headline's percentages.
- Every window and tab the code here opens in a profile's Chrome comes from `opens.window` or `opens.tab`
  (`../browser/chrome/README.md`); in `long-tasks/compare.py` and `long-tasks/drawn.py` the other arms' own servers
  open theirs, and `bench/run.py`'s `clear_chrome` opens each `chrome` arm's window itself, normal and on screen
  (`bench/README.md`).
