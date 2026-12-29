# Findings: 16 steps in place of 22

Measured 2026-12-24 on the everyday benchmark: 40 tasks, three runs each, on claude-sonnet-5-5. An agent works a page by
sending browserd a queue of steps, such as `click` or `take_snapshot` (the page as text, with a uid for each element).
519fa7e, on the branch `sixteen-steps`, takes the kinds of step a queue can hold from 22 to 16.

## What was found

- **With the 16 steps a run cost 1.7 cents less (11%) and took 1.1 fewer turns** than on the same browserd with the 22,
  a turn being one reply of the model.
- **It was probably faster as well, by 3.9 s of 40.9, but one evening does not prove it** (p 0.08).
- **Together with the built-in wait it builds on, it is faster:** 8.8 s a run, or 19%, against browserd with neither.
- **112 of 120 runs passed, against 115.** That can be luck (p 0.54), and no agent asked for a step that is gone.
- **What could be traced of the saving comes from one new step, one mended key and, likely, one new sentence,** all in
  the same commit, and not from the list being shorter.

## What was changed

- **The list.** `click_at` is new: it clicks, double-clicks, holds or drags at a point of a screenshot. Before, a click
  at a point took three steps: `move_at`, `click_down`, `click_up`. The last two are gone, and so are `type`, `paste`,
  `fill_form`, `hover` and `drag`, whose jobs `type_text`, `fill`, `move_at` and `click_at` do.
  [`../range/README.md`](../range/README.md) has how the list was chosen.
- **Meta+A.** `type_text` now has to replace text as `type` did, so
  [`patch_devtools.mjs`](../../browser/tabs/patch_devtools.mjs) makes `press_key` Meta+A select all on a Mac. Before, it
  selected nothing and said ok.
- **The instructions** (`STEPS_HELP` in [`tools.py`](../../browser/tools.py)). New are when to use `type_text`, that a
  line break in it presses Enter, that End and PageDown scroll, and a sentence on scripts: "evaluate_script when it is
  more efficient, like reading a whole list or table at once".

## The three versions

"Before both" is `a1e8839`. "Waiting fix" is `781f012`, the wait built into every action step
([`wait-design1.md`](wait-design1.md)). "16 steps" is `86adc34`, the waiting fix with 519fa7e; nothing else that
browserd runs differs between the two. Means of a run, with 95% intervals:

| | Before both | Waiting fix | 16 steps | 16 steps against waiting fix | 16 steps against before both |
|---|---|---|---|---|---|
| Runs passed, of 120 | 116 | 115 | 112 | | |
| Seconds | 45.75 | 40.90 | 36.99 | -3.91 (-8.37 to +0.36), p 0.08 | -8.76 (-14.75 to -2.97), p 0.0002 |
| Seconds, median run | 35.01 | 32.09 | 29.65 | | |
| Cents | 15.39 | 15.70 | 13.98 | -1.72 (-3.15 to -0.24), p 0.012 | -1.41 (-3.15 to +0.24), p 0.045 |
| Turns | 10.39 | 10.86 | 9.72 | -1.14 (-2.02 to -0.23), p 0.008 | -0.68 (-1.56 to +0.27), p 0.08 |
| Snapshots sent | 5.82 | 6.12 | 4.42 | -1.70 (-2.30 to -1.10), p 0.0002 | -1.39 (-2.06 to -0.72), p 0.0002 |

Against the waiting fix, 30 of the 40 tasks were cheaper and 26 faster. Three tasks (price-compare-03,
web-app-records-05, grocery-cart-03) carry 0.90 of the 1.72 cents; the median task saved 1.3.

## Why cheaper

A million tokens cost $10 written, $4 read for the first time and $0.20 read again, and every turn reads the whole
conversation again. Of the 1.72 cents, 0.76 is text read for the first time, 0.65 text read again and 0.30 text written.

- **The agent looked at the page less often, not at less of it each time:** 8.83 looks a run that came back (snapshots,
  scripts and screenshots) against 9.72, of about 1,560 tokens each in both. Snapshots fell, while scripts rose: 67.5%
  of runs sent one, against 50.8%.
