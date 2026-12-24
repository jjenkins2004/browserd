---
name: benchmark-task
description: How to add a task or a site to browserd's everyday benchmark, record one, write its fake (bench/suites/fakes/) or the lines it is graded on, or fix one that breaks on replay. Load it before you answer a question about any of these or open their files; it lists the fakes' shared helpers and which to use when. Use for "add a task to the benchmark", "add a site", "record a task", "make a fake for a site", "which helper", a URL that never matches the recording, a missed request, a wait page or bot check in a recording.
allowed-tools: Bash(python3 -m pydoc *)
---

# Add a task to the everyday benchmark

`bench/README.md` is the contract for the runner and the data folder (`<data>` below): read it first. Do the steps in
order; each ends with what done looks like. Run Python from the repo root.

Rules that hold in every step:

- Nothing from a real account goes in the repo: no token, cookie, email, id, ZIP code or location. Recordings stay in
  `<data>`.
- No agent clicks or solves a bot check: a person clears it. Amazon shows one after an agent's click; once it was
  cleared, an agent could record there for about five minutes.
- Checking out and buying stay unreachable.
- One headless Chrome at a time, up only while you drive it: start it for a test, stop it right after, and have none
  open while you write or wait. Each holds over 1 GB, and several agents' at once have pushed a 24 GB Mac into swap; a
  crash takes every agent's work with it.
- Never delete a run or a recording: set it aside in `<data>/_invalid/`.
- The set of tasks, their recordings, fakes and lines is a version: changing any makes the next one
  (`VERSION` in `bench/suites/everyday/__init__.py`), so get the author's word before a counted run uses the change.

## 1. Write the flow and say what is graded

- The flow goes in `bench/tasks/flows/<category>.json`; its fields are in `bench/README.md`, "A flow". Pick it by
  `bench/coverage.md` and `bench/tasks/selection.md`, and add its id to `TASKS` in `bench/suites/everyday/__init__.py`
  and its object, `TASK`, a `Recorded` or a `Live`, in `<task_with_underscores>.py` there, with `lines=[]` until step 7. Name in
  `sites` every site a run may open in a tab: which runs go side by side depends on it.
- Say in words what a run is graded on: 3 to 12 lines, from the flow's `gets`, `done_when` and `never`. Each is a fact
  the reply must report, a state the run must leave or a never (`bench/README.md`, "A line"); how the agent got there is
  no line. Step 7 writes them as code.

Done: every line can be decided from the reply, the logged requests, the account's snapshot or the tabs the run left
open.

## 2. Record it

