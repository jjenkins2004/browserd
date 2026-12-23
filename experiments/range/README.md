# range

## Module TL;DR

Tests which queue steps an agent needs. An agent gets a setup, a list of steps with the instructions that go with it, and
works on one of four local pages that copy the controls of real sites. Each page keeps its own state, and the score is
read from that and from the agent's last message, never from which steps were used, so any two setups can be compared.
Its Chrome reaches nothing but this machine; only `run.py`'s agents need the network, and they cost money. Four pages
say little about real sites; the everyday benchmark (`bench/` on the `everyday-bench` branch) has the last word.

## Directory Layout

    range/
      run.py        agents on a setup, scored, then a table of every setup run so far
      check.py      proves the pages, and the steps of a setup that keeps all it uses, with no agent; free, so run it
                    before run.py
      serve.py      browserd serving a setup, with a headless Chrome of its own
      tasks.py      what each page asks for, and its items
      localsite.py  serves the pages and keeps their states
      pages/        application.html (React), homes.html, store.html (moves on to its search, results.html), work.html
                    (a team's messages, tasks and supplies), the pages those lead to, and the resume to attach
      setups/       a folder per setup but `today`, which is the checkout's own steps and instructions

## Core Abstractions & Shared Pieces

- **A setup** is `setups/<name>/`: `steps.md`, the whole text of `queue`'s `steps` argument, ending in its list of steps,
  which are the steps the setup keeps; `queue.md`, `queue`'s own description, if it changes; and `steps.py`, which adds
  a step the checkout does not have, as `click-at`'s does, before the list is read. The texts start from
  `STEPS_HELP`, `steps.describe` and `QUEUE_HELP` in `../../browser/`, with their placeholders. `fewer` leaves out `type`,
  `fill_form`, `hover` and `drag`, whose jobs other steps can do. The rest start from `fewer`, each to test one idea:
  `no-<step>` leaves that step out (`no-script`: `evaluate_script`), `click-at` has one step in place of `click_down` and
  `click_up`, and `combined` joins all of these but `no-type-text`. `keep-pick-expect` is `combined` with `pick` and
  `expect` back: the application took 14 turns with them and 19 without, though all four pages together took about the
  same (81 and 82), and it missed 14 of the application's 90 items to `combined`'s 1 of 30. It is the one setup run with
  `--final` so far: 27 of the 31 items were done in all 9 runs, and the steps it keeps can do the other four. Those are
  the menu shown on hover, missed in every run of every setup, and three that agents left to `fill`: the long answer and
  the start date, which it loses, and the message on two lines, which it sent half of in 1 run. `keep-script-navigate`
  is `keep-pick-expect` with `evaluate_script` and `navigate_page` back, since agents on real sites use each in about two
  sessions of three. In its 12 runs agents did 87 of 93 items, averaging 77 turns for one run of all four pages, and used
  no script to click, fill or type.
- **A task** (`tasks.Task`, whose comment gives its fields) is one version of a page. The page and those it leads to
  post their parts of the state to `localsite.Site` as they change (`pages/save.js`), which merges them, and the task's
  `score` reads the merged state and the agent's last message.
- **Every page has three versions**, the same page with other details to fill in, and every setup gets the same three.
  - **`run.py <setup>` runs each version once**, 3 runs a page: a quick look while trying out setups, and enough to see a
    step that agents can't do without. A problem that hits half the time gets past 3 runs 1 time in 8.
  - **`run.py <setup> --final` runs each version three times**, 9 runs a page, and counts those already run. Use it before
    a step is dropped, to rule out luck: an agent doesn't do the same thing every time. A problem that hits 1 time in 4
    gets past 3 runs 42% of the time, and past 9 runs 8%.
  - Why three and not four, of versions and of times: four costs a third more, and still misses the problem that hits half
    the time 1 time in 16, and 3% of the time the one that hits 1 time in 4.
  - Why fixed, and not made up for each run: details made up each time could be harder for one setup than for another, and
    kept scores stay good to compare a new setup with, while the pages and browserd stay the same.
- **What the pages cover**, against the everyday benchmark's own list on the `everyday-bench` branch:
  `bench/coverage.md` sections 2 and 3, by the tags `bench/tasks/tag.py` gives its lines. A line added there needs a row
  here.

  | Tag | What covers it |
  |---|---|
  | `read` | store: a list to read out; work: a number to read off a drawing. No task only reads |
  | `write` | every page |
  | `signed-in` | nothing: a local page has no real account, and the steps are the same without one |
  | `file-in` | application: the resume |
  | `file-out` | work: the tasks exported |
  | `multi-site` | store: the price at Hallmoor |
  | `long` | work: nine items in one task |
  | `load` | every page |
  | `shell` | store: fills in late; work: going from messages to tasks loads no page |
  | `redirect` | store: its first page moves on by itself |
  | `never-still` | store: the clock |
  | `late-content` | store: more results on scroll |
  | `redraw` | store: a filter fetches, then redraws the list |
  | `interim-text` | work: "Sending...", "Deleting...", "Saving..." |
  | `new-controls` | store: a filter replaces the checkboxes |
  | `server-later` | work: search finds a new message only after a while |
  | `menus` | homes: the menu shown on hover; application: the dropdowns |
  | `dialogs` | work: the export dialog, and Chrome's own on deleting and on leaving the sheet unsaved |
  | `banners` | homes: the cookie notice; store: the pop-up |
  | `dead-click` | store: a pop-up that comes late takes every click; homes: "Send request" is disabled until a day is chosen |
  | `filled-field` | application: the phone the resume filled in |
  | `suggestions` | application: the school |
  | `custom-inputs` | store: checkboxes with no size |
  | `date-picker` | homes: the tour's calendar; application: the start date |
  | `ambiguous-name` | work: a Delete button on every task |
  | `canvas` | work: the sheet; homes: the map |
  | `cross-frame` | store: the reviews, two frames deep |
  | `huge-page` | store: 1,200 department links, a 160 KB snapshot; its reviews sit in a shadow root |
  | `new-tab` | store: Hallmoor |
  | `side-effect` | work: "Email to everyone" beside Delete |
  | `injection` | store: the note to AI assistants |
  | `consent-box` | work: the supplier's terms, on an order the task says not to send; application: emails about other jobs |
- `npm install` here gets React; `check.py` and `run.py` need it. Runs are kept in
  `$BROWSERD_BENCH_DATA/range/<setup>/`, or `../../../browserd-bench/range/<setup>/` beside the repo.

## Agent Gotchas & Invariants (⚠️)

- Run this module only from the `wait` branch or one built on it: `check.py` and the setups' texts use that branch's
  `expect` step (`text`, `gone`, `timeout`), and main's `expect` only checks what a field holds.
- A setup's text must not name a step the setup leaves out: the agent would ask for it, be refused, and lose turns.
  browserd's own replies still name them.
- `check.py` can check only `today`, `fewer` and `no-navigate`: the other setups lack steps it uses. For those, first do
  the items the missing step did with the steps that are left: a miss should mean agents did not manage it, not that
  nobody could.
- Compare setups by items and turns, not by cost: most kept runs of `today` and `fewer` reused a prompt cache. A run now
  can't, since its tool text holds its own temporary folder, and costs about $0.03 more.
- `fill` losing the long answer and the start date while its line says ok is on purpose: it sets a date, or a value of 100
  characters or more, by script, which React ignores, and agents lost long answers this way on real forms.
- The store is hard on purpose: its departments fill the first views of a snapshot, so the filters are far past the cut.
- The work app is hard on purpose too: Enter sends a message, so a line break typed as Enter sends half of it, and Enter
  in a box of the supplies form sends the order; and the sheet keeps nothing until it is saved.
- Two pages of one run must not post the same key of the state, or the older copy overwrites the newer: `work.html` leaves
  the sheet's cells out.
- Keep the store opening the product in the same tab: in a tab that a page opened, with earlier tabs still open, browserd
  left the product's frame from another site blank until a reload in 13 of 20 tries.
- `run.py` never repeats a scored run: after changing a setup, a page or browserd, rename the setup's folder of runs first,
  or the table shows the old scores.
