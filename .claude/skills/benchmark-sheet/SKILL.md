---
name: benchmark-sheet
description: How to write the result sheet of finished batches of browserd's everyday benchmark, in bench/sheets/. Load it before you make, fill in, change or commit a sheet, and before you compare runs of two dates from their sheets. Use for "write up the results", "make the result sheet", "put the results on GitHub", or when a batch or a set of batches is done. Not for an experiment's write-up (`experiment`).
---

# Write a benchmark's result sheet

Each time the benchmark is run it gets one sheet: a set of batches that were run to be read together, or one batch run
alone. A `--quick` batch gets none. A sheet says what ran, on what, and what came out. It never says what that means: no
"cheaper", "faster" or "best", no percent between two tools, no advice. That is worked out later, from the sheets.

A sheet is two files in `bench/sheets/`, named `<day of the first batch>_<the benchmark's version>`: the `.md` is the
page for people, the `.csv` has a line for each run. `bench/sheet.py` writes both, and every number in them.

## 1. Make it

On the machine that holds the results, name every batch of the set by its folder in `results/`:

    python bench/sheet.py <folder> [more folders...]

- The page's order is the order you name them in: browserd's versions on `main`, oldest first, then those on other
  branches, then the other tools; the same for each model, smallest model first. The results never decide the order.
- It stops when a batch is unfinished or not graded, when batches differ in the benchmark's version, the kind of machine
  or Claude Code (a sheet for each, then), and when that day has a sheet already (`--word <word>` names another).
- Leave no batch out because of its results. One that was stopped or spoiled is named in step 2.

Done: both files are in `bench/sheets/`.

## 2. Fill in each TO WRITE

Nothing else is typed. Use plain words, for a reader who was not there, and take the newest sheet as the example.

- **Machine:** system, processor, memory.
- **Settings:** how many recorded tasks ran at once, whether the live ones ran after or beside them, and the effort
  level. The first two are `WIDTH` in `bench/measure.py` and `batch` in `bench/run.py`, read at each commit in the
  page's second folded table: `git show <commit>:<file>`. No effort level is set unless
  `git grep effort <commit> -- 'bench/*.py'` finds one. Say which batches differ, and what recorded and live mean.
- **Tools:** what each version is, in under 30 words. For a browserd commit, what sets it apart from the ones above, and
  its branch: check it with `git log` and `git merge-base --is-ancestor`, as a later commit can lack what an earlier one
  has. Where two branches hold it, name the one that `git log` shows it was made for.
- **What happened:** only what changes how a number may be read, a bullet each: a fact in bold, then the tool, the model
  and the task it is about. Look for these, and write "Nothing." if there were none:
  - a batch that was stopped and carried on later, and why;
  - batches under another load, or on a commit of the benchmark that changed how runs are made;
  - a run that timed out, and runs set aside and done again (why is in the data folder's `_invalid/<run>/why.txt`);
  - a task that a tool is refused or never runs, so that its row is over other tasks (`bench/README.md` says which);
  - batches of that time that are not in the sheet, and why.

Done: `grep "TO WRITE" bench/sheets/*.md` finds nothing, and someone who reads only the page knows what ran, when, on
what, and what to look out for.

## 3. Check that it can be public

The repo is public. A sheet never holds an agent's reply, why a run failed in the grader's words, a page's or a mail's
text, a person's name, an address, an account, or a path with a user name. Task ids, versions, dates and numbers are
fine. `bench/sheet.py` copies none of it; what you wrote may.

Done: you read the page from top to bottom for these.

## 4. Leave it alone

A sheet that is committed is closed. Later batches get a sheet of their own, also when they repeat a tool and a model.
Only when its own runs were graded or done again is it made again: delete both files, run step 1, put your words back,
and say under "What happened" what was done again and when.

## To compare from sheets

Load each `.csv` with `csv.DictReader` and pair the runs on `task` and `rep`. First read both pages down to "Each task":
if the benchmark's version, the machine or Claude Code differs, the runs do not compare, and `seconds` do not where
another number of runs went at once. Leave out a task that one of the tools is refused or never runs; for cost alone,
also the pairs in which a run has no `cents`. Write what you find in your reply or an experiment's write-up, and name
the sheets there.