- `python bench/record.py --tasks <task>`, in a terminal, with the Testbed profile served by `nextserver.py` on 9250
  from a worktree of the `wait` branch (the `needs` files use its `expect` step) and no one else using its Chrome. It
  makes three passes, records the routes, checks each as it lands, and lists the recording. Its docstring says the rest:
  read it. Quit that Chrome first: the command then starts it with no other tab and with pages of 1200x836, the size
  replays run at, which some requests carry (Google Maps'). It refuses to record at another size or while a site is open
  in a tab.
- What the task needs besides its runs goes in `bench/suites/needs/<task>.json`; `needs/__init__.py` there says what
  each key is. Write it before the first pass:
  - Routes. A recording holds only the way its run took: a video opened by its URL leaves a click on the search result
    blank. So give each fixed page a right run may open that a recorded one may not: the flow's own start URL and the
    clicks from it. Of what each run chooses for itself (search words, a filter, a sort, a later page, an item), record
    only enough for a fake to answer the rest from (step 5).
  - A site that shows a new visitor a wait page (Cloudflare, Anubis, AWS WAF, Akamai): keep its cookies and visit it
    once before each run and route, so Chrome is through the wait.
  - An app the profile has used before asks only for what changed since, so the recording lacks the rest (Slack's
    channel list, Notion's rows): clear its databases and caches, which leaves its sign-in.
  - What a run leaves on its site (a cart, a message): a visit undoes it where a script may, a person where it is
    removed for good.
- After changing a route, run the command again the same day: it records only what is missing. Do the same when a bot
  check ended one: right after a person clears it, or some hours later if there is nothing to clear.

Done: three passes and every likely route, all of one day. A recording has one clock, so once that day is over
`record.py` adds nothing to it: `--again` sets it aside with its runs and records the task from the start.

## 3. Check the recording

- A run's "DONE: yes" does not make a recording good. Read each transcript, then the first recorded answer of each page
  the run used and of its data calls, by content and not status: a wait page can be a 403 (Cloudflare's, with a
  cf-mitigated header), a 202 that reloads with a time parameter (AWS WAF's) or a 200 of 3 to 8 KB. The word "captcha"
  alone means nothing; most good pages contain it.
- `record.py` sets a run aside when it finds one of the wait pages, bot checks and sign-in pages it knows. For another
  kind, add its mark to `CHECK` or `WALL` in `bench/landing.py`, fix the cause as in step 2 and record again from the
  start with `--again`: the first answer recorded is the first replayed.

Done: the first answer of every page and data call the task needs is the real one, not a check.

## 4. Walk it on replay

- `python bench/tools/replaychrome.py <task> <url> --days 30` opens a page in a Chrome of its own with no network, and
  lists what was missed; its docstring shows how to click through. Always with days, since a fresh recording hides clock
  bugs. Never walk in the Testbed Chrome, whose live connection hides leaks.
- Walk every route of the task, not only the one recorded. Compare values on the page with the recorded data: a page can
  look right and show a stale or empty number, as moving prices come over a WebSocket, which a replay never connects.
- A page that reloads itself may be in another colour scheme than the one recorded (YouTube, signed out): emulate the
  recording Chrome's, dark, with `page.call("Emulation.setEmulatedMedia", ...)`.

Done: each route shows what the live site showed, and you have a list of the misses that matter (not ads, which mostly
miss, nor a request that names today's date, which misses only because of `--days`).

## 5. Decide what each miss needs

| What was missed | What it needs |
|---|---|
| The URL or body has a part that is new on every load of the site, or changes with the page's version or the list it came from: a tracing id, a time-taken field, a random form boundary, a counter made from the clock | A matching fix in `bench/replay.py`: a row in `SITES` for one site's, `VOLATILE` or `TIMER` for any site's. Compare the missed request with the recorded one first (a chart stuck on "Loading" is usually this), and check that two recorded requests that differ only in that part (`entries.jsonl`) got the same data (their `body` files in `bodies/`). If their data differs a little, say one has a field the other lacks, the row goes in `LAST`, which leaves the part out only once nothing matches with it in |
| A fixed page that the task itself leads to and nobody recorded: an article, a form, a fixed list | That route recorded (step 2), or the whole task again when its recording is of an earlier day |
| A recorded page, asked for at another address of it: a slash at the end, other letter case | The task's own fake or, for a task without one, `bench/suites/fakes/addresses.py` (step 6) |
| A way through the site that each run chooses for itself: its own search words, a filter, a sort, a later page, any item of a list | A fake that answers it from what the recording holds (step 6). One more recorded route covers that route only, and the next run takes another |
| State the run made: a cart, a saved profile, a posted message | A fake (step 6) |
| An app whose requests never match, or a site whose calls carry another visitor's id because the replay lacks the cookies its server set (`target.py`'s `Visitor`) | A fake (step 6) |
| Nothing, but the page asks to sign in: a replayed task runs on a profile signed in to nothing, and the app looks in cookies or storage | A fake that seeds a made-up sign-in, as `slack.py` does (step 6) |
| An ad, telemetry | Nothing |

Done: every miss that matters has one of these.

## 6. Build a fake, if one is needed

A module in `bench/suites/fakes/` holding a class made with the recording folder;
pass that class to the task's object (`bench/suites/everyday/<task_with_underscores>.py`). How to write one, the traps,
and every shared helper with when to reach for it are below, printed from the helper file as this skill loads, so there
is no need to open it. (Where a command stands there instead, run `python3 -m pydoc ./bench/suites/fakes/__init__.py`.)

```!
python3 -m pydoc "${CLAUDE_SKILL_DIR}/../../../bench/suites/fakes/__init__.py"
```

Try it as the paragraph above that begins "Try one with" says.

Done: the pages show the run's state everywhere the site would (header counts, totals, a second tab), the tally's
`errors` is empty, and checkout is missed.

## 7. Write the lines

They go in the task's object, `lines=[...]` in `bench/suites/everyday/<task_with_underscores>.py`; `lines.py` there has
the kinds and `bench/README.md`, "A line", says what each check gets and returns. Start from a task like it.

- Work a right value out from the recorded pages (`recording.pages`), never write it in the module: recording the task
  again may change it. Only a value the task's own goal gives, such as an answer to put in a form, or a fixed one on a
  live site, which has no recording, is written there. A page's own data (JSON in a script tag, an attribute or an API's
  answer) is steadier than its markup. A value that no recorded answer holds and only the drawn page shows is saved by
  `record.py` as text: name the page under `texts` in the task's `needs` file.
- Where the task's fake made what the run saw, make the fake from `recording.folder` and ask it, as
  `collect_rows_03.py` does: the line then goes by what the run was served, not by a recorded page it never saw.
- A task is recorded 2 or 3 times, and a run is given a page's first version at its first load, the next at its next. So
  a fact has a right value for each version, unless the task's fake serves one version at every load, as `mapquest.py`
  does: then only that version's value is right.
- For what a run opened, searched or sent on a replayed site, declare `REQUESTS`: they look alike on every arm. For what
  it left in the test Google account, declare `ACCOUNT`, the snapshot taken after the run: a task with no replayed site
  has no requests, and a live site's posts are in none. For what a page holds at the end, such as a form's fields,
  declare `PAGE` and give the object's `page` a regex that the page's address matches: the check gets each tab left open
  there, as `testbed_tabs.js` saved it, and the line is unmet when there is none. Do not declare `CALLS`, the run's
  browser calls, as no task does now: their wording differs between browserd builds.
- A missed request showed the run nothing, or `replay.NOT_FOUND` where it asked for a tab's page, so it opened no page
  and set no filter (`requests.answered` leaves it out), yet the run did send it, so it breaks a never.
- Whether the reply reports a fact is the model's to say: no pattern on the reply. Say in the right value how loosely it
  may be told. Where an extra row would make the reply wrong, say `exactly these` or `and no others` in it: without
  those words the model may pass a reply that has one.
- Let a check raise when the recording lacks what it should hold: the run is then left ungraded, as the recording failed
  and not the run.

Done: right for any correct run and failing for a wrong one: each line is tried on a real run and on right and wrong
variants made by hand.

## 8. List the recording

`record.py` lists what it recorded. After any other change to the recording, `python bench/manifest.py --write <task>`,
then `python bench/manifest.py`.

Done: it says all recordings match, and `bench/suites/recordings.json` is in the commit.

## 9. Run it once end to end

`python bench/measure.py HEAD --k 2 --tasks <task>` serves browserd, runs the task twice on replay, grades
both runs and shows the result. Quit the Testbed and Replay Chromes and the server on 9250 first: it refuses to start
while they are open.

Done: both runs reached every page they asked for (the report lists the others under its table), each verdict is right
by your own reading of the transcript, and no miss in the run's `.replay.json`, beside its transcript, is one the task
needs.
