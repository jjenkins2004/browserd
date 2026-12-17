# Categories of browser-agent use

Compiled 2026-12-14 from the three research reports in `research/` (tech.md: developers and power users; everyday.md:
consumer browser agents; benchmarks.md: benchmark task mixes and usage data) and from the author's own browserd use
(`research/own-use.md`). Each category is a kind of specific action, not a broad topic. "Flows" is how many runs the
category gets, 178 in all: weighted by the measured usage data (chiefly the Perplexity Comet study of agent queries,
HUMAN Security's agent traffic and Web Bench's task mix), by how many independent sources name it, and by the author's
own use: the categories with an "own use" share hold 94 of the flows, and the 53 flows marked `"who": "author"` are
modelled on the author's own kinds of task. Three LinkedIn flows (job-search-13, lead-research-09, social-read-draft-09)
were added on 2026-12-17, once the test account existed; the flows column and the counts above keep their
2026-12-14 values.

Measured anchors: Comet agent queries split productivity 36%, learning 21%, media 16%, shopping 10%, jobs 7%,
travel 7%; top sites docs.google.com 12%, email 11%, linkedin.com 9%, youtube.com 7%, amazon.com 3.5%. Agent
traffic is 84% product and search pages and 1.5% checkout; Web Bench's live-site tasks are 64% read-only. The
author's own steps: job listing collection 38%, research and lookups 14%, job applications 10%, store listings 8%,
lead finding 7%, social 6%, email 6%.

Every flow stops before anything that buys, books, submits a real application or form to a third party, or posts
publicly. Signed-in flows act only inside the study's own test accounts (Google, Microsoft, GitHub, Slack, Notion,
Reddit, Amazon, LinkedIn).

| # | slug | category | evidence | own use | flows |
|---|---|---|---|---|---|
| 1 | job-search | Search job boards with filters and collect postings into a list | tech 7 sources; everyday 6 (Comet jobs 7.1%, LinkedIn 9.4% of queries); benchmarks 6 | 37.9% | 12 |
| 2 | job-apply | Fill an applicant-tracking form (Greenhouse, Lever, Ashby, Workday) and stop before submit | same sources as job-search | 10.2% | 9 |
| 3 | research-lookup | Look up facts across reference pages and summarize (docs, Wikipedia, arXiv, GitHub, government data, news) | benchmarks 8+ sources, 3 measured (Comet research 7.9%); Web Bench reads 64%; tech 3 | 14.1% | 15 |
| 4 | email | Triage webmail: search, read, label, archive, draft; send only to the test account itself | Comet email 11.2% (Gmail 70% of it); everyday 7 + 6; benchmarks 6, 2 measured; tech 4 | 6.0% | 10 |
| 5 | docs-sheets | Write and edit Google Docs, Sheets, Slides, Forms and Word or Excel online | Comet docs.google.com 12.0%, document editing 7.8%; everyday 6; benchmarks 5; tech 3 | | 10 |
| 6 | lead-research | Find businesses or companies and collect their details and contacts into a list | tech 4 (1 measured); benchmarks "collect data from many sites" 4 | 7.1% | 8 |
| 7 | social-read-draft | Search and read social threads and feeds, draft a reply without posting | Comet social 6.7%; tech 5; everyday 5 | 6.2% | 8 |
| 8 | web-app-records | Enter and update records and settings in web apps (Notion databases, Slack, GitHub issues and projects) | tech "no-API data entry" 4; benchmarks enterprise records 4, post or edit content 6 | | 8 |
| 9 | price-compare | Compare one product's price across retailers and look for a coupon | everyday 8 (2 measured, Amazon 43% of goods queries); tech 5; benchmarks 5 | | 8 |
| 10 | shop-filter | Search one retailer with filters and add the matches to a cart or wish list, stopping before checkout | benchmarks 7+, 3 measured (84% of agent traffic is product and search pages); everyday 6 | | 8 |
| 11 | travel-search | Search flights and hotels for given dates and compare, never booking | everyday 8; benchmarks 8 + 6, 3 measured each (travel leads agent spend); tech 5 | | 9 |
| 12 | app-qa | Check a web app's pages at desktop and phone widths and click through its flows (public demo apps standing in for one's own) | tech 8 sources + a log of 137,765 Playwright MCP calls; benchmarks 3 | 4.6% | 7 |
| 13 | coursework | Use course and learning sites: find what is due, read a module, do practice exercises | Comet courses 12.9%, the largest subtopic; everyday 5 (2 measured); benchmarks 3 | 2.0% | 7 |
| 14 | maps-places | Find places and routes on maps and check restaurant availability, never booking | everyday 4 + 6; benchmarks 5 + 7 | | 7 |
| 15 | listings-filter | Search listings with exact filters: homes, used cars, tickets, events, phone or insurance plans | benchmarks 5; everyday comparison sites 4; tech "watch a page" 4 | | 7 |
| 16 | dashboards | Read a dashboard or data page and report on it (repo insights, quotes and watchlists, status and stats pages) | tech 4 | 3.0% | 6 |
| 17 | catalog-to-draft | Read product pages on marketplaces and suppliers and draft listing copy into a doc or sheet | everyday marketplaces 6; benchmarks product search 7+ | 7.7% | 6 |
| 18 | summarize-media | Search YouTube and summarize a video's page, a long article or a podcast page | Comet media 15.8%, youtube.com 7.0%; everyday 5; benchmarks 5, 2 measured | | 6 |
| 19 | long-forms | Fill a long multi-step form from given details and stop before the final submit | everyday 7; tech 5; benchmarks 5 | | 6 |
| 20 | account-chores | Change account settings and profiles, and download statements or data exports, in the test accounts | benchmarks 4 (3 measured) + downloads 4; tech downloads 5; everyday 5 | 1.0% | 6 |
| 21 | collect-rows | Pull rows from paginated or infinite-scroll pages into CSV | tech 6 | | 6 |
| 22 | grocery-cart | Fill a grocery cart from a list or recipe, stopping before checkout | everyday 12 sources (the chore people report most); benchmarks 7, 2 measured | | 5 |
| 23 | calendar | Add, move and check events in Google or Outlook Calendar | everyday 6; benchmarks 5 | | 4 |

Left out: browser games (3–5 sources, little value for the wait study), mapping a site's hidden API and cloud
consoles (developer niches, folded into app-qa and account-chores), playlists on streaming services (no test account),
and restaurant or travel booking and checkout themselves (never done; their searches are in maps-places,
travel-search, shop-filter and grocery-cart).
