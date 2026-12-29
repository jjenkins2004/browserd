# sixteen-steps

## Module TL;DR

Compares batches of the everyday benchmark that are already run, to find what changed when an agent's queue went from
22 kinds of step to 16 (519fa7e): how long, how dear, and what the agents did differently. It reads transcripts and
grades only: no Chrome, no agent. What came out is in `../findings/sixteen-steps.md`.

## Directory Layout

    sixteen-steps/
      transcripts.py  reads a batch's transcripts and grades, for both scripts
      compare.py      two batches against each other, a row a measure
      presses.py      how each run first pressed the thing that no name picks out, on the three tasks that have one

    <data folder>/results/    $BROWSERD_BENCH_DATA/results, or ../../../browserd-bench/results beside the repo:
                              a folder a batch, holding <task>-r<n>.jsonl and <task>-r<n>.grade.json for each run

## Core Abstractions & Shared Pieces

- **`compare.py <folder A> <folder B>`** takes two names in the results folder. It prints how many runs passed, then for
  each entry of `MEASURES` the mean of a run in A and in B, the mean change over the tasks, its 95% range (bootstrap
  over tasks), p (runs shuffled between A and B within each task) and in how many tasks it fell. Seconds also get the
  median run. The three rows under cents add up to it.
- **`presses.py <folder> ...`** takes any number of names. It prints a line a run: the model reply that sent the first
  press, whether it went by name, by uid or at a point, how it ended (`ok`, `FAILED`, `not run`) and the start of what
  browserd said to it. Under each folder it counts the runs that went by name first. `THINGS` holds each task's thing,
  as a pattern its name has to fit.
- **`transcripts.read_batch(folder)`** gives both scripts a `Run` for each transcript. A `Run`'s `result` is
  the transcript's last event, and its `steps` are every `Step` the agent sent, those given to `tab_open` too.
  `Step.press` is where by name, by uid and at a point are told apart.

## Agent Gotchas & Invariants (⚠️)

- A model reply is one message id in the transcript. The result event's `num_turns` is another count, the tool calls
  plus one, so a reply that sends two calls counts twice there.
- A run's true output is only in its last event. The usage on the events before it is from when a reply began, and adds
  up to about a sixth.
- Steps are counted as sent, also those a stopped queue never ran and those of a call browserd refused.
- Steps reported through `queue_wait`, or stopped by `queue_cancel`, print as `not run`. None of the batches the
  write-up names has one.
- "At a point" is `click_at` with the 16 steps and `click_down` with the 22. A drag counts as one press.
- An `ok` press by name can still have pressed the wrong thing: on maps-places-01 the name fits the search box's own
  text. Read what browserd said to it.
- A run that got there without a press, as with `pick`, prints `never pressed it`.
- `DOLLARS_A_MILLION` holds claude-sonnet-5-5's prices. With another model the three parts no longer add up to cents.
- `compare.py` stops if the batches ran different tasks, but does not see that a task's replay changed. Compare batches
  with the same `benchmark_version` in their `config.json`.
