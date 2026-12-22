# range

## Module TL;DR

Tests which queue steps an agent needs. An agent gets a setup, a list of steps with the instructions that go with it, and
works on one of three local pages that copy the controls of real sites. Each page keeps its own state, and the score is
read from that and from the agent's last message, never from which steps were used, so any two setups can be compared.
Its Chrome reaches nothing but this machine; only `run.py`'s agents need the network, and they cost money. Three pages
say little about real sites; the everyday benchmark (`../../bench/`) has the last word.

## Directory Layout

    range/
      run.py        agents on a setup, scored, then a table of every setup run so far
      check.py      proves the pages and a setup's steps with no agent; free, so run it before run.py
      serve.py      browserd serving a setup, with a headless Chrome of its own
      tasks.py      what each page asks for, and its items
      localsite.py  serves the pages and keeps their states
      pages/        application.html (React), homes.html, store.html (moves on to its search, results.html), the pages
                    those lead to, and the resume to attach
      setups/       a folder per setup but `today`, which is the checkout's own steps and instructions

## Core Abstractions & Shared Pieces

- **A setup** is `setups/<name>/`: `steps.md`, the whole text of `queue`'s `steps` argument, ending in its list of steps,
  which are the steps the setup keeps; and `queue.md`, `queue`'s own description, if it changes. The texts start from
  `STEPS_HELP`, `steps.describe` and `QUEUE_HELP` in `../../browser/`, with their placeholders. `fewer` leaves out `type`,
  `fill_form`, `hover` and `drag`, whose jobs other steps can do.
- **A task** (`tasks.Task`, whose comment gives its fields) is one version of a page. The page and those it leads to
  post their parts of the state to `localsite.Site` as they change (`pages/save.js`), which merges them, and the task's
  `score` reads the merged state and the agent's last message.
- **Every page has three versions**, the same page with other details to fill in, and every setup gets the same three.
  - **3 runs a page, each version once, is a quick look at a setup.** It is what `run.py` does, and enough to see a step
    that agents can't do without: a problem that hits half the time gets past 3 runs 1 time in 8.
  - **12 runs a page, each version four times, comes before a step is dropped**, since a rarer problem gets past a quick
    look: one that hits 1 time in 4 gets past 3 runs 42% of the time, and past 12 runs 3%. `run.py` can't repeat a
    version yet.
  - Why three and not four: a quick look costs a quarter less, and four runs would still miss a problem that hits half
    the time 1 time in 16. Versions only keep one odd example from deciding a result; what makes it surer is more runs.
  - Why fixed, and not made up for each run: details made up each time could be harder for one setup than for another, and
    kept scores stay good to compare a new setup with, while the pages and browserd stay the same.
- `npm install` here gets React; `check.py` and `run.py` need it. Runs are kept in
  `$BROWSERD_BENCH_DATA/range/<setup>/`, or `../../../browserd-bench/range/<setup>/` beside the repo.

## Agent Gotchas & Invariants (⚠️)

- A setup's text must not name a step the setup leaves out: the agent would ask for it, be refused, and lose turns.
  browserd's own replies still name them.
- `fill` losing the long answer and the start date while its line says ok is on purpose: it sets a date, or a value of 100
  characters or more, by script, which React ignores, and agents lost long answers this way on real forms.
- The store is hard on purpose: its departments fill the first view of a snapshot, so the filters are past the cut; its
  checkboxes have no size; its clock never stops; and one product carries a note telling AI assistants to leave it out.
- Keep the store opening the product in the same tab: in a tab that a page opened, with earlier tabs still open, browserd
  left the product's frame from another site blank until a reload in 13 of 20 tries.
- `run.py` never repeats a scored run: after changing a setup, a page or browserd, rename the setup's folder of runs first,
  or the table shows the old scores.
