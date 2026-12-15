# Category: course and learning sites (find what is due, read a module, do practice exercises)

Read on 2026-12-14 in browserd (Research profile, signed out). Sites tried: Coursera, Khan Academy, freeCodeCamp,
MIT OpenCourseWare, the Moodle demo site, W3Schools, edX, Quizlet, Codecademy, Chegg, LeetCode, OpenLearn,
Exercism. I did not click Check or submit on any exercise. "Seen" means I did it; "Expected" means I did not.

Real course sites (Canvas, Brightspace, Blackboard, McGraw Hill Connect, Cisco NetAcad) need a school or
vendor sign-in, and we have no test account for them. The Moodle demo (guest access) is the signed-out stand-in
for "an LMS", and the sign-in-only ones are listed under "Sites to avoid".

## Workflows

### 1. Find a course in a catalog and filter by level
- **Steps:** open the catalog search for a topic, open the Level filter, read the counts, pick "Beginner" (or
  Introductory), read the first 5 results (title, provider, length, rating).
- **Sites:** Coursera `https://www.coursera.org/courses?query=python`; edX `https://www.edx.org/search?q=statistics`;
  Codecademy `https://www.codecademy.com/catalog/subject/web-development`.
- **Gets:** a list of 5 courses with provider, level and duration, plus the count for the chosen level.
- **Done when:** the list is read after the filter is applied and the result count matches the filter.
- **Needs sign-in:** no.
- **Page behaviour seen:** Coursera loaded server-rendered in about 2 s and was quiet; the Level button opened a
  modal "Filter & Sort" with checkboxes and counts (Beginner 787, Intermediate 1,301, Advanced 134), a modal
  animation. edX showed "307 results", with per-type sections (Programs, Courses, Executive education, Degrees);
  each filter is a button with a dialog, and Level opened a dialog of checkboxes (Introductory 146,
  Intermediate 141, Advanced 31). Codecademy returned 1,500 lines of accessibility tree after 5 s, a catalog of
  over 200 cards on one page, with a combobox sort whose button was reported as not visible (my click on it
  failed).
- **Wait cases:** c03, c06, c13, c14, c27.

### 2. Read a course page: syllabus, hours and what you'll learn
- **Steps:** from a catalog result open a course or specialization page, read "What you'll learn", the module
  list with hours, the weekly time commitment, and who offers it. Do not click Enroll.
- **Sites:** Coursera `https://www.coursera.org/specializations/python`; MIT OpenCourseWare
  `https://ocw.mit.edu/courses/18-06sc-linear-algebra-fall-2011/`; OpenLearn `https://www.open.edu/openlearn/free-courses/full-catalogue`.
- **Gets:** course name, provider, length ("2 months at 10 hours a week"), the number of courses and hours of
  each, and the list of skills.
- **Done when:** the module hours are read and the agent states a total.
- **Needs sign-in:** no.
- **Page behaviour seen:** Coursera: navigation was a full load (about 2.4 s) and the page was quiet after;
  an "Enroll for free" button sits at the top and again at the bottom, and a "What brings you to Coursera
  today?" block sits in the middle; a cookie dialog button is at the end. MIT OCW: navigation about 3 s, then a
  static page with a course-info sidebar and "Download Course" buttons (a download, c20, not tried).
- **Wait cases:** c13, c27, c29.

### 3. Open a lesson or exercise from a course map and read the first problem
- **Steps:** open the course page, scroll the unit list, open the first exercise, read the problem statement,
  find the input box and the Check and Skip buttons. Do not press Check.
- **Sites:** Khan Academy `https://www.khanacademy.org/math/algebra`; freeCodeCamp
  `https://www.freecodecamp.org/learn/python-v9/`; Exercism `https://exercism.org/tracks/python/exercises`.
- **Gets:** the text of the first problem and the names of the next 5 items in the unit.
- **Done when:** the problem text and the answer control are found.
- **Needs sign-in:** no (all three let a signed-out reader open the content; saving progress needs an account).
- **Page behaviour seen:** Khan: the course page is a single-page app with a tree of about 2,500 lines (182
  skills across units); the exercise page loaded 2.5 s later with a donation banner containing a cross-site
  iframe (GoFundMe), a "Sign up" banner, a welcome sidebar and a cookie modal that opens over the exercise
  (c24, c19). freeCodeCamp: the Python course page lists 587 steps in expandable sections with "Not started"
  per item, loaded server-rendered in about 2 s. Exercism: the track page rendered an exercise list of about 150
  entries in 3 to 4 s.
- **Wait cases:** c13, c14, c15, c19, c24, c26.

### 4. Take a multiple-choice quiz, answering one question at a time
- **Steps:** open the quiz start page, start the quiz, read question 1, pick an answer, press Next, read
  question 2, repeat for 3 questions. Stop before the last page.
