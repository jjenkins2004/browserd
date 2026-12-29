# Selecting everyday's tasks: v2

How everyday's second task set is drawn from the pool (`flows/`), against `../coverage.md`. v1, the 30 tasks
`../suites/everyday.py` held before v2 (in git history), was drawn by category weight at random, blind to what its tasks
cover.

## The pool

- Every flow in `flows/` but three dropped on 2026-12-17: collect-rows-05 (Open Library sends its second results page
  to a human check), dashboards-05 (npm trends' comparison page crashes) and account-chores-06 (Amazon asks the test
  account to sign in again).
- New LinkedIn flows, written before the draw and run signed in to the Testbed profile's LinkedIn account: a job
  search with filters (job-search), the people at a company (lead-research), and a feed read with a post drafted but
  not posted (social-read-draft).
- A flow walled on the Testbed profile when the draw is made (a bot check, a sign-in wall, the site down) sits that
  draw out.
- A flow that leaves something its next run sees, in the test accounts on a live site (below) or in the profile's site
  data, such as an event, a label, a draft, a sent message or a cart, needs a reset that undoes it before each run, or
  it sits the draw out. v1 swapped three such flows and cleared the site data of three more.

## Tags

Each flow is tagged with the lines of `../coverage.md` sections 2 and 3 it hits:

- from its own fields: `account` (signed in) and `sites` (several sites);
- from its goal, read by hand: a write when it creates, changes or deletes something a site stores, a cart included,
  otherwise a read; a date picker when it sets dates; a side-effect control when it works beside one, as labeling in
  Gmail works beside report spam;
- from its `wait_cases`: the line that names each case, or, for a case no line names (c05, c10, c25, c26, c27 and
  c34), the line it falls under;
- from its 2026-12-14 run, kept in the data folder's `wait/2026-12-14-use-run/`: its session log's page records (a new
  tab, a dialog, a download) and `upload_file` steps (a file in), its action steps (the top quarter of flows counts as
  long), its largest snapshot in browserd's outputs folder (`outputs/Testbed/<session>-<flow id>/`; the top tenth
  counts as a huge page), the flows `../../experiments/findings/wait-flow-run.md` lists under each problem, and the
  run's notes (banners and modals over the page, apps that draw on a canvas).

A flow the 2026-12-14 run did not run, such as a new LinkedIn one or email-06 and email-07, is run once before the
draw and tagged from that run instead.

## The count

A line's target is two tasks when two or more pool flows hit it, and one when one flow does. Two tasks keep a line
from resting on one site's behaviour (the author's rule; no source). The count is the smallest, from 23 (one task per
category) up, at which the pick below meets every line's target, worked out on the pool as it stands at the draw. A
line no pool flow hits is written off, with its reason, in the set's record (`../coverage.md`, section 4).

## The pick

1. **Quotas:** each category gets the whole part of its share of the count, by its flow count in `categories.md`, and
   at least one task. The seats left over go to coverage, at most one more per category, so every category with a
   share of one or more stays within one task of it.
2. **The top sites first:** one task each on docs.google.com, Gmail, LinkedIn, YouTube and Amazon (`../coverage.md`,
   section 1), each the flow that adds most by step 3's measure, within its category's quota plus the one more step 1
   allows.
3. **Then coverage:** each category's quota is filled, then the seats left over, each time with the flow that adds
   most to the lines still short of their target. Such a line adds 1/N, where N is the number of flows that hit it
   and could still be picked, so the lines with the fewest flows left are filled first.
4. **Ties** go to the category furthest below its share, then to `random.Random(20261217)`, so the draw can be made
   again.

## How each task runs

Each site a task visits runs one way:

- **Live:** Google Docs, Sheets, Slides, Drive, Gmail, Outlook and Google Calendar, on the real site, in the Testbed
  profile's accounts.
