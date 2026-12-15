# What technical people have browser agents do

Research for the wait study, December 2026. Scope: developers and power users driving a browser through an MCP
server (Playwright MCP, Chrome DevTools MCP, Claude in Chrome, agent-browser and others) or an agent framework
(Browser Use, Stagehand). Read through browserd on the Research profile: 50 content pages and 20 search pages.

## Measured sources at a glance

These are the only sources with counts. Everything else below is anecdote, mostly Reddit and Hacker News.

- **Perplexity Comet field study** (hundreds of millions of agent queries, 2025): Productivity 36%, Learning 21%,
  Media 16%, Shopping 10% of agent queries. Top sites: docs.google.com 12.0%, email 11.2%, linkedin.com 9.4%,
  youtube.com 7.0%, amazon.com 3.5%. Digital-technology workers are the biggest user group (28% of adopters, 30% of
  queries); their top sites are LinkedIn 6.5%, email 5.4%, Google Docs 4.0%. The population is mostly everyday
  users, not MCP users.
- **Web Bench** (2,454 tasks on 452 of the top-1000 sites): 64% read tasks, 21% create, 7% update, 6% delete,
  1.5% file download. Agents pass over 75% of read tasks but at best 46.6% of write tasks, and write tasks take
  2.8 times as many steps.
- **Playwright MCP production log** (137,765 tool calls over 7,358 prompts, filed as an issue): 151 prompts sent
  string widths to `browser_resize` (such as "390" and "1440"), so responsive checks of one's own app are routine.
- **Adoption**: npm downloads for the 30 days to 2026-12-13 were @playwright/mcp 45.7M, agent-browser 12.5M,
  chrome-devtools-mcp 12.4M and @browserbasehq/stagehand 10.0M. These count `npx` runs, not people. Browserbase
  ran more than 50M sessions in 2025. The GitHub Copilot cloud agent ships Playwright MCP on by default.

## 1. Candidate categories

Under "Page behaviour", **source** marks what a source shows and **likely** marks my own reading of the site,
which a test run should confirm.

### Check one's own UI change on the local dev server (screenshot at desktop and mobile widths, read console)

- **What they do:**
  - After a code edit, open `localhost:3000`, screenshot the changed page, and compare before and after.
  - Resize to phone and desktop widths and screenshot each.
  - Check a page built by a coding agent ("vibe coded") for visible bugs.
  - Record a short video demo of a feature, including clicking a canvas animation at set times.
  - Use the browser as a design loop: edit an SVG icon, refresh, screenshot, repeat.
- **Who:** tech people.
- **Evidence:**
  - https://www.reddit.com/r/ClaudeCode/comments/1y4d8cr/what_skill_or_mcp_are_you_using_for_browser_use/ — uses Playwright MCP for "testing my own stuff", mobile vs desktop, screenshots.
  - https://www.reddit.com/r/ClaudeAI/comments/1mchnnv/did_you_know_that_claude_code_can_use_the_browser/ — Claude Code QA-ing its own work on localhost; complaint that it judges pages without looking at screenshots.
  - https://www.ahmedelywa.com/blog/claude-code-workflows-part-1-visual-debugging — skill that screenshots localhost on a headless server, compares before and after, resizes viewport.
  - https://argos-ci.com/blog/coding-agents-ui-verification — every major coding agent now opens a browser to check its UI; Copilot's cloud agent runs Playwright MCP on localhost by default.
  - https://simonwillison.net/tags/playwright/ — "agentic manual testing" pattern; agent records a video of a canvas page with timed clicks.
  - https://hn.algolia.com/api/v1/items/47390817 — Chrome DevTools MCP used as an SVG editing loop with refresh and screenshot.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — testing vibe-coded sites and UX tours as part of a UAT suite.
  - https://github.com/microsoft/playwright-mcp/issues/1596 — measured: 183 `browser_resize` calls with string widths over 7,358 prompts.
  - **Strength:** 8 independent sources and 1 measured log. This is the most common developer use.
- **Page behaviour:**
  - **Source:** single-page apps where hot reload re-renders after each edit, and canvas animations that respond to clicks.
  - **Likely:** client-side routing; a dev server that recompiles on the first request, so the first load is slow.
- **Needs sign-in:** often the app's own login; OAuth or Entra logins are a named blocker (1mchnnv).

### Click through a multi-step flow of one's own app as an end-to-end test (signup, verify, dashboard, first action)

- **What they do:**
  - Run onboarding (signup, email verification, dashboard, first action) and catch console errors and broken redirects.
  - Log in, check the redirect to the dashboard, and watch the network calls.
  - Fill a checkout form to reproduce a bug ("why does submitting fail after entering an email").
  - Click through every page of the app in parallel to look for errors.
- **Who:** tech people.
- **Evidence:**
  - https://www.reddit.com/r/ClaudeAI/comments/1o9afej/claude_code_playwright_mcp_real_browser_testing/ — tests a full onboarding flow; caught two console errors and a broken redirect.
  - https://www.reddit.com/r/ClaudeAI/comments/1mchnnv/did_you_know_that_claude_code_can_use_the_browser/ — login, redirect check, console and network; "fails on authentication" for others.
  - https://addyosmani.com/blog/devtools-mcp/ — use case: reproduce user flows such as logging in and filling a checkout form.
  - https://browser-use.com/showcase — vendor demos "QA My Website" and "QA Every Page in Parallel".
  - https://www.reddit.com/r/AI_Agents/comments/1p9wcp6/use_cases_for_browser_agents/ — a team offers to pay for a UI-testing agent that works; others warn that agent-run functional tests are slow and flaky.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — a software engineer uses it for regression tests and new-feature tests.
  - **Strength:** 6 sources, all anecdote.
- **Page behaviour:**
  - **Source:** form submits followed by redirects, waits on network calls, and email verification steps.
  - **Likely:** validation messages appear after blur or submit; buttons stay disabled until a request finishes; toasts.
- **Needs sign-in:** the app's own test account.