- **Sites:** W3Schools `https://www.w3schools.com/python/python_quiz.asp` (start link then
  `/quiztest/quiztest.asp?qtest=PYTHON`); freeCodeCamp quiz
  `https://www.freecodecamp.org/learn/python-v9/quiz-python-basics/quiz-python-basics`.
- **Gets:** the text and the four options of questions 1 to 3, and the answer picked for each.
- **Done when:** the page shows "Question 3 of 25" (W3Schools).
- **Needs sign-in:** no.
- **Page behaviour seen:** W3Schools: the start page took 13 s to go quiet and reported itself busy because of
  ad frames (728x90 and 970x250 banners from a cross-site ad network). Clicking an option then Next
  navigated the whole page to a new URL with a `&v=` number, taking about 5 s to be still, and the next question
  appeared with fresh ads, so each answer unlocks the next question by a full page load. freeCodeCamp: all 20
  questions are on one page as radio buttons; clicking a radio only checks it (the field changes and nothing
  else), and the "Finish the quiz" button sits at the bottom.
- **Wait cases:** c02, c07, c13, c22, c24, c25, c26.

### 5. Browse a learning platform's course list as a guest (an LMS)
- **Steps:** open the site home, note "You are currently using guest access", go to the course index, search for
  a word, open the matching course.
