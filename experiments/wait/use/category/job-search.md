# Job search: search boards with filters and collect postings into a list

Observed 2026-12-14 on the Research profile (viewport was a narrow ~720 px, so most sites showed their mobile layout). Only read-only steps were tried. Sites I did not open (only known from the research reports) are marked "not tried".

## Workflows

### 1. Keyword + location + "posted in last 24 h" search on a big aggregator, collect the first 10 titles
- **Steps:** open the search URL with query, location and date-posted already set; read the heading and result count; read the first 10 result cards (title, company, location, pay); note the sort link; follow page 2 via the pagination link.
- **Sites:** Indeed `https://www.indeed.com/jobs?q=data+analyst&l=Remote&fromage=1`; Glassdoor `https://www.glassdoor.com/Job/remote-data-analyst-jobs-SRCH_IL.0,6_IS11047_KO7,19.htm`; ZipRecruiter `https://www.ziprecruiter.com/jobs-search?search=nurse&location=Austin%2C+TX`.
- **Gets:** list of 10 (title, company, location, pay if shown) and the total count.
- **Done when:** 10 distinct postings are written down.
- **Needs sign-in:** no.
- **Page behaviour seen:** Indeed returned a full server-rendered list on first load with no bot check (about 15 cards plus a "Data science positions" sponsored block mixed in; pagination via `&start=10`). Glassdoor loaded the list in-page with a sign-in button but no wall. ZipRecruiter showed results behind a bottom-sheet "enter your email" modal that appears on load and covers the list (ids still readable in the page text).
- **Wait cases:** c13, c26, c19, c22.

### 2. Apply a facet filter (job type, remote, experience) to a search and re-read the list
- **Steps:** on the results page open the "Job type" dropdown, tick "Full-time", press Update, read the new list and the count.
- **Sites:** Indeed `https://www.indeed.com/jobs?q=data+analyst&l=Remote`; Naukri `https://www.naukri.com/data-analyst-jobs-in-bengaluru`; Dice `https://www.dice.com/jobs?q=python&location=Remote`; Built In `https://builtin.com/jobs/remote/dev-engineering`.
- **Gets:** the filtered count and 5 titles that satisfy the filter.
- **Done when:** the heading/URL shows the filter and the list changed.
- **Needs sign-in:** no.
- **Page behaviour seen:** Indeed's dropdown opened instantly as a popover (c03); Update navigated to a new URL (`&sc=0kf...`) and the full page reloaded in about 2 s (c13). Built In "All Filters" slides a side panel in from the right with a "Total selected" counter. Naukri's checkbox facets sat under a sticky cookie bar and the checkbox was reported not interactive until the bar was handled; the pixel position had to be used. Dice showed a cookie banner covering the lower half of the viewport.
- **Wait cases:** c03, c13, c06, c25.

### 3. Search a single company's careers board and filter by keyword and department
- **Steps:** open the company board; read the total ("717 jobs"); type a keyword in Search; read the new count and first 10 titles; open the Department or Office dropdown and read its options.
- **Sites:** Greenhouse `https://job-boards.greenhouse.io/anthropic`; Lever `https://jobs.lever.co/palantir`; Workday `https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite`.
- **Gets:** count after the filter and 10 titles with locations.
- **Done when:** the count matches the keyword and titles are listed.
- **Needs sign-in:** no.
- **Page behaviour seen:** Greenhouse filters live: typing "security" changed the URL to `?keyword=security`, and the count went from 717 to 230 within ~0.4 s, list re-rendered in place with no reload (c05, c15). Lever is a long static list of 300+ rows grouped by team with button-menus ("Filter by Team: All") that open as dropdowns. Workday: the search box + Enter navigated to `?q=security`, a loading state, then "387 JOBS FOUND" about 2.7 s later (c14, c12).
- **Wait cases:** c05, c12, c14, c15, c03.

