# How Claude in Chrome reads so little, and what browserd can take from it

It mostly visits the same pages as browserd, but asks for them in smaller forms: the page's main part as plain words, a
search that stops at 20 elements, a script that returns a few fields, or only a picture. The pictures, extra requests
and longer calls it needs for that eat most of the saving. browserd can take the small forms without working from
pictures: on paper that brings a Sonnet run from 15.6 to about 11.5 cents and an Opus run from 31.0 to about 22.8. No
run has tested it.

Words used here. **Look**: a page read, a page search, a script or a picture. **Whole read**: browserd's `take_snapshot`
with no option, cut at 10,000 characters. **Page text**: Claude in Chrome's `get_page_text`. **uid**: the number
browserd prints on each line, used to press things. **Fact**: a number or three words in a row from the grader's right
answers. Cents are list price for one run, Sonnet 5.6 / Opus 5.6. Brackets are 95% ranges, from drawing the tasks again.
Each claim is marked shown, likely or guess.

## What browserd can take from this

| | Idea | Worth at most | How sure | Smallest test |
|---|---|---|---|---|
| 1 | **A words-only read:** the page's main part as plain lines, no uid, role, address or indent, a control's words once. For pages the agent reads and does not press | 1.6 (1.1 to 2.1) / 2.7 (1.9 to 3.7) cents. On top of the eleven print rules in [`page-reads.md`](page-reads.md) 0.7 / 1.3 | That it holds more facts than today's read: shown by replay. That agents would pick it: guess. Dropped since, as it adds little to the shorter print ([`agents-say.md`](agents-say.md)) | Sonnet, 3 runs each of `lead-research-09`, `job-search-06`, `catalog-to-draft-05`, `coursework-07`, `social-read-draft-05`, `lead-research-01`. Keep it if all 18 pass and they get cheaper |
| 2 | **No picture beside a page read, unless the next press is aimed from it** | 1.0 / 2.5 cents | Count shown, effect likely. The rule is in [`fixes.md`](fixes.md) | Run on 2026-12-29: [`three-changes`](../../2026-12-29-three-changes/README.md) |
| 3 | **`find` stops at 20 matching lines,** then says how many more there are and how to get them | 0.8 (0.3 to 1.5) / 1.1 (0.6 to 1.9) cents, with one more search counted each time the stop hides something used. Costs up to 0.5 / 0.3 requests a run | Likely. It hides something used in 37% / 26% of the searches it cuts | `price-compare-03`, `shop-filter-04`, `grocery-cart-03`, 3 runs each. Count requests first |
| 4 | **A shorter line beside each picture:** about 310 characters now, 100 there | 0.2 / 0.45 cents | Shown | None needed beyond the unit tests |
| | **The eleven print rules, 1 and 2 together** | **4.1 / 8.2 cents** | A ceiling: no extra request is counted | After each is tested alone |

3 is not in the sum: it overlaps with the print rules and with 1. The study of Playwright MCP
([`playwright.md`](playwright.md)) came to idea 1 by another road, with 0.75 / 1.0 cents for whole reads alone. Mine for
those is 0.7 / 1.1.

## What the runs show

### 1. Its fall from 17.3 to 14.5 cents, part by part

1.75 of the 2.81 is the benchmark's own setup change. The 1.06 left is not proven (-2.57 to +0.44), but it is a sum of
parts that are, and they pull in opposite directions (shown):

| Part, Sonnet 5.5 to 5.6 | Cents | 95% range | What it teaches |
|---|---|---|---|
| Whole reads | -0.85 | -1.37 to -0.32 | The new model can do with less page text when a picture comes first. On browserd the same line rose by 1.42 |
| Lines about open tabs, and a reminder on each call | -0.95 | -1.26 to -0.65 | Text repeated on every call is dear. browserd works in lists already and has little of it. Its picture line is the largest left (idea 4) |
| Its own words | -0.89 | -1.42 to -0.38 | Nearly all from 23.6 calls becoming 12.5. The notes between calls were only about 215 characters. browserd is at 9.3 calls: nothing to take |
| First prompt read again | -0.53 | -0.74 to -0.32 | Fewer requests (14.9 to 12.8). browserd is at 9.1 |
| Wrapping around replies | -0.19 | -0.29 to -0.11 | The same |
| Pictures | +2.20 | +1.52 to +2.99 | Full size went from 26% to 76% of them. Pictures are not a cheap way to look unless they are half size |
| Thinking | +0.37 | +0.25 to +0.49 | The same rise on all three tools |

