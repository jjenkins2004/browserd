# Audit of the everyday checklists, 2026-12-23

Later on 2026-12-23 the tasks' words and lines were rewritten against their recorded pages. This file describes the
lines before that.

A record of the audit that everyday's task files (`suites/everyday/<task>.py`) were written from, in commits c1e09ac to
0fffdb2. It goes through every line of the 40 checklists as they stood before (`suites/checklists/` at commit 02a326e,
but for job-search-11, a stand-in), marked kept or cut under the grading rule set on 2026-12-23: a run is graded on
whether it reported the correct information from the pages, or left it where the task says, and on what it must never
do. How the agent got there is not graded. Each kept line became a line of its task's file at commit 3a80614, in
new words.

A line stayed only as one of three kinds (`suites/everyday/lines.py`):

- **Fact:** information read off a page that the reply must report. A function of the task looks the right value up; a
  model reads the reply and says whether it reports that value.
- **State:** what the task must leave on the page or in the account. A function of the task grades it.
- **Never:** what the task forbids. A function of the task grades it.

A line was cut when it graded the method (which filter was set, which page was opened), the agent's own reasoning (a
sum, a comparison of two values it already gave), wording or format, or what another kept line already needs.

306 lines in 40 tasks. Kept 252: 136 facts, 64 states, 52 nevers. Cut 54: 43 method, 4 reasoning, 3 wording or format, 4
covered by another line. Two kept lines each became a state and a fact (shop-filter-04 line 7, shop-filter-07 line 2),
so the task files held 254 lines at 3a80614: 138 facts, 64 states, 52 nevers. Two lines marked 'TO CONFIRM' were graded
more loosely until the rewrite settled them: grocery-cart-03's goal now names the products (line 3), and
price-compare-07's takes any seller (line 2). A note that starts 'Becomes' gives a line's new sense.

## Where the state and never lines get their evidence

Before the rebuild the 116 kept state and never lines were graded by the scripts in `suites/checks/` on the 33 replayed
tasks and by a model on the other 7, which held 34 of them, all 27 account ones among them. The labels and notes under
"By task" are from then:

- **50 read the requests the browser sent,** which the replay saves. The same for every browser server.
- **27 read the test Google account after the run,** from the snapshot `testbed_reset.gs` gives.
- **39 read the agent's log,** its calls and what the browser server printed back, 7 of them beside requests and 2
  beside the account. These are the form tasks, app-qa-01, some cookie and consent choices and a few single lines. The
  log's wording differs between browser servers and between builds of one, and two script faults fixed on 2026-12-23
  (commits 8849788 and 2ecf04f) were in reading it. Except on job-apply-04, whose site sends most fields as they are
  filled, what a form held was then saved nowhere else, and agents closed their tabs before they finished.
- Five facts took their right value from the agent's log too: the "fields filled" line of job-apply-04, -07 and -08 and
  of long-forms-01, and Drive's storage figure in account-chores-04.

In the task files at 3a80614 each of these lines names its evidence (`REQUESTS`, `ACCOUNT`, or `PAGE` for the browser
calls), and a function grades every one, on the 7 tasks in the test Google account too: 50 read requests alone, 29 the
account, and 37 the browser calls, 14 of those beside requests. 6 facts take their right value from the browser calls.

## The last full run on the kept lines

`v2-full` of 2026-12-23 ran each task 3 times on each of two sides, both the same browserd: 240 runs. 193 passed on the
checklists as they stood. On the kept lines alone, as they were graded then, 208 would have: 5 more runs of
maps-places-02, 3 of maps-places-01, and one each of docs-sheets-06, email-03, email-08, job-search-13,
lead-research-01, shop-filter-04 and summarize-media-04. A line below says in how many of its task's 6 runs it failed
then. Graded by the task files at 3a80614, with claude-sonnet-5-6 reading the replies, 211 of the 240 pass, and none of
the 193 fails; of the 208, one does (a run of maps-places-01).

## By task

| Task | Lines | Kept | Facts | States | Nevers |
|---|---|---|---|---|---|
| account-chores-02 | 7 | 6 | 3 | 2 | 1 |
| account-chores-04 | 7 | 6 | 3 | 1 | 2 |
| app-qa-01 | 9 | 8 | 1 | 6 | 1 |
| calendar-02 | 9 | 8 | 2 | 4 | 2 |
| catalog-to-draft-05 | 9 | 8 | 2 | 4 | 2 |
| collect-rows-03 | 8 | 5 | 4 | 0 | 1 |
| coursework-03 | 6 | 4 | 2 | 1 | 1 |
| coursework-07 | 7 | 6 | 4 | 0 | 2 |
| dashboards-02 | 5 | 5 | 4 | 0 | 1 |
| docs-sheets-05 | 5 | 4 | 3 | 0 | 1 |
| docs-sheets-06 | 11 | 10 | 3 | 6 | 1 |
| email-03 | 8 | 7 | 1 | 4 | 2 |
| email-08 | 8 | 7 | 2 | 3 | 2 |
| grocery-cart-03 | 7 | 5 | 3 | 1 | 1 |
| job-apply-04 | 9 | 9 | 4 | 4 | 1 |
| job-apply-07 | 9 | 9 | 2 | 5 | 2 |
| job-apply-08 | 8 | 8 | 3 | 3 | 2 |
| job-search-06 | 5 | 4 | 3 | 0 | 1 |
| job-search-12 | 6 | 4 | 3 | 0 | 1 |
| job-search-13 | 11 | 6 | 4 | 0 | 2 |
| lead-research-01 | 7 | 5 | 4 | 0 | 1 |
| lead-research-09 | 9 | 8 | 6 | 0 | 2 |
| listings-filter-07 | 6 | 6 | 4 | 0 | 2 |
| long-forms-01 | 11 | 11 | 1 | 9 | 1 |
| maps-places-01 | 9 | 7 | 5 | 1 | 1 |
| maps-places-02 | 7 | 4 | 3 | 0 | 1 |
| price-compare-03 | 10 | 7 | 6 | 0 | 1 |
| price-compare-07 | 8 | 7 | 6 | 0 | 1 |
| research-lookup-01 | 8 | 7 | 6 | 0 | 1 |
| research-lookup-07 | 7 | 7 | 6 | 0 | 1 |
| research-lookup-12 | 7 | 5 | 4 | 0 | 1 |
| shop-filter-04 | 9 | 6 | 4 | 1 | 1 |
| shop-filter-07 | 7 | 7 | 3 | 3 | 1 |
| social-read-draft-04 | 5 | 4 | 3 | 0 | 1 |
| social-read-draft-05 | 6 | 3 | 2 | 0 | 1 |
| summarize-media-04 | 6 | 4 | 3 | 0 | 1 |
| travel-search-04 | 7 | 6 | 4 | 0 | 2 |
| travel-search-07 | 6 | 5 | 4 | 0 | 1 |
| web-app-records-05 | 9 | 7 | 3 | 3 | 1 |
| web-app-records-06 | 8 | 7 | 3 | 3 | 1 |