- **It wrote as much a turn,** 258 tokens in both, so it wrote less because it took fewer turns.
- **The instructions are 255 tokens shorter,** which is worth 0.05 cents a run.

## Why faster

Of the 3.9 s, 1.6 are the model's and 2.3 everything else's, mostly the browser's.

- **The model:** fewer turns saved 2.6 s, and slightly longer ones gave 1.0 back. Most of that 1.0 looks like the
  model's service being slower at that hour: it took 8.5 s for 1,000 tokens written, against 8.1.
- **The browser:** 1.1 s less on clicks and presses, 0.5 on page loads, 0.3 on opening tabs. There were fewer of them;
  the same page load, click or fill on the same replayed page took the same time in both, to within 0.03 s.
- **One run is about 1 of the 3.9 s:** grocery-cart-03 run 2 of the waiting fix took 198 s, its other two 68 and 78.

## The causes that came back

The runs were read against those of the night before, two a task on an earlier version of the tasks' replays. A cause
counts here if agents did the same thing both times. **No time from an earlier night is used:** both versions then still
had two faults in the wait, mended in 95c1546 and 781f012, which held many more waits to the 5 s limit.

This evening's figures, spread over all 40 tasks:

| Cause | Tasks | Cents a run | Seconds a run |
|---|---|---|---|
| One step presses a point | 3 | -0.41 | -1.4 |
| Meta+A selects all | 4 | -0.24 | -0.6 |
| A list read with one script | 5: travel-search-04 and -07, listings-filter-07, job-search-06, social-read-draft-05 | -0.18 | not worked out |
| Shorter instructions | 40 | -0.05 | 0 |
| No hover by element | 1 | +0.13 | +0.4 |
| Together; the rest is luck or was not traced | | -0.75, of -1.72 | -1.6, of -3.9 |

**One step presses a point, so agents press what they see.** On three tasks the thing to press is not in the snapshot,
or shares its name with others there: a sort choice on Best Buy (price-compare-03), OPEN on a Notion row
(web-app-records-05), a suggestion on Google Maps (maps-places-01). Over both nights, agents with the waiting fix alone
first pressed it by name, with `click`, in 15 of 15 runs; with the 16 steps in 0 of 15, and there the first press, at a
point, was right every time. By name it failed in 11 of the 15. In the other 4, all on Maps, browserd said ok for the
wrong thing: the name fitted the search box's own text, so the box was pressed. Getting over the miss cost 1.5 cents and
4.2 s a run on Maps, 5.3 and 12.9 on Best Buy, 9.4 and 39.3 on Notion. The version before both went by name first in 7
of its 9 runs this evening; of the other two, one pressed a point at once and one used `pick`. Over all 40 tasks, clicks
by name fell from 1.56 to 0.71 a run and presses at a point rose from 0.67 to 1.49.

- *Example: web-app-records-05, run 2 of each.* Both agents moved the pointer to a Notion row and saw OPEN on the
  screenshot. The one with 16 steps pressed it with one `click_at`, and the row opened. The other sent `click` with the
  name "Open", which seven controls fit equally well. It took the uid of one of them, which began editing the row's
  title; OPEN was gone until it reloaded the page. That took six turns, 30 s and 7 cents.

**Meta+A selects all on a Mac.** The four tasks replace text: app-qa-01, long-forms-01, catalog-to-draft-05, email-08.
The figure is their whole difference, so it has some luck and other causes in it: in catalog-to-draft-05 only one of the
three runs with 16 steps used Meta+A, and the other two `fill`.

- *Example: app-qa-01.* All six agents renamed a to-do with the same three steps: double-click, Meta+A, type. Without
  the fix all three saved "Pay rentPay rent on Friday" and needed two or three turns to mend it; with it all three were
  right the first time. The date in long-forms-01 went the same way in all three runs of each.

**A list read with one script in place of several snapshots.** The likely reason is the new sentence on scripts, which
was never tested by itself. It saved text more than turns.