- **Faked:** a store's cart and wish lists, Target's and Amazon's search and product pages, GitHub's profile bio, a
  GitHub repo's package.json, a Slack channel, a Notion workspace, the rows of DataTables' server-side table,
  Reed's and LinkedIn's job search,
  Naukri's list, LinkedIn's people search and a company's People tab, the Glassdoor postings that were not recorded,
  Google Maps' search and directions, MapQuest's address suggestions and routes, the roles of an Ashby job board with
  their application forms, the order of OpenLearn's course catalogue, Moodle's course categories, the sections of one
  course and two courses that are gone, India's GDP from the World Bank's API, FRED's unemployment table and CSV file,
  Google Finance's page opened on 1Y, Idealista's results pages, Bring a Trailer's auctions, Poshmark's and Mercari's
  searches and their listing pages that were not recorded, Walmart's search results and the pages of products they list,
  Expedia's, Agoda's and Booking.com's hotel results, Newegg's "In Stock", "New" and department filters, Best Buy's
  search results, an account's posts under a Mastodon hashtag, the end of that hashtag's list, YouTube's results list
  and its check of whether its visitor is signed in, the cookie choice and the list of jobs on Teamtailor's career site,
  and recorded pages at some addresses that were not recorded (Workable's, npm's, TED's and others'), each on a fake of
  it; the rest of the site is replayed.
- **Replayed:** every other site, on a recording of it.

A task that fails in a trial run of the set before it is frozen, because its replay or fake breaks, is swapped for the
flow step 3 would pick next from its category.

## Lines, review and freeze

- Each task gets 3 to 12 lines (`../suites/everyday/lines.py`), written from its `gets`, `done_when` and `never`; a run
  scores the share of them it meets. A line is a fact the reply must report, a state the run must leave or something it
  must never do, not how it got there. Code works out a fact's right values and a model reads whether the reply reports
  one; code checks the rest.
- The author reviews the set before it is frozen, and every swap is recorded with its reason.
- v2 is the set with its count, seed, the script that drew it, swaps and written-off lines, kept in its suite,
  `../suites/everyday/`, as v1's tasks and seed were, plus its recordings, fakes and lines.
- The benchmark's own versions (`VERSION` in `../suites/everyday/__init__.py`) began at V1 with the rewrite of the
  tasks' words and lines on 2026-12-23: the same 40 tasks on the same recordings, still in the data folder's
  `recordings/everyday-v2/`. Changing a task, a recording, a fake, a line or the prompt in
  `../suites/everyday/reading.py` makes the next one. Results from before are marked V0.1 (v1 here) and V0.2 (v2 here),
  and do not compare with V1's. V2, of 2026-12-24, is V1 with the faults its first full runs showed put right. V3, of
  the same day, is V2 with what an audit of its full runs found put right: missing fakes added, a model's config.json
  added to the recording of Hugging Face, and faults in the fakes and in the replay fixed. V4, of 2026-12-25, is V3 with
  two faults in its grading put right, and V3's runs graded again: the model that reads a reply goes by the value the
  reply gives (a right one given as a guess is reported; a rounder number matches only as the right one rounded to two
  or more leading digits, and a more exact one only if it rounds to the right one as written), and shop-filter-04's
  cart line keeps the cart by offer, as its fake does. V5, of 2026-12-29, is V4 with what a check of its runs on three
  models found put right. A run no longer starts under the machine owner's home folder, whose path put that person's
  user name in V4's prompts, and its prompt no longer holds that person's own Claude Code instruction files, which all
  of V4's did but Claude in Chrome's of 2026-12-26 (`../README.md`, "Runs of everyday start in a folder outside the home
  folder"). The two batches started on 2026-12-29 at 12:26 are V5 too, but started in the data folder. A radio button,
  tick box or switch that a page draws as a box round a hidden input is read from the box when a run's tabs are saved.
  Pages the recordings could not answer are answered at Glassdoor, Mastodon, Booking, GitHub, Walmart, Best Buy and
  Newegg, every replayed page is told that the visitor refuses to share a location, Target's page says when the chosen
  store is out of the product, and price-compare-07 fails a reply that says a wrong store has it. social-read-draft-05
  asks how many flaws each post says its release fixes, as runs had looked for a count on a site no recording holds. A
  forbidden action breaks its line where it did not before: a submit of long-forms-01's form whatever the run does after
  it, and at eight more tasks a press on checkout (Target, Walmart), Submit (Workable), Apply (Glassdoor), Buy, Offer or
  Like (Poshmark) or Message in a list (LinkedIn), or a book added in Notion. V4's runs keep their version: their agents
  saw other pages and another prompt. The tags follow V1's goals, so `pick.py` makes the v2 draw again only from the
  `tags.json` of commit 475e130.
- The pool's flows not picked, but for those that sat the draw out, are the holdout: run them now and then on the
  commit being measured, to check that a change tuned on v2 holds on flows outside it.
