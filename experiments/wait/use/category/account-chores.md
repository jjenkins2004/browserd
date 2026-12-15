# Category: account settings, profiles, statements and data exports

Method: help pages and signed-out redirects opened through browserd (Research profile). Settings pages themselves
need sign-in, so "Page behaviour seen" covers what was observed signed out (help pages, sign-in redirects);
in-app behaviour is expected from the help text and marked "expected". Typical pattern of the category: a settings
page, a toggle or a "request export" form, a confirmation, then an emailed link or a download that arrives
minutes to 30 days later.

## Workflows

### 1. Request a Google Takeout archive (select products, pick format, create export)
- **Steps:** open the Takeout page, leave all products selected or deselect all and tick Drive and Calendar, click Next step, choose delivery (link by email), one-time export, .zip, 2 GB, click Create export; read the "export in progress" notice.
- **Sites:** https://takeout.google.com ; help: https://support.google.com/accounts/answer/3024190
- **Gets:** the export's status text and the list of products selected; stop before Create export if unsent forms are preferred (filled-but-unsubmitted).
- **Done when:** the page says the export was created, or the Next step form shows the chosen options.
- **Needs sign-in:** Google.
- **Page behaviour seen:** help page is a static server-rendered article (about 1 s). Takeout itself expected: SPA with a long list of checkboxes, "Select all/Deselect all" local toggles, per-product "All data included" buttons opening modals, a risky-action delay notice.
- **Wait cases:** c02, c03, c05, c14, c19, c21.

### 2. Download a GitHub account archive and change profile settings
- **Steps:** open github.com/settings/profile, edit bio and pronouns fields (without saving), open Settings > Account > Export account data, read the request button and the "you will receive an email" notice.
- **Sites:** https://github.com/settings/profile ; https://github.com/settings/admin ; docs: https://docs.github.com/en/get-started/archiving-your-github-personal-account-and-public-repositories/requesting-an-archive-of-your-personal-accounts-data
- **Gets:** the profile fields' current values and the text of the export notice.
- **Done when:** the export section is read, or the request is confirmed.
- **Needs sign-in:** GitHub.
- **Page behaviour seen:** signed out, /settings/profile redirected at once to /login?return_to=... (c16). Docs search for "export account data" returned a results page with 1,759 hits in about 2 s, with a client-rendered list; one guessed docs URL was a 404 (docs paths move).
- **Wait cases:** c02, c13, c16, c19, c20.

### 3. Request Reddit data export and review account preferences
- **Steps:** open reddit.com/settings/data-request, read the form, open Settings > Account and Notifications tabs and toggle a switch (without confirming).
- **Sites:** https://www.reddit.com/settings/data-request ; help: https://support.reddithelp.com/hc/en-us/articles/360043048352
- **Gets:** the stated wait ("up to 30 days") and the delivery channel (inbox link).
- **Done when:** the request form shows a submitted state, or the notice is read.
- **Needs sign-in:** Reddit.
- **Page behaviour seen:** signed out, the URL redirected to /login/?dest=... and a modal login dialog opened over the page, with a Google button inside a cross-site iframe (c16, c19, c24). The help page (Zendesk) is plain server-rendered text, about 3 s.
- **Wait cases:** c03, c16, c19, c24, c04.

### 4. Export a Notion page, database or workspace
- **Steps:** open a page, click the three-dots menu, More, Export, pick PDF, Markdown & CSV or HTML, set include-content and page-format options, click Export; for a workspace use Settings > General > Export all workspace content.
- **Sites:** https://www.notion.com/help/export-your-content ; the Notion app
- **Gets:** the downloaded file's name and size, and the format chosen.
- **Done when:** the browser download starts (workspace export: an email link arrives).
- **Needs sign-in:** Notion.
- **Page behaviour seen:** the help article loaded as a static page in about 2 s (no waiting). In-app expected: nested menu opening with animation, a centered export dialog with dropdowns, a download that starts after a few seconds of server work, no navigation.
- **Wait cases:** c03, c19, c20, c21.

