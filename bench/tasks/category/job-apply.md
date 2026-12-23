# Job-apply: fill an ATS form and stop before submit

All flows are read-only: open the form, read its fields, try at most one harmless field (open a dropdown, then Escape), and never submit. None need sign-in. Observed 2026-12-14 on the Research profile.

## Workflows

### 1. Greenhouse board: search, open a job, jump to the inline form
- **Steps:** open the board, type "engineer" in Search, read the count, open the first result, click Apply, read the form's required fields.
- **Sites:** https://job-boards.greenhouse.io/embed/job_board?for=anthropic ; the same layout at job-boards.greenhouse.io/<company>.
- **Gets:** the result count, the job title, and a list of the required fields and their types.
- **Done when:** the agent has listed every required field and the Submit button is visible but unclicked.
- **Needs sign-in:** no.
- **Page behaviour seen:** typing in Search filtered the list in about 0.4 s with the URL gaining `&keyword=engineer` (717 jobs to 290), no reload. The job page is server-rendered with the form at the bottom of the same page; Apply scrolled in place (scrollY 0 to about 4100 of 8970) with no navigation. About 30 fields, most required. A reCAPTCHA Enterprise iframe sits at the foot of the form.
- **Wait cases:** c05, c12, c13, c01 (Apply only scrolls), c24.

### 2. Greenhouse: open a custom dropdown and read its options
- **Steps:** on a job's form, click the Country field, read the options, press Escape; do the same on a yes/no question.
- **Sites:** https://job-boards.greenhouse.io/anthropic/jobs/5468939008 ; any job-boards.greenhouse.io posting.
- **Gets:** the first 5 option labels of two dropdowns and whether the field kept its value after Escape.
- **Done when:** the dropdown has closed and the field is empty again.
- **Needs sign-in:** no.
- **Page behaviour seen:** Country is a react-select style combobox; the click opened a listbox of about 245 phone-prefixed countries at once (about 0.3 s). Escape closed it. Many questions are comboboxes with "Select...", not native selects. Resume has Attach, Dropbox, Google Drive and "Enter manually" buttons.
- **Wait cases:** c03, c02, c05.

### 3. Lever board: filter, open a posting, open the apply page
- **Steps:** open the board, open the Team filter, read its options, open a posting, go to its /apply page, list the fields.
- **Sites:** https://jobs.lever.co/palantir (a large board, 300+ postings); other jobs.lever.co/<company> boards. Spotify no longer uses Lever (its page is a cookie notice only).
- **Gets:** the team names in the filter, the posting's location and the apply page's field names.
- **Done when:** the agent has read name, email, phone, resume, links and any question cards, and not clicked "Submit application".
- **Needs sign-in:** no.
- **Page behaviour seen:** the board is one long server-rendered page (309 rows, no paging). Filter menus are buttons ("Filter by Team: All") that open a popup of about 112 items. The /apply page loads as a new full navigation (about 1 s). It has resume upload, name, email, phone, location, org, LinkedIn/GitHub/Portfolio, then a long run of checkboxes in one group. Two hCaptcha iframes and a Deny/Accept cookie box appear.
- **Wait cases:** c03, c13, c24, c22.

### 4. Ashby board: filter by department, open a role, switch to the Application tab
- **Steps:** open the board, choose a Department in the select, read the new count, open a role, click the Application tab, read the fields.
- **Sites:** https://jobs.ashbyhq.com/ramp ; other jobs.ashbyhq.com/<company>.
- **Gets:** the count before and after the filter (187 to 40 for one department) and the role's first 8 form fields.
- **Done when:** the Application tab is showing and the Submit button is visible, unclicked.
- **Needs sign-in:** no.
- **Page behaviour seen:** single-page app. The department filter is a native select; changing it re-rendered the list within 1 s and put `?departmentId=` in the URL. Opening a role and clicking the "Application" tab were route changes without a reload (URL gained `/application`, form present about 0.8 s later). The form has file inputs, radios, many checkboxes, a number and a textarea, plus a reCAPTCHA Enterprise iframe.
- **Wait cases:** c06, c15, c14, c24.

### 5. Ashby: reach the form by URL and read the questions
- **Steps:** from a job link, append `/application`, wait for the form, read every question and its type.
- **Sites:** https://jobs.ashbyhq.com/ramp/d64609dd-c391-45a2-bfdb-c1bb34e8f93c/application (job ids change; take one from the board).
- **Gets:** a list of the questions with their type (text, checkbox group, yes/no buttons, upload).
- **Done when:** the list covers the whole form, scrolled to the bottom.
- **Needs sign-in:** no.
- **Page behaviour seen:** app shell then data: the form was present about 1.3 s after navigation. Yes/No answers are buttons, not radios, and two checkbox groups hold 3 to 7 options each. Unanswered later questions did not hide on this form.
- **Wait cases:** c14, c07, c13.