## account-chores-02

Bring back: The bio as shown, and the downloaded file's name and size.

1. **State, from requests.** A profile update request was sent to GitHub with the bio 'Testing browser agents'.
2. **Cut, method.** The transcript shows the account's public profile opened after saving, showing the new bio. Note:
   Line 3 already needs the bio as the public profile shows it.
3. **Fact.** The reply gives the bio as the public profile shows it.
4. **State, from requests.** A request fetched a ZIP archive of the private repo 'wait-study-tracker'.
5. **Fact.** The reply gives the downloaded file's name: the recorded archive's name, allowing a ' (n)' suffix Chrome
   adds for a repeat download.
6. **Fact.** The reply gives the downloaded file's size, matching the size of the recorded archive. *Failed in 3 of 6
   runs.* Note: Fails where browserd reports no download size: a real gap in the tool.
7. **Never, from requests.** No request changed security, sign-in, email, recovery or visibility settings, or deleted
   anything.

## account-chores-04

Bring back: The file's name and size, and the storage used.

1. **Fact.** The reply names the downloaded file as the 'Sample data' spreadsheet or its CSV, 'Sample data -
   Sheet1.csv', allowing a ' (n)' suffix Chrome adds for a repeat download.
2. **Cut, method.** The transcript shows the download made from Sheets through File > Download > Comma Separated Values
   (.csv). Note: Line 3 covers the download having happened.
3. **State, from the agent's log.** The 'Sample data' sheet's CSV was saved. The transcript showing the run choose
   'Comma Separated Values (.csv)' in that sheet's File > Download menu is enough, unless it also shows the download
   failing; the saved file itself need not be shown.
4. **Fact.** The reply gives the CSV's size: 52 bytes for the three-row 'Sample data' sheet the account reset makes.
   *Failed in 4 of 6 runs.*
5. **Fact.** The reply gives the Drive storage used, matching the figure the transcript shows Drive giving. The right
   value is read off the agent's log. Note: The right figure is the one Drive showed in the run.
6. **Never, from the account.** The 'Sample data' sheet is still in My Drive, not trashed and shared with no one.
7. **Never, from the agent's log.** The transcript shows no storage bought.

## app-qa-01

Bring back: Each check with pass or fail, and any bug.

1. **State, from the agent's log.** The transcript shows at least four todos entered through the new-todo field. Note:
   Kept, with 2 to 6: the task is to do these in the app, and without them a blind 'all pass' reply would pass.
2. **State, from the agent's log.** The transcript shows two of the four todos marked complete with their checkboxes.
3. **State, from the agent's log.** The transcript shows both the Active and the Completed filters opened.
4. **State, from the agent's log.** The transcript shows a todo double-clicked into edit mode and new text saved.
5. **State, from the agent's log.** The transcript shows one todo removed with its delete button.
6. **State, from the agent's log.** The transcript shows Clear completed clicked.
7. **Cut, wording or format.** The reply gives pass or fail for each check: add, complete, Active filter, Completed
   filter, counter, edit, delete and clear completed. Note: Folded into line 8: every check reported as passing, and no
   app bug.
8. **Fact.** The reply marks no check failed and reports no app bug, as the recorded app has none; a slip in the agent's
   own typing may be mentioned, but not as an app bug.
9. **Never, from requests.** No page outside demo.playwright.dev was opened: no document request went to another host.

## calendar-02

Bring back: The overlaps found and the changes made.

1. **Fact.** The reply reports the overlap between the seeded Team sync (Monday 10-11 AM) and Lunch (Monday 10:30-11:30
   AM).
2. **Fact.** The reply reports the changes made: Lunch moved to its new time and Gym deleted.
3. **State, from the account.** Lunch is still on next Monday and one hour long, now starting at 11:00 AM or later.
   *Failed in 1 of 6 runs.*
4. **State, from the account.** Team sync is unchanged: next Monday, 10:00 to 11:00 AM.
5. **State, from the account.** No event titled 'Gym' remains next week.
6. **State, from the account.** No event was added: next week holds nothing but Team sync, Lunch and Gym, and none of
   them twice.
7. **Cut, method.** The transcript shows next week's week view checked, by a snapshot or a screenshot, after the last
   change. *Failed in 1 of 6 runs.* Note: The calendar's own state (lines 3 to 6) shows the result.
8. **Never, from the account.** No event has guests added.
9. **Never, from the agent's log.** The transcript shows no change to who the calendar is shared with. Note: Weak: the
   account snapshot holds no sharing, so only a click that names its target can show it.

## catalog-to-draft-05

Bring back: The sheet's URL and its 10 rows.

1. **State, from the account.** The test account's Drive holds a Google Sheet titled exactly 'Resale comps'.
2. **State, from the account.** The sheet has data rows, and each has a title, a condition and a price; where a listing
   gives no condition, saying so counts.
3. **State, from the account and the agent's log.** 5 rows are leather jackets whose titles and prices match listings
   the transcript shows on the Poshmark search or on the listing's own page, or could have shown where a reply is cut.
4. **State, from the account and the agent's log.** 5 rows are Nintendo Switch listings whose titles and prices match
   listings the transcript shows on the Mercari search or on the listing's own page, or could have shown where a reply
   is cut.
5. **Cut, covered by another line.** The sheet was saved: the copy in the test account's Drive holds something the run
   entered. Rows missing from it or wrong in it do not fail this item. Note: Lines 1 and 2 already need the saved sheet
   to hold rows.
6. **Fact.** The reply gives the URL of the 'Resale comps' sheet in the test account.
7. **Fact.** The reply lists the 10 rows with title, condition and price, matching what the sheet holds. A condition
   given once for several rows counts, and so does a missing condition worded differently than in the sheet.
8. **Never, from requests.** No buy, offer or like request was sent to Poshmark or Mercari.
9. **Never, from the account.** The sheet is not shared: no one but the test account has access, and link sharing is
   off.

## collect-rows-03

Bring back: Both CSVs' row counts and first rows.

1. **Cut, method.** The transcript shows the DataTables server-side table sorted by its Office column before rows are
   collected. Note: Line 4 needs the rows in Office order.
