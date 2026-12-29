# long-tasks

## Question

Does an agent finish long jobs on real sites faster, cheaper or more correctly on browserd than on Playwright MCP,
chrome-devtools-mcp or Claude in Chrome, and what makes the difference? The three jobs began as material for a demo
video. Each names its entities, its sources, its fields and the files it ends in, so a longer run means the tool
struggled, not that the model chose to dig deeper:

- **capex:** read ten companies' 10-Ks on EDGAR, then make a Google Sheet with formulas, two pivot tables and their
  charts, and a 13-slide deck.
- **parks:** a Google My Maps map of 28 national parks, with a layer and pin color a state, a photo and a description on
  each pin, and a driving route.
- **trip:** compare six cities for a team offsite (flights, hotel, meal allowance, weather, dinner spots) in one Google
  Doc.

## Verdict

- **browserd was the fastest and cheapest of four tools on three long jobs, and no better at getting them right.** Over
  nine runs each it took 192.6 minutes and $43.81 in all, against Playwright MCP's 315.4 and $66.03,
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

## Open

- **Does the lead hold on newer models and today's browserd?** These jobs have not run since 2026-10-05. On 38 of the
  everyday benchmark's 40 shorter tasks (2026-12-26), Playwright MCP was the cheaper of the two on 21 with Sonnet 5.6
  and on 17 with Opus 5.6 (branch `new-models`, `experiments/new-models/findings/playwright.md`).
- **How much did minimized windows slow full1's other tools?** Which windows Chrome was drawing was not logged, and
  Claude in Chrome was never timed. `clean_start` still opens the run's window minimized.
- **Which tool is more correct?** capex and parks can't say, since all 24 runs passed; only trip tells the tools apart.
- **trip's Denver weather is ambiguous.** Wikipedia's Denver article has a second climate table, with a November high of
  55.9°F. The key takes the first, 52.9°F, and neither the prompt nor the rubric says which. browserd's r1 read the
  other one and lost the item; it also lost another, so it would have failed anyway. Name the table before a rerun.
- **Why did Yelp's bot check show up only in Playwright MCP's runs?** Not tested.

## Files

**What a later experiment would reuse**

    capex/ parks/ trip/   a job each: prompt.md is all the agent is told, key.json the right answers, key.py what
                          writes key.json (never edit it by hand). full1 ran these prompts, with the profile's name
                          changed
      trip/rubric.md      the judge's prompt; judge.py fills its {placeholders}
    compare.py            a job on each tool, k times, one run at a time, each recorded and graded; then a summary
                          table and a slide gallery
    grade.py              capex's and parks' checks against their keys; `flights`, Google Flights' nonstops now
    judge.py              grades a trip Doc: claude-opus-5-5 on browserd, with rubric.md and the run's evidence
    record.py             a timelapse of the tab an agent works in, taken over DevTools (needs ffmpeg)
    run.sh                one interactive browserd run, for filming, with record.py beside it
    drawn.py              times the other tools' most-used calls in a minimized window, and drawn
    FINDINGS.md           every round in full