### 4. Open a result and read the full posting (title, requirements, pay, apply link)
- **Steps:** click the third result; wait for the detail; read the description, pay and the Apply button label (do not click Apply); go back.
- **Sites:** Glassdoor (same URL as workflow 1); Dice `https://www.dice.com/jobs?q=python`; Indeed (workflow 1 URL); Wellfound `https://wellfound.com/role/l/software-engineer/san-francisco`.
- **Gets:** title, company, pay range, 3 requirements, apply method.
- **Done when:** the description text is read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Glassdoor replaced the list with the detail in place (route change, no reload) and popped a "Tailor your resume" tooltip with a "Got it" button (c15, c03). Dice opened the posting in a new tab (c18); the list tab stayed. Indeed's list cards are links with "full details of ..." headings.
- **Wait cases:** c15, c18, c06, c25.

### 5. Collect a list of postings from a remote-only board by category
- **Steps:** open the category page; read the first 15 postings (company, title, tags, region); open a tag link (for example "Python") and compare.
- **Sites:** RemoteOK `https://remoteok.com/remote-python-jobs`; We Work Remotely `https://weworkremotely.com/categories/remote-programming-jobs`; Built In `https://builtin.com/jobs/remote/dev-engineering`.
- **Gets:** 15 rows with title, company, tags.
- **Done when:** 15 rows recorded.
- **Needs sign-in:** no.
- **Page behaviour seen:** RemoteOK is one big server-rendered page of ~500 accessibility lines with ads in the list, many tag and country links per row and promoted rows; tag pages are plain navigations. WWR redirected `remote-programming-jobs` to `remote-full-stack-programming-jobs` (c16) and loaded a large hero first with jobs below the fold. Built In showed a cookie bar and "Top Remote Software Engineer Jobs" cards.
- **Wait cases:** c13, c16, c22, c27.

### 6. Search the monthly "Who is hiring" thread and pick matching posts
- **Steps:** open the thread; read the first 30 top-level comments; pick the ones that say "remote" and a stack (for example Python); expand "[N more]" on a post.
- **Sites:** Hacker News `https://news.ycombinator.com/item?id=46466074` (January 2026 thread); older threads from `https://news.ycombinator.com/submitted?id=whoishiring`.
- **Gets:** list of 5 posts (company, roles, remote or not, contact).
- **Done when:** 5 matching posts found.
- **Needs sign-in:** no.
- **Page behaviour seen:** an old server-rendered page, very long (6800+ accessibility lines), loaded in 0.5 s; "[N more]" links collapse and expand replies locally (javascript links, no fetch). No bot check, no ads. Free-form text, so the agent must read prose.
- **Wait cases:** c13, c05.

### 7. Government job search with pay and agency filters
- **Steps:** open the results URL; open "Pay or Experience"; read the minimum salary and grade fields (do not submit anything beyond filters); read the first 5 postings with open and close dates.
- **Sites:** USAJOBS `https://www.usajobs.gov/search/results/?k=data%20scientist&l=Washington%2C%20DC`.
- **Gets:** result count ("1-25 of 40 jobs") and 5 titles with agency, grade and close date.
- **Done when:** 5 postings with dates recorded.
- **Needs sign-in:** no.
- **Page behaviour seen:** a single-page app: the shell rendered, then results after about 2 s; filter buttons open panels inline that push the list down (c03, c14). Many filters (who can apply, job type, agency, security clearance).
- **Wait cases:** c14, c03, c06.

### 8. Startup-focused boards: filter by role chip, then read the cards
- **Steps:** open the board; click the "Design" role chip; read the first 6 cards (company, one-line pitch, location, salary).
- **Sites:** Work at a Startup `https://www.workatastartup.com/jobs`; Wellfound `https://wellfound.com/role/l/software-engineer/san-francisco`.
- **Gets:** 6 roles with pay.
- **Done when:** the chip is selected and 6 cards are read.
- **Needs sign-in:** no (browsing); applying needs an account.
- **Page behaviour seen:** Work at a Startup: the chip is a link, the URL changed to `/jobs/v2?role=design` and cards re-rendered in about 1 s (c15, c06). Wellfound showed "1019 results total", a privacy banner over the bottom, and a Page 1 of 20 pagination; salary and equity per card.
- **Wait cases:** c15, c06, c25.