### Debug one's own page with DevTools data (console errors, failed requests, performance trace)

- **What they do:**
  - Find why images do not load by reading 404s and CORS errors.
  - Record a performance trace and find the cause of a slow LCP.
  - Debug styling and layout live.
  - Profile React rendering.
  - Debug a browser extension or an Electron app.
- **Who:** tech people.
- **Evidence:**
  - https://addyosmani.com/blog/devtools-mcp/ — five listed uses: verify changes, diagnose network and console errors, simulate users, debug layout, run performance audits.
  - https://developer.chrome.com/blog/chrome-devtools-mcp — setup test prompt is a performance check of developers.chrome.com.
  - https://hn.algolia.com/api/v1/items/47390817 — 234-comment thread: network request read-back, React profiling, Electron apps, "mega token guzzler".
  - https://api.github.com/repos/ChromeDevTools/chrome-devtools-mcp/issues?state=all&sort=comments&direction=desc&per_page=50 — top issues ask for extension debugging (#96) and an element picker (#268), and report sessions closing on Serial/Bluetooth pickers (#917).
  - **Strength:** 4 sources; the issue tracker shows real demand. Anecdote, no counts.
- **Page behaviour:**
  - **Source:** long-running trace recording during page load; network activity read after load.
  - **Likely:** wait for network idle before reading the request list.
- **Needs sign-in:** no for public pages; often the app's own login.

### Explore a staging app to write or repair automated tests (page objects, flaky tests)

- **What they do:**
  - Point the agent at a staging build so it can generate Selenide or Playwright page objects for a new feature.
  - Let the agent browse the live page next to a failing test to find timing or selector problems.
  - Reproduce a reported regression, then write the test.
  - Run scripted multi-step Microsoft 365 flows, such as sharing a OneDrive file through an iframe dialog.
- **Who:** tech people (QA engineers).
- **Evidence:**
  - https://www.reddit.com/r/softwaretesting/comments/1qwrtbq/how_are_you_using_playwright_mcp_in_your/ — staging, page objects, debugging flaky tests; several say MCP is costly in tokens.
  - https://github.com/microsoft/playwright-mcp/issues/535 — OneDrive share flow with iframe and dropdown waits fails.
  - https://github.com/microsoft/playwright-mcp/issues/447 — snapshot unusable on Power Apps and Dynamics 365 (iframes only).
  - https://hn.algolia.com/api/v1/items/43613194 — aria snapshot used to write Playwright tests; testing UAT environments.
  - https://www.google.com/search?q=reddit+playwright+mcp+what+do+you+use+it+for — r/Playwright snippet: "debug playwright tests or reproduce issues".
  - **Strength:** 4 or 5 sources, anecdote plus issue reports.
- **Page behaviour:**
  - **Source:** iframes; hidden-then-visible elements missing from snapshots; menus that appear after a click; file lists that load late (prompts say "wait 3-5 seconds").
- **Needs sign-in:** company staging or Microsoft 365 test tenant.

### Pull rows from a paginated or infinite-scroll page into CSV or JSON

- **What they do:**
  - Click through tens of pages of an admin user table and save them as CSV (the Claude Enterprise admin page).
  - Export a discography from rateyourmusic.
  - Export 100 followers or 30 post metrics from x.com.
  - Scrape a conference schedule into a new app.
  - Pull client-side-rendered LinkedIn job descriptions that a plain fetch cannot see.
- **Who:** both.
- **Evidence:**
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — admin table to CSV; LinkedIn jobs "client side rendered"; data off pages that hinder it.
  - https://browser-use.com/showcase — vendor demos: rateyourmusic discography, X followers and post metrics, portal results to CSV.
  - https://simonwillison.net/tags/playwright/ — scraping a conference site from a phone with a coding agent.
  - https://github.com/microsoft/playwright-mcp/issues/267 — request: scroll to load more content.
  - https://www.reddit.com/r/mcp/comments/1m7w31f/web_scraping_with_claude/ — scraping with an MCP; Twitter called very hard.
  - https://hn.algolia.com/api/v1/items/47890841 — browser harness and agent-browser used "for scraping".
  - **Strength:** 6 sources, anecdote.
- **Page behaviour:**
  - **Source:** infinite scroll that loads on scroll; client-side rendering; pagination.
  - **Likely:** rows load after a spinner, and virtualized lists drop rows that scroll out of view.
- **Needs sign-in:** often (an admin console, X, LinkedIn); public for directories.

### Read a logged-in analytics or admin dashboard and explain or report it (Search Console, GA4, Cloudflare)

- **What they do:**
  - Ask questions about live Google Search Console and GA4 dashboards.
  - Check Cloudflare and Search Console behind one's real login.
  - Pull daily reports from work tools that have no connector and send them on.
  - Find the right row or read a dashboard, which needs judgment.
- **Who:** both (site owners, SEO, ops).
- **Evidence:**
  - https://www.reddit.com/r/ClaudeCode/comments/1y4d8cr/what_skill_or_mcp_are_you_using_for_browser_use/ — Claude in Chrome for "Cloudflare, Search Console"; some Google consoles block headless browsers.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — GSC and GA4 analysis on live dashboards.
  - https://www.reddit.com/r/ClaudeCowork/comments/1uqtu2u/what_do_you_actually_use_browser_agents_for/ — pulls daily reports and does a timesheet in tools without connectors.
  - https://www.reddit.com/r/AI_Agents/comments/1uhvp85/how_are_you_using_browser_agents/ — reading a dashboard is where agents beat scripts.
  - **Strength:** 4 sources, anecdote.
- **Page behaviour:**
  - **Source:** the login wall, and Google refusing headless windows.
  - **Likely:** heavy single-page apps where charts (SVG or canvas) render after data requests; date-range pickers trigger reloads.
- **Needs sign-in:** yes (Google account, Cloudflare account).

### Search jobs that match a resume and fill applications (LinkedIn, Indeed, company ATS sites)

