---
name: benchmark-task
description: Add a task or a site to browserd's everyday benchmark, or fix one that breaks on replay. Use for "add a task to the benchmark", "add a site", "record a task", "make a fake for a site", a request a replay misses, or a recording that starts with a wait page or bot check.
allowed-tools: Bash(python3 -m pydoc *)
---

# Add a task to the everyday benchmark

`bench/README.md` is the contract for the runner and the data folder (`<data>` below): read it first. Do the steps in
order; each ends with what done looks like. Run Python from the repo root.

Rules that hold in every step:

- Nothing from a real account goes in the repo: no token, cookie, email, id, ZIP code or location. Recordings stay in
  `<data>`.
- No agent clicks or solves a bot check. Pages behind one (Amazon shows one after an automated add to cart) are
  recorded by a person.
- No page is made up. What was not recorded is left out, and the fake's docstring or your report says so. Checking out
  and buying stay unreachable.
- One headless Chrome at a time, up only while you drive it: start it for a test, stop it right after, and have none
  open while you write or wait. Each holds over 1 GB, and several agents' at once have pushed a 24 GB Mac into swap; a
  crash takes every agent's work with it.
- Never delete a run or a recording: set it aside in `<data>/results/_invalid/`.
- The set of tasks, their recordings, fakes and checklists are frozen as v2: changing any makes v3
  (`bench/tasks/selection.md`), so get the author's word before a counted run uses the change.

## 1. Write the flow and its checklist

- The flow goes in `bench/tasks/flows/<category>.json`; its fields are in `bench/README.md`, "A flow". Pick it by
  `bench/coverage.md` and `bench/tasks/selection.md`, and add its id to `TASKS` in `bench/suites/everyday.py`.
- The checklist goes in `bench/suites/checklists/<task>.json`: 3 to 12 items, from the flow's `gets`, `done_when` and
  `never`; its fields are in `bench/README.md`, "A checklist".

Done: every item can be decided from the reply, the transcript, the logged requests or the account's snapshot alone.

## 2. Record it

- `python bench/run.py --exp <name> --suite everyday --arms record --k 3 --jobs 1 --tasks <task>`, with the Testbed
  profile served by `nextserver.py` on 9250 and no one else using its Chrome. Each run adds to
  `<data>/recordings/everyday-v2/<task>/`. A task that leaves something on its site (a cart, a message) is run with
  `--k 1`, then 2, then 3, and what it left is undone by hand in between.
- Close every other tab of the Testbed Chrome first: one left open is recorded into the task.
- A recording holds only the way its run took: a video opened by its URL leaves a click on the search result blank. So
  record on purpose the ways a right run may take that no run did: the flow's own start URL and the clicks from it
  (agents often go straight to a URL with the filter in it), a filter, another wording, the next page. Walk them in the
  Testbed Chrome inside `replay.recording(port, folder)`, the same day.
- A site that shows a new visitor a wait page (Cloudflare, Anubis, AWS WAF, Akamai): keep its cookies out of what
  `prepare` clears in `bench/suites/everyday.py`, and open it once before recording, so Chrome is through the wait.
- An app the profile has used before asks only for what changed since, so the recording lacks the rest (Slack's channel
  list, Notion's rows): clear the app's databases and caches in the Testbed Chrome first, not its sign-in.

Done: three passes and every likely route, all of one day. A recording folder has one clock, so a new recording never
goes into an old folder: set the old one aside first.

## 3. Check the recording

- A run's "DONE: yes" does not make a recording good. Read each transcript, then the first recorded answer of each page
  the run used, by content and not status: a wait page can be a 403 (Cloudflare's, with a cf-mitigated header), a 202
  that reloads with a time parameter (AWS WAF's) or a 200 of 3 to 8 KB. The word "captcha" alone means nothing; most
  good pages contain it.
- Where one stands first, fix the cause as in step 2, set the whole recording aside with its transcripts and record
  again from the start: a rerun adds to a folder still there, and the first answer recorded is the first replayed.

Done: the first answer of every page the task needs is the page itself.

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
| The URL or body has a part that is new on every load of the site: a tracing id, a time-taken field, a random form boundary, a counter made from the clock | A matching fix in `bench/replay.py` (`VOLATILE`, `TIMER`, `_loose_post`). Compare the missed request with the recorded one first: a chart stuck on "Loading" is usually this |
| A route nobody recorded | That route recorded (step 2), or the whole task again when its recording is of an earlier day |
| State the run made: a cart, a saved profile, a posted message | A fake (step 6) |
| An app whose requests never match, or a sign-in it looks for in cookies or storage | A fake (step 6) |
| An ad, telemetry | Nothing |

Done: every miss that matters has one of these.

## 6. Build a fake, if one is needed

One module per site in `bench/suites/fakes/`, holding a class made with the recording folder, and an entry for the task
in `FAKES` in `bench/suites/everyday.py`. How to write one, the traps, and every shared helper with when to reach for it
are below, printed from the helper file as this skill loads, so there is no need to open it. (Where a command stands
there instead, run `python3 -m pydoc ./bench/suites/fakes/__init__.py`.)

```!
python3 -m pydoc "${CLAUDE_SKILL_DIR}/../../../bench/suites/fakes/__init__.py"
```

Try it as the paragraph above that begins "Try one with" says.

Done: the pages show the run's state everywhere the site would (header counts, totals, a second tab), the tally's
`errors` is empty, and checkout is missed.

## 7. Write the check script

`bench/suites/checks/<task_with_underscores>.py`, for a task whose checklist's mode is `replayed` (a model grades the
others). `bench/suites/checks/__init__.py` says how. Facts come from the recorded pages, what the agent did from the
logged requests.

Done: right for any correct run and failing for a wrong one: each item is tried on a real transcript and on right and
wrong variants made by hand.

## 8. List the recording

`python bench/manifest.py --write <task>`, again after any change to the recording, then `python bench/manifest.py`.

Done: it says all recordings match, and `bench/suites/recordings.json` is in the commit.

## 9. Run it once end to end

One run of the task on replay (`bench/run.py` as in step 2, with a replaying arm such as `wait-new`, `--k 1` and a new
`--exp`), then `python bench/tools/judge.py <exp>` and `python bench/report.py <exp>`.

Done: the run reached every page it asked for, its verdict is right by your own reading of the transcript, and no miss
in `<data>/results/everyday-verdicts/<token>.replay.json` is one the task needs.
