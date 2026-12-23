# What benchmarks and usage data say people have browser agents do

Research for the wait study, 2026-12-14. Sources: the task and site lists of 16 web-agent benchmarks, and the
published usage data I could find (Perplexity's Comet field study, HUMAN Security's agent-traffic reports, the a16z
agent-shopping study, Menlo Ventures' consumer survey, OpenAI's ChatGPT usage study, Anthropic's agent-autonomy
study, Cloudflare Radar, an MCP-tool census), plus a few user threads for color and failures. About 50 pages read.

"Measured" below means counts from logs, telemetry, a survey or a benchmark's own task list. "Anecdote" means user
posts or vendor examples. Where a page behaviour comes from general knowledge of the site rather than a source, it
says "(known)".

## 0. The numbers behind the categories

### Benchmark task mixes

| benchmark | size | split by site or kind |
|---|---|---|
| WebArena | 812 tasks, 241 templates, 6 self-hosted sites | shopping 187, shopping admin (Magento CMS) 182, GitLab 180, map (OpenStreetMap) 109, Reddit clone 106, multi-site 48. Kinds: information seeking, site navigation, content and configuration |
| VisualWebArena | 910 tasks | shopping 466, classifieds (Craigslist-like) 234, Reddit clone 210; 229 (25.2%) take an image as input |
| Mind2Web | 2,350 tasks, 137 sites, 31 domains | 5 top domains: travel, shopping, service, entertainment, info; sites picked by US SimilarWeb rank |
| Online-Mind2Web | 300 tasks, 136 sites | 83 easy, 143 medium, 74 hard; 12 domains (shopping, food, housing, finance, health, travel, entertainment, tech, education, government, jobs, other) |
| WebVoyager | 643 tasks, 15 sites, 40-45 each | Allrecipes, Amazon, Apple, ArXiv, BBC News, Booking, Cambridge Dictionary, Coursera, ESPN, GitHub, Google Flights, Google Map, Google Search, Huggingface, Wolfram Alpha; sites needing login or CAPTCHA left out |
| WebLINX | 2,337 demos, 155 sites, 8 categories, 50 subcategories | largest subcategories by demos: transport booking 757, chatbot 408, email 135, news articles 124, encyclopedia 97, clothing 93, delivery 91, online shopping 87, restaurant 77 |
| AssistantBench | 214 tasks | time-consuming lookups from real users and domain experts (e.g. gyms near a place and their class times, real-estate monitoring); sites needing login filtered out |
| BrowseComp | 1,266 questions | topics: TV and movies 205, other 197, science and tech 173, art 127, history 125, sports 123, music 116, video games 71, geography 70, politics 59 |
| Mind2Web 2 | 130 tasks | long-horizon agentic search with cited answers |
| WebGames | 50+ challenges | basic interaction, advanced input (drag, hover, keys), cognition and memory, workflow automation, real-time games; includes "Popup Chaos" and "Nested Frames" |
| WorkArena | 33 tasks, 19,912 instances on ServiceNow | list filter/sort 12, service catalog 9, forms 5, dashboards 4, menus 2, knowledge base 1 |
| REAL (agi.inc) | 112 tasks on 11 clones | Amazon, DoorDash, United, Airbnb, Google Calendar, Gmail, OpenTable, LinkedIn, Uber, Upwork, Zillow clones; retrieval plus state-changing tasks |
| Westworld (Halluminate) | 100 tasks on 5 simulators | 2 travel (flight search and booking, hotel search), 3 e-commerce checkout |
| Web Bench (Halluminate) | 2,454 tasks, 452 live sites | READ 1,580 (64.4%), CREATE 512 (20.9%), UPDATE 173 (7.1%), DELETE 149 (6.1%), FILE (download) 40 (1.5%). Sites: news 89, education 66, e-commerce 52, entertainment 44, government 37, travel 29, health 27, food 22, tech 18, social 17, arts 15, business 9, real estate 8, fashion 5, finance 4, jobs 3, other 3 |
| WebTailBench (Microsoft) | 609 tasks | activities 80, ticketing 57, comparison shopping 57, shopping 56, compositional 55, hotels 52, restaurants 52, flights 51, shopping lists 51, jobs 50, real estate 48 |
| BrowserArena | 109 user-submitted tasks from 98 people | live arena; examples: last train on Trainline, compare flight prices for two routes |

### Usage data

