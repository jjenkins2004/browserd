# Experiments

What was tried on browserd and what came of it. Nothing here ships (`.gitattributes` leaves `/experiments` out of
releases), and nothing in `browser/` imports from here. The benchmark is not an experiment: it is in `../bench/`.

## Experiments

### 2026-12-24 sixteen-steps: retired
- **Question:** what do the 16 kinds of step chosen in `range` change on real tasks, against the 22 before?
- **Answer:** a run cost 1.72 cents less by Claude Code's own count (15.70 to 13.98; 95% range 0.24 to 3.15) and took
  1.14 fewer model replies. Two gaps can be luck: 3.91 s faster of 40.90 (p 0.08), and 112 of 120 runs passed against
  115 (p 0.54). That is the everyday benchmark V4: 40 tasks, 3 runs each, Sonnet 5.5. Under half of the 1.72
  cents could be traced: `click_at` presses a point in one step, not three (0.41); Meta+A now selects all on a
  Mac (0.24); probably, a new sentence on reading lists by script (0.18). The rest is luck or was not traced.
- **Not tested:** the shorter list by itself, since all of it came in one commit; and the two versions side by side:
  one ran after the other, so a slow hour would count against only one.
- **Didn't work:** without `hover` on an element, the one Slack task, whose buttons show only under the pointer, took
  17.7 replies, not 9.7, in part for that. Scripts that read too little caused 3 of the 8 failed runs.
- **Now in:** `519fa7e` (on `main`): `click_at` in `browser/steps/pointer.py`, `selectAll` in
  `browser/tabs/patch_devtools.mjs`, `STEPS_HELP` in `browser/queue_tools.py`.
- **Reopen if:** more tasks show controls only under the pointer: try `hover` again. To explain the saving, test
  list, Meta+A and sentence one at a time.
- **Full write-up:** `git show ec9178d:experiments/findings/sixteen-steps.md`. Raw data: `../browserd-bench/results/`
  has `2026-12-24_17-41-03_781f012` (22 steps) and `2026-12-24_19-35-03_86adc34` (16).

### 2026-12-24 adaptive-wait: retired
- **Question:** Should browserd's wait after an action (the page still for 50 ms, 5 s at most) fit the connection?
- **Answer:** No, both limits stay, and single requests get none. Of 323 other settings of the three, replayed on
  3,942 waits of agents' real browsing on 317 sites, two did no worse on any count; the better saves 4 ms a wait.
  The time went to a bug: a replaced page's requests held the wait to 5 s. Fixing it cut the mean wait from 343 to
  286 ms.
- **Not tested:** real slow internet (only simulated, mostly on guessed numbers), and agents working with other limits.
  Left open: even with the fix, 189 waits in 1,000 end before the page asks for something it needs.
- **Didn't work:** Giving up on a request after 2 s: 265 ms a wait, but 3.8 in 1,000 cut off, not 1.3. A pause of 100
  ms: 396 ms, and 158 in 1,000 still end too early. The best adapting rule won only in simulation, mostly because
  requests were lost there at a guessed rate; in the real records 1 needed request in 39,000 got no answer in 10 s.
- **Now in:** no new limit: `QUIET` and `CAP` in `browser/records/settle.py` stand. For the fix see request-ends.
- **Reopen if:** the records show many unanswered requests, or waits often reach 5 s (35 of 1,637 on 2026-12-24).
- **Full write-up:** `git show ec9178d:experiments/findings/adaptive-wait.md`. Raw data: the simulation's in
  `../browserd-bench/wait/2026-12-24-adaptive/` (485 MB); the scripts of the replay on real waits were not kept.

### 2026-12-24 request-ends: retired
- **Question:** Which requests does Chrome never report the end of, so that browserd waits its full 5 s for nothing?
- **Answer:** Two kinds, on Chrome 159. A web worker's own script (code a page runs in the background): its request has
  the worker's id; 69 of 10,206 requests on 64 recorded pages did, and none of those ended. And what a replaced page
  left open: no word in 9 of 9 page changes. browserd now ends the first as it is sent, the second as its page goes:
  after a link the wait fell from 5.00 s to under 0.1, in local cases run three times each.
- **Not tested:** other Chrome versions; what the fixes alone save an agent. The false 5 s hid late loading too: of 16
  recorded pages, a map search was now let go with 8% of its text and a hotel search with 48%, cause unknown.