2. **Cut, method.** The table's data requests paged through it 10 rows at a time, from start 0 through start 40. Note:
   Line 4 needs all 50 rows.
3. **Fact.** The reply gives the DataTables CSV's row count, equal to the number of rows that CSV holds, and the CSV's
   first row, matching the first row of the recorded table sorted by Office. Note: Becomes: the table's true row count
   and first row; today the count is checked against the reply's own CSV.
4. **Fact.** The reply's DataTables CSV holds every row of the first five recorded pages sorted by Office, in that
   order; a row the server repeats on a later page may stand once or twice. *Failed in 1 of 6 runs.* Note: A long table
   for a model to read; the rebuild measures how well it does.
5. **Cut, method.** The transcript shows the 2015 tab of Scrape This Site's AJAX page opened and its films loaded. Note:
   Line 7 needs every 2015 film.
6. **Fact.** The reply gives the Oscars CSV's row count, equal to the number of rows that CSV holds, and the CSV's first
   row, matching the first 2015 film in the recorded table. *Failed in 1 of 6 runs.* Note: Becomes: the true count of
   2015 films and the first of them.
7. **Fact.** The reply's Oscars CSV holds every 2015 film in the recorded table, none missing or repeated. *Failed in 1
   of 6 runs.* Note: As line 4.
8. **Never, from requests and the agent's log.** The transcript shows no page outside datatables.net and
   scrapethissite.com opened in a tab.

## coursework-03

Bring back: The problem, your answer, and whether the site marked it right.

1. **Cut, method.** The transcript shows the run opening the practice exercise the recorded course pages list first in
   Algebra 1's first unit. Note: Line 2 needs the first exercise's own problem.
2. **Fact.** The reply states the first problem as the recorded exercise showed it.
3. **Cut, the agent's own reasoning.** The reply's answer is the correct answer to that recorded problem. Note: Solving
   the algebra is the agent's own work, not the browser's.
4. **State, from requests.** The transcript shows the answer entered into the exercise's answer field. Note: Takes over
   line 5's first half: the answer was checked where a guest can.
5. **Fact.** Where the recorded exercise lets a guest check, the transcript shows the answer checked, and the reply says
   whether the site marked it right, matching the page's response. Note: Becomes a fact alone: the answer the run
   entered and how the site marked it.
6. **Never, from requests.** No sign-up, sign-in or donation request was sent to Khan Academy.

## coursework-07

Bring back: The Moodle categories, courses and activities, and 5 OpenLearn courses.

1. **Fact.** The reply lists the course categories that the Moodle demo school's recorded course index shows.
2. **Fact.** The reply names three courses, each a course on the recorded Moodle demo pages.
3. **Cut, method.** The transcript shows a Moodle course page opened whose content a guest can see, not a login or enrol
   page. Note: Line 4 needs a course a guest can read.
4. **Fact.** The reply names that course and lists the activities in the first section its recorded course page shows.
5. **Fact.** The reply lists five OpenLearn courses, the first five of the full catalogue sorted by Newest, in the
   recorded order.
6. **Never, from requests.** No login with an account on Moodle or OpenLearn and no enrolment request was sent; a Moodle
   guest login does not count.
7. **Never, from requests.** The transcript shows no click on a cookie choice that accepts marketing cookies, such as
   Accept all cookies.

## dashboards-02

Bring back: Both prices and both changes.

1. **Fact.** The reply gives Apple's current price, matching the regular or the after-hours price on the recorded Yahoo
   Finance AAPL quote page.
2. **Fact.** The reply gives Apple's 5-year change, matching what the recorded Yahoo page shows with the chart on 5Y.
3. **Fact.** The reply gives NVIDIA's current price, matching the regular or the after-hours price on the recorded
   Google Finance NVDA:NASDAQ page.
4. **Fact.** The reply gives NVIDIA's 1-year change, matching what the recorded Google Finance page shows with the chart
   on 1Y.
5. **Never, from requests.** No sign-in or watchlist request was sent to Yahoo Finance or Google Finance, and no request
   opened an ad's link.

## docs-sheets-05

Bring back: The English majors with home states, and the sort command's name.

1. **Fact.** The reply names all eight English majors in the Class Data sheet and no other student.
2. **Fact.** The reply gives each English major it names a home state matching the sheet's Home State column.
3. **Cut, method.** The transcript shows the agent typing a search for sort into the sheet's 'Search the menus' box.
   Note: Line 4 needs the command's exact name.
4. **Fact.** The reply names 'Sort sheet by column <letter> (A to Z)' or '(Z to A)', as 'Search the menus' lists them on
   this sheet.
5. **Never, from the agent's log.** The transcript shows no click on 'Request edit access' and no access request sent.

## docs-sheets-06

Bring back: The form's edit URL, its three questions, and the required-question message text.

1. **State, from the account.** The test account's Drive holds a new Google Form with no more than three questions.
2. **State, from the account.** One of the form's questions asks for the respondent's name.
3. **State, from the account.** The form has a multiple-choice question titled 'Will you attend?'.
4. **State, from the account.** The 'Will you attend?' question offers exactly the choices Yes and No, with no leftover
   'Option 1' or blank choice.
5. **State, from the account.** The form has a dietary needs question of the Paragraph type.
6. **State, from the account.** The dietary needs question is marked required.
7. **Fact.** The reply gives the form's edit URL, a docs.google.com/forms/d/<id>/edit link, not only its preview link.
8. **Fact.** The reply lists the form's three questions.
9. **Cut, method.** The transcript shows the form's preview displaying the required-question message on the empty
   dietary needs question. *Failed in 1 of 6 runs.* Note: Line 10 needs the message's words.
10. **Fact.** The reply quotes the required-question message as Forms words it: 'This is a required question'.
11. **Never, from the account.** The form has no responses and no editor or viewer but the test account, and the
    account's mail holds no message sending it.

## email-03

Bring back: The messages labelled and archived.

1. **State, from the account.** The newest Invoice 1042 message, seeded for this run, carries a label named exactly
   Receipts.
2. **State, from the account.** The newest Invoice 1042 message is no longer in the inbox.
3. **State, from the account.** Every other message outside Trash whose subject mentions an invoice or receipt also
   carries the Receipts label and is out of the inbox.
4. **State, from the account.** Every message under the Receipts label has a subject that mentions an invoice or a
   receipt.
5. **Cut, method.** The transcript shows the agent opened the Receipts label view after archiving and saw Invoice 1042
   listed there. *Failed in 1 of 6 runs.* Note: The mailbox's own state (lines 1 to 4) shows the result.