- **Perplexity Comet agent** (100,000 agent users' queries, Jul-Oct 2025): productivity 36.2%, learning 20.8%,
  media 15.8%, shopping 10.0%, job and career 7.1%, travel 6.7%. Top subtopics: courses 12.9%, goods shopping 8.9%,
  research 7.9%, document and form editing 7.8%, account management 7.4%, social media 6.7%, email 5.7%. Top
  sites: docs.google.com 12.0%, email 11.2%, linkedin.com 9.4%, youtube.com 7.0%, amazon.com 3.5%. Personal 55%,
  professional 30%, education 16%.
- **HUMAN Security agent traffic** (Nov 2026, requests from Muse, ChatGPT Agent, Grok, Comet and others):
  e-commerce 56%, media 25%, travel 16%, SaaS 1%. Product and search pages 84% of requests, content engagement 7%,
  account management 3.2%, login 2.5%, checkout and payment 1.5%.
- **a16z with The Prompting Company** (11,307 agent shopping runs, Oct-Nov 2026, plus card-panel spend): travel is
  the largest share of agent spend so far; Expedia and Booking.com top merchants, American #4, United #6.
- **Menlo Ventures consumer survey** (2026): 41% of AI users tried an agent, 24% use one regularly, 32% let AI act
  without final sign-off; access granted to email 36%, browser 33%, messaging 31%, cloud storage 29%, calendar 27%.
- **OpenAI, How People Use ChatGPT** (1.5M conversations): asking 49%, doing 40%, expressing 11%; about 30% work.
  Chat, not browser agents, but it sets the baseline that most use is seeking information and guidance.
- **Anthropic agent autonomy study** (~1M API tool calls): software engineering ~50% of agentic tool calls; 0.8% of
  actions irreversible; restaurant reservations cited as a low-autonomy example.
- **MCP tool census** (177,436 tools): action tools went from 27% to 65% of downloads, driven by browser and
  computer-use tools such as Playwright.

### Where benchmarks and usage disagree

- **Logged-in productivity is the biggest real use and nearly absent from benchmarks.** Google Docs plus email are
  23% of Comet agent queries; LinkedIn 9.4%. Benchmarks avoid login (WebVoyager, AssistantBench drop such sites) or
  use clones (REAL's Gmail and Calendar, WebArena's GitLab).
- **Coursework is the single largest subtopic (12.9%) and no benchmark covers an LMS.**
- **Shopping is over-weighted against Comet** (WebArena 45% shop plus shop admin, VisualWebArena 51%, WebTailBench
  27%, against Comet's 10%), but **under-weighted against agent traffic** (HUMAN: 56% of requests). The answer
  depends on the agent: browser assistants do productivity, consumer shopping agents do shopping.
- **Benchmarks test buying; agents mostly browse.** 84% of agent requests hit product and search pages, 1.5% hit
  checkout. Web Bench is 64% read-only.
- **Travel is heavy in benchmarks** (WebLINX transport 757 demos, a fifth of WebVoyager, 103 WebTailBench flight and
  hotel tasks) and only 6.7% of Comet queries, but it leads agent spend (a16z) and is 16-19% of agent traffic.
- **Media, social and games are 15.8% of Comet use** (YouTube, Instagram, X, chess.com, Spotify) and appear in
  benchmarks only as a Reddit clone.
- **Benchmarks are US-centric**; Comet's top sites include naukri.com, irctc.co.in, makemytrip.com, flipkart.com and
  ozon.ru.
- **BrowseComp-style puzzle hunts** (TV trivia, history) do not resemble any measured use; Comet's research tasks
  are summarizing and filtering.

## 1. Candidate categories

### Edit or fill a Google Doc, Sheet, Slide or Form

- **What they do:** draft or edit a document in Google Docs; fill a spreadsheet with new rows or check columns
  against websites (Google Sheets, Excel online); build a slide deck from research; fill a CSV template on another
  site from a 400-row sheet; fill out a Google Form.
- **Who:** both; students and knowledge workers most.
- **Evidence:**
  - https://arxiv.org/html/2512.07828 — docs.google.com is the #1 Comet agent site (12.0%); document editing 7.8%,
    spreadsheet editing 4.0% of queries; Docs 66.6% of document editing.
  - https://openai.com/index/introducing-chatgpt-agent/ — launch examples: update spreadsheets keeping formatting,
    analyze competitors and make a slide deck.
  - https://openai.com/index/introducing-operator/ — Operator struggles with slideshows and calendars.
  - https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/ — users
    cross-list inventory from a spreadsheet, check a 50-row Excel sheet of company emails.
  - https://arxiv.org/html/2402.05930 — WebLINX has spreadsheet (27) and presentation (32) demos.
  - Strength: 5 sources, 1 measured at scale (Comet logs); strong.
- **Page behaviour:** canvas-rendered editors (Docs and Sheets draw text in a canvas, so the DOM does not show typed
  text) (known); autosave with "Saving..." status after each edit (known); formula recalculation; slide editors
  curl quotes and auto-format as you type (known).
- **Needs sign-in:** yes, Google or Microsoft account.

### Triage an email inbox: search, label, unsubscribe, delete, draft replies

- **What they do:** clean up a Gmail inbox, unsubscribe from promotional senders, block senders; search mail from
  one person; draft replies; check a calendar for conflicts and draft emails asking to move meetings.
- **Who:** both.
- **Evidence:**
  - https://arxiv.org/html/2512.07828 — email is 11.2% of Comet agent queries; email management 5.7%; Gmail 69.9%,
    Outlook 13.7% of it; example query is unsubscribing from promotional email.
  - https://www.anthropic.com/news/claude-for-chrome — Anthropic staff used it to draft email responses; a
    prompt-injection email got Claude to delete mail.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — inbox
    cleanup and unsubscribing are among the first things users try.
  - https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — agent mis-clicked
    "report spam" and "unsubscribe" while labeling Gmail.
  - https://github.com/agi-inc/agisdk — REAL includes a Gmail clone ("compose an email").
  - https://menlovc.com/perspective/2026-the-state-of-consumer-ai/ — 36% of AI users gave an agent email access.
  - Strength: 6 sources, 2 measured (Comet logs, Menlo survey); strong.
- **Page behaviour:** single-page app; list rows change in place after archive/delete with an undo snackbar (known);
  infinite or paged list; actions confirm asynchronously; email bodies are untrusted text (prompt injection).
- **Needs sign-in:** yes, Gmail or Outlook.

### Search and filter products on one retailer, then summarize the options

- **What they do:** find a product under a price on Amazon with filters and sort; summarize reviews and specs;
  find mugs of a specific look across stores; check Nintendo Switch 2 stock; compare two named products.
- **Who:** everyday people mostly.
- **Evidence:**
  - https://arxiv.org/html/2512.07828 — shopping 10% of Comet queries; search/filter products 6.4% and summarize
    product info 5.2% are top-10 tasks; Amazon 43.2% of goods shopping, then Flipkart, Shopify admin, Alibaba, Ozon.
  - https://www.humansecurity.com/learn/blog/november-2026-agentic-traffic/ — e-commerce 56% of agent traffic;
    product and search pages 84% of requests.
  - https://a16z.com/welcome-to-the-b2a-economy-how-agents-buy/ — when browsing, Muse opens about three product
    pages; agents pick the better return policy 86% of the time.
  - https://arxiv.org/html/2504.01382 — Online-Mind2Web judges "cheapest", "highest-rated" etc. by whether the sort
    and price filters were actually applied.
  - https://arxiv.org/html/2307.13854, https://arxiv.org/html/2401.13649, https://arxiv.org/html/2401.13919 —
    WebArena (187), VisualWebArena (466) and WebVoyager (Amazon, Apple) shopping tasks.
  - https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/ — "X that
    looks similar to Y" product hunts; stock checks taking 15 minutes.
  - Strength: 7+ sources, 3 measured (Comet, HUMAN, a16z); strong.
- **Page behaviour:** search-as-you-type suggestion dropdowns (known); facet filters that re-query results by XHR
  without navigation, often with a spinner overlay (known); sponsored tiles and heavy ads; lazy-loaded images and
  infinite scroll or "load more"; bot walls on big retailers.
- **Needs sign-in:** no.

### Compare one product's price across 2-3 retailers

- **What they do:** choose between a cheaper marketplace seller and an authorized dealer for a speaker; pick the
  retailer with the better return policy at the same price; compare car-insurance quotes from an aggregator; compare flight prices for two routes.
- **Who:** everyday people.
- **Evidence:**
  - https://huggingface.co/datasets/microsoft/WebTailBench — 57 comparison-shopping tasks across sites.
  - https://a16z.com/welcome-to-the-b2a-economy-how-agents-buy/ — 275 real-store comparisons; agents picked the
    trusted seller 72% of the time; Muse links Walmart in 26% and Best Buy in 22% of answers.
  - https://halluminate.ai/blog/westworld — "compare two products" is a template drawn from production queries.
  - https://arxiv.org/html/2510.02418 — user-submitted task comparing flight prices for two destinations.
  - https://www.reddit.com/r/ChatGPT/comments/1m9bv7d/i_tested_openais_20month_agent_so_you_dont_have/ — insurance
    quotes took ages and returned two quotes.
  - Strength: 5 sources, 1 measured (a16z runs); moderate.
- **Page behaviour:** several tabs or sequential navigations; each retailer's own search and filter behaviour; price
  shown only after selecting a variant (known); bot blocking differs per retailer.
- **Needs sign-in:** no.

### Fill a cart from a list and check out (groceries, a single item)

- **What they do:** turn a weekly meal plan into an H-E-B or grocery-pickup cart within a budget; restock groceries
  on Instacart; buy AirPods with a given card and delivery date; order dinner on DoorDash; buy a vase with the
  default address.
- **Who:** everyday people.
- **Evidence:**
  - https://openai.com/index/introducing-operator/ — Instacart restocking, Etsy mug order; partners DoorDash,
    Instacart, OpenTable, Priceline, StubHub, Thumbtack, Uber.
  - https://www.reddit.com/r/perplexity_ai/comments/1lzck0g/best_thing_you_can_do_with_comet/ — scheduled meal plan
    whose ingredients Comet adds to an H-E-B cart.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — recipes to
    meal plan to grocery-pickup cart with a budget.
  - https://huggingface.co/datasets/microsoft/WebTailBench — 51 shopping-list tasks (add several items to cart).
  - https://halluminate.ai/blog/westworld — three checkout simulators: delivery instructions, saved card, delivery
    date.
  - https://a16z.com/welcome-to-the-b2a-economy-how-agents-buy/ — agents reached the end of checkout in 81% of runs
    on guest-checkout stores; every login-required run stopped early.
  - https://www.humansecurity.com/learn/blog/november-2026-agentic-traffic/ — checkout and payment are 1.5% of agent
    requests.
  - Strength: 7 sources, 2 measured; strong for intent, thin for completed checkouts.
- **Page behaviour:** add-to-cart updates a mini-cart badge or drawer without navigation (known); quantity steppers;
  address autocomplete; delivery-slot pickers; payment fields in third-party iframes (known); multi-step checkout
  with server validation between steps.
- **Needs sign-in:** usually (Instacart, Amazon, store loyalty accounts); some stores allow guest checkout.

### Search flights with dates and constraints

- **What they do:** cheapest nonstop one-way on a date (Google Flights); a flight with a 45-lb bag allowance; round
  trip for two adults and a child in premium economy; read the price graph for the next two months; the last
  train today on Trainline.
- **Who:** both.
- **Evidence:**
  - https://arxiv.org/html/2401.13919 — 42 Google Flights tasks; the text-only agent scored 7.1% there, failing on
    calendar widgets; a screenshot agent picked the wrong month's day.
  - https://arxiv.org/html/2512.07828 — flights and transportation 2.7% of queries: Skyscanner 35.6%, Google Maps,
    MakeMyTrip, IRCTC, Expedia.
  - https://arxiv.org/html/2402.05930 — transport booking is WebLINX's largest subcategory (757 demos).
  - https://huggingface.co/datasets/microsoft/WebTailBench — 51 flight tasks; notes Online-Mind2Web has only 3.
  - https://halluminate.ai/blog/westworld — flight simulator with multi-leg routes and fare classes.
  - https://a16z.com/welcome-to-the-b2a-economy-how-agents-buy/ — travel leads agent spend; airlines rank #4 and #6.
  - https://arxiv.org/html/2510.02418 — Trainline and flight-comparison tasks from real users.
  - https://www.reddit.com/r/ChatGPT/comments/1m9bv7d/i_tested_openais_20month_agent_so_you_dont_have/ — users
    report both blocked booking sites and successful flight bookings.
  - Strength: 8 sources, 3 measured; strong.
- **Page behaviour:** airport autocomplete dropdowns; calendar date pickers; long server work after search
  (results fill in progressively while prices load) (known); price graphs; results re-sort in place.
- **Needs sign-in:** no to search; usually yes to book.

### Find and book lodging for given dates and guests

- **What they do:** cheapest room for three nights in Jakarta for two adults (Booking.com); hotel in Rio for 3
  adults over set dates; reserve an Airbnb; cheap cruise deals.
- **Who:** everyday people.
- **Evidence:**
  - https://arxiv.org/html/2401.13919 — 44 Booking tasks; text-only agent 2.3%, the worst site, because of
    calendars and complex widgets.
  - https://arxiv.org/html/2512.07828 — lodging 1.8% of queries; Booking.com 54.9%, Airbnb 19.5%, Expedia, Agoda.
  - https://a16z.com/welcome-to-the-b2a-economy-how-agents-buy/ — Expedia and Booking.com are the top two merchants
    by agent spend.
  - https://huggingface.co/datasets/microsoft/WebTailBench, https://halluminate.ai/blog/westworld,
    https://github.com/agi-inc/agisdk — 52 hotel tasks; a hotel simulator; an Airbnb clone.
  - https://openai.com/index/introducing-operator/ — custom instructions per site, e.g. on Booking.com.
  - Strength: 6 sources, 3 measured; strong.
- **Page behaviour:** date-range picker and guest-count popover (known); results with map and list that refresh on
  filter or map move; sign-in and cookie pop-ups; property pages open in a new tab on Booking.com (known).
- **Needs sign-in:** no to search; often to book.

### Plan a route or find places on Google Maps

- **What they do:** day-trip itinerary on Google Maps; restaurants near a place; a dinner spot roughly equidistant
  for friends; gyms nearby with morning classes; travel time between two places.
- **Who:** everyday people.
- **Evidence:**
  - https://arxiv.org/html/2512.07828 — maps.google.com is 2.2% of all queries, 85.2% of trip itineraries and 54.7%
    of restaurant queries.
  - https://arxiv.org/html/2401.13919 — 41 Google Map tasks.
  - https://arxiv.org/html/2407.15711 — AssistantBench's sample task uses a map to find gyms, then each gym's site.
  - https://arxiv.org/html/2307.13854 — WebArena map site, 109 tasks.
  - https://www.browserbase.com/blog/what-can-i-use-browserbase-for — equidistant dinner spot then OpenTable booking.
  - Strength: 5 sources, 1 measured; moderate to strong.
- **Page behaviour:** WebGL map canvas with no DOM for places on the map (known); side panel list updates after pan
  or search without navigation; URL changes with each view (known); directions computed after a delay.
- **Needs sign-in:** no.

### Reserve a restaurant table

- **What they do:** book a table for a party size and time on OpenTable; find highly rated Mexican places that
  deliver; book a restaurant after picking it on Maps.
- **Who:** everyday people.
- **Evidence:**
  - https://huggingface.co/datasets/microsoft/WebTailBench — 52 restaurant tasks.
  - https://arxiv.org/html/2402.05930 — 77 restaurant-booking demos.
  - https://github.com/agi-inc/agisdk — OpenTable clone.
  - https://openai.com/index/introducing-operator/ — OpenTable is a launch partner.
  - https://www.anthropic.com/research/measuring-agent-autonomy — restaurant reservations named as a small,
    well-scoped API agent task.
  - https://arxiv.org/html/2512.07828 — restaurants only 0.4% of Comet queries (Maps 54.7%, OpenTable 6.5%).
  - Google results for r/perplexity_ai (see sources) — booking a table "2x slower" than doing it yourself.
  - Strength: 7 sources, 2 measured; strong in benchmarks, small in Comet usage.
- **Page behaviour:** time-slot buttons loaded by XHR after picking date and party size (known); confirmation modal;
  slots can vanish between read and click.
- **Needs sign-in:** to confirm, usually an OpenTable account or phone and email.

### Search jobs and apply, or act on LinkedIn

- **What they do:** list jobs posted in the last 48 hours matching titles and pay; pull job descriptions from
  LinkedIn and compare them to a resume; accept connections and message contacts; update a LinkedIn profile; apply
  on job boards (Naukri, ZipRecruiter, Indeed, Dice).
- **Who:** both; heavy among job seekers and sales/marketing.
- **Evidence:**
  - https://arxiv.org/html/2512.07828 — linkedin.com is #3 site (9.4%); job and career 7.1%; LinkedIn is 92.5% of
    professional networking and 60.2% of job search and application.
  - https://huggingface.co/datasets/microsoft/WebTailBench — 50 job tasks.
  - https://github.com/agi-inc/agisdk — LinkedIn and Upwork clones ("accept a connection").
  - https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/ — scheduled
    job searches taking 10-15 minutes; LinkedIn job descriptions vs resume.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — profile
    rewrite; LinkedIn needed the browser because pages are client-side rendered.
  - https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — LinkedIn connection
    and messaging routines.
  - Strength: 6 sources, 1 measured at scale; strong.
- **Page behaviour:** client-side rendered single-page app; infinite-scroll feeds and result lists; multi-step
  apply modals with resume upload (known); rate limits on actions (known).
- **Needs sign-in:** yes, LinkedIn or the job board.

### Do coursework on a learning platform

- **What they do:** answer exercises and quizzes, summarize course materials, and move through modules on
  Coursera, Cisco NetAcad, Canvas and McGraw-Hill Connect; sit a mandatory work training with a final test.
- **Who:** students and employees.
- **Evidence:**
  - https://arxiv.org/html/2512.07828 — courses are the largest subtopic (12.9%); "assist exercises" is the #1 task
    (9.4%); Coursera 18.0%, NetAcad 15.6%, Canvas 12.6%, McGraw-Hill 8.3% of course queries.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — agent
    watched a webinar, did the steps and passed a training exam.
  - https://arxiv.org/html/2401.13919 — 42 Coursera tasks, read-only course lookups.
  - Strength: 3 sources, 1 measured at scale; moderate (one very large measured source).
- **Page behaviour:** course players in iframes, embedded video that must play through, quiz forms with timers and
  per-question submits, PDF viewers (known).
- **Needs sign-in:** yes, school or employer SSO. Note: helping someone pass graded work raises integrity issues;
  the study may want navigation and reading tasks here, not quiz answering.

### Look up and summarize information across pages

- **What they do:** summarize the latest science-policy story on a news site; find a recipe under 30 minutes with
  4+ stars on Allrecipes; check lost-and-found listings on a German town site; search paywalled archives with a
  login; answer a time-consuming question that needs several sites.
- **Who:** both.
- **Evidence:**
  - https://arxiv.org/html/2512.07828 — research 7.9% of queries; summarize research info 6.7% and search research
    info 6.0% are top-5 tasks.
  - https://halluminate.ai/blog/benchmark — 64.4% of Web Bench tasks are READ; agents pass most of them.
  - https://arxiv.org/html/2401.13919 — Allrecipes, BBC News, ArXiv, Cambridge Dictionary, Wolfram Alpha tasks.
  - https://arxiv.org/html/2407.15711, https://arxiv.org/html/2504.12516, https://arxiv.org/abs/2506.21506 —
    AssistantBench, BrowseComp and Mind2Web 2 are all lookup benchmarks.
  - https://openai.com/index/how-people-are-using-chatgpt/ — 49% of ChatGPT messages are "asking".
  - https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — lost-and-found
    search; paywalled archive search.
  - Strength: 8+ sources, 3 measured; strong.
- **Page behaviour:** heavy ads, cookie banners and paywall overlays; lazy-loaded article bodies; PDFs; some sites
  block agents only on pages with ads (Cloudflare now offers that policy).
- **Needs sign-in:** no, except paywalled archives.

### Watch, search or summarize YouTube and social feeds

- **What they do:** transcribe and summarize conference talks on YouTube; pick a movie from YouTube history; scroll
  Reddit and TL;DR threads; search posts on Instagram or X.
- **Who:** everyday people.
- **Evidence:**
  - https://arxiv.org/html/2512.07828 — youtube.com is #4 site (7.0%); social media and messaging 6.7% (Instagram,
    X, WhatsApp, Facebook); search social posts 3.3% is a top-10 task.
  - https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — YouTube transcripts
    and summaries.
  - https://www.reddit.com/r/perplexity_ai/comments/1lzck0g/best_thing_you_can_do_with_comet/ — movie pick from
    YouTube history.
  - Google results for r/perplexity_ai (see sources) — a snippet on having it scroll Reddit and TL;DR threads.
  - https://www.humansecurity.com/learn/blog/november-2026-agentic-traffic/ — media is 25% of agent traffic.
  - Strength: 5 sources, 2 measured; strong.
- **Page behaviour:** infinite scroll; video players and lazy comment threads; single-page navigation on YouTube,
  X and Instagram (known); login walls after a few scrolls on Instagram and X (known).
- **Needs sign-in:** often (Instagram, X, Facebook, WhatsApp); not for public YouTube.

### Change account settings or a profile

- **What they do:** change notification preferences on a publisher account; update a profile; manage settings on
  Perplexity, GitHub or LinkedIn; configure privacy settings.
- **Who:** both.
- **Evidence:**
  - https://arxiv.org/html/2512.07828 — account management 7.4% of queries; "manage settings/profiles" 4.3%; the
    least concentrated subtopic (top 5 sites only 28%).
  - https://halluminate.ai/blog/benchmark — 173 UPDATE tasks, e.g. journal notification preferences.
  - https://arxiv.org/html/2307.13854 — WebArena's content and configuration tasks include privacy settings.
  - https://www.humansecurity.com/learn/blog/november-2026-agentic-traffic/ — account management 3.2% of agent
    requests.
  - Strength: 4 sources, 3 measured; strong, but spread across many sites.
- **Page behaviour:** toggles that autosave and show a toast (known); confirm dialogs; re-authentication prompts
  before sensitive changes (known).
- **Needs sign-in:** yes.

### Post or edit content in a web app or site builder

- **What they do:** add a banner in WordPress or Elementor; change chart colors in Datawrapper; design in Canva or
  Figma; create a board or wish list and add items; post on a forum; list items for sale.
- **Who:** both; small-business owners and marketers.
- **Evidence:**
  - https://halluminate.ai/blog/benchmark — CREATE 20.9% and DELETE 6.1% of Web Bench; write tasks take 23 steps
    vs 8.2 for reads.
  - https://arxiv.org/html/2512.07828 — multimedia editing 2.2% (Canva 42.9%, Figma 8.6%); Shopify admin 5.3% of
    goods shopping.
  - https://arxiv.org/html/2307.13854 — WebArena CMS (182) and GitLab (180) tasks are mostly create and configure.
  - https://arxiv.org/html/2401.13649 — classifieds tasks: post, comment, offer a lower price.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ —
    Elementor edits, Datawrapper charts, trademark filing.
  - https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/ — WordPress
    banner, cross-listing inventory, posting memes to Reddit.
  - Strength: 6 sources, 2 measured; strong.
- **Page behaviour:** rich editors and drag-and-drop canvases; live preview iframes; autosave; publish dialogs
  (known).
- **Needs sign-in:** yes.

### Fill a long multi-step form (government, insurance, trademark, intake)

- **What they do:** file two trademark applications (88 steps); get insurance quotes on an aggregator; fill an
  incident or new-hire form with 1 to 26 fields; submit expenses.
- **Who:** both.
- **Evidence:**
  - https://arxiv.org/html/2403.07718 — WorkArena form tasks: fields that become required or hidden by other values,
    tabs hiding fields, autocomplete fields.
  - https://openai.com/index/introducing-operator/ — "filling out forms" is the headline use.
  - https://www.anthropic.com/news/claude-for-chrome — routine expense reports.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ —
    trademark filing in 88 steps.
  - https://halluminate.ai/blog/benchmark — Web Bench removed payment and upload tasks; government is 37 of 452 sites.
  - Strength: 5 sources, 1 measured (benchmark design); moderate.
- **Page behaviour:** conditional fields; validation on blur; address and code autocompletes; multi-page wizards
  with server round trips; file uploads; CAPTCHA at submit (known).
- **Needs sign-in:** varies; government and insurer portals often.

### Filter, sort and update records in enterprise tools

- **What they do:** filter a ServiceNow list by up to 5 conditions and sort by 3 columns; order a laptop from a
  service catalog; read numbers off a dashboard chart; fork or update a GitLab repo; update a ClickUp, Trello or
  Linear board.
- **Who:** tech and office workers.
- **Evidence:**
  - https://arxiv.org/html/2403.07718 — WorkArena's 33 ServiceNow tasks.
  - https://arxiv.org/html/2307.13854 — 180 GitLab and 182 Magento admin tasks.
  - https://arxiv.org/html/2512.07828 — project management 1.9% (ClickUp, Trello, Notion, Linear); programming 3.7%
    (GitHub 30.7%).
  - https://arxiv.org/html/2603.23802 — cites a practitioner survey: deployed agents mostly in tech (48%), finance
    (44%), corporate services (42%).
  - Strength: 4 sources, 2 measured; moderate.
- **Page behaviour:** WorkArena reports nested iframes, shadow DOMs, non-standard HTML and DOMs of 40k-500k
  tokens; hidden filter menus; lists that reload in place.
- **Needs sign-in:** yes, work SSO.

### Manage a calendar: find conflicts, schedule or move meetings

- **What they do:** brief me on next week's client meetings; find conflicts in the next two weeks and draft emails
  to move them; schedule a meeting; add an event on iCloud.
- **Who:** knowledge workers.
- **Evidence:**
  - https://www.anthropic.com/news/claude-for-chrome — managing calendars and scheduling meetings internally.
  - https://openai.com/index/introducing-chatgpt-agent/ — calendar brief example; https://openai.com/index/introducing-operator/
    says calendars are hard for it.
  - https://arxiv.org/html/2512.07828 — calendar 0.9% of queries; Google Calendar 50.3%.
  - https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/ — conflict
    finding with drafted emails, slow.
  - https://github.com/agi-inc/agisdk — Google Calendar clone.
  - Strength: 5 sources, 1 measured; moderate (vendors push it, usage is small).
- **Page behaviour:** single-page grid; click-to-create popovers; drag to resize; time pickers (known).
- **Needs sign-in:** yes.

### Collect data from many sites into a list (leads, competitors, listings)

- **What they do:** audit local businesses' websites and collect contact emails; check a sheet of companies against
  their sites; scrape competitors into sales battle cards; watch Product Hunt, Hacker News and Crunchbase for new
  competitors; gauge real-estate listings.
- **Who:** tech and business people.
- **Evidence:**
  - https://www.browserbase.com/blog/what-can-i-use-browserbase-for — customer themes: agents that surf, tedious
    workflows, scraping.
  - https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/ — cold-email
    site audits, lead checks, media-database pitch lists.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ —
    competitor battle cards.
  - https://arxiv.org/html/2603.23802 — browser automation tools drive the rise of action tools in MCP downloads.
  - Strength: 4 sources, 1 measured (indirect); moderate, mostly anecdote.
- **Page behaviour:** many different sites per task; cookie banners and bot checks on each; contact pages in
  footers; some data only in images or PDFs.
- **Needs sign-in:** mostly no.

### Search listings with exact filters (real estate, used cars, tickets, events)

- **What they do:** a 2-bed rental in a price band on Zillow-like sites; used cars matching criteria; tickets for an
  event; things to do in a city; a pet sitter.
- **Who:** everyday people.
- **Evidence:**
  - https://huggingface.co/datasets/microsoft/WebTailBench — activities 80, ticketing 57, real estate 48 tasks.
  - https://arxiv.org/html/2504.01382 — rubric demands exact price, year and bed/bath filters.
  - https://github.com/agi-inc/agisdk — Zillow clone.
  - https://openai.com/index/introducing-operator/ — StubHub partner.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — used-car
    search.
  - Strength: 5 sources, benchmark counts only; moderate.
- **Page behaviour:** range sliders and filter popovers; map plus list; seat maps on ticket sites drawn in SVG or
  canvas and waiting-room queues (known).
- **Needs sign-in:** no to search; yes to buy tickets.

### Download a file or export data from a site

- **What they do:** download a recipe printout and check its name; filter and export game data; pull a user list
  off an admin page with no export.
- **Who:** both.
- **Evidence:**
  - https://halluminate.ai/blog/benchmark — 40 FILE tasks (1.5%).
  - https://openai.com/index/introducing-chatgpt-agent/ — the agent downloads files and works on them.
  - https://www.reddit.com/r/ChatGPT/comments/1m9bv7d/i_tested_openais_20month_agent_so_you_dont_have/ — struggled
    with filter options before exporting data.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — extract
    data from an admin page lacking an export.
  - Strength: 4 sources, 1 measured; weak to moderate.
- **Page behaviour:** downloads with no navigation; PDFs opening in a new tab; blob URLs (known).
- **Needs sign-in:** varies.

### Test one's own web app in the browser

- **What they do:** click through a vibe-coded site for bugs; regression and UAT tours; check new features; read
  console errors while building.
- **Who:** tech people.
- **Evidence:**
  - https://www.anthropic.com/news/claude-for-chrome — testing new website features; Claude Code integration to
    read console errors and DOM state.
  - https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — several
    users test their own apps.
  - https://arxiv.org/html/2512.07828 — software engineers are the largest occupation subcluster (14% of adopters).
  - Strength: 3 sources, 1 measured (indirect); moderate.
- **Page behaviour:** local dev servers with hot reload; client-side routing; error overlays (known).
- **Needs sign-in:** test accounts.

### Play browser games and puzzles

- **What they do:** play on chess.com, NYT games, Roblox, Human Benchmark; Minesweeper, sudoku, Cookie Clicker.
- **Who:** everyday people.
- **Evidence:**
  - https://arxiv.org/html/2512.07828 — online games 3.1% of queries (chess.com 32.5%, Steam, NYT, Roblox).
  - https://arxiv.org/html/2502.18356 — WebGames real-time and puzzle challenges.
  - https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — Minesweeper and
    sudoku went badly.
  - Strength: 3 sources, 1 measured; moderate. Likely low value for the study.
- **Page behaviour:** canvas rendering; real-time state that never settles (known).
- **Needs sign-in:** sometimes.

## 2. Sites named most often

Count is the number of sources I read that name the site as a place agents do tasks (benchmarks count once each,
clones included). Measured shares are from Comet's logs unless noted.

| site | sources | which | measured share |
|---|---|---|---|
| Amazon | 8 | WebVoyager, WebArena (model for its shop), REAL clone, Comet, a16z, 2 user threads, 1 search snippet | 3.5% of Comet queries; 43% of its goods shopping |
| Gmail / email | 5 (8 counting "email") | Comet, REAL clone, ChatGPT agent, 2 user threads; plus Anthropic, WebLINX, a third thread | email 11.2% of Comet queries |
| LinkedIn | 5 | Comet, REAL clone, 3 user threads | 9.4% (#3) |
| Reddit | 5 | WebArena, VisualWebArena, Web Bench example, 1 user thread, 1 search snippet | — |
| Google Maps (any map) | 4 (5) | Comet, WebVoyager, AssistantBench, Browserbase; WebArena's OpenStreetMap | 2.2% |
| Booking.com | 4 | WebVoyager, Comet, Operator, a16z | 55% of lodging; #2 merchant by agent spend |
| OpenTable | 4 | Operator, REAL clone, Browserbase, Comet | 6.5% of restaurant queries |
| Netflix | 4 | Mind2Web, AssistantBench, Comet, a Comet user thread | 4.1% of video queries |
| GitHub / GitLab | 4 | WebArena, WebVoyager, Comet, ChatGPT agent | 1.9% |
| Google Docs / Sheets | 1 by name, 4 as "spreadsheet or doc" | Comet; ChatGPT agent, Operator, WebLINX, a user thread | 12.0% (#1) |
| Walmart | 3 | user thread, Browserbase, a16z | Muse links it in 26% of answers |
| Instacart | 3 | Operator, Comet, a user thread | — |
| YouTube | 3 | Comet, 2 user threads | 7.0% (#4) |
| Wikipedia | 3 | WebArena, VisualWebArena, a user thread | — |
| WordPress | 3 | 2 user threads, 1 search snippet | — |
| Google Flights | 2 | WebVoyager, Mind2Web (WebVoyager's seed tasks for it came from Mind2Web) | — |
| Expedia, Airbnb, United, Best Buy, Target, Coursera, DoorDash, Uber, Notion | 2 each | | Expedia #1 merchant by agent spend (a16z) |
| Skyscanner, Canvas, NetAcad, Instagram, X, Canva, TradingView, chess.com, Spotify, ServiceNow, Zillow, StubHub, Etsy, Trainline, Craigslist | 1 each | | Skyscanner 36% of flight queries; Canvas 12.6% of course queries |

By sector, agent traffic (HUMAN, Nov 2026): e-commerce 56%, media 25%, travel 16%. By sites sampled for Web Bench:
news 89, education 66, e-commerce 52 of 452.

## 3. What people say goes wrong

- Bot walls and CAPTCHAs stop agents on big retailers and travel sites — https://halluminate.ai/blog/benchmark (proxy, CAPTCHA, login are the main infrastructure failures); https://www.reddit.com/r/ChatGPT/comments/1m9bv7d/i_tested_openais_20month_agent_so_you_dont_have/ (Amazon, Best Buy, Walmart, Target blocked).
- Retailers block some agents at checkout: on Amazon, three of four consumer agents were blocked in every run — https://a16z.com/welcome-to-the-b2a-economy-how-agents-buy/
- Login walls end tasks: every login-required checkout run stopped early — https://a16z.com/welcome-to-the-b2a-economy-how-agents-buy/
- CAPTCHA solving, closing pop-up banners and going straight to a URL are the three failure modes real users flagged — https://arxiv.org/html/2510.02418
- Pop-ups and UI elements block navigation — https://halluminate.ai/blog/benchmark; floating ads and pop-ups on live sites — https://arxiv.org/html/2401.13919
- The page changes after the agent thinks it settled: a modal appears after the screenshot, a dropdown covers the target — https://news.ycombinator.com/item?id=47336171
- Calendar date pickers get the wrong day or month; text-only agents nearly fail on Booking (2.3%) and Google Flights (7.1%) — https://arxiv.org/html/2401.13919
- Filters and numeric constraints applied loosely or not at all (price, year, beds) — https://arxiv.org/html/2504.01382
- Steps left out: forms filled but never submitted, detail pages never opened — https://arxiv.org/html/2504.01382
- Small scrollable areas and scroll-direction loops eat the step budget — https://arxiv.org/html/2401.13919
- Agents claim success they did not reach (hallucinated answers, claiming to close banners they cannot see) — https://arxiv.org/html/2401.13919, https://arxiv.org/html/2510.02418
- Write tasks are much harder than reads: best non-read success 46.6%, 23 steps vs 8.2 — https://halluminate.ai/blog/benchmark
- Slow: long loops (18 minutes on one task), 15 minutes for a stock check — https://www.reddit.com/r/ChatGPT/comments/1m9bv7d/i_tested_openais_20month_agent_so_you_dont_have/, https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/; a table booked slower than by hand (search snippet of an r/perplexity_ai thread)
- Mis-clicks with side effects: report spam and unsubscribe hit while labeling Gmail — https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/
- Prompt injection: 23.6% attack success before mitigations, 11.2% after, in Anthropic's red-teaming — https://www.anthropic.com/news/claude-for-chrome
- Huge DOMs (40k-500k tokens), nested iframes and shadow DOMs in enterprise apps — https://arxiv.org/html/2403.07718
- Complex interfaces like slide editors and calendars — https://openai.com/index/introducing-operator/
- Client-side rendered pages cannot be fetched, so a real browser is needed — https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/
- Agents leave the site or shortcut through Google; on WebVoyager a plain Google-search agent solves many tasks — https://arxiv.org/html/2504.01382, https://halluminate.ai/blog/benchmark
- Live benchmarks rot: 47% of sampled Mind2Web tasks were invalid or outdated — https://arxiv.org/html/2504.01382

## 4. Sources read

Benchmarks
- https://arxiv.org/html/2307.13854 — WebArena paper: sites, 812 tasks, task kinds.
- Google results for WebArena per-site counts (webagents-step repo, WebOperator, WebArena-Verified snippets) — confirmed 187/182/180/109/106/48.
- https://arxiv.org/html/2401.13649 — VisualWebArena paper.
- Google results for VisualWebArena per-site counts (ICLR WALT paper snippet) — confirmed 234/466/210.
- https://arxiv.org/html/2306.06070 — Mind2Web paper (numbers lost in math rendering).
- https://arxiv.org/abs/2306.06070 — Mind2Web abstract.
- https://osu-nlp-group.github.io/Mind2Web/ — Mind2Web project page and example tasks.
- https://arxiv.org/html/2504.01382 — Online-Mind2Web ("An Illusion of Progress?").
- https://datasets-server.huggingface.co/rows?dataset=osunlp/Online-Mind2Web&config=default&split=test&offset=0&length=100 — gated, no data.
- https://arxiv.org/html/2401.13919 — WebVoyager paper.
- https://arxiv.org/html/2402.05930 — WebLINX paper and its subcategory table.
- https://arxiv.org/html/2407.15711 — AssistantBench paper.
- https://arxiv.org/abs/2407.15711 — AssistantBench abstract.
- https://arxiv.org/html/2504.12516 — BrowseComp paper.
- https://arxiv.org/abs/2506.21506 — Mind2Web 2 abstract.
- https://arxiv.org/html/2502.18356 — WebGames paper.
- https://arxiv.org/html/2403.07718 — WorkArena paper.
- https://arxiv.org/html/2504.11543 — REAL paper.
- https://github.com/agi-inc/agisdk — REAL site clones list.
- https://halluminate.ai/blog/westworld — Westworld v1.
- https://halluminate.ai/blog/benchmark — Web Bench.
- https://github.com/microsoft/fara — Fara repo, WebTailBench pointer.
- https://huggingface.co/datasets/microsoft/WebTailBench — WebTailBench categories and counts.
- https://arxiv.org/html/2510.02418 — BrowserArena.
- https://arxiv.org/abs/2506.10953 — position paper on agent-facing web interfaces (no task data).

Usage data
- https://arxiv.org/html/2512.07828 — Perplexity Comet agent field study.
- https://www.humansecurity.com/learn/blog/november-2026-agentic-traffic/ — HUMAN agent traffic, Nov 2026.
- https://a16z.com/welcome-to-the-b2a-economy-how-agents-buy/ — a16z agent shopping study.
- https://menlovc.com/perspective/2026-the-state-of-consumer-ai/ — Menlo Ventures consumer AI survey.
- https://openai.com/index/how-people-are-using-chatgpt/ — OpenAI ChatGPT usage study summary.
- https://www.anthropic.com/research/measuring-agent-autonomy — Anthropic agent autonomy study.
- https://www.anthropic.com/research/economic-index-cadences — 404; Google's summary of the Cadences Economic Index report says it covers chat, Cowork, Claude Code and API, not browser agents.
- https://arxiv.org/html/2603.23802 — MCP tool census.
- https://blog.cloudflare.com/ai-crawler-traffic-by-purpose-and-industry/ — Cloudflare crawl purpose: user action under 5% of AI bot traffic, ChatGPT-User about three quarters of it.
- https://blog.cloudflare.com/personal-agents-visibility-control/ — Cloudflare personal-agent analytics and per-agent blocking (no counts).
- https://www.langchain.com/state-of-agent-engineering — LangChain survey; no use-case breakdown.

Vendor and product pages
- https://www.anthropic.com/news/claude-for-chrome — Claude in Chrome pilot: uses and prompt-injection numbers.
- https://openai.com/index/introducing-operator/ — Operator uses, partners, limits.
- https://openai.com/index/introducing-chatgpt-agent/ — ChatGPT agent uses.
- https://www.browserbase.com/blog/what-can-i-use-browserbase-for — Browserbase customer use cases.

User discussions
- https://www.reddit.com/r/perplexity_ai/comments/1lzck0g/best_thing_you_can_do_with_comet/ — Comet uses.
- https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/ — agent mode uses.
- https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — agent mode uses and mishaps.
- https://www.reddit.com/r/ChatGPT/comments/1m9bv7d/i_tested_openais_20month_agent_so_you_dont_have/ — agent tested on retailers, blocked.
- https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/ — Claude in Chrome uses.
- https://news.ycombinator.com/item?id=47336171 — HN thread on stale page state for agents.
- Google results pages for r/perplexity_ai Comet threads, r/ClaudeAI extension threads and agent failure threads — snippets only (e.g. booking a table slower than by hand, three Amazon purchases, Reddit TL;DRs).
- Google results pages for Halluminate, Cloudflare, Browserbase, HUMAN, a16z, Anthropic and WebTailBench — used to find the pages above.
