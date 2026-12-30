# What a page read should return, so that a model that reads widely still reads little

**Say everything once, in a short form, and hide nothing.** Five print rules take 47% of the characters off browserd's
page reads (45% on Opus). They are worth about 3.1 cents a run on Sonnet 5.6 (15.6 to 12.5) and 5.0 on Opus 5.6 (29.9 to
24.9), 0.6 and 1.2 more than the eleven rules found on 12-26. Showing less (main content first, an outline, a lower cut)
adds nothing on top once the extra looks are paid for. The one design that hides lines and still comes out ahead is a
budget for broad searches: 0.4 and 0.65 more, and it needs its own test.

**Built and run since** ([`../../2026-12-29-three-changes/`](../../2026-12-29-three-changes/README.md)), without step 5,
which confused the agents shown it, and with the menu marks and the headings under a cut given back
([`agents-say.md`](agents-say.md)). The rest of this page is the design as it stood before that.

All of this is replay: 114 stored runs a model (38 tasks, 3 runs each) were printed again under each design. No agent
has seen any of it. A second, rougher count from the raw replies, without the shorter list of headings under a cut and
the rule on address-only matches, takes off 39% and 37%. Characters are **shown**; every cent is **likely** at best.

**Words.** Whole read: `take_snapshot` with no option. Search: `take_snapshot` with `find`. Cut: browserd stops a read
at 10,000 characters. Runs missing something: runs where a uid, address, typed text or answer fact that the agent used
later would not have been in any reply before that point. Net: cents saved less the extra looks needed to get those
things back.

## What browserd can take from this

| Idea | Worth at most, Sonnet / Opus, cents a run | How sure | Smallest test |
|---|---|---|---|
| Steps 1 to 5 below: the short print | 3.1 / 5.0 | likely; the ranges are clear of zero | `price-compare-07`, `shop-filter-04`, `price-compare-03`, 3 runs each, then one batch |
| Step 6: a budget for broad searches, rarest matches first | 0.4 / 0.65 more, 0.2 / 0.3 if agents look again more often | likely, but it hides things | the same tasks and `research-lookup-12`, with and without |
| Main content first, menus folded | 0 / 0 | likely | none; do not build |
| Outline first, or whole reads cut at 5,000 | -0.2 / -0.3 and -0.25 / -0.4 | likely | none; do not build |
| After an action, only what changed on the page | 0 on top of step 5 | likely | none; step 5 covers it |

## The design

Before and after, one product on a shop's result page. The same part of that page went from 15,715 to 4,595 characters.

    uid=1_88 link "Dyson V10 ... $349.95 Was $499.99" url="https://www.walmart.com/sp/track?…"      1_88 link "Dyson V10 ... $349.95 Was $499.99" url="/sp/track?…"
      uid=1_89 heading "Dyson V10 ... $349.95 Was $499.99" level="3"
    uid=1_90 image "Dyson V10 ..." url="https://i5.walmartimages.com/seo/..."                        1_90 image "Dyson V10 ..."
    uid=1_91 button "Add - Dyson V10 ..."                                                            1_91 button "Add - Dyson V10 ..."
    uid=1_92 StaticText "current price Now $349.95, Was $499.99"                                     1_92 "current price Now $349.95, Was $499.99"
    uid=1_93 heading "Dyson V10 ..." level="3"

Build in this order, in `view()` of `browser/steps/steps.py`, one commit each. Each row adds to the rows above it;
brackets are 95% ranges over the tasks.

| Step | Adds on Sonnet 5.6 | Adds on Opus 5.6 |
|---|---|---|
| 1. Shorter form | 2.05 (1.55 to 2.62) | 3.32 (2.42 to 4.40) |
| 2. Long names once in a card | 0.20 (0.03 to 0.43) | 0.40 (0.09 to 0.82) |
| 3. Bare uids | 0.36 (0.30 to 0.42) | 0.61 (0.47 to 0.78) |
| 4. Address-only matches: the first three | 0.12 (0.04 to 0.23) | 0.12 (0.02 to 0.25) |
| 5. Repeats in the same tab | 0.34 (0.21 to 0.48) | 0.50 (0.32 to 0.68) |
| **All five** | **3.06 (2.32 to 3.98)** | **4.96 (3.59 to 6.67)** |