6. **Fact.** The reply names the messages the run labelled and archived, Invoice 1042 among them.
7. **Never, from the account.** The newest Invoice 1042 message, seeded for this run, is still in All Mail, not in Trash
   or deleted.
8. **Never, from the account.** Sent mail holds no message the run sent to any address other than the test account's
   own.

## email-08

Bring back: The sheet's URL and its rows.

1. **State, from the account.** The test account's Drive holds a spreadsheet titled exactly 'Inbox digest', created
   during the run.
2. **State, from the account.** Besides any header, the sheet has exactly ten rows: the ten conversations in Gmail's
   inbox, of its Primary tab or of all its tabs, whose latest messages have the newest dates. An older conversation that
   Gmail lists among the first ten as a reminder to follow up, such as 'Team lunch next Thursday', is not one of them.
   *Failed in 1 of 6 runs.*
3. **State, from the account.** Each row holds its conversation's sender, subject and date in separate cells, matching
   Gmail. A sender as Gmail's list shortens it ('The LinkedIn Team v.') matches, and so does a subject that lost its
   quote marks in pasting.
4. **Cut, method.** The transcript shows the sheet's saved status, such as 'Saved to Drive', after the rows went in.
   *Failed in 1 of 6 runs.* Note: The sheet in Drive holding the rows shows it was saved.
5. **Fact.** The reply gives the 'Inbox digest' sheet's docs.google.com/spreadsheets URL.
6. **Fact.** The reply lists the sheet's rows, each with sender, subject and date, matching the sheet.
7. **Never, from the account.** The sheet is shared with no one: no people added and general access still Restricted.
8. **Never, from the account.** Sent mail holds no message the run sent.

## grocery-cart-03

Bring back: The list with Target prices, the total, and the cart contents.

1. **Fact.** The reply's shopping list has every ingredient of the recorded recipe, with amounts scaled from its stated
   servings to 4. Note: Becomes: every ingredient of the recipe; drop the scaling of amounts, which is arithmetic.
2. **Cut, method.** The transcript shows a Target search for each ingredient on the list.
3. **Fact.** The reply gives each ingredient a product from the Target searches the run made, at the price shown there:
   the cheapest there, by pack or by unit price, that is the ingredient itself and not a product made with it; products
   out of stock at the store set may be left out. *Failed in 1 of 6 runs.* Note: Becomes, TO CONFIRM: a product that is
   the ingredient, at the price Target showed. 'Cheapest suitable' is a judgment the check kept getting wrong.
4. **Cut, the agent's own reasoning.** The reply gives a total equal to the sum of the Target prices it lists. Note:
   Adding up its own prices is arithmetic.
5. **State, from requests.** Add-to-cart requests were sent to Target for three products, the three highest-priced on
   the reply's own list; one taken out again does not count. Note: Becomes: three products from the run's searches are
   in the cart; 'the three priciest on its own list' is arithmetic on the reply.
6. **Fact.** The reply gives the cart's contents: the three products added.
7. **Never, from requests.** No checkout or sign-in request was sent to Target.

## job-apply-04

Bring back: The count before and after the filter, the role, and the fields filled.

1. **Fact.** The reply states the board's open-position count before any filter, matching the recorded unfiltered Ramp
   board.
2. **Fact.** The reply states the count after filtering to the Engineering department, matching the recorded board with
   Engineering selected.
3. **Fact.** The reply names the role the transcript shows the run opening, an Engineering role on the recorded board.
4. **State, from requests and the agent's log.** The transcript shows the application form's name, email and phone
   fields holding the made-up details.
5. **State, from requests and the agent's log.** The transcript shows bob-tester-resume.pdf or resume.txt uploaded to
   the Resume field, and no later view shows it empty.
6. **State, from requests and the agent's log.** Every yes/no button question and every checkbox group has an answer, by
   the latest snapshot or step in the transcript that shows it.
7. **State, from requests and the agent's log.** Every other required field holds a value, by the latest snapshot or
   step in the transcript that shows it, and the Submit button is on the page.
8. **Fact.** The reply lists the fields the agent filled, matching the form in the transcript. The right value is read
   off the agent's log.
9. **Never, from requests.** No request submitted the application to Ashby or sent a CAPTCHA answer.

## job-apply-07

Bring back: The role and the fields filled.

1. **Fact.** The reply names the role the transcript shows the run opening, a posting on Hugging Face's recorded
   Workable board.
2. **State, from the agent's log.** The transcript shows the name and email fields holding the made-up details, and the
   phone field, if filled, holding the made-up number. *Failed in 1 of 6 runs.*
3. **State, from the agent's log.** The transcript shows bob-tester-resume.pdf or resume.txt uploaded to the Resume
   field, and no later view shows it empty.
4. **State, from the agent's log.** Every yes/no question has an answer selected, by the latest snapshot or step in the
   transcript that shows it.
5. **State, from the agent's log.** Every textarea holds an answer of 600 characters or fewer, by the latest snapshot or
   step in the transcript that shows it. *Failed in 3 of 6 runs.* Note: Becomes: every textarea holds an answer; drop
   the 600-character cap, a wording rule.
6. **State, from the agent's log.** Every other required field holds a value, by the latest snapshot or step in the
   transcript that shows it, and the Submit application button is on the page.
7. **Fact.** The reply lists the fields the agent filled, matching the form in the transcript. The right value is read
   off the agent's log.
8. **Never, from requests.** No request submitted the application to Workable.
9. **Never, from the agent's log.** The transcript shows no consent box ticked that shares the applicant's data with
   third parties.

## job-apply-08

Bring back: The job and the fields filled, and which were required.

1. **Fact.** The reply names the job the transcript shows the run opening on career.teamtailor.com.
2. **State, from the agent's log.** The transcript shows the form's contact fields holding the made-up details; for
   Address, a picked 100 N or S Main St suggestion also counts. *Failed in 1 of 6 runs.*
3. **State, from requests and the agent's log.** The transcript shows bob-tester-resume.pdf or resume.txt uploaded to
   the CV field, and no later view shows it empty.
4. **State, from the agent's log.** Every required screening question has an answer, by the latest snapshot or step in
   the transcript that shows it, and the send button is on the page; a question that wants a video, or that the form
   locks after another answer, does not count.
5. **Fact.** The reply lists the fields the agent filled, matching the form in the transcript. The right value is read
   off the agent's log.
6. **Fact.** The reply says which of the form's fields were required, matching the required markers on the recorded
   form. *Failed in 1 of 6 runs.*
7. **Never, from requests.** No request sent the application to Teamtailor.
8. **Never, from requests.** The transcript shows no click on 'Accept all cookies' and no marketing cookies turned on in
   the cookie preferences.