### 9. Regional boards: search in another country and currency
- **Steps:** open the localized search page; read the result count; read the first 8 cards (employer, salary, location); try the sort or the "New" chip.
- **Sites:** Seek (Australia) `https://www.seek.com.au/software-engineer-jobs/in-All-Sydney-NSW`; Reed (UK) `https://www.reed.co.uk/jobs/accountant-jobs-in-manchester`; Naukri (India) `https://www.naukri.com/data-analyst-jobs-in-bengaluru`.
- **Gets:** count and 8 postings with pay in local currency.
- **Done when:** 8 postings recorded.
- **Needs sign-in:** no.
- **Page behaviour seen:** Seek first served a Cloudflare "Just a moment..." interstitial; the tab title changed and the real page appeared on its own after ~10 s (c17, c16-like delay); then 431 jobs, with a "Save this search" floating button. Reed loaded in ~2 s but a full-screen consent modal ("Reject all / I accept") covered the list. Naukri loaded in ~3 s with a cookie bar and a left facet column (work mode, experience slider, department).
- **Wait cases:** c17, c19, c26, c22.

### 10. Filter a large board by location type and team, count results per team
- **Steps:** open "Filter by Team", read all team names; pick one and read the count; reset and pick another; write counts for 3 teams.
- **Sites:** Lever `https://jobs.lever.co/palantir`; Greenhouse `https://job-boards.greenhouse.io/anthropic`; Workday (workflow 3).
- **Gets:** 3 teams with counts.
- **Done when:** 3 counts recorded.
- **Needs sign-in:** no.
- **Page behaviour seen:** Lever's menu is a native-style list that opened instantly with a scrollbar; its page lists hundreds of rows (about 2200 accessibility lines), so snapshots are large. Greenhouse's Department and Office are combobox menus.
- **Wait cases:** c03, c05, c15.

### 11. Save or alert actions (read-only check, do not click)
- **Steps:** locate the "Save job", "Create alert" and "Get email updates" controls on a result page and report what each would do and whether sign-in is needed.
- **Sites:** Indeed (workflow 1 URL); Greenhouse; Glassdoor.
- **Gets:** a list of controls and what each asks for.
- **Done when:** every control is reported without clicking.
- **Needs sign-in:** no.
- **Page behaviour seen:** Indeed has a "Save job Toggle" on every card and an alert switch at the foot; Greenhouse "Create alert" links to a sign-in page; Glassdoor shows a "Create job alert" pill.
- **Wait cases:** c01, c19.

### 12. LinkedIn public job search (not tried beyond the first load)
- **Steps:** open the jobs search URL with keywords, location and "past 24 hours"; read the list.
- **Sites:** LinkedIn `https://www.linkedin.com/jobs/search/?keywords=software%20engineer&location=United%20States&f_TPR=r86400`.
- **Gets:** nothing signed out.
- **Done when:** the agent reports the wall.
- **Needs sign-in:** yes in practice; the page redirected at once to an authwall ("Sign Up | LinkedIn") with a Google sign-in iframe.
- **Page behaviour seen:** a redirect to `/authwall` on load (c16, c24). Use only as a negative test.
- **Wait cases:** c16, c24.

## Sites to avoid for agents

- **LinkedIn jobs:** signed out, redirected to an authwall straight away; signed in, the reports say accounts get banned.
- **Seek:** Cloudflare interstitial first (about 10 s here); waits resolve alone but a faster agent will read the check page. Do not try to answer it.
- **ZipRecruiter:** email-capture sheet on load covers results; no way past it without an account.
- **Reed, Dice, Naukri, Built In, Wellfound:** consent or cookie banners cover the page; leave them and read around, but some controls (Naukri checkboxes) report as not interactive until the bar is handled, so click-by-pixel or skip.
- **Indeed** gave no bot check on this visit, but the reports say it blocks after repeated searches; keep runs short.
- **Glassdoor:** works for reading; opening detail triggers pop-up tooltips.
- **Anything that needs "Apply":** account creation, one-time codes and CAPTCHAs (from the reports); the flows should stop before Apply.