(Steps 4 and 5 were scored in the other order. Repeats come last here because they carry the most risk of the five.)

1. **Shorter form.** A text line inside a link or button that repeats its words is left out, but only when that link or
   button is itself printed. Header: `## Page view (cvpw.txt)`, with the folder told once. "(12 lines left out by find)"
   becomes "…12". Addresses on the page's own site: path only. No address on pictures, on links to the page itself, or a
   second time in one read. States that say little (`focusable`, `haspopup`, `level`, `valuemin` and the like) go. The
   cut note lists 20 headings, not 40.
2. **Long names once.** A heading inside a link or button that says the same goes too. Beside one, a text, heading or
   picture goes only if all of this holds: its name has 20 characters or more; one of the last two links, buttons,
   headings or pictures within 14 lines said exactly the same, or the same plus a price; and the last of them is not a
   checkbox, radio or switch. Links and buttons keep their whole name.
3. **Bare uids.** `1_92 "text"` for `uid=1_92 StaticText "text"`. The queue already takes a uid with or without `uid=`.
4. **Address-only matches.** When a pattern does not itself look like an address, lines it matches only in their address
   stop after the first three.
5. **Repeats.** A line this tab already printed with the same uid and words: a whole read prints "(24 as before)" in its
   place, a search prints "(as before: 1_88 1_91)" so the uids are still there.

Three things that must hold: `find` runs on today's full line, or patterns that name a role or `uid=` stop matching. The
10,000 is counted on today's longer form, or a third of the saving is lost (12-26). A uid that is no longer printed
still works in a step.