### 5. Export Slack workspace data (admin) and read the plan table
- **Steps:** open Settings & administration > Workspace settings > Import/Export Data > Export, choose date range, start export, read the "we'll email you" message.
- **Sites:** https://slack.com/help/articles/201658943-Export-your-workspace-data ; the workspace's /admin/settings page
- **Gets:** which export options the plan has and the status after starting.
- **Done when:** the Export History row shows a queued or ready item.
- **Needs sign-in:** Slack (workspace owner).
- **Page behaviour seen:** the help page navigation hit the 30 s navigation timeout (c17) but the text was already in the DOM and readable; the article is a heavy page with a plan comparison table. Expected in-app: a history table that fills after a delay, polled status.
- **Wait cases:** c17, c21, c23, c06.

### 6. Request Amazon personal data and view order history report
- **Steps:** open Request Your Information from Account > Content and Devices > Privacy, choose the data category (orders, payments), pick Submit Request, confirm via emailed verification; alternatively Your Orders > Download order reports with a date range.
- **Sites:** https://www.amazon.com/gp/help/customer/display.html?nodeId=GXPU3YPMBZQRWZK2 ; https://www.amazon.com/gp/b2b/reports
- **Gets:** list of data categories offered, or the report request's status.
- **Done when:** the request confirmation page shows, or a report row says Ready.
- **Needs sign-in:** Amazon.
- **Page behaviour seen:** the help URL redirected to a different node id (c16) and loaded a large server-rendered page with the full department list and keyboard-shortcut text first (noise, c27 possible). Bot checks did not appear on help pages.
- **Wait cases:** c13, c16, c06, c20, c21.

### 7. Download Microsoft account data and review privacy settings
- **Steps:** open account.microsoft.com/privacy, scroll to Download your data, click Create export, choose categories and size, confirm.
- **Sites:** https://account.microsoft.com/privacy/download-data ; https://account.microsoft.com/privacy
- **Gets:** the categories offered and the export state.
- **Done when:** the page shows "your request has been received" with a date.
- **Needs sign-in:** Microsoft.
- **Page behaviour seen:** the deep link redirected to /account/privacy?silentSignInAttempt=1&ru=... (c16, a silent sign-in attempt, then a landing page saying "Sign in to manage your data"). One support article URL guessed was a "page not found" in a shell (the help site moves articles).
- **Wait cases:** c14, c15, c16, c22.

### 8. Edit LinkedIn account preferences and request a data archive
- **Steps:** open Settings & Privacy > Data privacy > Get a copy of your data, tick "Want something in particular", choose categories, click Request archive; also change a visibility toggle.
- **Sites:** https://www.linkedin.com/mypreferences/d/categories/account ; https://www.linkedin.com/psettings/member-data
- **Gets:** which categories are offered and the confirmation text.
- **Done when:** the page says the archive is being prepared (emailed within about 10 minutes to 24 hours).
- **Needs sign-in:** none of the test accounts (expected to need LinkedIn; use only as a read test).
- **Page behaviour seen:** signed out, redirected to /uas/login?session_redirect=... a plain sign-in form with Google and Apple buttons (c16).
- **Wait cases:** c15, c16, c06, c04.

### 9. Streaming and fitness exports: Spotify privacy download, Strava bulk export, Netflix data request
- **Steps:** open the privacy or account page, choose "Request data" (Spotify: Account privacy > Download your data; Strava: Settings > My Account > Download or Delete Your Account > Get Started > Request Your Archive; Netflix: Account > Download your personal information), read the confirmation.
- **Sites:** https://www.spotify.com/account/privacy/ ; https://support.strava.com/hc/en-us/articles/216918437-Exporting-your-Data-and-Bulk-Export ; https://help.netflix.com/en/node/100624
- **Gets:** how long each service says the export takes (Strava: emailed; Spotify: up to 30 days for extended history) and its format.
- **Done when:** the confirmation text or the "email sent" notice shows.
- **Needs sign-in:** none of the test accounts (help pages work signed out; the settings need sign-in).
- **Page behaviour seen:** Spotify redirected to accounts.spotify.com login with a reCAPTCHA notice (c16, bot check possible). Strava help redirected to a new article URL (c16) and loaded as a static article. Netflix help page loaded as static text with a sign-in link (c13).
- **Wait cases:** c13, c16, c04, c20.