### 2. Task by task, where both tools passed all runs

It takes in less page text in every group of tasks, forms included. Who is cheaper depends on whether pictures, own
words and requests eat that up. I read the median run of both tools on all 32 Sonnet tasks and 16 of the 23 on Opus.
Minus means Claude in Chrome is cheaper, in cents a task.

| Sonnet: why | Tasks | Gap | Page text | Pictures | Rest | Requests |
|---|---|---|---|---|---|---|
| **By sight only.** One picture a step and next to no page text. browserd took the same pictures and page text on top: `maps-places-02`, `job-search-13`, `web-app-records-05`, `email-03`, `app-qa-01`, `web-app-records-06` | 6 | **-4.8** | -5.2 | +0.2 | +0.2 | -0.6 |
| **Same pages as plain words:** `lead-research-09`, `job-search-06` | 2 | **-4.4** | -6.1 | +1.2 | +0.5 | +1.0 |
| **Shops:** pictures of the results, small searches, page text with a limit. browserd took searches and reads of 8,000 to 16,500 characters: `price-compare-03`, `price-compare-07`, `shop-filter-04`, `grocery-cart-03`, `travel-search-07` | 5 | **-3.4** | -11.5 | +4.4 | +3.7 | +6.9 |
| **A picture, then a script for the wanted fields:** `social-read-draft-05`, `job-search-12`, `maps-places-01`, `collect-rows-03`, `lead-research-01` | 5 | **-2.7** | -5.7 | +1.1 | +1.9 | +3.3 |
| **Forms.** browserd fills by uid in one list. It pressed points and looked every few fields, and in `long-forms-01` submitted by mistake and filled it all again: also `job-apply-04`, `job-apply-08` | 3 | **+8.2** | -2.7 | +5.3 | +5.7 | +6.9 |
| **Google Forms preview froze:** `docs-sheets-06` | 1 | **+8.1** | -4.2 | +2.6 | +9.7 | +14.0 |
| **Short jobs,** where more requests and pictures outweigh the text: `docs-sheets-05`, `social-read-draft-04`, `calendar-02`, `coursework-03`, `coursework-07`, `dashboards-02`, `travel-search-04`, `summarize-media-04` | 8 | **+1.2** | -3.7 | +2.2 | +2.7 | +4.2 |
| **Typed the table twice:** `email-08`, `catalog-to-draft-05` | 2 | **+1.1** | -4.6 | +1.5 | +4.2 | +3.8 |

- **Totals:** 18 tasks cheaper there (68 cents in sum), 14 cheaper on browserd (45). All 3 runs beat all 3 on 10 and on
  5 of them.
- **Opus: 7 cheaper there, 16 on browserd.** The same reasons on its side: by sight (`web-app-records-05`,
  `job-search-13`), plain words (`lead-research-09`, `coursework-07`), shops (`shop-filter-04`, 23 cents), and narrow
  looks where browserd took wide searches or whole transcripts (`coursework-03`, `summarize-media-04`). On browserd's
  side: forms (4 tasks, +8.6 each), six where one or two browserd scripts got what took Claude in Chrome 3.1 more
  requests (+4.7 each), and six with the same road but more and larger pictures (+3.3 each).
- **Part of each gap is luck in picking.** Tasks picked on one run and measured on the other two: -2.5 instead of -3.8
  cents (Sonnet), -4.9 instead of -8.5 (Opus).
- **It does not skip pages.** 77% of the difference in page text is on pages both tools read as text (Sonnet). Only 19%
  is on pages it only photographed.