**Then, on its own: step 6, the search budget.** For a search that matches more than 3,000 characters (today's form):
split the pattern at its top-level `|`. Keep five lines of each kind (same role, same depth, same parts matched); text
over 60 characters is not counted as a kind. If it is still over, fill the 3,000 from the part with the fewest matches
up, and print in page order. End with what was left out, like "31 more of `\$`".

**What to count in the live test:** characters of page reads (31,454 a run now; about 16,800 if the agents do the same
things), page reads (5.96), requests (9.1), passes (114 of 114). One batch is enough to see 3 cents: running the same
tasks again moved the mean by about 0.8. Two more page reads a run would eat about two thirds of the saving, so that is
the point to stop and look why.

## What the runs show

**Hiding more does not pay.** Each row is added to the five steps. "Looser" also lets agents open 31% of the reads the
design newly shortened, which is how often they read on after a cut today.

| Added to the five steps, Sonnet 5.6 / Opus 5.6 | More characters saved | More cents saved | Runs missing something, of 114 | Extra requests a run | Net | Net, looser |
|---|---|---|---|---|---|---|
| (the five steps alone) | 14,674 / 12,060 | 3.11 / 5.00 | 4 / 2 | 0.04 / 0.02 | 3.06 / 4.96 | the same |
| Main content first, menus outside it one line each | 174 / 382 | 0.06 / 0.19 | 8 / 19 | 0.08 / 0.19 | +0.04 / -0.07 | -0.24 / -0.52 |
| Header, menus, side panels and footer all folded | 604 / 860 | 0.14 / 0.38 | 18 / 28 | 0.20 / 0.36 | +0.03 / -0.17 | -0.25 / -0.59 |
| Outline: headings, controls, 3 lines under each | 2,281 / 1,744 | 0.47 / 0.72 | 42 / 40 | 0.62 / 0.54 | -0.19 / -0.30 | -0.41 / -0.66 |
| Whole reads cut at 5,000 | 2,935 / 2,314 | 0.60 / 0.96 | 49 / 44 | 0.61 / 0.49 | -0.25 / -0.40 | -0.44 / -0.75 |
| Whole reads after an action cut at 3,000 | 618 / 588 | 0.12 / 0.23 | 22 / 16 | 0.23 / 0.18 | -0.08 / -0.25 | -0.13 / -0.34 |
| After an action, only lines the page did not hold before | -18 / 11 | 0.00 / 0.01 | 5 / 2 | 0.04 / 0.02 | -0.01 / 0.00 | the same |
| Searches cut at 3,000 | 2,811 / 2,077 | 0.58 / 0.81 | 23 / 17 | 0.38 / 0.21 | +0.05 / +0.26 | -0.17 / -0.10 |
| Searches over 3,000: five of a kind | 1,329 / 1,507 | 0.31 / 0.65 | 10 / 9 | 0.11 / 0.08 | **+0.23 / +0.44** | +0.04 / +0.16 |
| **Step 6: that, then rarest first** | 2,869 / 2,381 | 0.61 / 0.96 | 20 / 14 | 0.24 / 0.14 | **+0.40 / +0.65** | **+0.17 / +0.32** |

- **An extra look costs more than 0.25 cents.** 0.25 is the prompt read again. With the call the model writes it is 0.4
  to 0.6 on Sonnet, and with the text it brings 0.8 to 1.5 (Opus: 1.5 to 3.2).
- **At the lowest price I can defend** (0.6 and 1.2 cents for request and text) the 5,000 cut comes out 0.26 and 0.39
  ahead. It still hides something used in 49 and 44 of 114 runs, and each is a chance of a wrong answer.
- **Why folding menus gives nothing:** step 5 already drops a menu seen before in the tab, and the room a fold frees
  fills up with the next part of the page.

**What would be hidden, by name.** I went through the full list for the five steps and for step 6, by the hidden line
and what used it, not by whole transcripts.

- **Five steps:** one real case, `job-search-12-r2` on Opus (a "Next" link that matched only in its address). The other
  5 are not losses: a heading used only as a place to read on from (3), a uid from another page, a chance match of three
  words.
- **Step 6:** the model's context length on Hugging Face (`research-lookup-12`, 3 of 3 on Sonnet), the npm link
  (`research-lookup-01`), the "4 Stars & Up" filter and the cart link (`shop-filter-07`), the size filter
  (`shop-filter-04`), the product's own link (`price-compare-03`, `price-compare-07`), hotel names (`travel-search-07`).
  The 22 lines that hold "token" on that page of prose are not 22 product cards.
- **Main content first:** the job filters (`job-search-13`), "Create new label" (`email-03`), the sheet's menu search
  (`docs-sheets-05`), the store choice (`price-compare-07`), "Search or ask" (`web-app-records-05`).
- **Outline:** the very links looked for: job postings (`job-apply-07`, `job-apply-08`, `job-search-06`), repositories
  (`research-lookup-01`), the course unit (`coursework-03`).
- **Cut at 5,000:** boxes to fill in and the button that saves (`job-apply-07`, `maps-places-02`, `account-chores-02`,
  `coursework-03`).

**Which pages carry it.** Cents of page reads a run on Sonnet, old model to new. The short print takes 42% to 50% off
every kind, so this is not only a shop problem.

| Kind of page | Old to new | Share now | Five steps save | Opus: now, saved |
|---|---|---|---|---|
| Shops | 1.70 to 2.42 | 36% | 1.22 | 3.95, 1.90 |
| ... result lists alone | 1.38 to 1.37 | 20% | 0.73 | 2.75, 1.32 |
| ... product pages and carts | 0.32 to 1.05 | 16% | 0.49 | 1.20, 0.58 |
| Job lists, postings and forms | 0.84 to 1.24 | 18% | 0.53 | 1.82, 0.79 |
| Other lists and feeds | 0.45 to 0.70 | 10% | 0.30 | 0.93, 0.41 |
| Mail, documents, work apps | 0.39 to 0.61 | 9% | 0.27 | 1.38, 0.51 |
| Maps and travel | 0.44 to 0.59 | 9% | 0.25 | 1.12, 0.45 |
| Everything else | 0.63 to 1.16 | 17% | 0.53 | 2.06, 0.94 |

- On the fair tasks of [`where-the-cost-went.md`](where-the-cost-went.md), with the owner's instructions taken out, the
  five steps would put browserd at 11.5 cents on Sonnet (Playwright MCP 14.1, Claude in Chrome 14.2), 21.2 on Opus (27.2
  and 27.1) and 0.91 on Haiku (1.68 and 1.33).
- After the five steps the new model's wide reading would cost 3.6 cents a run. The old model's narrow reading cost 4.4
  in today's print.
- The five steps would have saved the old model 2.05 too, so they close about 1.0 of the 3.90 cent rise. The rest is
  saved on reading both models do.
- Ten tasks hold 54% of the saving, led by `price-compare-07`, `shop-filter-04` and `price-compare-03`, but 37 of 38
  tasks save something.
- Searches cut at 10,000: 65 on Sonnet, 43 of them on shop pages. 16 were followed by another look at the same page.
  Step 6 would have shown what that look found in 5 of the 12 cases where it was used.

## What did not hold up

- **"The waste is in shop result lists."** They cost the most, but not more than before. The rise is on product pages
  and carts (+0.74), which the old model often read by script.
- **One of the eleven rules has a hole.** It drops a text line whose link was not matched by the search, so the words
  appear nowhere (`price-compare-03-r2` on Opus). Step 1 has the fix, which costs nothing. The figures hold: my own
  count from the raw text gives 0.69 and 1.03 cents for that rule (0.67 and 1.01 before) and 0.29 and 0.46 for the "…12"
  line (0.27 and 0.41).
- **My first "say it once" rule was wrong, and the replay did not notice.** It dropped a cart's quantity "1" because the
  button beside it held a 1, and the "Video" and "Article" marks in a course list. I found it by reading dropped lines.
  The strict rule in step 2 costs 0.03 cents. Whoever builds this should read 50 dropped lines too.
- **Shortening button names ("Add … to cart") and joining short texts on one line** add under 0.1 cents net and take
  away a name to press by, or a uid. Left out.

## Still open

- Whether agents read more, or less, when each read is shorter. Only a live run can tell.
- What an agent read and turned down leaves no trace, so every design that hides lines is worse than its row says. The
  five steps drop only repeats, addresses, states and headings past the 20th.
- Step 5 trusts the agent to look back: in about half the runs the newest showing of something used would be an "as
  before". Its memory must start over with each session, and it needs a way to print all again, since an agent whose
  history was summarised no longer has the first showing.
- Step 3's saving partly rests on an assumed split of tokens inside a line. A flat rate a character gives slightly more
  in total (7,029 tokens a run against 6,882).
- Step 6 on pages of prose. Using it only where most matches are links or buttons might keep the gain and lose the harm.
  Not tested.

## Where the numbers come from

Results: `2026-12-24_19-35-03_86adc34` (Sonnet 5.5), `2026-12-26_00-59-18_ec9178d` (Sonnet 5.6),
`2026-12-26_07-17-13_ec9178d` (Opus 5.6). `account-chores-04` and `listings-filter-07` are left out. List prices.

Scripts in the data folder, `analysis-2026-12-29/first-look/`: `designs.py` (prints a read under a design), `score.py`
(the replay), `steps2.py` (both main tables), `kinds.py`, `lost.py` (what would be hidden), `dropped.py`, `follow.py`,
`recount.py`, `late.py`. They build on `analysis-2026-12-26/reading-cuts/`. `check_today.py`: with no option the printer
gives all 1,295 stored reads back character for character.