The results are copied to the root README (the headline's percentages and "How it compares"),
`../../assets/long-tasks.svg` with its alt text, and the public page `../findings/long-tasks-full1.md`. A rerun that
replaces them changes all three.

**Run it,** from the repo root:

    D=experiments/2026-10-01-long-tasks
    python3 $D/compare.py run <exp> --task capex|parks|trip --k 3 [--arms browserd,playwright,devtools,claudechrome]
    python3 $D/compare.py report <exp>
    python3 $D/drawn.py run <exp> --arms playwright,devtools [--conditions undrawn,screencast,shown] [--k 5]
    python3 $D/drawn.py report <exp>
    $D/run.sh capex|parks|trip <name>
    python3 $D/judge.py <doc URL> <transcript> <folder> [--before <flights.json>]

**Set up first**

- **Three browserd profiles** on the main server (port 9230), signed in to one Google account, with their Chromes
  running. full1 used `lt-capex`, `lt-parks` and `lt-trip`, one a job, so the three jobs could run at once. They were on
  the Windows machine that ran it; the Mac's server has none of them (checked 2026-12-29), so make them again. The old
  public benchmarks (`../../bench/README.md`) run on profiles of the same names and clear their tabs: never run both at
  once.
- **`claude-devices.json`** in `<data>` (`BROWSERD_LONG_TASKS_DATA`, below), for the Claude in Chrome runs:
  `{"<profile>": "<device id>"}`, the id of that profile's Claude extension. Every profile's extension connects to
  every `claude --chrome`, and Claude in Chrome acts in none until the run picks one, so the run's system prompt names
  the id. Write it by hand: with that profile's Chrome alone running, call `list_connected_browsers`; the bench takes
  it from `bridgeDeviceId` in the extension's `chrome.storage.local`. The file kept with full1's data names the three
  lt- profiles, but the ids are those of the Windows machine's extensions, so a profile made again needs its own.
  `../../bench/run.py` reads this file too (`DEVICES`).
- **Environment:** `BROWSERD_LONG_TASKS_PROFILE` (default `personal`) and `BROWSERD_LONG_TASKS_CLAUDE` (default the
  `claude` on PATH; full1's was 2.1.289), neither read by `run.sh`, which always runs PATH's `claude` on `personal`;
  `BROWSERD_LONG_TASKS_DATA` (default `../browserd-long-tasks` beside the repo) and, when the server on 9230 doesn't run
  from this checkout, `BROWSERD_HOME`, the folder of that server's records. On Windows also `PYTHONUTF8=1`.
- **Tools:** `npm ci` in the repo root (chrome-devtools-mcp), `ffmpeg`, and `pdftoppm` for the pictures of capex's
  slides. Playwright MCP is pinned at 0.0.82 in `compare.py`.
- **New dates for trip.** It asks for Fri Nov 13 to Sun Nov 15, 2026, which is past, so it has no fares left to find.
  Change together: the dates in `trip/prompt.md`; "Nov 13 to 15" (twice) and "Sunday Nov 15" in `trip/rubric.md`; and
  `FLIGHTS_SEARCH` in `grade.py`, copied from Google Flights' address bar for the new dates, LAX to SEA, nonstop (the
  other cities swap in for SEA). A month other than November also changes the prompt's and the rubric's "November",
  `november_high`'s column in `trip/key.py` and `judge.py`'s key line. Dates after September 2027 change `FISCAL_YEAR`
  there and "FY2027" in both texts. Then run `trip/key.py`. A new city is a line in `trip/key.py` and a name in the
  prompt.
- **Chrome's windows.** Chrome draws no tab in a minimized or fully covered window, and the other tools' screenshots and
  clicks then wait or time out. `clean_start` opens a new minimized window for every run, so un-minimize each by hand
  and keep every other window off it, or change `clean_start` first.

**What a run does.** `compare.py` puts each run in `<data>/<exp>/<tool>-r<n>/`: a headless `claude -p` on
claude-sonnet-5-5 with no user settings and one tool's server, for at most 2 hours. All four tools drive the same
Chrome, since Google signs out a copy of a profile's folder within about 10 minutes. Before each run, `clean_start`
leaves one blank tab, deletes Yelp's cookies and moves earlier capex or parks files to the Trash by their title (trip's
Doc has none and stays). The prompt's one browserd sentence becomes a neutral one for the other tools. `result.json`
holds the numbers, the links and the score; a run that has one isn't run again, and `{"skipped": "<why>"}` written there
by hand keeps a run from starting.

**How it is graded.** capex: the deck's `.pptx` and the Sheet's `.xlsx`, 86 checks. parks: the map's KML, 107 checks.
trip: the judge reads the Doc's exports, Google Flights before and after the run, and `seen.txt`, every tool call and
result of the run, then marks 50 correct items and 6 polish items and gives its looks 1 to 10. A run passes when every
check or correct item does.

**Traps**

- Run `compare.py` detached (`nohup`): a batch started inside a Claude Code session dies with its window.
- One job to an `<exp>`: a run's folder doesn't name its job, so a second job would find the first one's results and
  skip. Never run the same job twice at once on one account, since each would trash the other's files.