### 3. How it finds what it needs with so little text

| What it uses | What comes back, Sonnet | Limit | Nearest in browserd |
|---|---|---|---|
| `get_page_text`, 1.1 a run | 4,843 characters: title, address, the words of the main part or article. No menus, footer, links or numbers to press | 50,000, or `max_chars` | whole read, 2.35 a run, 6,950 |
| `find`, 0.7 a run | 1,167: the 20 closest elements, names cut at 60, "off-screen" or "hidden", and how many more matched | 20 elements | `find`, 3.0 a run, 4,362. Median 18 matching lines, mean 32 |
| Script, 2.3 a run | 763 | a string stops at 1,000 | script, 1.4 a run, 2,373 |
| `read_page`, 0.2 a run | an outline with numbers to press. "interactive" lists only what is on screen, about 750 | 50,000 | the same whole read |
| Picture, 7.7 a run | a line of about 100 characters and the picture. A scroll sends one back unasked | none | picture, 4.1 a run, line of 310 |

**The same recorded page, read whole by both** (51 pages, from the Sonnet, Opus and Haiku runs):

| | Characters | Facts on the page that the read showed |
|---|---|---|
| browserd's whole read, as given | 438,972 | 417 of 565 (74%) |
| Claude in Chrome's page text | 252,424 | 512 of 565 (91%) |
| browserd's main part as plain words, also cut at 10,000 (idea 1, by replay) | 241,212 | 537 of 565 (95%) |

- The median page is 0.36 of browserd's read, and 0.18 of browserd's read before the cut. So today's cut falls before
  the facts on many long pages, while the plain words fit whole (shown).
- On all 85 pages browserd read whole that hold graded facts: 76% shown today in 723,000 characters, 93% as plain words
  in 398,000 (shown).
- **It has a flaw not to copy:** on 6 of the 51 pages it took one small "article" for the page and returned 140 to 290
  characters. TED, Hugging Face and Yellow Pages are among them. Take the main part, or everything but menus and footer.
- **43% of browserd's page reads never give a uid or an address to a later step** (2.5 of 5.9 a run on Sonnet, 2.5 of
  5.5 on Opus), and they cost 2.6 / 4.5 cents. There the uids are paid for and not used. A quarter of clicks already go
  by name, so a press after a words-only read is possible.

### 4. Does it fail from reading too little?

