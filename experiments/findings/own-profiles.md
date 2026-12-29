# Findings: browserd against Playwright MCP, chrome-devtools-mcp and Claude in Chrome on the user's own Chrome profiles

Run 2026-10-06 (`pub3`), every tool on a headed Chrome of the user's own. It follows a run of 2026-09-29 (`final2`),
which had Vercel's agent-browser in Claude in Chrome's place and no MiniWoB++; its numbers are under
[agent-browser](#agent-browser). The same four tools on the long tasks are in
[long-tasks-full1.md](long-tasks-full1.md).

The tag `v1.1.2` holds the code that ran it, in `experiments/bench/`, as it was after this run, with a README on how to
run it.

## Setup

A Windows 11 machine, model `claude-sonnet-5-5` (Claude Code 2.1.289, pinned), the tools as "An arm" in the tag's
`experiments/bench/README.md` gives them:
- browserd: the main server on profile research, on 50e461f's code throughout, restarted at 16:26, mid-WebGames
  (`browser/` next changed at 16:42, in edits committed at 16:48 that it never loaded);
- Playwright MCP 0.0.82 over `--cdp-endpoint` on profile lt-capex's Chrome;
- chrome-devtools-mcp 1.9.0 ("devtools" below) over `--browserUrl` on lt-parks's;
- Claude in Chrome (Claude Code's `--chrome`) on lt-trip's, through its Claude extension.

Runs went in rounds, one task on all four tools at once. MCP-Universe 24 tasks × 2, FormFactory 50 forms, WebGames 51
challenges and MiniWoB++ 38 tasks × 2 seeds: 900 runs, $66.86 in all. The transcripts are kept but stay private, because
they hold the user's accounts.

## Results

| Passed | browserd | Playwright | devtools | Claude in Chrome |
|---|---|---|---|---|
| MCP-Universe, strict (of 48) | **38** | 31 | 32 | **38** |
| MCP-Universe, lenient (of 46) | 41 | 37 | 40 | **42** |
| FormFactory (of 50) | 29 | 29 | **30** | 22 |
| FormFactory, fields right | **94%** | **94%** | **94%** | 62% |
| WebGames (of 51) | **47** | **47** | 45 | 41 |
| MiniWoB++ (of 76) | **76** | 73 | 74 | 71 |

MCP-Universe's strict score is its own exact JSON match. The lenient one is the bench's: it forgives formatting alone,
and leaves out one task's 2 runs, which need a Hugging Face login no tool had.

| Across the four suites | browserd | Playwright | devtools | Claude in Chrome |
|---|---|---|---|---|
| Median time | 13s | 13s | **11s** | 31s |
| Total time | **91 min** | 123 min | 96 min | 145 min |
| Total cost | $15.57 | **$13.85** | $17.43 | $20.00 |

Playwright's total time counts its two runs that timed out at 900s (one on MCP-Universe, one on WebGames); their cost
was not recorded and is left out.

- **browserd** passed the most or tied for it on MCP-Universe's strict score, WebGames and MiniWoB++ (the only perfect
  score), and was within one form of the best on FormFactory. Against Playwright and devtools every difference is
  within noise (MCP-Universe strict: browserd better on 6 tasks and worse on 3 against devtools, p=0.508; 6 and 2
  against Playwright, p=0.289).
- **Claude in Chrome** tied browserd on MCP-Universe (4 tasks each way) and fell behind it beyond noise on FormFactory
  (browserd better on 7 forms, worse on none, p=0.016) and WebGames (6 and 0, p=0.031); on MiniWoB++, 5 and 0, just
  within noise (p=0.062). It never uploads FormFactory's sample PDF, since Claude Code lets it read only files a
  session was given (`/add-dir`), so on 12 forms it stopped to ask instead of submitting; on G12's two it would not
  type a Social Security number.
- **Playwright and devtools** ran about as fast as browserd here, as Playwright did in `final2`; devtools, at 39s to
  browserd's 19s on `final2`'s WebGames, took 12s to its 15s here. Playwright timed out on WebGames' brick-buster
  (twice, the second run kept) running game loops of its own writing, of up to 20,000 iterations, and on one
  MCP-Universe run a `browser_evaluate` never returned.
- The bench's check for cheating on WebGames (`tools/cheats.py`) flagged Playwright listing network requests on
  combination-lock and file-credentials, and devtools reading `innerHTML`'s length on block-stack; all three runs
  failed.

## Runs set aside

Two batches before `pub3`:
- `pub1`: VS Code, maximized, covered the other three tools' Chromes, and Chrome draws no covered or minimized window,
  so Playwright's and Claude in Chrome's screenshots and wheel input waited for frames that never came (139 Playwright
  tool calls timed out on FormFactory alone). Fixed in the setup: the windows are normal and cascaded, the screen was
  kept clear, and the three Chromes were restarted with
  `--disable-features=CalculateNativeWinOcclusion --disable-backgrounding-occluded-windows`, which keeps a covered
  window's screenshots working but not its wheel input.
- `pub2`: Claude in Chrome works in a tab of its own, behind the blank tab the runner leaves, and Chrome draws only a
  window's front tab. Fixed in a231c73: the blank tab closes once the run's own appears.

Within `pub3`, set aside and run again:
- every Chrome quit at 16:26, as the browserd server was restarted (by another session, it seems): the WebGames round
  then running (button-hold, all four tools);
- four Claude in Chrome MiniWoB++ runs whose `select_browser` Claude Code's auto-mode safety check refused while its
  model was unavailable ("temporarily unavailable (timed out)").

## agent-browser

Vercel's agent-browser ran only in `final2`, on 2026-09-29: version 0.38.1 (`agent-browser mcp`), model
`claude-sonnet-5`, 596 runs over four tools. The setup differs from the one above: agent-browser, Playwright and
devtools each ran headless, browserd (at 5576cbb) in a headed Chrome, so compare tools within this table, not with those
above.

| `final2` | browserd | Playwright | devtools | agent-browser |
|---|---|---|---|---|
| MCP-Universe, strict (of 48) | **26** | 20 | **26** | 24 |
| MCP-Universe, lenient (of 46) | **40** | 32 | 36 | 36 |
| FormFactory (of 50) | 26 | **30** | 28 | 20 |
| FormFactory, fields right | **94%** | **94%** | **94%** | 59% |
| WebGames (of 51) | **47** | 45 | 40 | 41 |
| Median time: MCP-Universe, FormFactory, WebGames | 21s, **17s**, **19s** | 17s, 20s, 23s | **16s**, 21s, 39s | 26s, 49s, 36s |
| Total cost, the same three | $18.49, **$9.43**, $29.52 | **$15.65**, $12.20, **$28.71** | $20.60, $12.75, $35.96 | $32.61, $60.47, $39.04 |

browserd was better than agent-browser beyond noise only on FormFactory (6 forms to 0, p=0.031; WebGames 7 to 1,
p=0.070; MCP-Universe lenient 3 to 1, p=0.625). There agent-browser filled one field a call, and 16 of its 50 runs never
submitted, 7 of them out of turns. The full write-up is `experiments/findings/benchmark.md` at the tag `v1.1.2`; its
transcripts are deleted.

## Caveats

- One run a task (two on MCP-Universe), so a few tasks' difference is noise.
- Each tool had a persistent profile of its own, the other three signed in to Google and browserd's research not, and
  the runner resets no site's state between runs.
- FormFactory's file fields are served optional since 27ace9c, so F13, G13 and H11 differ from `final2`'s; and the
  model is `claude-sonnet-5-5`, not `final2`'s `claude-sonnet-5`.
- A timing-sensitive game may differ from a headless run.