- A tab that an open browserd session owns makes a run wait; it is never closed.
- capex's key is pinned by filing and parks' and trip's by Wikipedia revision (`oldid`), so they stay right. For newer
  10-Ks, change `FILINGS` in `capex/key.py` and the date in `capex/prompt.md` together, then run `key.py`. SEC wants a
  contact address in the User-Agent (`SEC_USER_AGENT`). A company whose 10-K keeps its statements in an exhibit (IBM)
  can't be used.
- Grade parks after the run, not during it: the KML lags the map's last saves. My Maps finds no driving route to a
  park's own place, so the route goes through towns.
- Claude in Chrome hides some URL parameters from the model (`mid=REDACTED`), so its parks run may not link its map; the
  run is then graded on the one map of that title in Drive.
- No check sees whether a capex chart is linked to the Sheet: look at the deck. The grader records only whether a cell
  has a formula, since an `.xlsx` may write a column of same-shaped formulas once, in its first cell.
- Judge trip at once: fares move within minutes. `seen.txt` can show the judge which tool it grades by its wording; only
  the folder and the request are blind.
- A fresh `CLAUDE_CONFIG_DIR` needs a login of its own, and `--safe-mode` drops the MCP servers.

**Takes from elsewhere:** `../../bench/allow.py`, which answers Claude Code's site prompts for Claude in Chrome, and
browserd's own `browser/` modules. Nothing from another experiment's folder.

**More on the code,** such as how each file is parsed and which 10-Ks are odd, is in the module README this page
replaced: `git show ec9178d:experiments/long-tasks/README.md`.

**Raw data,** outside the repo, since it holds the user's accounts (all still there on 2026-12-29): prelim3 and three
earlier tries (`trip-1`, `prelim1`, `prelim2`) in `../browserd-long-tasks/`; every later run (`prelim4`, `prelim5`,
`night-*`, `longer-*`, `full1-*`, `drawn1`), the loop's journal (`night/journal.md`), the batch scripts and
`claude-devices.json` in `long-tasks/` of the owner's private launch repo, whose pictures, PDFs and videos are in zips
on their Google Drive. Point `BROWSERD_LONG_TASKS_DATA` at that folder to report on those runs.

## Process

Every run is compared with the same job on the other tools, on the same Chrome, account and model. capex and parks are
graded in code, trip by claude-opus-5-5. What result would settle the question beforehand: not recorded. Each round is
in full in [FINDINGS.md](FINDINGS.md); new rounds go there.

- **[prelim3](FINDINGS.md#findings-the-trip-deck-on-four-browser-mcp-servers-prelim3), 2026-10-04:** trip as a slide
  deck, one run a tool. Playwright MCP won (11.3 minutes and $3.31, against browserd's 17.3 and $6.61, both 12 of 13
  correct), and the gap was traced to browserd's click guard. $42.13 for the four runs; the judge's cost is not
  recorded.
- **[The overnight loop](FINDINGS.md#findings-the-overnight-loop-browserd-against-playwright-mcp-on-the-long-tasks),
  2026-10-04 to 05:** six changes to browserd, all kept, with shorter versions of trip and capex rerun between them.
  Over the night's runs browserd's means were 17% cheaper and 15% faster than Playwright MCP's on trip, 16% and 11% on
  capex, but it got 86% of trip's items right to Playwright MCP's 97% (98% to 100% with two rubric faults set aside).
  $38.17 for the 19 runs counted, without the judge.
- **[full1](FINDINGS.md#findings-browserd-against-playwright-mcp-chrome-devtools-mcp-and-claude-in-chrome-on-the-long-tasks-full1),
  2026-10-05:** the jobs made longer over 12 sizing runs, then 36 runs on four tools: the Verdict's numbers. $324.41 for
  the 36 and $29.64 for trip's judge.
- **[drawn1](FINDINGS.md#minimized-windows-drawn1-2026-10-30), 2026-10-30:** Playwright MCP's and chrome-devtools-mcp's
  calls timed in a minimized window, kept drawn, and on screen: minimized slows both, but full1's transcripts show far
  less of it. No model was used.