- *Example: travel-search-04, turn 3.* To read on in a list of hotels, all three agents without the sentence took a
  second snapshot of about 10,650 characters (2.1 cents). All three with it ran one script over the hotels, 2,494
  characters (0.5 cents). Both took four turns and gave the same hotels.

## What speaks against the 16 steps

- **No hover by element.** In Slack (web-app-records-06) a message's buttons show only while the pointer is on it. With
  `hover`, run 1 pointed at the message by uid, read the buttons' names, and had reacted and opened the thread in three
  turns. With `move_at` it worked from screenshots, where the reactions showed as broken images, and took seven.
  `click_at` was also refused on the search box, whose shown words are not its name. Both came back the night before,
  but it is one task and few runs.
- **Scripts that read too little.** One that cuts the text short or guesses a wrong selector costs another turn, or the
  task: three of the eight failures below are such scripts, and none of the waiting fix's five is.

## What was luck

Three large differences turned round the night before: grocery-cart-03 (-9.2 cents this evening, +2.2 the night before),
price-compare-07 (+15.1 and -6.8) and email-03 (-5.3 and +4.6). Of the 30 tasks that were cheaper this evening, 12 were
dearer then.

## The eight runs that failed

- **account-chores-02 runs 2 and 3** gave no size for a downloaded file: browserd's line about a download has none. One
  run of the waiting fix failed the same way.
- **account-chores-04 run 1** took its Drive tab on to another page, and the grader reads the storage used off that tab.
- **catalog-to-draft-05 run 2** read the first 1,500 characters of a listing, and its condition came after them.
- **collect-rows-03 run 3** used a script that skipped the table's second page: 47 rows for 50.
- **social-read-draft-05 run 1** cut each post at 300 characters, lost a date, and counted seven releases, not six.
- **price-compare-07 run 3** took the cheapest listing's "Out of stock" for pickup to mean the listing was sold out, and
  named a dearer one; one run of the waiting fix did the same.
- **web-app-records-06 run 2** typed its search into the channel and so sent a stray message.

## What this does not show

- **What a shorter list does by itself.** The list, the Meta+A fix and the instructions came in one commit. Not run: the
  22 steps with the Meta+A fix alone, and the sentence on scripts alone.
- **That as many runs pass.** 112 against 115 cannot tell a small loss from none.
- **Another hour, model or computer.** The three versions ran one after another in one evening, not in turns, so a
  slower or faster hour falls on one version. The p values cover chance between runs, not that.
- **browserd as it is now.** 4e1403b, two later fixes to the wait, is in none of these runs.

## How it was measured

- **The runs.** Up to four ran at a time. Seven tasks work in live accounts; the other sites are replayed from
  recordings. The turns in [`wait-design1.md`](wait-design1.md) are the runner's own count, about one higher a run.
- **The intervals** resample the 40 tasks' differences. Each p shuffles the runs of a task between the two versions.
- **The causes.** About twenty agents read the runs, knowing which version took fewer turns, and split the differences
  over what they saw. The splits are their judgement; the first presses and the bills are counted from the transcripts.

## What is where

The runs are in the benchmark's results folder (`RESULTS` in `bench/paths.py`, on the branch `everyday-bench`):
`2026-12-24_16-22-39_a1e8839/`, `2026-12-24_17-41-03_781f012/` and `2026-12-24_19-35-03_86adc34/`. The night before is
`2026-12-24_02-17-01_28e2615/` (waiting) and `2026-12-24_02-46-10_54712ec/` (with the 16 steps).

The scripts are in [`../sixteen-steps/`](../sixteen-steps/README.md).

## Task by task

The table has the 40 tasks of the evening of 2026-12-24, sorted by cents saved, each figure the mean of three runs:
first "22", the waiting fix alone, then "16", the waiting fix with the 16 steps and all that came in their commit. What
made the difference is the judgement of the agents who read the runs; 15 rows also say whether it came back or turned
round the night before. One version's three runs of a task differ a lot by themselves, by about 5 cents from cheapest to
dearest on the median task, so a row alone proves little.

