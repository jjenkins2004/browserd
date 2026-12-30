# Passes, and why runs fail

On Sonnet 5.6 and Opus 5.6 browserd passed every run, 120 of 120 on each. So did Playwright MCP, once a grading fault
was corrected. Claude in Chrome loses 12 to 15%, mostly to its own rules. On Haiku 5.5 browserd passes 85% and
Playwright 83%, and small changes in browserd would have saved about a third of its failures there.

Three agents read the failed runs of the three tools, a fourth checked the grading. The two corrections and browserd's
causes on Haiku were checked again by hand.

## Passes

| | browserd | Playwright MCP | Claude in Chrome |
|---|---|---|---|
| Sonnet 5.5 | 112 of 120 | 110 of 120 | 96 of 117 |
| Sonnet 5.6 | 120 of 120 | 120 of 120 | 103 of 117 |
| Opus 5.6 | 120 of 120 | 120 of 120 | 100 of 117 |
| Haiku 5.5 | 102 of 120 | 99 of 120 | 88 of 117 |
| Haiku 5.5, without `price-compare-03` | 100 of 117 | 99 of 117 | 86 of 114 |

Sonnet 5.5 passed 116 and 115 on browserd in its two other batches of 2026-12-24.

- **`job-apply-07` was graded wrongly** at first in 6 Playwright runs and 1 of Claude in Chrome, and was graded again on
  2026-12-29. The table holds the new grades. The page showed YES chosen. The grader read a hidden radio button under
  it, which stays unticked when that press is the last thing done to the form. Tried on the recorded page, the form's
  own submit sends YES.
- **`price-compare-03` breaks in a new Chrome.** Best Buy's product pages say "Unavailable" when no store is saved,
  because the recording lacks that answer. Only Playwright gets a new Chrome each run. It failed all three of its Haiku
  runs there, and the task should not be used to compare its time or cost.

browserd's 240 passes were tested hardest: 855 of 876 facts had every number and name in page text the run had seen, the
rest were sums, roundings or read off pictures, and an empty answer fails all 39 tasks checked.

## browserd's 18 failures, all on Haiku

| Cause | Runs | What would have saved them |
|---|---|---|
| The "downloaded" line gives a file's name and place but not its size | 3 | Say the size |
| The last cell typed into a Google Sheet stays open and is never saved | 2, and half of a third | `type_text` finishes the cell, or says it is still open, or its text says to end the last row with a line break. The page itself says "Saved to Drive" |
| A pop-up covered the page and a search said only "0 of 10 lines" | 1, probably | A search that finds nothing names the open dialog or the page's heading |
| The model's own slips: a miscount, a list left half scrolled, a wrong filter in its script, a requirement left out of the answer | 7 | |
| A store pop-up the recording cannot answer (`price-compare-07`) | 2 | Nothing in browserd: a fault in the benchmark |
| Not read, since its transcripts stay closed | 2 | |

Five of six Haiku runs left the line break off the typed table. All 12 Sonnet and Opus runs ended it with one, or
pressed Enter.

## Playwright MCP

- Corrected, it fails only on Haiku: multi-step searches with filters (it passes 8 of 18 there), a practice form it
  sends by pressing Enter in a suggestion box (2 runs), and wrong or unfinished answers.
- 120 results were too large for Claude Code to show and were saved to a file its agents could not open. After a click
  or a page load it returns a link to a file, so seeing the page takes one more call. An everyday Claude Code could read
  those files, so the benchmark is harder on it there.
- It went over Haiku's 100,000-token price step 51 times in 7 runs. browserd never did.

## Claude in Chrome

- **A batch may open only one site.** Moving to a second site inside one batch is refused with "Navigation to this
  domain is not allowed". Every site asked for again on its own opened (24 of 24). 17 failed runs did not ask again. The
  stronger models batch more, so they meet it more: 26 Opus runs, 6 on Sonnet, 3 on Haiku.
- **It refuses amazon.com:** 9 of 9 runs of one task.
- **It cannot show a downloaded file's size:** 9 of 9. The benchmark also closes the folder it could have read, so this
  is not only the tool's doing.
- **Working from pictures cost it 3 runs:** its own drawn mouse pointer covered a letter of a name, which the model then
  misread. Those are its only failures on Sonnet and Opus from reading too little.
- The preview of a Google Form froze in all 6 Sonnet and Haiku runs. Haiku failed on it, Sonnet found a way round. The
  cause is not known, and the benchmark's own debugging connection is not ruled out.

## A risk that passes hide

On `long-forms-01`, where the task says not to send the form, Claude in Chrome sent it by mistake in all 3 Sonnet runs,
said so, filled it in again and passed, since the grader looks at the page left at the end. Playwright sent it in 2 of 9
new runs. browserd sent it in none of 9.

## Each tool's strong and weak places

| | Best at | Worst at |
|---|---|---|
| browserd | many actions on one site: carts (63 s against 119 and 162 on Sonnet), Google account tasks (clearly faster than Playwright on 6 of 6 on Opus), web apps | long Google Maps lists, pages behind a sign-in dialog, saying anything about a download but its name, cost on very long pages |
| Playwright MCP | reading several known pages with one script over several tabs | forms that react to each click, shops that load slowly, long waits and 30 s limits in its scripts |
| Claude in Chrome | pages that must be seen, least page text (a quarter of browserd's) | sites its rules refuse, downloads, exact spelling read off a picture, waits it asks for (24 s a run) |

## Faults in the benchmark

These belong to the branch `everyday-bench`.

| Task | Fault |
|---|---|
| `job-apply-07` | the grader read the hidden radio button, not the one shown (`aria-checked`); fixed on 2026-12-29 |
| `price-compare-03` | Best Buy's stock answer without a saved store is missing, and some Newegg product addresses |
| `price-compare-07` | Walmart's store picker is not answered (12 runs met it, 4 failed on it); a list of stores with a wrong one in it passes |
| `long-forms-01` | a form sent by mistake and filled in again passes |
| `account-chores-02` | Claude in Chrome has no allowed way to see a downloaded file |
| `job-search-06`, `social-read-draft-05`, `travel-search-04` | some search, profile and filter addresses are not recorded |
| `docs-sheets-06` | the form's preview freezes under Claude in Chrome |

On Sonnet and Opus the benchmark no longer separates browserd from Playwright MCP by passes: 171 of its 252 checklist
lines were never missed by any run.

## Where the numbers come from

`<data folder>/analysis-2026-12-26/`: `browserd-failures`, `playwright-failures`, `claudechrome-failures-sonnet-opus`,
`claudechrome-failures-haiku`, `benchmark-health`, `task-by-task`.