- **What they do:**
  - Fetch jobs, tailor the resume, then have Playwright MCP fill the application, create accounts, answer open questions and screenshot the confirmation.
  - Go down a list of saved jobs on LinkedIn and Indeed and apply.
  - Find jobs posted in the last 24 hours that fit a resume.
  - Run 5 agents in parallel, each on its own application.
- **Who:** both.
- **Evidence:**
  - https://www.reddit.com/r/ClaudeCode/comments/1rwxicb/claudecode_automatically_applying_for_jobs/ — one application every 5-10 minutes, about 120k tokens each (40k after switching tools).
  - https://www.reddit.com/r/ClaudeCode/comments/1wyjvqj/using_claude_code_to_automate_job_applications/ — LinkedIn and Indeed; blocked at one-time codes and account creation; LinkedIn bans.
  - https://www.reddit.com/r/ClaudeCowork/comments/1uqtu2u/what_do_you_actually_use_browser_agents_for/ — job search from a resume; career sites hard enough to need Chrome.
  - https://www.reddit.com/r/AI_Agents/comments/1slc8rj/tested_6_browser_use_agents_for_realworld_tasks/ — job applications are first on one tester's list of daily tasks.
  - https://browser-use.com/showcase — vendor demos: remote jobs on LinkedIn, senior roles on a careers site.
  - https://arxiv.org/html/2512.07828 — Job & Career is a top-level topic; "complete applications" is a named task.
  - https://hn.algolia.com/api/v1/search?query=browser%20agent&tags=story&hitsPerPage=30 — Show HN for an open-source agent that applies for jobs.
  - **Strength:** 7 sources (1 measured taxonomy without a share for this topic).
- **Page behaviour:**
  - **Source:** account creation, email or one-time-code checks, CAPTCHAs, bot detection on large job sites.
  - **Likely:** multi-page forms; resume upload followed by a parser that fills fields with a delay; autocomplete fields (location, school); embedded ATS iframes.
- **Needs sign-in:** LinkedIn or Indeed, or a new account per employer ATS.

### Research a company or find leads (tech stack, LinkedIn contacts, startup directories)

- **What they do:**
  - Agents with 50-100 turns each find a company's tech stack and business information for a sales team.
  - Scrape competitor sites to build sales battle cards.
  - Find 3 leads or a contact on LinkedIn.
  - Map biotech startups from the Y Combinator directory.
- **Who:** both (sales, founders, marketers).
- **Evidence:**
  - https://hn.algolia.com/api/v1/items/45030760 — custom Puppeteer research agents for sales, with navigate and click only.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — competitor battle cards.
  - https://browser-use.com/showcase — vendor demos: LinkedIn leads, YC directory, Europages, trade-show exhibitors.
  - https://arxiv.org/html/2512.07828 — measured: linkedin.com is 96% of professional-networking queries and the top site for digital-technology, management and marketing users.
  - **Strength:** 4 sources, 1 measured.
- **Page behaviour:**
  - **Source:** many short reads across sites from a search start.
  - **Likely:** LinkedIn is a heavy single-page app with lazy-loaded profile sections; directories filter as you type.
- **Needs sign-in:** LinkedIn yes; directories no.

### Compare one product's price or stock across several retailers (Amazon, Best Buy, Target)

- **What they do:**
  - Monitor competitor prices for thousands of products across Amazon, Best Buy and 10-20 local retailers.
  - Check price and stock for 20 products at one Target store.
  - Find the best-value item by price per use from top Amazon results.
  - A shop scrapes rival stores to adjust its own prices.
- **Who:** both.
- **Evidence:**
  - https://www.reddit.com/r/ClaudeCode/comments/1ycdikd/i_need_help_with_agentic_web_scraping/ — retailer staff blocked after 10-20 searches; replies say to use APIs and revisit product URLs.
  - https://hn.algolia.com/api/v1/items/43613194 — B2B price scraping of competing stores; a shopper's criteria are finer than site filters.
  - https://research.contrary.com/company/browserbase — Browserbase customers scrape product info, commodity quotes and gas prices.
  - https://browser-use.com/showcase — vendor demos on Target, Amazon, Walmart.
  - https://arxiv.org/html/2512.07828 — measured: "search/filter products" is 6% of all agent queries and 6.4% for digital-technology users.
  - **Strength:** 5 sources, 1 measured.
- **Page behaviour:**
  - **Source:** bot walls and rate limits on search pages.
  - **Likely:** heavy ads and recommendation carousels; prices and stock load after store selection; search-as-you-type suggestions.
- **Needs sign-in:** no (a store choice sometimes).

### Draft and publish a social post or comment, or export one's post metrics (LinkedIn, X, Reddit)

- **What they do:**
  - Filter LinkedIn posts, draft comments in one's voice, queue them for approval, then publish with Playwright.
  - Draft a LinkedIn post or an X reply; export one's X posts or metrics.
  - Monitor Reddit threads for keywords and track Instagram.
  - Make posts on one's behalf as a daily agent task.
- **Who:** both.
- **Evidence:**
  - https://www.reddit.com/r/ClaudeAI/comments/1t4etkj/i_built_a_claude_code_skill_that_automates/ — LinkedIn comments published by Playwright after human approval; the author admits it breaks the terms of service.
  - https://www.reddit.com/r/AI_Agents/comments/1uhvp85/how_are_you_using_browser_agents/ — Reddit keyword monitoring, Instagram tracking, WhatsApp Web.
  - https://www.reddit.com/r/AI_Agents/comments/1slc8rj/tested_6_browser_use_agents_for_realworld_tasks/ — "making posts on my behalf".
  - https://browser-use.com/showcase — vendor demos on LinkedIn and x.com.
  - https://arxiv.org/html/2512.07828 — measured: social media is 7% of agent queries; marketing users' top tasks are creating and searching social posts (8.1% each).
  - **Strength:** 5 sources, 1 measured.