### 6. Workday: search, open a job, press Apply, stop at "Start Your Application"
- **Steps:** open the careers site, read the "JOBS FOUND" count, open the first result, click Apply, read the dialog's options, close it.
- **Sites:** https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite ; other *.myworkdayjobs.com sites.
- **Gets:** the job count (2000 for one site), the first job's title and the three dialog choices.
- **Done when:** the dialog is closed and nothing was clicked inside it. "Apply Manually" leads to account creation, so never click it.
- **Needs sign-in:** no, up to the dialog; the next step requires an account the agent must not create.
- **Page behaviour seen:** app shell then data: the list appeared about 3 s after load, 20 per page with a pager. Clicking a result row from the list did nothing in my try (c01), though opening the job URL directly worked in 0.7 s. Apply opened a modal in about 2 s with "Autofill with Resume", "Apply Manually", "Use My Last Application" and a nested "Apply With LinkedIn" iframe pointing at linkedin.com.
- **Wait cases:** c14, c01, c19, c03, c24.

### 7. Workable: read an application form
- **Steps:** open the company board, read the job list, open a job's /apply/ page, list the fields.
- **Sites:** https://apply.workable.com/huggingface/ ; other apply.workable.com/<company>.
- **Gets:** the field list and the number of required radio questions.
- **Done when:** the Submit button is visible and unclicked.
- **Needs sign-in:** no.
- **Page behaviour seen:** the board is a single-page app (list present about 2.6 s after load) with a cookie button. The /apply/ page shows the whole form on one page: name, email, summary, file upload, several textareas, yes/no radio groups and a privacy checkbox; "Import resume from" button; no captcha iframe seen.
- **Wait cases:** c14, c13, c21.

### 8. Teamtailor: open the form from a job page
- **Steps:** open the jobs list, open a job, click "Apply for this job", read the form.
- **Sites:** https://career.teamtailor.com/jobs ; other *.teamtailor.com career sites.
- **Gets:** the list of form fields and which are required.
- **Done when:** the form is open and unsubmitted.
- **Needs sign-in:** no.
- **Page behaviour seen:** server-rendered list; the job page loaded in about 2.7 s. Clicking Apply opened a dialog on the same URL within 1.5 s with radios, numbers, textareas, a file input and checkboxes; a cookie box with analytics and marketing toggles also sits on the page.
- **Wait cases:** c03, c19, c13.

### 9. SmartRecruiters: search a company's openings
- **Steps:** open the company page, type "engineer" in the job search, press Enter, read the list.
- **Sites:** https://jobs.smartrecruiters.com/Visa (redirects to careers.smartrecruiters.com/Visa).
- **Gets:** the first 5 job titles and locations (I could not get them: see below).
- **Done when:** results are listed or "no results" is shown.
- **Needs sign-in:** no.
- **Page behaviour seen:** a redirect to the careers subdomain; a cookie dialog (Reject/Accept) and a play-video button on the hero. Enter navigated to `?search=engineer` in about 0.2 s, but no job links appeared in the accessibility tree after about 2 s: the list is loaded late or in a shadow root. Treat it as a hard case.
- **Wait cases:** c16, c12, c13, c31, c26, c01.

### 10. Rippling ATS: board behind a redirect
- **Steps:** open the board, read the job list, open one job.
- **Sites:** https://ats.rippling.com/rippling/jobs.
- **Gets:** the job count and the first job's title.
- **Done when:** the job page is open.
- **Needs sign-in:** no.
- **Page behaviour seen:** the URL redirected to the company's own site, rippling.com/careers/open-roles, which embeds links to ats.rippling.com job pages (about 3 s settle).
- **Wait cases:** c16, c14, c13.

### 11. Greenhouse embedded on a company site (cross-site frame)
- **Steps:** open an employer's career page that embeds a Greenhouse form, scroll to the form, read the fields.
- **Sites:** the Anthropic board's embed URL above is the frame's own page; a company page with `gh_jid=` in its URL embeds it. I did not find one to test.
- **Gets:** the field list.
- **Done when:** the fields are listed from inside the frame.
- **Needs sign-in:** no.
- **Page behaviour seen:** not tested. Expected effect inside a cross-site frame.
- **Wait cases:** c24, c32.

## Sites to avoid
- Workday "Apply Manually" and every later step: needs a new account and email verification.
- LinkedIn Easy Apply and Indeed: sign-in walls (from the research reports).
- Wellfound (wellfound.com/jobs): a privacy banner greeted me and the content sat behind it; sign-in is expected for apply.
- BambooHR: bamboohr.bamboohr.com/careers redirected to the marketing home, so no real board found; need a real company slug.
- Jobvite (jobs.jobvite.com/careers/jobvite/jobs): rendered a near-empty "Employ Careers" page with no listings.
- Any form with a visible CAPTCHA (Greenhouse, Ashby: reCAPTCHA Enterprise; Lever: hCaptcha): reading is fine, but never interact with the challenge. None showed a challenge during read-only steps.