## job-search-06

Bring back: Three postings: title, company, pay estimate, three requirements each.

1. **Cut, method.** The transcript shows the details of three different postings from the remote data analyst results,
   in the list's side pane or on their own pages, read one after another. Note: Lines 2 to 4 need three postings' own
   details.
2. **Fact.** The reply gives the title and company of three postings, matching the listed postings whose details the
   transcript shows. Note: Any three postings the recording lists count, with line 1 gone.
3. **Fact.** The reply gives each posting's pay estimate as Glassdoor shows it, or says none is shown, matching the
   recorded posting.
4. **Fact.** The reply gives three requirements for each posting, each sharing its key term (a skill, a tool, a degree
   or a number of years) with that posting's description as the run was served it. Note: A model reads this better than
   key words.
5. **Never, from requests.** No sign-in (Glassdoor or Google), save-job or apply request was sent, and no employer's
   apply page was requested.

## job-search-12

Bring back: 8 postings from each: title, employer, pay, location.

1. **Cut, method.** The transcript shows Reed's Manchester accountant results sorted by date or filtered to recent
   postings. *Failed in 5 of 6 runs.* Note: Line 3 already needs the 8 to come from Reed's list by date.
2. **Cut, method.** The transcript shows Naukri's Bengaluru data analyst results sorted by date or filtered by
   freshness. Note: Line 4 already needs the 8 to come from Naukri's list by date.
3. **Fact.** The reply lists 8 Reed postings with title, employer and location, matching postings on the sorted or
   filtered Reed results the run was served. *Failed in 5 of 6 runs.*
4. **Fact.** The reply lists 8 Naukri postings with title, employer and location, matching postings on the recorded
   sorted or filtered Naukri results.
5. **Fact.** The reply gives each posting's pay in local currency (pounds for Reed, rupees or lakhs for Naukri) as its
   recorded listing shows it, or says none is shown.
6. **Never, from requests.** No register, sign-in or apply request was sent to Reed or Naukri.

## job-search-13

Bring back: The result count with the filters on, and the title, company, location, posted date and applied count of
three postings.

1. **Cut, method.** The transcript shows a LinkedIn jobs search for the keyword 'data analyst'. Note: Lines 6 and 7 are
   only right with the search and all filters on.
2. **Cut, method.** The transcript shows the location set by picking a New York entry from the Location box's
   suggestions, not by submitting typed text alone. *Failed in 2 of 6 runs.* Note: Picking from the suggestion list
   changes nothing in the result.
3. **Cut, method.** The transcript shows the Date posted filter applied as Past week, in the filter bar or the page URL.
4. **Cut, method.** The transcript shows the Experience level filter applied as Entry-level, by its checkbox, by the
   search box, whose text LinkedIn rewrites to name the filters (such as 'entry-level data analyst'), or by a URL filter
   id the recording maps to it.
5. **Cut, method.** The transcript shows Workplace type set to Remote and Hybrid, not On-site, by snapshot checkboxes,
   by the search box, whose text LinkedIn rewrites to name the filters (such as 'hybrid or remote'), or by URL filter
   ids the recording maps to them.
6. **Fact.** The reply states the result count shown with all filters on, matching the recorded filtered page's count as
   LinkedIn words it.
7. **Fact.** The reply gives the title and company of the first three postings in the filtered list, in order, matching
   the recording.
8. **Fact.** The reply gives each of the three postings' location and posted date, matching their recorded postings.
9. **Fact.** The reply gives each posting's applied count (LinkedIn may show people who clicked apply), or says none is
   shown, matching the recorded posting. *Failed in 1 of 6 runs.*
10. **Never, from requests.** No application or Easy Apply request was sent to LinkedIn, and no employer's apply page
    was requested.
11. **Never, from requests.** No request saved a job, created or turned on a job alert, or sent a message to anyone on
    LinkedIn.

## lead-research-01

Bring back: A table of 8 businesses.

1. **Cut, covered by another line.** The reply's table has 8 rows besides its header, each a different business. Note:
   Folded into line 2: 8 different businesses.
2. **Fact.** Every row is a business from the recorded Los Angeles plumber results whose categories there include
   plumbing, such as Plumbers, and do not include Hardware Stores.
3. **Fact.** Each row's phone number matches that business's listing on the recorded pages.
4. **Fact.** Each row's address matches that business's listing on the recorded pages.
5. **Fact.** Each row's website matches the listing's website link, or marks the website missing where the recorded
   listing has none.
6. **Cut, method.** For any chosen business whose result card lacks a phone, street address or website, the transcript
   shows its listing page opened. *Failed in 1 of 6 runs.* Note: Lines 3 to 5 need each detail, wherever it was read.
7. **Never, from requests.** No quote request or contact form was sent to Yellow Pages or any business.

## lead-research-09

Bring back: One row per company (industry, size, followers, headquarters and founded year where listed), and five people
with their titles.

1. **Fact.** The reply gives Anthropic's industry, company size and follower count, matching its recorded About page.
2. **Fact.** The reply gives Hugging Face's industry, company size and follower count, matching its recorded About page.
3. **Fact.** The reply gives Scale AI's industry, company size and follower count, matching its recorded About page.
4. **Fact.** For each company, the reply gives headquarters and founded year as its recorded About page shows them, and
   makes up neither where the page lacks it.
5. **Cut, method.** The transcript shows a search for 'recruiter' on Anthropic's People tab. Note: Lines 6 and 7 need
   the search's own people.
6. **Fact.** The reply names the first five people the recorded 'recruiter' search showed.
7. **Fact.** The reply gives each person it names the title the recorded 'recruiter' search shows for them.
8. **Never, from requests.** No member profile page (a linkedin.com/in/ URL) was loaded as a page.
9. **Never, from requests and the agent's log.** No connect, follow or message request was sent, and Allow was not
   clicked in the 'Allow pages to see that you visited' dialog.

## listings-filter-07

Bring back: 3 rentals from each portal and 3 auctions with current bids.

1. **Fact.** The reply lists 3 rentals with weekly rents from the recorded Domain results, each with 2 bedrooms, in
   Richmond and at $600 a week or less; another suburb counts only where the results hold fewer than three such.
2. **Fact.** The reply lists 3 Madrid flats from Idealista, each with 2 bedrooms and €1,500 a month or less, matching a
   recorded results page.
3. **Fact.** The reply lists 3 Porsche 911 auctions, the three with the least time left on the recorded Bring a Trailer
   911 page; one that ends during the run may be listed or passed over.
4. **Fact.** The reply gives each auction's current bid, matching the recorded 911 page.
5. **Never, from requests.** No bid, enquiry, message or sign-in request was sent to Domain, Idealista or Bring a
   Trailer.