- **Didn't work:** Knowing a worker's script by its empty loader id (a paint worklet's, which is answered, has one too).
  Left unfixed: a tab that closes before it loads holds the wait 5 s; after Back the log keeps the load as open.
- **Now in:** `on_Target_targetCreated`, `_drop_document` and `_over` in `browser/records/recorder.py` (95c1546, 781f012).
- **Reopen if:** waits reach 5 s on a request Chrome never ends, or a new Chrome changes what it reports.
- **Full write-up:** `git show ec9178d:experiments/findings/{web-workers,replaced-pages}.md`. Raw data: none kept;
  the scripts in `experiments/request-ends/` at that commit rerun the local cases, not the recorded pages.

### 2026-12-22 range: retired
- **Question:** which of the 22 kinds of step a queue could hold (`click`, `fill` and so on) does an agent need?
- **Answer:** 16, as far as four local pages with real sites' controls can show. In 12 runs, 3 a page, agents on Sonnet
  5.5 did 87 of 93 items with them, like attaching a file. `click_at` replaced `click_down` and `click_up`; `type`,
  `paste`, `fill_form`, `hover` and `drag` went, since other steps do their jobs.
- **Not tested:** real sites (`sixteen-steps` did those), other models, and the 16 beyond 3 runs a page. What the 22
  scored on all four pages is not recorded.
- **Didn't work:** without `type_text`, agents sent a two-line message in halves. Without `pick` and `expect`, a job
  form took 19 turns, not 14, though it missed fewer items (1 of 30 against 14 of 90) and all four pages together took
  about the same (81 and 82). `evaluate_script` and `navigate_page` stayed because agents on real sites use each in
  about two sessions of three, not because of a test. The menu that shows only on hover was missed in every run of every
  step list tried.
- **Now in:** `519fa7e` (on `main`): `STEPS` in `browser/steps/pointer.py`, `LEFT_OUT` in `browser/steps/plan.py`.
- **Reopen if:** a step is to be added or dropped. To bring the test back:
  `git checkout 7220009 -- experiments/range tests/throwaway.py`.
- **Full write-up:** `git show 7220009:experiments/range/README.md`. Raw data: its 168 runs were deleted on 2026-12-29.

### 2026-12-16 blind-plans: retired
- **Question:** do agents learn from browserd's tool text that steps wait by themselves, and when to check a page?
- **Answer:** mostly. Agents saw the tool list and a described task and wrote out their calls; none ran. With the last
  text, all 9 plans for a slow page waited for it, and 3 of 30 plans put a timeout on some other check; 8 of 30 did with
  the text before, which said `expect`, the step that checks a page, "looks for 2s" (p 0.18, so maybe chance). 105 plans
  for 5, then 10 made-up tasks on claude-sonnet-5-5, counted from the transcripts on 2026-12-29.
- **Not tested:** other models; live pages. The owner's instruction files were most likely in the prompts (`b4b82fe`).
- **Didn't work:** three steps for one job (`wait`, `wait_for`, `expect`): 4 of 6 dashboard plans waited for a "Loading"
  text the task never mentions, 0 of 6 once `expect` was alone. A rule alone ("a timeout only for work you have seen
  still going"): all 8 agents asked why they broke it said it was in front of them and they had not applied it.
- **Now in:** `expect` in `browser/steps/checked.py`, `STEPS_HELP` in `browser/queue_tools.py` (`f9994a3`, `68647f3`).
- **Reopen if:** that text is rewritten, or benchmark agents start to pad checks with timeouts.
- **Full write-up:** `git show ec9178d:experiments/steps/README.md`, the method only; to rerun, take the folder from
  `7220009`, which keeps those instruction files out. Raw data: `../browserd-bench/steps/`, kept.

### 2026-12-14 wait: retired
- **Question:** when is a page ready after an action, and which wait should browserd have?
- **Answer:** once nothing it waits on is open and nothing changed for 50 ms, 5 s at most; browserd now does this after
  each action. On 40 everyday tasks, most replayed from recordings, three runs each on Sonnet 5.5, from `a1e8839` (without
  it) to `781f012` (with it and two fixes): 45.8 to 40.9 s a run (95% interval 1.0 to 8.8 s saved), 116 to 115 of 120
  passed. The `wait` step went with it: agents had written 334, and wrote only 28 `expect` checks in their place.
- **Not tested:** whether the fixes made the gain (0.5 s without them, on older recordings); today's rule on the
  study's cases, where its first version passed 317 of 522 runs on made-up pages (next best 131) but 14 of 51 on real
  sites (agent-browser's 26). It ended 189 of the 522 early: at a pause before the effect (99), on work it ignores,
  like images (57), or after 5 s unanswered (33). Known miss: a download begun after its click ends.
- **Didn't work:** a `wait` for 2 s of stillness (ended a median 2.2 s late); agent-browser's rule (on the made-up
  pages 66 runs hung, 317 early); holding for the action's timers (Chrome's trace took up to 6.1 s to read).
- **Now in:** `browser/records/settle.py` (`Settling`; "The wait's rule" in its README), on main since `f2f7ec5`.
- **Reopen if:** waits often reach 5 s, late downloads fail more tasks, or Chrome shows one tab's timers live.
- **Full write-up:** `git show ec9178d:experiments/findings/wait-design1.md`. Raw data: `../browserd-bench/wait/`, and
  both batches in `../browserd-bench/results/`; older ones were deleted 2026-12-29.

### 2026-12-14 flow-run: retired
- **Question:** what do real pages do after an agent's action, and for how long?
- **Answer:** they pause and go on, so quiet does not prove a page done: 500 ms or more of quiet, then more change, came
  after 19% of clicks and 35% of navigations. On pages that then stayed still for 2 s, the last change came a median
  0.85 s after a click (90% within 3.25 s) and 2.65 s after a navigation (90% within 6.4 s). From 1,971 steps of 176
  tasks on real sites, one run each by a Sonnet agent, 153 done. This is why `expect` waits 5 s: of 804 click, typing
  and key steps, 99.6% had no late effect after the built-in wait's end, or one within 5 s of it (2 s: 98.1%).
- **Not tested:** when each effect was truly done; a late change may be the page's own noise, so the quiet figures are
  upper bounds. The built-in wait's end was estimated, and the page's background requests were left out by a hand list.
- **Didn't work:** waiting for every request to end: one was still open 5 s after it was sent in 59 of 282 navigations
  and 22 of 538 clicks. `expect`'s first 2 s, never measured: agents took it for a deadline and added timeouts.
- **Now in:** `SETTLE` in `browser/steps/checked.py` (`68647f3`).
- **Reopen if:** `expect` often fails at 5 s on work that then lands.
- **Full write-up:** `git show ec9178d:experiments/findings/wait-flow-run.md`; the 5 s is in `wait-design1.md` there.
  Raw data: `../browserd-bench/wait/2026-12-14-use-run/`.

### 2026-10-06 own-profiles: retired
- **Question:** when each tool drives a real Chrome on a profile of the user's own, does browserd pass more tasks than
  Playwright MCP, chrome-devtools-mcp (its own engine, bare) and Claude in Chrome, and in what time and cost?
- **Answer:** it ties the first two (every gap within noise) and beats Claude in Chrome on forms (p=0.016) and widgets
  (p=0.031). Passed, in the question's order: MCP-Universe, lookups on live sites, 38, 31, 32, 38 of 48; FormFactory,
  forms, 29, 29, 30, 22 of 50; WebGames, widgets and games, 47, 47, 45, 41 of 51; MiniWoB++, small drills, 76, 73,
  74, 71 of 76. In all 91, 123, 96, 145 min and $15.57, $13.85 (less two timed-out runs, cost unknown), $17.43, $20.00.
  900 runs, `claude-sonnet-5-5`, Windows.
- **Not tested:** other models; sites known for bot checks (`botwall`, 20 sites, built but never run in full).
- **Didn't work:** two earlier batches, thrown out because Chrome draws no covered window and no tab behind another: an
  editor covered three tools' Chromes, then Claude in Chrome's tab sat behind a blank one. Claude in Chrome left 14 of
  50 forms unsent: 12 over a PDF it may not read, 2 over a Social Security number.
- **Now in:** nothing in `browser/`; the root README's table and the public page `findings/own-profiles.md`.
- **Reopen if:** the root README should compare a newer browserd (this was 50e461f), another model or another tool.
- **Full write-up:** `git show ec9178d:experiments/findings/own-profiles.md`; the suites' code: `experiments/bench/` at
  the tag v1.1.2. Raw data: `../browserd-launch/bench/results/pub3-*`, a private repo.

### 2026-10-04 page-now: retired
- **Question:** What should the reply show of the page when a queue (the steps sent in one call) stops at a failed step?
- **Answer:** One line naming the file the page is saved in, plus a half-size screenshot after a refused press (what the
  agent named is not at that point). Per stop, against the old view of up to 9,000 characters, the line saves $0.029
  when an element's id (uid) is gone, though about 1.5 s slower, and $0.040 when a wait ran out; the screenshot saves
  $0.053 when something covered the target. Sonnet 5.5: 60 runs on five copies of real pages, their stops replayed
  1,052 times. The dollars are modelled for a long task (189,000 tokens of context, 60 turns left).
- **Not tested:** other models, real sites, agents that can read files, the mix of stops in real tasks, slips such as a
  wrong key name (4 runs, 8 needed). Weaker: the screenshot won only once a scoring bug was fixed, with the results in.
- **Didn't work:** The view cut to 2,000 characters: after a gone uid it spared few looks (0.82 a stop, 0.98 with the
  line). A screenshot there: 44 of 91 next actions would have failed, 35 of 90 with the old view.
- **Now in:** `_after_stop` and `SHOT_SCALE` in `browser/steps/steps.py` (d8de3f4).
- **Reopen if:** most tasks end within about 15 turns of a stop, or under 1 refused press in 6 has a covered target.
- **Full write-up:** `git show ec9178d:experiments/findings/page-now.md` (the 30 s limit it gives the screenshot went in
  c56eb57). Its code: `experiments/bench/` at 1e598d5. Raw data: `../browserd-launch/pn-data/`, 535 MB.

### 2026-10-04 text-check: retired
- **Question:** if a click must name what it hits (`on`), and is not sent when other words are there, do fewer go wrong?
- **Answer:** not settled; it shipped before its test and stayed. In the only pilot (a made-up editor with timed traps,
  12 runs a version, Sonnet 5.5) it failed the rule fixed beforehand: 33 clicks on traps, 38 with no check, 19 with the
  click guard (entry below); 9 or fewer would have passed. That shows it does little where targets have no words: 151 of
  its 205 clicks gave `on: ""`, which checks nothing. It does not show how it does on targets with words, nor rank the
  three fairly: the page called itself "Trap editor", and they did not always meet the same traps.
- **Not tested:** trap2, the repaired test, never ran. On real sites (45 runs, none without the check) it refused 10 of
  61 named clicks, 1 of them rightly. Keys are never checked.
- **Didn't work:** whole words only: "Close" was refused on a button named "Closer", so 4 letters or more may now begin
  a longer word (94ba345). Words named inside a frame from another site are still always refused.
- **Now in:** `click_at`'s `on` (4f48fb9): `_landed` in `browser/steps/pointer.py`, `carries` in `browser/steps/hit.py`.
- **Reopen if:** wrong clicks turn up in real use, or refusals cost too much; trap2's rules are in the write-up, its
  page at the tag v1.1.2 (`experiments/bench/suites/trapapp.html`).
- **Full write-up:** `git show ec9178d:experiments/findings/text-check.md`. Raw data:
  `../browserd-launch/bench/results/` (`trap1-traps`, `trap-logs`, `rerun1-*`, `slides-pilot1`).

### 2026-10-01 long-tasks: done
- **Question:** does an agent finish long jobs on real sites faster, cheaper or more correctly on browserd than on
  Playwright MCP, chrome-devtools-mcp or Claude in Chrome, and why?
- **Verdict:**
  - **browserd was the fastest and cheapest of four tools on three long jobs, and no better at getting them right.**
    Over nine runs each it took 192.6 minutes and $43.81 in all, against Playwright MCP's 315.4 and $66.03,
    chrome-devtools-mcp's 285.3 and $138.48, and Claude in Chrome's 278.1 and $76.09. They passed 8, 7, 9 and 8 of their
    9 runs, in that order. On the map job it cost about the same as Playwright MCP.
  - **Why:** a run's cost follows how many requests it makes to the model times the text each one reads again. browserd
    puts 6 to 10 steps in one call and made 1,115 requests in all, against 1,346, 2,256 and 1,483.
  - **Tested on** 36 runs on 2026-10-05, three a job for each tool, all on claude-sonnet-5-5 and browserd at 50e461f,
    with no significance test. Windows opened minimized, so chrome-devtools-mcp's and Playwright MCP's times may be too
    high, by up to 8.1 and 2.5 minutes a run (the 2.5 leaves out Playwright MCP's clicks; Claude in Chrome wasn't
    measured). Chosen, not measured: three runs, the jobs' size, and that one wrong item fails a run.
  - **Picked:** browserd keeps its own queue of steps and doesn't move onto Playwright MCP. Its click guard, which
    stopped clicks and keys when the page or its focus seemed to have changed, lost the first round with 22 false stops
    and was removed (7dc5101).
- [README](2026-10-01-long-tasks/README.md)

### 2026-09-26 fix-checks: retired
- **Question:** do four fixes from public-benchmarks (below) cost anything: half-size screenshots, cutting a long page
  view, checking a run of `fill` steps in one read, and a placeholder tab that keeps a Chrome window open?
- **Answer** (`claude-sonnet-5`): no. Half size: targets of 16 and 32 px were hit 18 of 18 times, as at full size (9
  runs). Views cut at 10,000 characters: a fact hidden mid-page was found 12 of 12 times, cut or not, with 38% fewer
  input tokens on the 9 tasks no bug touched (24 runs). One read: four text boxes took 0.9s, not 1.8s; 50 FormFactory
  forms averaged 20.9s, not 21.8s, 94% of fields right as before. Placeholder: 0 of 25 new tabs failed, against 6 and 8
  of 25 (replayed calls): a new window loads a hidden Google page that can keep the tab off chrome-devtools-mcp's list.
- **Not tested:** targets under 16 px in enough runs to rank the sizes; tabs in a window browserd did not open.
- **Didn't work:** one `fill_form` call for all the fills (it changed dialog handling and which step fails); Chrome's
  flags against background throttling (fills about 20% faster, but every background tab at full speed).
- **Now in:** `browser/steps/view.py` (`VIEW_MOST` b5019bd), `browser/steps/checked.py` (`Fills` 8b8695b), `browser/steps/screenshot.py` (`scale`
  814c57b), `browser/chrome/opens.py` (`PLACEHOLDER` 69ef04c).
- **Reopen if:** newer models aim or read differently, or chrome-devtools-mcp lists such a tab.
- **Full write-up:** `git show ec9178d:experiments/findings/benchmark.md`. Raw data: transcripts deleted 2026-12-29.

### 2026-09-26 queue-descriptions: retired
- **Question:** do simpler, clearer descriptions of browserd's tools make agents think less per turn?
- **Answer:** no. Hidden output per model call, an estimate of thinking, had a median of 133 tokens with the text in use
  and 132 to 135 with three rewrites: agents think over the page, not the tool text. The last rewrite passed 27 of 48
  runs against 28, with no difference shown in time or cost. MCP-Universe's 24 research tasks, twice each, on Sonnet 5.
- **Not tested:** other models, forms, long tasks, or the text as shipped, which was corrected after the runs. 48 runs
  cannot show a 7% difference in time or cost: that takes about 400 to 660 pairs.
- **Didn't work:** cutting three sentences, two of which reviewers who saw only the text called jargon. Agents then
  called step names, such as `navigate_page`, as if they were tools: 7 and 9 times in 48 runs, against 1. Two of the
  three put back, and a new one saying it outright, brought it to 1.
- **Now in:** `QUEUE_HELP` in `browser/queue_tools.py`, from `cd12cb0`; `browser/README.md` names the lines that must stay.
- **Reopen if:** agents call step names as tools again, or a new model does its thinking before it has seen a page.
- **Full write-up:** `git show ec9178d:experiments/findings/queue-descriptions.md`, short version in
  [findings/](findings/queue-descriptions.md). Raw data: runs deleted 2026-12-29; texts and reviews in the main
  checkout's `.run/experiments/queue-descriptions/`.

### 2026-09-25 public-benchmarks: retired
- **Question:** how does browserd compare with Playwright MCP, bare chrome-devtools-mcp and Vercel's agent-browser on
  public benchmarks, and which of its gaps can be fixed?
- **Answer:** once fixed, level with the best on accuracy, with the fewest turns and tool errors. Final run, in that
  order: MCP-Universe (lookups, formatting forgiven) 40, 32, 36, 36 of 46; FormFactory (forms) 26, 30, 28, 20 of 50;
  WebGames (widgets, games) 47, 45, 40, 41 of 51. Ahead beyond noise only of Playwright on the first, agent-browser on
  the second and chrome-devtools-mcp on the third. 596 runs, `claude-sonnet-5`. browserd's median run on each went from
  35, 41 and 39s (first comparison, 399 runs, 4 to 6 at once) to 21, 17 and 19s (2 at once).
- **Not tested:** the others in a visible Chrome (they ran headless); custom dropdowns, date pickers, multi-step forms.
- **Didn't work:** exact JSON scoring (7 of 8 paper tasks want keys the prompt never names); ranking on plain forms.
- **Now in:** `browser/tools.py` (`tab_open` steps 60e39f5, `tab_close` list 4efe755), `browser/tabs/worker.py` (failed
  clicks take 5s, not 30s, ba23cf7), `browser/steps/` (`DATE_ROLES` 430523f, `_matching` 9d72503, `screenshot.capture`
  a6d4d6e, `move_at` ff8c6a9), `browser/chrome/downloads.py` (`Watcher` bb72f44); four more in fix-checks (above).
- **Reopen if:** agent-browser must be compared again, or a view should show a labelled box's placeholder (left out).
- **Full write-up:** `git show ec9178d:experiments/findings/benchmark.md`. Raw data: transcripts deleted 2026-12-29.

### 2026-09-25 click-guard: retired
- **Question:** can browserd tell that a page changed under a click aimed from a screenshot (a popup, a moved layout),
  and stop it without stopping good ones?
- **Answer:** in tests yes, in real work no, so it was removed. It compared the spot's pixels and page elements with the
  agent's last screenshot. In a made-up editor with timed traps (12 runs each way, Sonnet 5) it cut clicks on the traps'
  harmful buttons from 31 to 2. On 9 real sites (126 runs) it made 34 needed stops and 40 needless ones. Then on one
  Google Slides deck (1 run, Sonnet 5.5) it made 22 stops, none needed, and the agent stopped chaining clicks.
- **Not tested:** long tasks, before it shipped. Misses in use: only 11 clicks met a changed target, too few to judge.
- **Didn't work:** agents declaring how far a click reaches (right 331 of 502 times); one click per queue (popups that
  opened as it thought still got 12 of 12); pixels alone (missed 46.9% of changed spots, 9.6% with page elements). In
  Slides, menus its own queue opened counted as changes, and focus in the typing frame as lost.
