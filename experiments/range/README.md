# range

## Module TL;DR

Tests which queue steps an agent needs. An agent gets a setup, a list of steps with the instructions that go with it, and
works on one of three local pages that copy the controls of real sites. Each page keeps its own state, and the score is
read from that, never from which steps were used, so any two setups can be compared. Its Chrome reaches nothing but this
machine; only `run.py`'s agents need the network, and they cost money. Three pages say little about real sites; the
everyday benchmark (`../../bench/`) has the last word.

## Directory Layout

    range/
      run.py        agents on a setup, scored, then a table of every setup run so far
      check.py      proves the pages and a setup's steps with no agent; free, so run it before run.py
      serve.py      browserd serving a setup, with a headless Chrome of its own
      tasks.py      what each page asks for, in four versions, and its items
      localsite.py  serves the pages and keeps their states
      pages/        application.html and form.html (React), homes.html and the lists.html it links to, and the resume to
                    attach
      setups/       a folder per setup but `today`, which is the checkout's own steps and instructions

## Core Abstractions & Shared Pieces

- **A setup** is `setups/<name>/`: `steps.md`, the whole text of `queue`'s `steps` argument, ending in its list of steps,
  which are the steps the setup keeps; and `queue.md`, `queue`'s own description, if it changes. The texts start from
  `STEPS_HELP`, `steps.describe` and `QUEUE_HELP` in `../../browser/`, with their placeholders. `fewer` leaves out `type`,
  `fill_form`, `hover` and `drag`, whose jobs other steps can do.
- **A task** (`tasks.Task`, whose comment gives its fields) is one version of a page. The page posts its whole state to
  `localsite.Site` as it changes (`pages/save.js`), and the task's `score` reads the last state posted.
- `npm install` here gets React; `check.py` and `run.py` need it. Runs are kept in
  `$BROWSERD_BENCH_DATA/range/<setup>/`, or `../../../browserd-bench/range/<setup>/` beside the repo.

## Agent Gotchas & Invariants (⚠️)

- A setup's text must not name a step the setup leaves out: the agent would ask for it, be refused, and lose turns.
  browserd's own replies still name them.
- `fill` losing the long answer and the start date while its line says ok is on purpose: it sets a date, or a value of 100
  characters or more, by script, which React ignores, and agents lost long answers this way on real forms.
- `run.py` never repeats a scored run: after changing a setup, a page or browserd, rename the setup's folder of runs first,
  or the table shows the old scores.