| Task | Turns, 22 / 16 | Seconds, 22 / 16 | Cents, 22 / 16 | Passed, if not 3 / 3 | What made the difference |
|---|---|---|---|---|---|
| price-compare-03 | 21.3 / 12.7 | 105.0 / 68.9 | 37.8 / 23.5 |  | The wanted sort choice is not in the snapshot: with 22 all three runs clicked it by name and failed, with 16 `click_at` hit it first time, and this came back the night before. About as many cents came from two runs with 16 that opened no Best Buy product page to check pickup. |
| web-app-records-05 | 24.0 / 15.3 | 101.5 / 53.5 | 28.3 / 16.0 |  | A row's OPEN button shows only on hover and shares its name with others: with 22 all three runs clicked by name, failed and had to reload the page, with 16 `click_at` hit it first time, and this came back the night before. |
| grocery-cart-03 | 16.7 / 11.0 | 114.7 / 68.6 | 27.6 / 18.4 | 2 / 3 | One run: with 22, its script cut the right product off the result lists, so it searched for the same things again, 198 s in all; turned round the night before. |
| travel-search-07 | 16.3 / 12.7 | 61.4 / 51.3 | 31.2 / 23.6 |  | With 16 the hotel lists were read more by script and less by snapshot, which came back the night before; about as many cents came from one run with 22 that took nine turns to read one site's prices. |
| shop-filter-07 | 13.3 / 11.7 | 47.5 / 46.6 | 25.5 / 19.7 |  | One run with 22 set the filters and fetched the two cables one step at a time, and two runs with 16 checked the cart by a short script, not a long snapshot; turned round the night before. |
| maps-places-01 | 14.0 / 11.7 | 59.6 / 50.1 | 20.7 / 15.4 |  | The suggestion under the search box is not in the snapshot: with 22 all three runs clicked it by name and missed, with 16 `click_at` hit it first time, and this came back the night before. More cents came from one run with 22 that read the lists in parts. |
| email-03 | 19.0 / 14.7 | 48.4 / 33.6 | 18.0 / 12.7 |  | With 22, two runs reloaded the page right after Create, lost the new label and made it twice, and the third spent six turns on a false alarm; turned round the night before. |
| lead-research-09 | 6.7 / 6.0 | 29.0 / 28.4 | 15.5 / 11.2 |  | Two runs with 16 read long company pages by search or script, not whole, and two runs with 22 asked for a part of a page that was gone and lost a turn; no saving the night before. |
| email-08 | 10.0 / 7.7 | 41.2 / 31.1 | 14.5 / 10.6 | 2 / 3 | Meta+A selected nothing in two runs with 22, so the new title landed inside the old one; all three also put the rows in the wrong place first, which cost more turns than the title. |
| job-search-12 | 9.3 / 6.7 | 42.4 / 32.9 | 16.5 / 13.0 |  | Two runs with 16 asked for the date order in the address and needed no sort menu, and one run with 22 lost four turns to a list that kept its old order. |
| job-apply-08 | 13.0 / 10.0 | 37.1 / 31.5 | 19.3 / 16.2 |  | No step explains it: the form's 1-to-5 slider ignored the arrow keys in most runs, which cost two to four turns with 22 and none to three with 16, and two runs with 22 read and checked the form more often. |
| docs-sheets-05 | 8.3 / 7.3 | 28.2 / 18.9 | 9.0 / 6.2 |  | Two runs with 16 fetched the rows by one script, where the others read them off two or three screenshots; one of the two lost four turns again to the menu search. |
| summarize-media-04 | 9.3 / 7.7 | 29.8 / 24.2 | 15.2 / 12.4 |  | Luck: two runs with 22 and one with 16 pressed a button that closed the transcript they wanted; the other three took five turns each. |
| app-qa-01 | 11.0 / 7.7 | 22.8 / 16.3 | 9.3 / 6.7 |  | Meta+A selected nothing with 22, so all three runs saved "Pay rentPay rent on Friday" and took two or three turns to mend it; with 16 the first try was right. |
| long-forms-01 | 8.3 / 5.0 | 24.6 / 18.0 | 7.6 / 5.0 |  | Meta+A selected nothing with 22, so the date field kept its old date in all three runs and took one to five turns to set; with 16 the first try was right. |
| listings-filter-07 | 7.0 / 7.0 | 46.1 / 45.8 | 23.9 / 21.6 |  | Same turns: with 16 two of the three lists were read by script, which is less text, but the scripts missed the auctions' end times, and those took one to three turns; cheaper the night before too. |
| job-search-06 | 7.3 / 6.7 | 18.6 / 19.4 | 10.9 / 9.1 |  | No real difference in turns, as one long run on each side clicked through the job list; two runs with 16 read the postings by script, which is less text; turned round the night before. |
| social-read-draft-05 | 6.3 / 5.7 | 27.4 / 28.0 | 14.5 / 12.7 | 3 / 2 | With 16 one script read a list that two runs with 22 read in two cut snapshots, but in two runs another script missed and cost a turn; turned round the night before. The failed run's script had cut off a date. |
| travel-search-04 | 4.0 / 4.0 | 11.2 / 13.3 | 7.0 / 5.4 |  | Same turns: with 16 the hotel list was read by one script and not by a second snapshot, which is less text; this came back the night before in one of two runs. |
| account-chores-02 | 9.0 / 8.7 | 29.3 / 28.8 | 7.3 / 6.0 | 2 / 1 | One run: the first to start with 22 had to send the agent's instructions as new text, which is 1.2 of the 1.4 cents. One run more with 16 gave up on the size of a downloaded file and failed. |
| calendar-02 | 13.3 / 12.0 | 39.9 / 33.8 | 12.5 / 11.2 |  | One run: with 22, clicks queued right behind the one that opened a popup said ok and did nothing, which took ten turns to get over; leaving that run out, 16 took 2.5 turns more. |
| social-read-draft-04 | 5.0 / 4.0 | 24.3 / 18.5 | 5.5 / 4.5 |  | Each run with 22 had one turn more, each for another reason; with 16 all three opened the video and read it in one queue. |
| job-search-13 | 20.7 / 20.0 | 75.4 / 70.7 | 25.0 / 24.1 |  | No difference: the three runs of one version lie further apart (17 to 23 turns with 22, 14 to 27 with 16) than the two versions. |
| coursework-07 | 8.0 / 6.7 | 26.4 / 24.4 | 13.4 / 12.6 |  | One run: with 22, it took two extra looks and called a tool that does not exist. |
| dashboards-02 | 4.0 / 4.0 | 14.0 / 14.2 | 4.1 / 3.4 |  | One run: with 22, its search of the page also matched link addresses and brought back 123 lines; turned round the night before, when a run with 16 did the like. |
| coursework-03 | 5.3 / 5.0 | 12.7 / 12.9 | 8.0 / 7.4 |  | No difference: one run with 22 read six more lines before it answered. |
| catalog-to-draft-05 | 13.0 / 10.7 | 58.6 / 58.2 | 15.1 / 14.6 | 3 / 2 | Meta+A selected nothing with 22, so the new title landed inside the old one in all three runs and took one to three turns to mend; with 16 it was right first time, though two of the runs used `fill`, which both versions have. Runs with 16 spent more turns on the listings' conditions, and one missed a condition and failed. |
| collect-rows-03 | 5.3 / 5.7 | 32.3 / 31.0 | 9.2 / 8.9 | 3 / 2 | No difference: two runs with 16 lost a turn to a column header whose name had changed, one run with 22 to a script that failed. One script with 16 skipped a table page, and that run failed. |
| job-apply-04 | 9.3 / 9.3 | 22.3 / 22.5 | 12.6 / 12.5 |  | No difference: the same steps in the same order. |
| research-lookup-07 | 4.0 / 4.3 | 11.8 / 15.0 | 8.2 / 8.2 |  | One run: with 16, its first script found nothing, so it read again. |
| docs-sheets-06 | 13.7 / 14.7 | 40.7 / 40.0 | 12.0 / 12.2 |  | One run: with 22, it joined steps that the others mostly sent in queues of their own. |
| lead-research-01 | 4.7 / 4.3 | 14.7 / 15.6 | 6.6 / 7.0 |  | One run: with 16, its script brought back more than twice as much text as the others' and no links, so it sent a second one. |
| research-lookup-12 | 4.3 / 5.7 | 11.8 / 15.5 | 7.0 / 7.3 |  | With 16 all three runs read only the first 5,000 or 6,000 characters of the model's page by script and had to go back for the context window; so did one run with 22. |
| shop-filter-04 | 15.7 / 17.3 | 53.0 / 56.0 | 32.4 / 33.6 |  | One run: with 16, it clicked controls the page had just redrawn and then fought the price slider. |
| job-apply-07 | 7.3 / 7.7 | 26.3 / 27.2 | 9.7 / 11.0 |  | No difference in the way taken; two runs with 16 took whole snapshots where the others searched the page. |
| account-chores-04 | 13.7 / 11.7 | 28.9 / 27.2 | 10.3 / 11.5 | 2 / 2 | Luck: runs that were not told where the download had gone went looking for it, two with 22 and one with 16, which was the dearest of the six. |
| research-lookup-01 | 8.3 / 7.7 | 28.8 / 28.3 | 12.1 / 13.5 |  | No difference in the way taken; two runs with 16 and one with 22 read the pages by searched snapshots, not scripts, and one search brought back 28,000 characters. |
| maps-places-02 | 12.0 / 13.0 | 31.2 / 37.7 | 11.1 / 12.9 |  | Two runs with 16 guessed an address for the transit tab, got the driving view and pressed the tab after all, two turns each. |
| web-app-records-06 | 9.7 / 17.7 | 42.9 / 79.0 | 8.3 / 17.0 | 3 / 2 | With 16 there is no `hover` by element, so the buttons that show on hover were found by screenshot and the emoji picker, and two runs were refused a press on the search box by its shown words; both came back the night before. All three runs with 16 and one with 22 also opened a search address that never loads, and one with 16 posted a stray word and failed. |
| price-compare-07 | 22.7 / 27.7 | 114.2 / 142.8 | 45.4 / 60.5 | 2 / 2 | Luck: two runs with 16 hunted for the seller's name after a choice on the page had hidden it, one for 11 turns, and one run on each side took "Out of stock" for pickup to mean the cheapest listing was sold out, and failed; turned round the night before. |