- **Page behaviour:**
  - **Likely:** infinite-scroll feeds; contenteditable composers with @mention autocomplete; posts that appear optimistically, then confirm.
  - **Source:** Reddit is blocked for Claude in Chrome (1y4d8cr).
- **Needs sign-in:** yes (LinkedIn, X).

### Do data entry or change settings in a web app that has no API (timesheets, YouTube Studio, WordPress, Datawrapper)

- **What they do:**
  - Schedule YouTube video releases and reply to comments in YouTube Studio once the API quota runs out.
  - Fill in a timesheet and do data entry in work tools.
  - Make small edits in the Elementor (WordPress) page builder.
  - Recolour bars in a Datawrapper chart.
  - Fix a Calendly link wired to an old Zoom account.
- **Who:** both.
- **Evidence:**
  - https://www.reddit.com/r/ClaudeCowork/comments/1uqtu2u/what_do_you_actually_use_browser_agents_for/ — YouTube Studio at 100 videos a day; timesheet and data entry.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — Elementor, Datawrapper, Calendly, timesheets, a LinkedIn profile update.
  - https://www.reddit.com/r/AI_Agents/comments/1p9wcp6/use_cases_for_browser_agents/ — most useful "when there's no API".
  - https://arxiv.org/html/2512.07828 — measured: account management is 7% of agent queries; "manage settings/profiles" is 5.7% for digital-technology users.
  - **Strength:** 4 sources, 1 measured.
- **Page behaviour:**
  - **Source:** drag-and-drop uploads the extension could not do (YouTube Studio).
  - **Likely:** rich editors and page builders inside iframes; autosave indicators; modals; date-time pickers.
- **Needs sign-in:** yes (Google, WordPress admin, work SaaS).

### Download statements, bills or invoices from account portals