### 10. Instagram or Discord data package and privacy settings
- **Steps:** read the help article, then Accounts Center > Your information and permissions > Export your information (Instagram), or User Settings > Privacy & Safety > Request all of my Data (Discord).
- **Sites:** https://help.instagram.com/181231772500920 ; https://support.discord.com/hc/en-us/articles/360004957991-Your-Discord-Data-Package
- **Gets:** the format options (HTML or JSON) and the stated wait.
- **Done when:** the help article is read; in-app, "request submitted".
- **Needs sign-in:** none of the test accounts.
- **Page behaviour seen:** both help pages are server-rendered and load in 1-2 s; Instagram's help center expands nested "How do I..." sections in place (c03 style local accordions); the Discord article body loaded after the header (c14).
- **Wait cases:** c03, c13, c14, c21.

### 11. Download a bank, payment or payroll statement
- **Steps:** sign in, open Statements and documents, choose the account and month, click the PDF link, wait for the download or the PDF viewer tab.
- **Sites:** https://www.paypal.com/myaccount/statements/ ; https://www.chase.com/ ; https://wise.com (help centre)
- **Gets:** the statement file name and its month.
- **Done when:** the PDF has downloaded or opened.
- **Needs sign-in:** none of the test accounts; real account needed, so test only the signed-out first steps.
- **Page behaviour seen:** PayPal redirected to /signin?returnUri=... (c16). Chase page for statements was a 404 with a cookie banner and an advertising notice (c25 style). Wise help article URL was dead ("we lost this page"), the shell still rendered the full mega-menu. Expected: statement lists loaded by slow back-end queries and PDFs opened in a new tab (c18, c20).
- **Wait cases:** c14, c16, c18, c20, c17.

### 12. Pull tax records or an Apple privacy export from a government or large vendor portal
- **Steps:** open the portal's page, read the options (IRS: online, mail or phone; Apple: Request a copy of your data), choose the data types, read the ID-verification notice.
- **Sites:** https://www.irs.gov/individuals/get-transcript ; https://privacy.apple.com/ ; https://www.gov.uk/personal-tax-account
- **Gets:** the list of record types available and the delivery method.
- **Done when:** the sign-in or ID-verification step is reached.
- **Needs sign-in:** none of the test accounts; stop at the sign-in step.
- **Page behaviour seen:** IRS page is a static government page, text immediate. privacy.apple.com loaded with almost no text (an app shell; the body held only a footer, c14). GOV.UK showed a cookie banner first and the content below it.
- **Wait cases:** c14, c13, c16, c22.

### 13. Change a Google account profile and privacy settings
- **Steps:** open myaccount.google.com > Personal info, open Name, read the edit dialog, back out; open Data & privacy > Web & App Activity and read the toggle state.
- **Sites:** https://myaccount.google.com ; https://myaccount.google.com/data-and-privacy
- **Gets:** current values of profile fields and each activity toggle (on or off).
- **Done when:** the values are listed; no change saved.
- **Needs sign-in:** Google.
- **Page behaviour seen:** not opened signed out; expected a client-routed SPA with side panel and route changes without reload, edit dialogs that animate in, toggles that open a confirmation dialog.
- **Wait cases:** c03, c15, c19, c02.

## Sites to avoid for agents
- **Reddit settings** and **Spotify** signed out: redirect to a login modal or login page; Spotify's sign-in advertises reCAPTCHA.
- **LinkedIn**: preferences redirect to a login wall; known to ban agent accounts (see the research reports).
- **Chase, PayPal and bank portals**: sign-in walls, MFA, and bank-grade bot detection; the statement URL I tried was a 404, links move.
- **Slack help**: navigation timed out at 30 s; content readable but the load never "finishes".
- **Duolingo help**: the guessed support URL redirected to the marketing home page; Wise and Microsoft support URLs from memory were dead. Prefer search to find the current article.
- **Amazon**: heavy pages and likely bot checks on settings; help pages are fine.