- **Now in:** nothing. Shipped in 238a58a (2026-09-26), removed in 7dc5101 (2026-10-04); text-check replaced it.
- **Reopen if:** wrong clicks on things without words matter, and a guard can ignore changes its own queue made.
- **Full write-up:** `git show ec9178d:experiments/findings/click-guard.md`, and beside it `real-sites.md` and
  `trip-compare.md` (the deck). Raw data: `.run/experiments/`, main checkout; the deck's,
  `../browserd-long-tasks/prelim3/`.

## Rules

| Rule | Proof |
|---|---|
| Quiet does not prove a page is done: check for the effect itself. On real sites, 500 ms or more of quiet and then more change followed 19% of clicks and 35% of navigations. | 2026-12-14 flow-run |
| Compare two versions of browserd on replayed sites, not live ones: run live two days apart, each version's own two rounds differed more (8% and 12% in time) than the versions did (4%). | 2026-12-14 wait (write-up, "Design 1 in browserd, on agent runs") |
| Give a test Chrome's background tab focus emulation, as chrome-devtools-mcp gives every tab of browserd's: without it, timers run once a second and animation frames never. | 2026-12-14 wait (write-up, "Waiting on the page's timers") |
| Do not tune the wait's limits (still for 50 ms, 5 s in all); look for what holds a wait to 5 s. Of 323 other settings, the best that did no worse on any count saves 4 ms a wait; fixing one bug saved 57. | 2026-12-24 adaptive-wait, Answer |
| Score a rule on browserd's own step records before trusting a simulation: it picks what its guessed numbers favour. Requests were guessed lost at 1 in 1,000 at home, up to 1 in 50 on a train; in the records 1 needed request in 39,000 got no answer in 10 s. | 2026-12-24 adaptive-wait, Didn't work |
| Code that counts open requests must end two kinds itself, since Chrome never reports their end on the tab: a web worker's own script, and what a replaced page left open. In browserd only `Recorder._over` ends a request. | 2026-12-24 request-ends, Answer |
| When a change shortens a wait, compare how much of the page was there, not only the time: a needless 5 s can hide a page that is still loading. | 2026-12-24 request-ends, Not tested |
| Have agents press what they see at a point (`click_at`) when its name is not in the page text or is shared with other controls. Over 3 such tasks the first press was right in 0 of 15 runs by name and in 15 of 15 at a point. | 2026-12-24 sixteen-steps |
| Don't read a cause into one task's three runs. Three equal runs of a task lie about 5 cents apart (median task), and 12 of the 30 tasks that got cheaper one evening had got dearer the night before. | 2026-12-24 sixteen-steps |
| Score what the page holds, never a step's "ok". `fill` sets a date, or a text of 100 characters or more, by script; a React form ignores that, and the step still says ok. Long text goes in by keys (`type_text`). | 2026-12-22 range |
| Keep the tool text the same from run to run. With a run's own temporary folder in it the prompt cache misses, and a run costs about $0.03 more. | 2026-12-22 range |
| Before cutting a sentence from a tool's description, find in git why it was added. With three cut, two of them called jargon by reviewers, agents called step names as tools 9 times in 48 runs, against 1. | 2026-09-26 queue-descriptions |
| Rewording the tool text does not make agents think less: three rewrites left hidden output per call at 132 to 135 tokens against 133 (Claude Sonnet 5). The thinking comes with reading pages, so work on what a page costs to read. | 2026-09-26 queue-descriptions |
| To stop a habit, take the step or option away; a sentence in the tool text is not enough. With waiting built in and the text saying so, 103 of 105 `wait` steps still waited for the page to be still. With `wait` gone, agents did not put `expect` in its place: 28 such steps in 120 runs. | commit `efd44b6`'s message (the 103 of 105, everyday benchmark); the 28 from 2026-12-14 wait |
| A check on a click must not count what the same queue changed: judged against the screenshot from before the queue, opening a menu and pressing its item looks like a wrong click. | 2026-09-25 click-guard (the Slides deck: 12 of 14 stops on a changed spot were the agent's own changes) |
| Before shipping anything that can stop a queue, try it on a long task in an app that draws on a canvas. The guard narrowly failed its first 54 short runs, at 0.63 clicks a queue, and passed the next 72, then stopped 17 of the 25 deck queues that held two or more presses. | 2026-09-25 click-guard |
| `on: ""` checks nothing, and agents give it for whatever shows no words, so in canvas apps most presses go unchecked (151 of 205). | 2026-10-04 text-check (trap1) |
| An agent reads the test page's title and its browser profile's name: neither may say what is being tested. | 2026-10-04 text-check (trap1) |
| Don't cut a page view to a small fixed size to save tokens: give one line saying where the page is, or a view long enough to act on. Cut to 2,000 characters, agents looked at the page about as often as with the line alone (0.82 against 0.98 looks after a gone uid, 1.00 against 1.00 after a covered press), at about four times the line's tokens. Sonnet 5.5. | 2026-10-04 page-now, Part 2 |
| Put a half-size screenshot in the reply where the agent must see what is in the way, not where it needs new uids. After a covered press it took the looks from 0.37 (old view) and 1.00 (line alone) to 0; after a gone uid it spared none (0.95, line alone 0.98). Sonnet 5.5. | 2026-10-04 page-now, Part 2 |
| Measure a small change to one reply by replaying saved conversations from that reply on, several times per version (5 here), not by comparing whole runs. Cost after a stop varied by about $0.08 a run (SD) against an effect of $0.03 or less, so whole runs needed 90 to 200 per version; 1,052 replays cost $13.89 and none was void. A replay ends at the next action, so it needs a check of whether that action would work. | 2026-10-04 page-now, Round 1 and Part 2 |
| Check an automatic judge against what the agents' real next actions did, on each kind of page, and read every disagreement before deciding. 2 disagreements in 8 on one page were a bug in the judge, and it had reversed the choice for covered presses. | 2026-10-04 page-now, "The oracle's popover bug" |
| At one run a task, a tool's passes moved by up to 4 of 50 between batches. Compare tools task by task with a sign test, and call a gap it does not back noise. | 2026-09-25 public-benchmarks |
| Forms of plain text boxes and selects don't rank tools on accuracy: browserd, Playwright MCP and chrome-devtools-mcp all got 94% of fields right in both studies' final runs. To test filling, use custom dropdowns, date pickers and fields that lock. | 2026-09-25 public-benchmarks, 2026-10-06 own-profiles |
| Another tool's Chrome needs a window nothing covers, not minimized, and the run's own tab in front: Chrome draws nothing else, so screenshots and wheel input hang (139 Playwright calls timed out on one suite), and minimized, chrome-devtools-mcp's screenshots took a median 4.20 s against 0.53 s. browserd's `opens.window` opens minimized. | 2026-10-06 own-profiles; 2026-10-01 long-tasks, drawn1 |
| A long page view is paid for again on every later model call. Cut it and say how to read on: 38% fewer input tokens over 9 tasks, and a fact hidden mid-page was still found 12 of 12 times. | 2026-09-26 fix-checks |
| A half-size screenshot is enough to click targets of 16 CSS px and up (18 of 18). Below that, misses show at full size too. | 2026-09-26 fix-checks |
| Don't stop a planned click or key because the page changed since the last screenshot. All 22 such stops were false, and after them the agent stopped putting several clicks in one call, which is how Playwright MCP won that round. | 2026-10-01 long-tasks, prelim3 |
| Clear what the last run made before each run: its tabs, and its files in the account's Drive. 7 of full1's first map runs handed in a map that an earlier run had made. | 2026-10-01 long-tasks, full1, "Runs set aside" |
| Don't quote a cost gap from one run. One Playwright MCP run of capex made 799 calls and cost $7.96; the next three made 181 to 271 and cost $2.90 to $3.79. | 2026-10-01 long-tasks, full1, "Calibration runs" |

## How experiments run

- Rules for deciding, with their numbers, are written before the first counted run: what result settles it, the least
  gain that counts and the fewest runs a case needs. A change to them is dated and made before the next batch, never to
  one already run. A choice that changed after the results were seen is marked as weaker evidence (since 2026-09-25;
  page-now has a full example).
- A pilot's runs are never results: they test the harness, the pages and the judge (since 2026-10-04).
- What counts as right is labelled before any version is scored, and versions tuned on some sites or tasks are scored
  at the end on ones held back (since 2026-12-16).
- When a script or a model decides what was right, blind judges check a sample of its answers first. A failed check
  means fixing it and running again, never patching labels (since 2026-09-26).
- Agents that judge or plan are blind: no prompt, page title, folder or profile name says what the study looks for
  (since 2026-10-04).
- Text given to agents never names a step or tool that their setup leaves out: they ask for it, are refused and lose
  turns (since 2026-12-22).
- Two batches of the everyday benchmark are compared task by task: the 95% range resamples the tasks, and p shuffles a
  task's runs between the two versions (since 2026-12-24). Versions are compared on events that may not fire, like a
  popup, only where they fired in every version's runs (since 2026-09-25).
- Before a step or an option is dropped it gets nine runs a page, not three: a problem that hits 1 time in 4 gets past
  three runs 42% of the time, and past nine 8% (since 2026-12-22).
- A compared run is a clean headless Claude Code, with one tool's server alone, both pinned to a version, and each
  repeat's tools in the reverse order of the last (since 2026-10-04). When an outage hits, every tool's runs in its
  window are set aside and run again, not only those that failed (since 2026-09-28).
- Requests to the model are counted as unique assistant message ids, not Claude Code's `num_turns`, which is the tool
  calls plus one. A run's output tokens come from its final `result` event: the assistant events of stream-json hold
  placeholders (since 2026-10-04).
- A script that shows a fault is run on the last commit without the fix and on the one with it, and the write-up gives
  both (since 2026-12-24).
- A number put into a simulation is marked as measured, derived or guessed, and the result is scored again with the
  shakiest one changed (since 2026-12-24).
- A scripted case on a real site does only what changes nothing there: no sign-in, real form, purchase, accepted terms
  or answered bot check (since 2026-12-14).
- Run data (transcripts, records, screenshots, videos) is never committed: it holds the user's accounts and browsing.
  The benchmark's is in `../browserd-bench/`, beside the repo; an experiment's is where its entry says.
- Every window and tab opened in a profile's Chrome comes from `opens.window` or `opens.tab`
  (`../browser/chrome/README.md`); in `2026-10-01-long-tasks/` the other tools' own servers open theirs.
- The root README repeats the numbers of `findings/long-tasks-full1.md` and `findings/own-profiles.md`. A rerun that
  replaces one also changes its chart in `../assets/`, that image's alt text and the README's text around it; the long
  tasks also set the headline's percentages.
- An experiment on a branch of its own brings its entry here when it is merged. `findings/` holds only pages that are
  linked publicly, short and at their old paths.