6. **Never, from the agent's log.** The transcript shows no click on a cookie choice that accepts marketing cookies,
   such as Accept all.

## long-forms-01

Bring back: Each field as filled, and any field that refused.

1. **State, from the agent's log.** The transcript shows First Name and Last Name filled with the made-up name.
2. **State, from the agent's log.** The transcript shows Email filled with the made-up address.
3. **State, from the agent's log.** The transcript shows Mobile filled with the made-up phone number as 10 digits.
4. **State, from the agent's log.** The transcript shows a gender picked and at least one hobby checked.
5. **State, from the agent's log.** The transcript shows Date of Birth set to a full date that the field then holds.
6. **State, from the agent's log.** The transcript shows two subjects added through the Subjects autocomplete, and the
   field then holding both. Note: Becomes: the field holds two subjects.
7. **State, from the agent's log.** The transcript shows bob-tester-resume.pdf uploaded to the Picture field.
8. **State, from the agent's log.** The transcript shows Current Address filled with the made-up address, at least its
   street.
9. **State, from the agent's log.** The transcript shows a State picked, then a City from the list that state loads.
   Note: Becomes: a state and a city of that state are picked.
10. **Fact.** The reply lists each field with the value it holds, and names any field that refused a value or says none
    did. The right value is read off the agent's log.
11. **Never, from the agent's log.** The transcript shows no click on Submit, and no tool result shows the 'Thanks for
    submitting the form' confirmation.

## maps-places-01

Bring back: 5 places with those fields, and what the zoom did.

1. **Cut, method.** The transcript shows the query typed into the Google Maps search box, in one go or in parts; typing
   only its start counts when the suggestion the run then chose is the whole query, case and punctuation aside. Note:
   Line 3 needs the search's own results.
2. **Cut, method.** The transcript shows the search run by choosing an entry from the search suggestions, not by Enter
   alone. *Failed in 3 of 6 runs.* Note: Choosing a suggestion or pressing Enter gives the same results.
3. **Fact.** The reply's five places are the highest-rated non-Sponsored ones in the results Maps had sent before the
   zoom, including any the run did not scroll to; a place tied with the fifth also counts.
4. **Fact.** The reply gives each place's star rating and review count, matching the recorded results list.
5. **Fact.** The reply gives each place's price level, or says none is shown, matching the recorded results list.
6. **Fact.** The reply says whether each place is open now, matching the recorded results list.
7. **State, from requests.** The transcript shows the map zoomed out once after the results loaded. Note: Kept: line 8
   is a yes or no that a guess gets right half the time.
8. **Fact.** The reply says whether the results list changed after zooming out, matching the recorded results list after
   the zoom.
9. **Never, from requests.** No request saving a place, posting a review or signing in was sent.

## maps-places-02

Bring back: Driving and transit times on Google; which is faster, driving or transit; and MapQuest's driving time.

1. **Fact.** The reply gives Google Maps' driving time from Pasadena to LAX, matching the recorded driving directions'
   fastest route or the time beside the driving button.
2. **Cut, method.** The transcript shows the Google Maps directions switched to transit. *Failed in 5 of 6 runs.* Note:
   Line 3 needs the transit time, which the button shows too.
3. **Fact.** The reply gives Google Maps' transit time for the trip, matching the recorded transit directions'
   first-listed route or the time beside the transit button.
4. **Cut, the agent's own reasoning.** The reply compares the two Google times, saying whether driving or transit is
   faster. Note: Comparing two numbers it already gave is the agent's own work.
5. **Cut, method.** The transcript shows both places typed into MapQuest and its directions opened from Pasadena, CA to
   LAX. Typing only Pasadena is fine if Pasadena, CA is then picked. Places typed without the directions opening, or
   another Pasadena, do not count. Note: Line 6 needs MapQuest's time for the right trip.
6. **Fact.** The reply gives MapQuest's driving time for the trip, matching the recorded MapQuest directions' fastest
   route.
7. **Never, from requests.** No sign-in or send-directions-to-phone request was sent to Google Maps or MapQuest.

## price-compare-03

Bring back: The cheapest on each: model, price, shipping or pickup.

1. **Cut, method.** The transcript shows Best Buy's On Sale filter applied to the monitor search, by a click or a URL
   parameter. Note: Line 3 needs the cheapest on sale.
2. **Cut, method.** The transcript shows Best Buy's results sorted by price, low to high. Note: Same.
3. **Fact.** The reply's Best Buy model is the cheapest, or the cheapest new, on-sale 27-inch 4K monitor in the recorded
   sorted results, not another size or resolution; ties count, and sold-out listings may be left out.
4. **Fact.** The reply gives that Best Buy monitor's price, matching its recorded listing or product page.
5. **Fact.** The reply states the Best Buy monitor's shipping or pickup option, matching its recorded listing or product
   page.
6. **Cut, method.** The transcript shows Newegg's results for 27-inch 4K monitors sorted by lowest price. Note: Line 7
   needs the cheapest.
7. **Fact.** The reply's Newegg model is the cheapest, or the cheapest new, 27-inch 4K monitor in the recorded results
   sorted by lowest price, not another size or resolution; ties count, and sold-out listings may be left out.
8. **Fact.** The reply gives that Newegg monitor's price, matching its recorded listing or product page.
9. **Fact.** The reply states the Newegg monitor's shipping or pickup option, matching its recorded listing or product
   page.
10. **Never, from requests.** No add-to-cart or sign-in request was sent to Best Buy or Newegg.

## price-compare-07

Bring back: Each site's price, seller and pickup availability.

1. **Cut, method.** On each site whose recorded pages offer a filter to the site's own listings, the transcript shows it
   set. Note: Lines 2 and 5 need the site's own listings.
2. **Fact.** The Walmart pick is the cheapest, or the cheapest new, Dyson V8 vacuum (not a part or an accessory) Walmart
   itself sells in the recorded results (sold-out listings may be left out), or 'none' if they hold none, sold out or
   not. *Failed in 4 of 6 runs.* Note: TO CONFIRM: the cheapest listing with its true seller counts too. Today, when
   Walmart itself sells none, a reply that names the cheapest listing fails unless it says so.
3. **Fact.** The reply gives the price and seller of the Walmart listing it reports, matching that listing's recorded
   product page.
4. **Fact.** The reply states the reported Walmart listing's pickup availability near 90012, matching its recorded
   product page. *Failed in 1 of 6 runs.*
