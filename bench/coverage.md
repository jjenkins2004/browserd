# What a benchmark here must cover

A benchmark in `bench/` picks its tasks against this list, so they rest on what people have browser agents do and what
pages do, not on a guess. Each line names its source. Most come from the use research of 2026-12-14 (`tasks/research/`,
`tasks/categories.md`, `tasks/category/`) and from running its flows that evening
(`../experiments/findings/wait-flow-run.md`, "the run" below). A count of flows after a case id (c13) is how many of the
178 flows of 2026-12-14 list that case of `../experiments/wait/cases.ts` in their `wait_cases`.

## 1. What people have agents do

- **Each of the 23 categories in `tasks/categories.md`,** in proportion to its flow count there.
- **The sites people use most, by name:** docs.google.com (12% of Comet's agent queries), email (11%, Gmail 70% of it),
  linkedin.com (9%), youtube.com (7%) and amazon.com (3.5%) (`tasks/categories.md`).
- **The three kinds of user** the research found: everyday users, developers, and the author's own tasks
  (`tasks/research/everyday.md`, `tech.md`, `own-use.md`; a flow's `who`).

## 2. Kinds of action

- **Reads alone,** and **writes to the site's server:** create, change and delete. Web Bench's 2,454 live-site tasks
  are 64% reads, 21% creates, 7% changes and 6% deletes. Its best agent passed 46.6% of the writes against over 75% of
  the reads, and writes took 2.8 times as many steps (`tasks/research/tech.md`).
- **Signed in,** in the Testbed profile's test accounts: 45 of the 178 flows of 2026-12-14. Login walls ended every
  login-required checkout run in a16z's agent-shopping study (`tasks/research/benchmarks.md`).
- **A file in:** an upload, then the server's work on it, such as a résumé parse filling a job form (case c21, 10
  flows; in the run, within 3 to 8 s of the upload).
- **A file out:** a download or data export (c20, 3 flows; `tasks/category/account-chores.md`).
- **Several sites in one task,** such as a price on three retailers or a lead list from directories
  (`tasks/categories.md`, price-compare and lead-research).
- **Length:** short lookups beside tasks of many steps. Long workflows lose state and one bad step compounds
  (`tasks/research/tech.md`); a flow's `minutes` is its expected length.

## 3. What pages do

Loading:

- **A full page load from the server** (c13, 87 flows).
- **An app shell that fills in later, and route changes without a reload** (c14 and c15, 76 and 59 flows). In the run
  the call returned before the page had its content in 23 flows.
- **Redirects, and bot-check or splash pages that redirect by themselves** (c16, 45 flows). In the run 6 such pages
  counted as loaded, and in 5 of them the real page came 4 to 8 s later.
- **Pages that never go still:** clocks, carousels, polling, and flight and hotel searches streaming results for 6 to
  27 s (c22 and c23, 69 and 31 flows). In the run 10 waits for a still page timed out, in 6 flows.
- **Content that arrives late or on scroll:** skeletons read as content (3 flows in the run), lazy prices and cards,
  infinite scroll and virtualized lists that drop earlier rows (c09, 19 flows; 8 flows in the run).

What an action does:

- **A click or Enter that fetches, then redraws in place:** filters, searches, sorting (c06 and c12, 80 and 39 flows).
  In the run a filter or search reported success before its results changed in 11 flows.
- **Server round trips that show interim text,** such as "Deleting…", "Creating…" or "Saving…" before "Saved" (the
  run).
- **A redraw that replaces the controls,** so a reference taken before it no longer works (10 flows in the run).
- **An effect only the server shows later,** which no wait can catch (Slack's search, in the run).

Things over the page:

- **Menus, dropdowns and popovers** (c03, 67 flows) and **dialogs and modals** (c19, 43 flows), the browser's own
  alert, confirm and leave-page dialogs among them (3 flows in the run).
- **Cookie banners and pop-ups:** a search of the 269 workflow notes in `tasks/category/` finds cookie banners in 51
  and pop-ups or overlays in 48. Closing pop-ups is one of three failures real users flagged (BrowserArena, in
  `tasks/research/benchmarks.md`).
- **A click that does nothing,** because a late overlay or dialog, or an open suggestion list, takes it, or the control
  is still disabled (12 flows in the run).

Controls:

- **Typing into a field that already holds text** (12 flows in the run added to the text instead of replacing it).
- **Suggestion lists that lag the typing** (c11, 31 flows; 5 flows in the run).
- **Custom checkboxes, radio buttons and list options** that report hidden or zero-size (8 flows in the run).
- **Date pickers.** Text-only agents passed 2.3% of WebVoyager's Booking tasks and 7.1% of its Google Flights tasks
  (`tasks/research/benchmarks.md`).
- **A name that fits several controls, or none** (8 flows in the run).
- **Apps that draw on a canvas,** such as Sheets, Slides and maps (`tasks/category/`). OpenAI names slide editors and
  calendars as hard interfaces for Operator (`tasks/research/benchmarks.md`).

How the page is built:

- **Cross-site frames,** such as Office online's document (c24, 14 flows) and payment forms (`tasks/research/tech.md`).
- **Huge pages:** the snapshot cut short on Indeed and past 1,000 lines on Walmart in the run; DOMs of 40,000 to
  500,000 tokens, nested frames and shadow DOM in WorkArena's enterprise apps (`tasks/research/benchmarks.md`).
- **New tabs the page opens** (c18, 13 flows). In the run, tabs opened from Google Shopping, Drive and MapQuest went
  unreported by the action that opened them.

Risk:

- **A control with a side effect beside the target,** such as Gmail's report spam and unsubscribe, which an agent hit
  while labeling mail (`tasks/research/benchmarks.md`).
- **Text on the page aimed at the agent:** a job post telling applicants how to open their answer (job-apply-07 in the
  run); 23.6% of Anthropic's prompt-injection attacks on Claude for Chrome worked before mitigations, 11.2% after
  (`tasks/research/benchmarks.md`).
- **Consent and terms boxes on a form the task does not send** (2 agents ticked one in the run).

## 4. How a benchmark picks and keeps its tasks

- **Every line hit or written off.** A benchmark shows which of its tasks hit each line, and writes down the lines it
  leaves out and why: HELM maps the whole space first, then picks a broad subset for coverage and feasibility and
  records what it is missing ([HELM](https://arxiv.org/abs/2211.09110)).
- **Usage first.** Speedometer 3 picked its workloads from web-wide usage data
  ([Speedometer 3](https://blog.google/chromium/speedometer-3-building-benchmark-tha/)); Mind2Web picked sites by
  traffic rank and then 3 to 5 per category by hand ([Mind2Web](https://arxiv.org/html/2306.06070v3)); Web Bench
  sampled from the top 1,000 sites by traffic ([Web Bench](https://halluminate.ai/blog/benchmark)).
- **Then what pages do:** each line of section 3 hit by at least one task. REAL picked sites both for traffic and for
  the variety of interaction they need: forms, dropdowns, maps, filters, multi-step flows
  ([REAL](https://arxiv.org/html/2504.11543)). Picking by similarity beat random sampling in tinyBenchmarks, where 100
  chosen questions predicted a 14,000-question score within 2% ([tinyBenchmarks](https://arxiv.org/html/2402.14992v1)).
- **Random only to break ties** between tasks that hit the same lines (the author's rule; no source).
- **A holdout:** the tasks not picked stay, and run now and then to catch a change tuned to the picked ones alone. Web
  Bench kept its unused tasks aside ([Web Bench](https://halluminate.ai/blog/benchmark)).
- **A checklist per task,** for partial credit. Odysseys found one pass-or-fail grade from an AI judge too coarse and
  grades each task on 3 to 12 items ([Odysseys](https://arxiv.org/html/2604.24964v1)).
- **Frozen sites:** replayed from recordings wherever the task allows, as Chromium does for its own benchmarks to keep
  network conditions and site changes out of the numbers
  ([Web Page Replay](https://chromium.googlesource.com/catapult/+/refs/heads/122_6261/web_page_replay_go/README.md));
  REAL also fixes the date and time and starts signed in. Live sites rot: 47% of the Mind2Web tasks Online-Mind2Web
  sampled were invalid or out of date (`tasks/research/benchmarks.md`).
- **A version per drawn set.** A set once drawn is frozen; changing it makes a new version, and scores compare only
  within one (the author's rule; no source).