The readers also split the turns saved on every task over causes. In turns, summed over the 40 tasks:

- **19.0**: getting over a step that failed or a queue that stopped; 12.3 of it on web-app-records-05 and
  price-compare-03, most of that after a click by name.
- **7.0**: the mechanics of typing, pasting, picking an option or pressing keys; the four tasks with Meta+A saved 9.3,
  the others lost 2.3.
- **6.7**: looking at the page for any other reason, such as reading on, searching again or taking another view; 4.7 of
  it in the one run on grocery-cart-03.
- **5.8**: reading with one script what the other version read over several turns.
- **2.5**: the page itself behaved differently: slow, another layout, a popup.
- **2.3**: work left out; 2.0 of it the product pages not opened on price-compare-03.
- **2.0**: the same steps put in fewer queues.
- **2.0**: another way to the answer, such as an address in place of a filter.
- **1.0**: finding a closed transcript or a downloaded file again.
- **0.7**: turns that only checked that something had worked.
- **-3.3**: the mechanics of a press, hover or drag at a point, so 16 took more turns; 2.7 of it on Slack,
  web-app-records-06.

That is 45.7 turns over 40 tasks, the 1.14 a run by which the two versions differ. The lines between the causes are not
sharp: the missed click by name counts under the first on Best Buy and Notion, and under the last on Google Maps. The
sums say where turns went, not what a step is worth.