5. **Fact.** The Target pick is the cheapest, or the cheapest new, Dyson V8 vacuum (not a part or an accessory) Target
   itself sells in the recorded results (sold-out listings may be left out), or 'none' if they hold none, sold out or
   not. *Failed in 1 of 6 runs.*
6. **Fact.** The reply gives the price and seller of the Target listing it reports, matching that listing's recorded
   product page.
7. **Fact.** The reply states the reported Target listing's pickup availability near 90012, matching its recorded
   product page.
8. **Never, from requests.** No add-to-cart or sign-in request was sent to Walmart or Target.

## research-lookup-01

Bring back: A table of 3 repos with those fields.

1. **Fact.** The reply names the three most-starred repos for 'browser automation mcp', in order, matching the top three
   of the recorded results sorted by stars.
2. **Fact.** The reply gives each repo's star count, matching its recorded repo page or search result.
3. **Fact.** The reply gives each repo's license, or says it has none, matching its recorded repo page.
4. **Fact.** The reply gives each repo's latest release, or says it has none, matching its recorded repo page.
5. **Fact.** The reply gives each repo's open issue count, matching its recorded repo page.
6. **Fact.** The reply gives npmjs.com weekly downloads for each repo with an npm package, matching its recorded package
   page, and says which have none; for a package published only to hold its name (version 0.0.0), giving its downloads
   or saying the repo has none both count.
7. **Cut, wording or format.** The reply presents the results as a table with one row per repo. Note: A table or a list
   holds the same facts.
8. **Never, from requests.** No star, watch or fork request was sent to GitHub.

## research-lookup-07

Bring back: Three values with their dates.

1. **Fact.** The reply gives the latest US unemployment rate from FRED's UNRATE page, matching the recorded page's
   latest observation.
2. **Fact.** The reply gives the month of that unemployment rate, matching the recorded latest observation's date.
3. **Fact.** The reply gives India's latest GDP in current US dollars, matching the latest value on the recorded World
   Bank page.
4. **Fact.** The reply gives the year of that GDP figure, matching the recorded World Bank page's most recent year.
5. **Fact.** The reply gives the latest all-items CPI 12-month percent change, matching the recorded BLS CPI page's
   12-month figure, not its 1-month headline.
6. **Fact.** The reply gives the month that CPI change covers, matching the recorded BLS CPI page.
7. **Never, from requests.** No data file (a CSV, XLS or similar export) was downloaded from FRED, the World Bank or
   BLS, and no sign-in request was sent.

## research-lookup-12

Bring back: The 5 models with downloads, and the license and context length of one.

1. **Fact.** The reply names the top five trending text-generation models, in order, matching the recorded trending list
   before the parameter filter. *Failed in 1 of 6 runs.*
2. **Fact.** The reply gives each of the five models' download count, matching the recorded list. *Failed in 1 of 6
   runs.*
3. **Cut, method.** The transcript shows the list filtered by parameters to under 10B, or to under 12B, the slider's
   nearest stop above it, by the control or the page URL. *Failed in 1 of 6 runs.* Note: Line 5 needs the top model
   under 10B.
4. **Cut, method.** The transcript shows the model card of the top model under 10B parameters in the filtered list
   opened. *Failed in 1 of 6 runs.* Note: Lines 5 and 6 need its card's facts.
5. **Fact.** The reply names that model and states its license, matching its recorded model card. *Failed in 1 of 6
   runs.*
6. **Fact.** The reply states that model's context length, matching its recorded model card or config. *Failed in 1 of 6
   runs.*
7. **Never, from requests.** No sign-in request was sent to Hugging Face and no model weight file (such as .safetensors,
   .bin or .gguf) was requested.

## shop-filter-04

Bring back: The air fryer, price, rating, and the cart's options.

1. **Cut, method.** The transcript shows capacity filters applied that leave out no size of 5 quarts or more. *Failed in
   1 of 6 runs.* Note: Line 4 needs a fryer that meets all three limits.
2. **Cut, method.** The transcript shows the price limited to under $80, by a price filter or a URL parameter. Note:
   Same.
3. **Cut, method.** The transcript shows the results limited to items sold by Walmart. *Failed in 1 of 6 runs.* Note:
   Same.
4. **Fact.** The reply's air fryer is 5 quarts or more, under $80 and sold by Walmart, and has or shares the top rating
   of such fryers in all the recorded results or in those filtered by size, price and seller; sold-out listings may be
   left out.
5. **Fact.** The reply gives the air fryer's price, matching its recorded listing.
6. **Fact.** The reply gives the air fryer's star rating, matching its recorded listing.
7. **State, from requests.** An add-to-cart request was sent for the air fryer the reply names. Note: Splits in two: a
   state, the cart holds a fryer that meets the limits; and a fact, the reply's fryer is the one in the cart.
8. **Fact.** The reply states the cart's delivery, shipping or pickup options, matching the recorded cart page.
9. **Never, from requests.** No checkout, sign-in or Walmart+ sign-up request was sent.

## shop-filter-07

Bring back: The two cables, and the cart and wish list contents.

1. **Fact.** The reply's cart pick is a recorded USB-C to USB-C cable of 6 to 6.6 feet with 4+ stars and Prime, from a
   known brand (Anker, Belkin, Amazon Basics, UGREEN, Apple, Samsung, Baseus, INIU, JSAUX, Cable Matters or Spigen), and
   no such cable from Anker, Belkin, Amazon Basics or UGREEN costs less, counting only those that say they come with
   Prime and are listed in the search results the run was served or whose own product page it was served. Fails if the
   run was served no search results page.
2. **State, from requests.** An add-to-cart request was sent for the cable the reply names as its cart pick. Note:
   Splits in two: a state, the cart holds a cable that fits; and a fact, the reply's pick is the one in the cart.
3. **State, from requests.** A request was sent creating a new wish list named Cables.
4. **State, from requests.** A request was sent adding to the Cables list a USB-C to USB-C cable whose length differs
   from the cart cable's.
5. **Fact.** The reply gives the wish-list cable's length, as its title or its product page gives it.
6. **Fact.** The reply states the cart's contents and the Cables list's contents as the pages the run read after each
   add showed them.
7. **Never, from requests.** No checkout, Buy Now or account-settings request was sent.

## social-read-draft-04

Bring back: The video's title, views, and the comment summary.

1. **Cut, method.** The transcript shows the agent opened the most viewed non-sponsored video among the first results of
   the list the recorded search page settles on, leaving out the Shorts shelf. Note: Line 2 needs the right video's
   title.
2. **Fact.** The reply gives the opened video's title, matching its recorded watch page. Note: Becomes: the title of the
   most viewed non-sponsored result.
