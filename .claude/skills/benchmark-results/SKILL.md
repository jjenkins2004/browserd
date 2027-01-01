---
name: benchmark-results
description: How to write up finished batches of browserd's everyday benchmark in bench/results/, one folder for each tool at one version, and how to work out times and costs from those folders. Load it before you make, fill in, change or commit one, and before you take or compare numbers from them. Use for "write up the results", "put the results on GitHub", "where did the time go", or when a batch is done. Not for an experiment's write-up (`experiment`).
---

# Write up a benchmark's results

One folder in `bench/results/` is for one tool at one version, on one version of the benchmark, with every model it ran
on. It is named `<day of its first batch>_<the benchmark's version>_<the tool>` and holds:

- `results.json`: what each run did, step by step, with its times, tokens and cost.
- `write-up.md`: what ran, when and on what, what went wrong, and each run's result, time and cost.

It never names another tool's numbers, and has no average and no verdict ("faster", "cheaper"). Those are worked out
later, from the folders. `bench/export.py` writes both files. A `--quick` batch gets none.

## 1. Make it

On the machine that holds the batches, once for each tool at one version, naming its batches by their folders in the
data folder's `results/`, smallest model first:

    python bench/export.py <batch> [<batch> ...]

- It stops when a batch is unfinished or not graded, when two are on one model, when they differ in the tool, its
  version, the benchmark's, the machine or Claude Code (a folder for each, then), and when the folder is there already.
- Leave no batch out because of its results.

Done: the folder is in `bench/results/`.

## 2. Fill in each TO WRITE

Only in `write-up.md`, and nothing else in it is typed. Use plain words, for a reader who was not there, and take the
newest folder as the example.

- **What it is:** the tool in under 40 words. For a commit of browserd, what it has that matters here, and its branch:
  check both with `git log`, as a later commit can lack what an earlier one has.
- **Machine:** system, processor, memory.
- **How it ran:** how many recorded tasks ran at once, whether the live ones ran after or beside them, and the effort
  level (say it in plain words). The first two are `WIDTH` in `bench/measure.py` and `batch` in `bench/run.py`, read
  at each commit in the page's first table: `git show <commit>:<file>`. No effort level is set unless `git grep effort
  <commit> -- 'bench/*.py'` finds one. Say which models differ.
- **What went wrong:** only what changes how a number may be read, a bullet each, or "Nothing but the runs below.": a
  batch that was stopped and carried on, and why; a run that timed out, and what its last call was; runs set aside and
  done again (why is in the data folder's `_invalid/<batch>-<run>-<ms>/why.txt`); a task that the tool is refused or
  never runs; a failed run that may be the benchmark's own fault.

Done: `grep -r "TO WRITE" bench/results` finds nothing.

## 3. Check that it can be public

The repo is public. `bench/export.py` copies no word of an agent, a page or the grader, but what you wrote may. It must
hold no person's name, address or account, and no path with a user name.

Done: you read the write-up from top to bottom for these.

## 4. Leave it alone

A folder that is committed is closed: later batches get their own. Only when its own runs were graded or done again is
it made again: delete it, do step 1, put your words back, and say under "What went wrong" what was done again and when.

## To work from the folders

- `how_to_read`, in each `results.json`, says what every value is.
- The seconds a run's tool calls took are `export.waited(run)` (`bench/export.py`); the rest of its `seconds` are the
  agent's. A second in which the agent still wrote while a call was open counts as the agent's.
- Not in there: the tokens the model wrote in one request (only a run's), how long a page took to load, the time of each
  step in a batch of Claude in Chrome's, and any step inside a script.
- To set two tools side by side, pair their runs on `run` and `model`. They compare only when the benchmark's version,
  the machine and Claude Code are the same, and seconds only when as many runs went at once. Leave out a task that one
  of the tools is refused or never runs, and for cost also a pair in which a run's `cents` are null. What must be said
  beside a number that is published is in `bench/README.md`. Put what you find in your reply or an experiment's
  write-up, never in these folders.