| Failed runs | Sonnet 5.6 | Opus 5.6 | Haiku 5.5 | Sonnet 5.5 |
|---|---|---|---|---|
| Its own rules: a second site in one batch, Amazon | 8 | 14 | 4 | 4 |
| Size of a downloaded file (its rules and the benchmark's) | 3 | 3 | 3 | 3 |
| **Read too little:** a fact taken from a picture, text cut off or filtered away, a list not scrolled to its end | **3** | **0** | **8** | **3** |
| Everything else | 0 | 0 | 11 | 7 |

So on the 5.6 models it is 3 of 31, all one name misread off a picture and never read as text. I then tried to break
"browserd could read far less without losing passes":

| Test | Result | Speaks for reading less? |
|---|---|---|
| Runs of one browserd task and model, ranked by page text (684 runs, 27 failed) | Failed runs sit at 0.54, where 0.5 means no link. Sonnet 5.5 0.53, Haiku 0.54 | Yes |
| The least text any passing Sonnet or Opus run of browserd took, against Sonnet 5.6's mean | 45% over the 38 tasks | Yes, but each is the luckiest of 15 runs |
| The same ranking on Claude in Chrome (414 runs, 51 failed) | Failed runs sit at 0.32, chance 3%. Without runs cut short by a refusal 0.25, chance 9% on 6 tasks | **No, not down to its level** |
| Where its right answers came from | In 28 of 99 passed Sonnet runs, most facts are in no text it got, so they most likely came from pictures. On browserd 13 of 114 | **No:** the pictures carry part of the load |
| Haiku | 8 of 26 failures are from reading too little | **No** for the small model |
| Cutting browserd's reads by length (12-26 replay) | A 3,000 cut hides something used in 79 of 117 runs | **No** |

**The claim holds for form and scope, and fails for length** (likely). Drop uids, addresses and menus, and more facts
are shown, not fewer. Cut the same form shorter and facts go.

### 5. browserd with looks that small

Costs here include runs that Claude in Chrome was refused, which are cheap. On the tasks no tool was refused, browserd
is 0.5 cents cheaper than it on Opus, not 1.9 dearer ([`where-the-cost-went.md`](where-the-cost-went.md)).

| Cents a run | Sonnet 5.6 | Opus 5.6 (32 tasks) |
|---|---|---|
| Today, of which looks | 15.6, 9.5 | 31.0, 20.2 |
| Tokens of looks: browserd, Claude in Chrome | 21,239, 12,826 | 23,380, 15,859 |
| **browserd with that many look tokens, at its own requests** | **11.9** (10.2 to 13.8) | **24.4** (20.1 to 29.2) |
| The eleven print rules (26.8 on Opus where it was priced more exactly, [`page-reads.md`](page-reads.md)) | 13.1 | 26.5 |
| + words only where no uid or address was used | 12.5 | 25.3 |
| + no picture beside a page read unless aimed from | **11.5** | **22.8** |
| Claude in Chrome today | 14.5 | 29.1 |

The sum: a token of look costs browserd 0.00045 / 0.00087 cents, written once and read again by each later request.
Multiply by the smaller number of tokens and leave the rest of the run as it is.

**What stands in the way**
- **The agent chooses the look.** A words-only read saves only if it is picked, before the agent knows whether it will
  press something there. The 5.6 models plan both looks in one call.
- **Pressing needs a uid.** 57% of page reads give one, or an address, to a later step. Those need the print rules, not
  idea 1.
- **Small looks bring more looks.** It makes 0.6 more requests a run that only look, about 0.2 / 0.4 cents. Ten more
  would eat the gain on Sonnet, nine on Opus.

## What did not hold up

- **"It reads a third of the page text."** Without its tab lines it is a quarter (8,900 characters against 34,900). In
  tokens of looks, pictures included, it is 60% (Opus 68%).
- **An earlier count of its looks was too low.** It left out the pictures a scroll sends back, 0.6 a run on Sonnet and
  1.3 on Opus.
- **Working from pictures, as a way to save.** Pictures cost it 2.2 / 5.0 cents more than browserd, and they led to the
  three misread names.
- **Capping what a script returns.** The 1,000-character stop cut 0.5 scripts a run, and three in four of those cuts on
  Sonnet cost another look at the same page.
- **"Fewer reads" as the main reason.** Smaller reads give 3.7 of the 5.8 cents it saves on text (Sonnet), fewer reads
  2.1.

## Still open

- Whether a 5.6 model picks a words-only read by itself, and whether it then looks again.
- Whether words-only could be the default for a whole read, with uids left on controls. That shape would save 4.1 / 6.6
  cents before any harm, print rules included, but it loses 11 to 12% of the uids used and every address.
- Time was not measured for any idea.

## Where the numbers come from

- Result folders: browserd `2026-12-26_00-59-18_ec9178d` and `2026-12-26_07-17-13_ec9178d`, Claude in Chrome
  `2026-12-26_02-45-02_claude-in-chrome-1.0.124` and `2026-12-26_09-23-49_claude-in-chrome-1.0.124` (files before 12-27
  only). Haiku and Sonnet 5.5 folders for parts 3 and 4. `account-chores-04` and `listings-filter-07` are left out.
- Scripts, in `<data folder>/analysis-2026-12-29/claude-in-chrome/`: `bytask.py` and `groups.py` (part 2), `matched.py`
  (page by page), `kinds.py`, `samepage.py`, `facts.py`, `wordfacts.py`, `uiduse.py`, `words.py`, `mixed.py` (part 3),
  `source.py`, `less.py` (part 4), `q5.py`, `findcap2.py` (part 5, idea 3), `ownwords.py`, `luck.py`. Part 1 is from the
  sibling folder `ledger`.