- **What they do:**
  - Log in to each provider every month, download the statement and attach it to a reimbursement.
  - Download utility bills as PDFs on a schedule.
  - Download invoices from a vendor portal with no API.
  - Work an insurance claims portal (a dentist's office).
- **Who:** both.
- **Evidence:**
  - https://hn.algolia.com/api/v1/items/43613194 — the monthly reimbursement chore as a target.
  - https://www.reddit.com/r/selfhosted/comments/1jf5cip/solution_for_automatically_downloading_utility_bills/ — Browser Use is suggested; scripts break on MFA and login changes.
  - https://www.beri.net/article/browserbase-vs-playwright-vs-claude-computer-use-vendor-portal-automation — invoice download from a vendor portal; argues for a script with the agent as fallback.
  - https://research.contrary.com/company/browserbase — an insurance claims portal as a use case.
  - https://halluminate.ai/blog/benchmark — measured share in a benchmark: file-download tasks are 1.5% of Web Bench.
  - **Strength:** 5 sources; no usage counts.
- **Page behaviour:**
  - **Source:** MFA, PDFs that open in a new tab (Browser Use issue #1982 below), file downloads.
  - **Likely:** session timeouts and statement lists filled by slow back-end queries.
- **Needs sign-in:** yes (utility, bank-like or vendor portal).

### Fill a long multi-page form from given details and stop before the final submit

- **What they do:**
  - File two trademarks, 88 steps, with the user reading the last confirmation screen.
  - Get quotes from the top 10 insurers' sites.
  - Prepare a passport appointment on USPS.
  - Read a form, draft answers to a local doc for review, then fill without submitting.
- **Who:** both.
- **Evidence:**
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — trademark filing; tip to fill without submitting.
  - https://www.reddit.com/r/ClaudeCowork/comments/1uqtu2u/what_do_you_actually_use_browser_agents_for/ — insurance quotes from 10 insurers.
  - https://browser-use.com/showcase — vendor demo: passport appointment on tools.usps.com.
  - https://halluminate.ai/blog/benchmark — measured: write tasks (create, update, delete) are 34% of Web Bench and fail far more often than reads.
  - https://github.com/browser-use/browser-use/issues/817 — custom dropdowns are not selectable (see also #370, #3415 below).
  - **Strength:** 5 sources, 1 benchmark measurement.
- **Page behaviour:**
  - **Likely:** wizard steps that each wait on a server round trip; fields that appear based on earlier answers; address autocomplete; government sites with long server waits.
  - **Source:** custom dropdowns and autocomplete selection.
- **Needs sign-in:** sometimes (a USPTO or insurer account); quotes often not.

### Map a site's hidden API by recording network calls while clicking

- **What they do:**
  - Record requests and responses while the agent clicks every control on YouTube, then generate a typed API client.
  - Map interactions to network calls to skip UI complexity.
  - Wrap logged-in sites as CLI commands that call their internal APIs.
- **Who:** tech people.
- **Evidence:**
  - https://hn.algolia.com/api/v1/items/47390817 — three separate commenters describe this pattern.
  - https://hn.algolia.com/api/v1/search?query=chrome%20devtools%20mcp&tags=story&hitsPerPage=10 — a post titled "Reverse Engineering APIs with Chrome DevTools MCP".
  - https://github.com/microsoft/playwright-mcp/issues/1128 — request for POST and PUT payloads in the network tool.
  - **Strength:** 3 sources, anecdote.
- **Page behaviour:**
  - **Likely:** fetch and XHR fire after each interaction; single-page apps; streaming or long-poll requests.
- **Needs sign-in:** often.

### Set up cloud or web infrastructure through vendor consoles (Cloudflare DNS, GitHub, DigitalOcean)

- **What they do:**
  - Set up a whole website by driving GitHub, DNS and Cloudflare.
  - Create a DigitalOcean droplet in the browser, then finish setup over SSH.
  - Sign in to Google consoles that block headless browsers.
- **Who:** tech people.
- **Evidence:**
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — GitHub, DNS and Cloudflare setup.
  - https://www.reddit.com/r/ClaudeAI/comments/1mchnnv/did_you_know_that_claude_code_can_use_the_browser/ — DigitalOcean droplet via Playwright, then n8n install.
  - https://www.reddit.com/r/ClaudeCode/comments/1y4d8cr/what_skill_or_mcp_are_you_using_for_browser_use/ — Google consoles block the headless window.
  - **Strength:** 3 sources, anecdote.
- **Page behaviour:**
  - **Likely:** long server work (provisioning progress bars); confirmation modals; console single-page apps; 2FA.
- **Needs sign-in:** yes (GitHub, Cloudflare, cloud provider).

### Watch a page on a schedule and act when it changes (listings, live feeds, deals, chat web apps)

- **What they do:**
  - Run a daily apartment search across rental portals.
  - Check the Oscars live feed every five minutes and update one's picks site.
  - Pull dates and deadlines out of a WhatsApp Web group each morning.
  - Watch Expedia for a package deal under a budget.
  - Research government grants every two weeks into a spreadsheet.
- **Who:** both.
- **Evidence:**
  - https://www.reddit.com/r/ClaudeCowork/comments/1uqtu2u/what_do_you_actually_use_browser_agents_for/ — daily rental search; grants research every two weeks.
  - https://hn.algolia.com/api/v1/items/47390817 — Oscars realtime feed checked on a 5-minute loop.
  - https://www.reddit.com/r/AI_Agents/comments/1uhvp85/how_are_you_using_browser_agents/ — WhatsApp Web parsing; Reddit keyword alerts to Slack.
  - https://browser-use.com/showcase — vendor demos: daily scheduled task, Expedia deal watch, Slack monitoring.
  - **Strength:** 4 sources, anecdote.
- **Page behaviour:**
  - **Likely:** live-updating pages over websockets or polling, so the page never settles; chat apps with virtualized scrollback.
- **Needs sign-in:** WhatsApp and Slack yes; listings no.

### Triage a web mail inbox (Gmail: clean up, unsubscribe, block senders, summarise)

- **What they do:**
  - Clean up a Gmail inbox step by step, asking along the way.
  - Unsubscribe from senders and block some.
  - Summarise the first three emails in web mail.
  - Find payments in email to update a group spreadsheet.
- **Who:** both (measured mostly everyday).
- **Evidence:**
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — Gmail cleanup, unsubscribe, block.
  - https://www.reddit.com/r/LocalLLaMA/comments/1igdnx2/ok_i_admit_it_browser_use_is_insane_using_gemini/ — summarising web email.
  - https://www.reddit.com/r/ClaudeCowork/comments/1uqtu2u/what_do_you_actually_use_browser_agents_for/ — payments in email to a spreadsheet (a reply asks why not a Gmail connector).
  - https://arxiv.org/html/2512.07828 — measured: email services are 11.2% of agent queries, second only to Google Docs.
  - **Strength:** 4 sources, 1 strongly measured.
- **Page behaviour:**
  - **Likely:** a heavy single-page app; actions show an undo toast before they happen; virtualized message list; unsubscribe opens a new tab or dialog.
- **Needs sign-in:** yes (Google account).

### Edit a Google Doc or Sheet in the browser

- **What they do:**
  - Create or edit a document.
  - Fill a spreadsheet with gathered data.
  - Update a shared sheet that tracks payments.
- **Who:** both (measured mostly everyday and students).
- **Evidence:**
  - https://arxiv.org/html/2512.07828 — measured: docs.google.com is the top agent site at 12.0%; document editing is 8% of queries.
  - https://hn.algolia.com/api/v1/items/43613194 — Google Sheets called a poor fit for a general browser MCP.
  - https://www.reddit.com/r/ClaudeCowork/comments/1uqtu2u/what_do_you_actually_use_browser_agents_for/ — shared spreadsheet updated by an agent.
  - **Strength:** 3 sources, 1 strongly measured.
- **Page behaviour:**
  - **Likely:** canvas-rendered text in Docs and Sheets, so snapshots show no words; autosave status; cell editing that needs keyboard input.
- **Needs sign-in:** yes (Google account).

### Compare flights or hotels across booking sites

- **What they do:**
  - Compare flights for a group trip over several date windows and booking sites.
  - Find hotels within a five-minute walk of an address on Booking.com.
  - Compare multi-city flights on Google Flights.
  - Book a restaurant table on OpenTable.
- **Who:** both (measured mostly everyday).
- **Evidence:**
  - https://www.reddit.com/r/AI_Agents/comments/1uhvp85/how_are_you_using_browser_agents/ — group-trip flight comparison across booking sites.
  - https://browser-use.com/showcase — vendor demos: Google Flights, Booking, Vrbo, Expedia, OpenTable.
  - https://arxiv.org/html/2401.13919 — WebVoyager benchmark uses Google Flights, Booking and Google Maps.
  - https://arxiv.org/html/2512.07828 — measured: travel topics shrink over time as users shift to productivity; booking.com is a top site for hospitality workers.
  - https://www.reddit.com/r/LocalLLaMA/comments/1igdnx2/ok_i_admit_it_browser_use_is_insane_using_gemini/ — a local model took 20 minutes to find flights.
  - **Strength:** 5 sources, 2 measured or benchmark.
- **Page behaviour:**
  - **Likely:** airport autocomplete; date-picker widgets; long searches that fill progressively; maps; bot walls on big travel sites.
  - **Source:** remote debugging trips bot detection on flight and hotel sites (47890841).
- **Needs sign-in:** no for search.

### Build a shopping cart from a list and stop before checkout (groceries, Amazon, store pickup)

- **What they do:**
  - Turn recipes into a meal plan and fill a store's grocery-pickup cart on a budget.
  - Build an Instacart cart by lowest unit price.
  - Finish a Home Depot pickup cart.
  - Reach the last step of buying tickets on Ticketmaster.
- **Who:** both (measured mostly everyday).
- **Evidence:**
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — grocery pickup cart from a meal plan.
  - https://browser-use.com/showcase — vendor demos: Instacart, DoorDash, Home Depot, Amazon carts.
  - https://www.reddit.com/r/LocalLLaMA/comments/1igdnx2/ok_i_admit_it_browser_use_is_insane_using_gemini/ — Amazon CAPTCHA solved; Ticketmaster to the final step.
  - https://arxiv.org/html/2512.07828 — measured: goods shopping is 9% of agent queries; amazon.com 3.5%.
  - **Strength:** 4 sources, 1 measured.
- **Page behaviour:**
  - **Likely:** search-as-you-type; add-to-cart side drawers and toasts; store-selector modals; heavy ads; queue pages (Ticketmaster).
- **Needs sign-in:** usually (store account for pickup).

### Look up facts on a reference site (GitHub repo stats, arXiv, Hugging Face, docs)

- **What they do:**
  - Find the number of stars of a GitHub repo (the Browser Use quickstart example).
  - WebVoyager tasks on GitHub, arXiv, Hugging Face, Wolfram Alpha and the Cambridge Dictionary.
  - Read docs while coding.
- **Who:** both; the benchmark tasks are generic.
- **Evidence:**
  - https://raw.githubusercontent.com/browser-use/browser-use/main/README.md — quickstart task is a GitHub star count.
  - https://arxiv.org/html/2401.13919 — 643 tasks on 15 sites; sites needing login or CAPTCHA were left out.
  - https://arxiv.org/html/2512.07828 — measured: github.com is 1.85% of agent queries.
  - **Strength:** 3 sources (2 benchmark or measured); reads like this are the easy case per Web Bench.
- **Page behaviour:**
  - **Likely:** mostly server-rendered; GitHub uses partial page loads; Wolfram Alpha computes after submit.
- **Needs sign-in:** no.

## 2. Sites named most often

Count = independent sources read that name the site as a place agents were used (a measured share is noted where
one exists).

| Site | Sources | Note |
|---|---|---|
| localhost / own app or staging | 12 | the main developer target |
| linkedin.com | 7 | 9.4% of Comet agent queries |
| amazon.com | 6 | 3.5% of Comet agent queries |
| Google Search / Maps / Flights | 5 | maps.google.com 2.2% |
| Email web apps (Gmail) | 4 | 11.2% of Comet agent queries |
| github.com | 4 | 1.85% |
| x.com | 3 | 2.0% |
| youtube.com (incl. Studio, Music) | 3 | 7.0% |
| docs.google.com (Docs, Sheets) | 3 | 12.0%, top site |
| booking.com | 3 | top site for hospitality users |
| reddit.com | 3 | blocked for Claude in Chrome |
| Google Search Console / GA4 | 2 | |
| Cloudflare dashboard | 2 | |
| Instacart / grocery store sites | 2 | |
| Microsoft 365 (OneDrive, Dynamics) | 2 | from issue reports |
| Indeed, Best Buy, Target, Ticketmaster, DigitalOcean, WhatsApp Web, Instagram, Elementor, Datawrapper, Calendly, YouTube Studio | 1 each | |

## 3. What people say goes wrong

- Each snapshot is large, so a job application cost about 120k tokens until the user switched tools — https://www.reddit.com/r/ClaudeCode/comments/1rwxicb/claudecode_automatically_applying_for_jobs/
- A `wait_for` call returned a 20k-token response — https://api.github.com/search/issues?q=repo:microsoft/playwright-mcp+wait+in:title&per_page=30&sort=comments (#1131)
- Navigation returns before the next page is ready, so the model must re-read; a user asked for smart waiting — https://github.com/microsoft/playwright-mcp/issues/1065
- Agents fail to wait until a page refreshes with new information — https://github.com/microsoft/playwright-mcp/issues/150
- `browser_wait_for` silently caps waits at 30 s and waits only for text, not elements — https://api.github.com/search/issues?q=repo:microsoft/playwright-mcp+wait+in:title&per_page=30&sort=comments (#1767, #1117, #389)
- On single-page apps the accessibility tree updates before the screen catches up — https://www.reddit.com/r/ClaudeCode/comments/1rwxicb/claudecode_automatically_applying_for_jobs/
- Hidden-then-visible elements are missing from the snapshot, and an iframe share dialog cannot be entered — https://github.com/microsoft/playwright-mcp/issues/535
- Power Apps and Dynamics 365 snapshots show only iframes — https://github.com/microsoft/playwright-mcp/issues/447
- Iframes, nested payment iframes, dropdowns and scroll containers break Browser Use — https://api.github.com/search/issues?q=repo:browser-use/browser-use+is:issue+(iframe+OR+scroll+OR+%22new+tab%22+OR+dropdown+OR+wait+OR+loading)+in:title&sort=comments&per_page=30
- A tab opened by a click goes unnoticed (Playwright MCP #1089; Browser Use #3657, #5529) — https://api.github.com/repos/microsoft/playwright-mcp/issues?state=all&sort=comments&direction=desc&per_page=60
- Claude in Chrome cannot see popup windows and is blocked on some sites, such as Reddit — https://www.reddit.com/r/ClaudeCode/comments/1y4d8cr/what_skill_or_mcp_are_you_using_for_browser_use/
- A background tab frozen by Chrome hangs fetches while still answering simple evals — https://www.reddit.com/r/ClaudeCode/comments/1y4d8cr/what_skill_or_mcp_are_you_using_for_browser_use/ ; https://api.github.com/repos/ChromeDevTools/chrome-devtools-mcp/issues?state=all&sort=comments&direction=desc&per_page=50 (#775)
- Alert dialogs go undetected, and native device pickers close the session — https://api.github.com/repos/ChromeDevTools/chrome-devtools-mcp/issues?state=all&sort=comments&direction=desc&per_page=50 (#713, #917)
- Fresh Playwright profiles lose logins; 2FA and expiring sessions break unattended runs — https://www.reddit.com/r/mcp/comments/1yf2nwx/best_mcps_to_drive_your_browsers_with/
- Apps behind Google OAuth or Entra cannot be tested without an existing session — https://www.reddit.com/r/ClaudeAI/comments/1mchnnv/did_you_know_that_claude_code_can_use_the_browser/
- Some Google consoles refuse headless windows — https://www.reddit.com/r/ClaudeCode/comments/1y4d8cr/what_skill_or_mcp_are_you_using_for_browser_use/
- Retail search pages block after 10-20 searches — https://www.reddit.com/r/ClaudeCode/comments/1ycdikd/i_need_help_with_agentic_web_scraping/
- Driving a real profile brought CAPTCHAs into the user's own browsing and site blocks — https://hn.algolia.com/api/v1/items/43613194
- In one benchmark, 5 of Chrome's 6 failures were on ad-heavy pages and 1 on a Cloudflare check — https://www.reddit.com/r/mcp/comments/1yb36f7/i_benchmarked_playwright_mcp_chrome_devtools_mcp/
- Proxy, CAPTCHA and login problems cause 14-36% of agent failures on real sites — https://halluminate.ai/blog/benchmark
- Write tasks fail far more than reads (46.6% best vs over 75%) because they take 2.8 times as many steps — https://halluminate.ai/blog/benchmark
- The agent calls a page fine without looking at its screenshot — https://argos-ci.com/blog/coding-agents-ui-verification ; https://www.reddit.com/r/ClaudeAI/comments/1mchnnv/did_you_know_that_claude_code_can_use_the_browser/
- Failed clicks, scrolls and dropdown picks are reported as successes — https://api.github.com/search/issues?q=repo:browser-use/browser-use+is:issue+(iframe+OR+scroll+OR+%22new+tab%22+OR+dropdown+OR+wait+OR+loading)+in:title&sort=comments&per_page=30 (#5438, #5361)
- A guessed `input[type=email]` selector missed Google's sign-in field, which is `type=text` — https://www.reddit.com/r/ClaudeCode/comments/1y4d8cr/what_skill_or_mcp_are_you_using_for_browser_use/
- Text entry failed on google.com, and the agent typed the query into the URL instead — https://hn.algolia.com/api/v1/items/43613194
- 13.8% of prompts in one production log hit a malformed `browser_evaluate` call — https://github.com/microsoft/playwright-mcp/issues/1596
- Long workflows lose state, and one bad step compounds — https://www.reddit.com/r/LocalLLaMA/comments/1uh0uz7/whats_the_latest_on_agent_browser_use/
- Logins plus 3 or more steps break screenshot-driven agents — https://www.reddit.com/r/AI_Agents/comments/1slc8rj/tested_6_browser_use_agents_for_realworld_tasks/
- Agent-run functional tests are slow, costly and hard to trust; data setup and teardown also break — https://www.reddit.com/r/AI_Agents/comments/1p9wcp6/use_cases_for_browser_agents/
- `evaluate_script` reading `textContent` exposes prompt injection hidden in display:none text — https://hn.algolia.com/api/v1/items/47390817
- Connecting to a Chrome with about 2,000 tabs hangs or crashes it — https://api.github.com/repos/ChromeDevTools/chrome-devtools-mcp/issues?state=all&sort=comments&direction=desc&per_page=50 (#1921)

## 4. Sources read

Content pages:

- https://www.reddit.com/r/softwaretesting/comments/1qwrtbq/how_are_you_using_playwright_mcp_in_your/ — QA teams on Playwright MCP
- https://www.reddit.com/r/mcp/comments/1yf2nwx/best_mcps_to_drive_your_browsers_with/ — browser MCP tier list, auth discussion
- https://www.reddit.com/r/ClaudeCode/comments/1y4d8cr/what_skill_or_mcp_are_you_using_for_browser_use/ — which browser tool for which job
- https://www.reddit.com/r/AI_Agents/comments/1p9wcp6/use_cases_for_browser_agents/ — UI testing demand, testing caveats
- https://www.reddit.com/r/AI_Agents/comments/1uhvp85/how_are_you_using_browser_agents/ — workflows: WhatsApp, Reddit, flights, reports
- https://www.reddit.com/r/ClaudeCowork/comments/1uqtu2u/what_do_you_actually_use_browser_agents_for/ — day-to-day uses
- https://www.reddit.com/r/ClaudeCode/comments/1rwxicb/claudecode_automatically_applying_for_jobs/ — automated job applications
- https://www.reddit.com/r/ClaudeCode/comments/1wyjvqj/using_claude_code_to_automate_job_applications/ — LinkedIn and Indeed applications
- https://www.reddit.com/r/ClaudeCode/comments/1ycdikd/i_need_help_with_agentic_web_scraping/ — competitor price monitoring
- https://www.reddit.com/r/mcp/comments/1m7w31f/web_scraping_with_claude/ — scraping via MCP
- https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — 40+ comments on Claude in Chrome uses
- https://www.reddit.com/r/ClaudeAI/comments/1mchnnv/did_you_know_that_claude_code_can_use_the_browser/ — self-QA on localhost
- https://www.reddit.com/r/ClaudeAI/comments/1o9afej/claude_code_playwright_mcp_real_browser_testing/ — onboarding flow test
- https://www.reddit.com/r/ClaudeAI/comments/1t4etkj/i_built_a_claude_code_skill_that_automates/ — LinkedIn comment publishing
- https://www.reddit.com/r/LocalLLaMA/comments/1igdnx2/ok_i_admit_it_browser_use_is_insane_using_gemini/ — Browser Use on Amazon, Ticketmaster, email
- https://www.reddit.com/r/LocalLLaMA/comments/1uh0uz7/whats_the_latest_on_agent_browser_use/ — long workflows
- https://www.reddit.com/r/AI_Agents/comments/1slc8rj/tested_6_browser_use_agents_for_realworld_tasks/ — six agents on daily tasks
- https://www.reddit.com/r/mcp/comments/1yb36f7/i_benchmarked_playwright_mcp_chrome_devtools_mcp/ — driver benchmark, ad-heavy failures
- https://www.reddit.com/r/selfhosted/comments/1jf5cip/solution_for_automatically_downloading_utility_bills/ — bill downloads
- https://hn.algolia.com/api/v1/items/43613194 — HN, Show HN: Browser MCP (217 comments)
- https://hn.algolia.com/api/v1/items/47390817 — HN, Chrome DevTools MCP (234 comments)
- https://hn.algolia.com/api/v1/items/47890841 — HN, Show HN: Browser Harness
- https://hn.algolia.com/api/v1/items/45030760 — HN, Claude for Chrome (406 comments)
- https://developer.chrome.com/blog/chrome-devtools-mcp — Chrome DevTools for agents docs
- https://addyosmani.com/blog/devtools-mcp/ — Chrome DevTools MCP use cases
- https://www.ahmedelywa.com/blog/claude-code-workflows-part-1-visual-debugging — screenshot workflow on a headless server
- https://argos-ci.com/blog/coding-agents-ui-verification — which coding agents check UI in a browser
- https://simonwillison.net/tags/playwright/ — agentic manual testing, video demos, scraping
- https://www.beri.net/article/browserbase-vs-playwright-vs-claude-computer-use-vendor-portal-automation — vendor portal automation trade-offs
- https://research.contrary.com/company/browserbase — Browserbase sessions and customer uses
- https://raw.githubusercontent.com/browser-use/browser-use/main/README.md — Browser Use README
- https://browser-use.com/showcase — 81 vendor example tasks with sites
- https://arxiv.org/html/2512.07828 — Perplexity Comet agent usage study (measured)
- https://halluminate.ai/blog/benchmark — Web Bench task mix and failures (measured)
- https://arxiv.org/abs/2401.13919 — WebVoyager abstract
- https://arxiv.org/html/2401.13919 — WebVoyager site list
- https://huggingface.co/datasets/osunlp/Online-Mind2Web — Online-Mind2Web dataset card
- https://marklongden.com/benchmarks/agent-browsers — agent browser benchmark summary
- https://github.com/microsoft/playwright-mcp/issues/1065 — auto-wait after navigation request
- https://github.com/microsoft/playwright-mcp/issues/535 — OneDrive iframe flow
- https://github.com/microsoft/playwright-mcp/issues/1596 — production tool-call log
- https://github.com/microsoft/playwright-mcp/issues/150 — wait for refresh request
- https://api.github.com/repos/microsoft/playwright-mcp/issues?state=all&sort=comments&direction=desc&per_page=60 — most-discussed Playwright MCP issues
- https://api.github.com/search/issues?q=repo:microsoft/playwright-mcp+wait+in:title&per_page=30&sort=comments — Playwright MCP wait issues
- https://api.github.com/repos/ChromeDevTools/chrome-devtools-mcp/issues?state=all&sort=comments&direction=desc&per_page=50 — most-discussed DevTools MCP issues
- https://api.github.com/search/issues?q=repo:browser-use/browser-use+is:issue+(iframe+OR+scroll+OR+%22new+tab%22+OR+dropdown+OR+wait+OR+loading)+in:title&sort=comments&per_page=30 — Browser Use interaction issues
- https://api.github.com/repos/browserbase/stagehand/issues?state=all&sort=comments&direction=desc&per_page=40 — returned nothing usable
- https://api.npmjs.org/downloads/point/last-month/ — npm monthly downloads per package (queried one by one)

Search pages:

- https://www.google.com/search?q=reddit+playwright+mcp+what+do+you+use+it+for
- https://www.google.com/search?q=%22What+skill+or+MCP+are+you+using+for+browser+use%22+reddit+ClaudeCode
- https://www.google.com/search?q=reddit+%22browser+agent%22+what+are+you+actually+using+it+for+use+cases
- https://www.google.com/search?q=study+browser+agent+usage+data+share+of+tasks+categories+Comet+OR+Browserbase+OR+%22browser+use%22+percent
- https://www.google.com/search?q=arxiv+%22The+Adoption+and+Usage+of+AI+Agents%3A+Early+Evidence+from+Perplexity%22
- https://www.google.com/search?q=%22Claude+in+Chrome%22+OR+%22computer+use%22+most+common+tasks+anthropic+report+browser+usage+share
- https://www.google.com/search?q=%22playwright+mcp%22+OR+%22chrome+devtools+mcp%22+%22claude+code%22+my+workflow+blog+verify+UI+changes+screenshot
- https://www.google.com/search?q=reddit+claude+code+playwright+apply+to+jobs+automatically+greenhouse+workday+lever
- https://www.google.com/search?q=reddit+r%2Fwebscraping+AI+agent+browser+MCP+scraping+claude+code+infinite+scroll+login
- https://www.google.com/search?q=Browserbase+million+browser+sessions+customers+use+cases+announcement
- https://www.google.com/search?q=%22What+are+the+best+real-world+uses+for+the+Claude+Browser%22+reddit
- https://www.google.com/search?q=reddit+LocalLLaMA+browser-use+local+model+what+tasks+works+fails
- https://www.google.com/search?q=reddit+claude+code+browser+automate+posting+linkedin+OR+%22x.com%22+OR+twitter+posts+playwright+OR+%22claude+in+chrome%22
- https://www.google.com/search?q=reddit+browser+agent+download+invoices+from+vendor+portals+every+month+claude+OR+playwright+OR+%22browser+use%22
- https://www.google.com/search?q=reddit+%22Tested+6+browser+use+agents+for+real-world+tasks%22
- https://hn.algolia.com/api/v1/search?query=browser%20mcp&tags=story&hitsPerPage=30
- https://hn.algolia.com/api/v1/search?query=browser%20agent&tags=story&hitsPerPage=30
- https://hn.algolia.com/api/v1/search?query=chrome%20devtools%20mcp&tags=story&hitsPerPage=10
- https://hn.algolia.com/api/v1/search?query=playwright%20mcp&tags=story&hitsPerPage=10
- https://hn.algolia.com/api/v1/search?query=claude%20for%20chrome&tags=story&hitsPerPage=8
