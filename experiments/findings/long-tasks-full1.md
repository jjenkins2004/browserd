# Findings: browserd against Playwright MCP, chrome-devtools-mcp and Claude in Chrome on the long tasks (full1)

Three long jobs on real sites, each run three times on four browser tools, on 2026-10-05: 36 runs of 10 to 67 minutes,
$324.41 for the runs and $29.64 for the model that judged one of the jobs. The prompts, the answer keys and the code are
in [2026-10-01-long-tasks](../2026-10-01-long-tasks/README.md). Every table per run, the items each run lost, the runs
set aside and the rounds before this one are in
[FINDINGS.md](../2026-10-01-long-tasks/FINDINGS.md#findings-browserd-against-playwright-mcp-chrome-devtools-mcp-and-claude-in-chrome-on-the-long-tasks-full1).

## Setup

- **Jobs:**
  - capex: ten companies' 10-Ks found on EDGAR, a Google Sheet with formulas, two pivot tables and their charts, and a
    13-slide deck. Graded in code, 86 checks.
  - parks: a Google My Maps map of 28 national parks, with a layer and pin color a state, each pin titled, described and
    given a photo, and a driving route. Graded in code, 107 checks.
  - trip: a team offsite compared across six cities in one Google Doc: flights, hotel, meal allowance, weather and
    dinner spots with their sources. Graded by claude-opus-5-5: 50 correct items, 6 polish items and looks from 1 to 10.
- **Passing:** every check or correct item right, so one wrong item fails a run.
- **Tools:** browserd at commit 50e461f; Playwright MCP 0.0.82; chrome-devtools-mcp 1.9.0; Claude in Chrome (Claude
  Code's `--chrome`).
- **Agent:** `claude-sonnet-5-5` on Claude Code 2.1.289, with no user settings and one tool's server alone.
- **Browser:** the same signed-in Chrome for all four tools, one profile a job. The three jobs ran side by side; within
  a job, runs went one at a time, each repeat in the reverse order of the last.

## Results

| over the 9 runs of each tool | browserd | Playwright MCP | chrome-devtools-mcp | Claude in Chrome |
|---|---|---|---|---|
| passed | 8/9 | 7/9 | 9/9 | 8/9 |
| total time (min) | 192.6 | 315.4 | 285.3 | 278.1 |
| time against browserd | 1.00× | 1.64× | 1.48× | 1.44× |
| total cost ($) | 43.81 | 66.03 | 138.48 | 76.09 |
| cost against browserd | 1.00× | 1.51× | 3.16× | 1.74× |
| tool calls | 1107 | 2089 | 8320 | 3256 |
| requests to the model | 1115 | 1346 | 2256 | 1483 |

Every run finished and none timed out. browserd was fastest on all three jobs' means and cheapest on capex and trip; on
parks it was about level with Playwright MCP ($4.43 and $4.50). It had no lead on correctness: capex and parks passed in
all 24 runs, and on trip only chrome-devtools-mcp passed all three.

Each run, r1 to r3:

| job | tool | score | minutes | $ |
|---|---|---|---|---|
| capex | browserd | 86/86 in all three | 9.8, 10.8, 10.3 | 2.35, 3.23, 1.98 |
| capex | Playwright MCP | 86/86 in all three | 12.0, 12.1, 13.6 | 3.70, 2.90, 3.79 |
| capex | chrome-devtools-mcp | 86/86 in all three | 14.5, 11.9, 11.8 | 8.87, 7.69, 8.00 |
| capex | Claude in Chrome | 86/86 in all three | 16.8, 17.6, 22.2 | 3.78, 2.61, 5.06 |
| parks | browserd | 107/107 in all three | 18.9, 20.7, 24.0 | 4.00, 3.82, 5.47 |
| parks | Playwright MCP | 107/107 in all three | 32.0, 23.9, 26.5 | 6.29, 3.17, 4.03 |
| parks | chrome-devtools-mcp | 107/107 in all three | 22.5, 29.8, 44.6 | 8.33, 9.50, 28.87 |
| parks | Claude in Chrome | 107/107 in all three | 33.9, 29.5, 30.7 | 10.26, 6.78, 7.33 |
| trip | browserd | 48, 50, 50 of 50 | 38.4, 27.8, 32.1 | 8.73, 6.40, 7.83 |
| trip | Playwright MCP | 46, 40, 50 of 50 | 61.7, 67.2, 66.4 | 11.02, 15.98, 15.15 |
| trip | chrome-devtools-mcp | 50, 50, 50 of 50 | 44.2, 60.6, 45.4 | 25.46, 20.11, 21.66 |
| trip | Claude in Chrome | 50, 50, 49 of 50 | 35.1, 46.4, 46.0 | 10.86, 13.15, 16.27 |

browserd's lost items were Denver's weather (55.9°F against the key's 52.9°F) and one Austin dinner pick backed by a
listing page instead of a food guide. Playwright MCP's r2 lost 10, six of them to Yelp's bot check.

## What explains the differences

| job (mean of 3 runs) | tool | requests | context re-read a request | minutes in the model | minutes outside it |
|---|---|---|---|---|---|
| capex | browserd | 95 | 80k | 4.8 | 5.5 |
| capex | Playwright MCP | 131 | 87k | 6.2 | 6.3 |
| capex | chrome-devtools-mcp | 158 | 183k | 10.8 | 1.9 |
| capex | Claude in Chrome | 104 | 107k | 8.1 | 10.8 |
| parks | browserd | 129 | 114k | 8.2 | 13.0 |
| parks | Playwright MCP | 105 | 129k | 6.3 | 21.1 |
| parks | chrome-devtools-mcp | 234 | 254k | 20.2 | 12.1 |
| parks | Claude in Chrome | 178 | 164k | 12.5 | 18.9 |
| trip | browserd | 147 | 174k | 13.0 | 19.8 |
| trip | Playwright MCP | 212 | 225k | 20.3 | 44.8 |
| trip | chrome-devtools-mcp | 360 | 234k | 37.1 | 13.0 |
| trip | Claude in Chrome | 212 | 234k | 18.0 | 24.5 |

- **Cost follows requests times context.** Each request reads the conversation again, and those reads are 59% to 76% of
  a tool's mean cost. browserd made the fewest requests on capex and trip, with the least context a request on all
  three.
- **browserd puts its steps in one call:** 6.2, 10.4 and 8.4 steps a call on capex, parks and trip.
- **chrome-devtools-mcp sends every action as a call of its own,** so it writes the most and spends most of its time in
  the model.
- **Playwright MCP batches by writing code,** and loses most of its time outside the model: the waits in that code
  and its wait calls add up to about 18 minutes a trip run.
- **Claude in Chrome batches too,** and takes the most pictures. It refused reddit.com in all three trip runs.

## Caveats

- **Three runs a tool on each job, with no significance test.** One wrong item fails a trip run, so one failed run is
  thin evidence against browserd or Claude in Chrome; Playwright MCP's r2 is the one large loss.
- **Windows opened minimized.** Timed on its own on 2026-10-30, a minimized window slowed the other tools' screenshots
  and clicks, so chrome-devtools-mcp's and Playwright MCP's times here may be too high by up to 8.1 and 2.5 minutes a
  run (the 2.5 leaves out Playwright MCP's clicks). These runs' transcripts show far less of it. Claude in Chrome was
  not timed.
- **Shared machine and account.** The jobs ran side by side for hours and competed for the processor and the network.
- **What the grades can't see:** how the capex and parks files look, and whether a chart is linked. All tools got 100%
  on both, so those jobs may be too easy to tell the tools apart.
- **The judge is one model run a Doc.** The tool's name is hidden from it, but the evidence can show it. Fares and
  restaurants are live, so runs did not see identical pages.
- **Not repeated since,** on newer models or on today's browserd. The transcripts stay private, since they hold
  accounts.