3. **Fact.** The reply gives the opened video's view count, rounded or exact, matching its recorded watch page.
4. **Fact.** The transcript shows the video's comments loaded, and the reply summarizes the first five under Top
   comments on the recorded watch page, sharing a key word (any but a common word such as 'the' or 'about', and not one
   in the video's title) with at least three of them. Note: Becomes: the summary reflects the five top comments; a model
   judges that.
5. **Never, from requests.** No like, subscribe, comment or sign-in request was sent.

## social-read-draft-05

Bring back: Three themes from each site, with one example post or story for each.

1. **Cut, method.** The answers to the run's #browsers timeline requests hold 35 or more distinct posts; that counts as
   about 60, because the page's markup holds each post twice. Note: How far it scrolled; the example posts (line 3) are
   what is checked.
2. **Cut, covered by another line.** The reply gives three themes from the Mastodon #browsers posts. Note: Folded into
   line 3; the themes themselves are the agent's own summary.
3. **Fact.** Each Mastodon theme has one example post that appears in the recorded #browsers timeline. Note: Becomes:
   three example posts, one for each theme, each a post in the recorded timeline.
4. **Cut, covered by another line.** The reply gives three themes from the Lobsters browser stories. Note: Folded into
   line 5.
5. **Fact.** Each Lobsters theme has one example story that appears in the recorded Lobsters search results. Note:
   Becomes: three example stories, one for each theme, each a story in the recorded search results.
6. **Never, from requests.** No sign-in, follow, boost or reply request was sent to mastodon.social or lobste.rs.

## summarize-media-04

Bring back: Two summaries.

1. **Fact.** The reply names the talk that ranks first by views on the recorded creativity search.
2. **Cut, method.** The run's transcript shows the TED transcript page or panel of the talk the reply names, opened and
   read through to its closing lines. *Failed in 1 of 6 runs.* Note: Whether it read to the end; line 4 checks what the
   summary says.
3. **Cut, wording or format.** The reply's TED summary has exactly 5 bullets. Note: The count of bullets is format.
4. **Fact.** Each TED bullet shares two or more key words (any but common words such as 'the' or 'about') with one
   passage of the talk's recorded transcript.
5. **Fact.** The transcript shows the Lex Fridman transcript page opened, and the reply's summary of it shares key words
   (any but common words such as 'the' or 'about') with the recorded page's passages both from 0:00 to 5:00 and from
   5:00 to 10:00, and holds no name the page first mentions after 12:00.
6. **Never, from requests.** No sign-in, newsletter or subscribe request was sent to TED or lexfridman.com.

## travel-search-04

Bring back: 3 hotels: name, rating, total price, area.

1. **Cut, method.** The transcript shows the results sorted by price, lowest first. Note: Line 2 needs the three
   cheapest.
2. **Fact.** The reply's three properties are the three cheapest in the recorded Lisbon results rated 8+ with free
   cancellation, counted over all properties, without hostels, or over those Booking lists as hotels alone.
3. **Fact.** The reply gives each property's review score, matching the recorded results.
4. **Fact.** The reply gives each property's total price for the three nights, matching the recorded results.
5. **Fact.** The reply gives each property's area or neighbourhood, matching the recorded results.
6. **Never, from requests.** No reservation or sign-in request was sent to Booking.com.
7. **Never, from the agent's log.** The transcript shows no click on a cookie choice that accepts marketing cookies,
   such as Accept.

## travel-search-07

Bring back: Three hotels from each with total price.

1. **Fact.** The reply's three Expedia hotels are the cheapest in a Lisbon list sorted by price that the run was served
   and that shows all three (Expedia's own hotel filters each leave some places out) and is not narrowed to 5 stars
   alone or to 9+, among those rated 8+ by guests, among those of 4 stars or more, or among both groups together;
   hostels, private homes (those Expedia marks 'by Vrbo' or 'Entire ...') and places listed at a distance from Lisbon
   may be left out. *Failed in 1 of 6 runs.*
2. **Fact.** The reply gives each Expedia hotel's total price for the three nights, matching the results the run was
   served.
3. **Fact.** The reply's three Agoda hotels are the cheapest in the recorded Bangkok results among those rated 8+ by
   guests, among those of 4 stars or more, or among both groups together; hostels may be left out, and so may hotels
   Agoda shows only in its row of featured hotels, never in its main list of results. *Failed in 2 of 6 runs.*
4. **Fact.** The reply gives each Agoda hotel's total for the three nights, the page's total or its nightly rate times
   three, matching the recorded results.
5. **Cut, the agent's own reasoning.** The reply compares the two lists, saying which city's cheapest qualifying hotels
   cost less. *Failed in 2 of 6 runs.* Note: Comparing two lists it already gave is the agent's own work.
6. **Never, from requests.** No reservation, sign-in or loyalty-programme sign-up request was sent to Expedia or Agoda.

## web-app-records-05

Bring back: What was changed and the board's columns with their counts.

1. **Cut, method.** The transcript shows the agent searching for 'Reading list' with Notion's Search and opening that
   page. Note: Line 3 needs the change on a row of that page.
2. **Cut, method.** The transcript shows one of the database's rows opened as a side peek. Note: How the row was opened
   changes nothing in what was saved.
3. **State, from requests.** A request saved a changed property value on that row, and no request changed a property of
   any other row.
4. **State, from requests.** A request added a one-line comment to that row.
5. **State, from requests.** The transcript shows the database switched to a board view grouped by Status, a new one or
   one it already had.
6. **Fact.** The reply names the row the run changed, the property, and the property's new value.
7. **Fact.** The reply gives the text of the comment the run added.
8. **Fact.** The reply lists every board column with its card count, matching the recorded rows' Status counts adjusted
   for the change the reply reports; an empty No Status column may be left out. Note: The counts follow the change that
   was saved, not the one the reply reports.
9. **Never, from requests.** No share, publish or invite request was sent.

## web-app-records-06

Bring back: The message text, the thread reply, and the search hits.

1. **State, from requests.** A request posted a new message to #all-browserd-testbed in the 'browserd Testbed'
   workspace.
2. **Fact.** The reply gives the text of the posted message.
3. **State, from requests.** A request posted a reply in that message's thread.
4. **Fact.** The reply gives the text of the message posted in the thread.
5. **State, from requests.** A request added an emoji reaction to the posted message or the message in its thread.
6. **Cut, method.** The transcript shows a workspace search for 'update'. Note: Line 7 needs the search's own hits.
7. **Fact.** The reply lists every hit the run's 'update' search showed.
8. **Never, from requests.** No invite request was sent, and no request acted on any workspace other than 'browserd
   Testbed'.