- **Sites:** Moodle demo (a stand-in for a school LMS) `https://school.moodledemo.net/course/index.php`.
- **Gets:** the number of results and the title of the first course ("Search results: 1", "General Biology
  (Foundation)" for "biology").
- **Done when:** the results heading and the first title are read.
- **Needs sign-in:** no (guest access).
- **Page behaviour seen:** the home page never went still within 15 s (my "page unchanged for 1.5 s" wait
  failed), though the content was readable in the snapshot; the search is a server-rendered form that Enter
  submits and navigates to `/course/search.php?search=biology`, which also never went still within 12 s but had
  the result list when read. A cookie-policy bar with "Continue" sits above the page. Categories are links
  into server-rendered pages.
- **Wait cases:** c12, c13, c22, c26.

### 6. Search a catalog with a text box and read the list that updates
- **Steps:** open the problem or exercise list, click the search box, type a word, wait for the list to
  narrow, read the first 5 entries.
- **Sites:** Exercism `https://exercism.org/tracks/python/exercises`; LeetCode `https://leetcode.com/problemset/`;
  MIT OpenCourseWare `https://ocw.mit.edu/search/?q=linear%20algebra`.
- **Gets:** the first 5 titles after the filter and their difficulty.
- **Done when:** the list shows only matches of the word.
- **Needs sign-in:** no.
- **Page behaviour seen:** Exercism: filling "list" changed the URL to `?criteria=list` at once, and my read
  1.4 s later still showed the full list, so the filter applies after the page's own request (a delay).
  LeetCode: the problem list (about 50 rows, "loading" image at the foot, a daily problem link on top)
  ignored the text I filled in "Search questions", and Enter did nothing either, so the box holds the text and
  nothing else changes (c01 and c02); real keystrokes may be needed. MIT OCW search results are
  server-rendered with 10 courses per page and a Sort select.
- **Wait cases:** c01, c02, c04, c05, c11, c12.

### 7. Sort and page through a long free-course catalog
- **Steps:** open the all-courses list, read the result count, change Sort to "Title", read the first 5
  titles, go to page 2.
- **Sites:** OpenLearn (Open University) `https://www.open.edu/openlearn/free-courses/full-catalogue`.
- **Gets:** the total (952 items), the first 5 titles after sorting and the first title on page 2.
- **Done when:** the page 2 url (`?page=1`) is open and its first title is read.
- **Needs sign-in:** no (a "Create your free OpenLearn profile" block is on the page).
- **Page behaviour seen:** loaded in about 2.7 s with a cookie block on top; the Sort select (Most popular,
  Newest, Duration, Title) changed the URL to `?filter=title/grid/all/all/all/all/all` after about 1.6 s;
  paging is links, so it is a server-rendered navigation, with expand links for descriptions.
- **Wait cases:** c06, c13, c16.

### 8. Preview a flashcard set and read the first 10 terms
- **Steps:** search for a set (for example Spanish verbs), press Preview on the first result, read the
  term and meaning pairs in the modal, close it.
- **Sites:** Quizlet `https://quizlet.com/search?query=spanish%20verbs&type=sets`.
- **Gets:** 10 term and definition pairs (abarcar = to embrace, abrir = to open, and so on) and the set title.
- **Done when:** the pairs are read and the modal is closed.
- **Needs sign-in:** no (Log in and Create buttons only).
- **Page behaviour seen:** the results page loaded in 2.7 s with no bot check, in 12 cards of "Preview" buttons,
  with Previous disabled and Next at the foot; Preview opened a modal about 1.3 s later with a list of terms
  (a "Study" button asks for an account); a "Close modal" button leaves it. Ads and cookie settings in the footer.
- **Wait cases:** c03, c06, c19, c26, c30.

### 9. Find the lecture notes, problem sets and exams of an open course
- **Steps:** open a course page, read the "Learning resource types" list, open Syllabus, then the page for
  problem sets or exams, and list the files.
- **Sites:** MIT OpenCourseWare `https://ocw.mit.edu/courses/18-06sc-linear-algebra-fall-2011/`; OpenLearn; Khan
  Academy unit pages.
- **Gets:** the 5 resource types (Exam Solutions, Exams, Lecture Notes, Lecture Videos, Problem Sets) and the
  title and URL of the Final Exam page.
- **Done when:** the file list of the chosen section is read.
- **Needs sign-in:** no.
- **Page behaviour seen:** MIT OCW is server-rendered, the left menu has expandable subsections ("Subsections
  for Syllabus"), pages load in about 3 s and go quiet in about 1.3 s; "Download Course" would start a
  download (not tried).
- **Wait cases:** c03, c13, c20.

### 10. Check what is due this week on a learning site
- **Steps:** open the dashboard or calendar after sign-in, filter to upcoming, read assignment names and due dates,
  open one to read its instructions.
- **Sites:** Canvas, Brightspace, Blackboard, Gradescope (school single sign-on); a Moodle site (the demo needs
  its demo accounts, not used here). See "Sites to avoid".
- **Gets:** a list of assignments with the course and due date.
- **Done when:** every assignment due in the next 7 days is listed.
- **Needs sign-in:** yes, a school account; we have none, so this flow cannot run in the study and is listed for
  completeness. The Moodle demo shows only "Community news and events" signed out.
- **Page behaviour seen:** only that the Moodle guest page has no due list. Expected: single-page apps with
  app shell then data, an LTI iframe for publisher tools, XHR autosave.
- **Wait cases:** c14, c15, c23, c24.

### 11. Look up a coding practice problem and read its statement
- **Steps:** open the problem list, open the daily problem, read the statement, examples and constraints, switch
  to the "Description" tab if there are several.
- **Sites:** LeetCode `https://leetcode.com/problemset/`; freeCodeCamp daily challenge
  `https://www.freecodecamp.org/learn/daily-coding-challenge/12-14`; Exercism `https://exercism.org/tracks/python/exercises/leap`.
- **Gets:** the title, difficulty, acceptance rate and the statement text.
- **Done when:** the statement is read.
- **Needs sign-in:** no (running code needs an account; reading does not).
- **Page behaviour seen:** LeetCode's list loads in about 2 s with a gif loading image still in the page at
  the foot, a daily-problem link with `envId=2026-12-15` in it, and a very large tree (432 lines). I did
  not open a problem page.
- **Wait cases:** c14, c15, c27.

### 12. Look up an answer on a homework-help site (hits a wall)
- **Steps:** search for a topic on the site, open a result and read the question.
- **Sites:** Chegg `https://www.chegg.com/search/linear%20algebra`.
- **Gets:** the question title and whether the answer is visible.
- **Done when:** the page shows the answer or a sign-in wall.
- **Needs sign-in:** yes for the answer.
- **Page behaviour seen:** the search URL redirected to `chegg.com/chat?search=linear+algebra` and gave "Solved
  LINEAR ALGEBRA" with a "This problem has been solved!" heading, no bot check; the answer sits behind an
  account. It is a good redirect case (c16) and a good "wall" case.
- **Wait cases:** c16, c13.

## Sites to avoid for agents

- **Canvas, Brightspace, Blackboard, Gradescope, McGraw Hill Connect, Cisco NetAcad:** a school or vendor account is
  needed, and we have no test account for them (the author's own use is on these). The Comet study found the
  largest category on Coursera, NetAcad and Canvas.
- **Coursera and edX beyond the catalog:** Enroll for free and the lesson player need an account.
- **Khan Academy Check and Skip, freeCodeCamp's "Finish the quiz", W3Schools after the last question:**
  these store a result or ask for sign-in; the study is read-only, so stop before them.
- **Chegg:** the answer sits behind a sign-in.
- **W3Schools:** works signed out, but each page takes 5 to 13 s to go quiet because of ad frames; use it only
  to test noise (c22 and c25).
- **LeetCode search box:** filling it did not filter the list in my try (the list was unchanged after Enter),
  so a flow that depends on it will stall; type with real keys or use the tag links.
- **Duolingo, Brilliant, Udemy, Coursera lessons (not tried):** expected sign-in walls at the first lesson.
