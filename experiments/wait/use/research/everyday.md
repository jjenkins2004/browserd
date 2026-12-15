# What everyday people have browser agents do

Research for the wait study: which concrete browser actions consumers hand to agents such as ChatGPT agent
(formerly Operator), ChatGPT Atlas, Perplexity Comet, Claude in Chrome, Chrome auto browse (Gemini), and
Copilot Mode in Edge, and what the pages do after each action. Read on 2026-12-14 in browserd (Research
profile): 33 content pages plus about 16 search-result pages.

## Read this first

- **One source is measured at scale.** Perplexity and Harvard classified hundreds of millions of Comet agent
  queries (Jul–Oct 2025) by topic, task and site ([S1]). It is the only telemetry found. Menlo Ventures'
  July 2026 survey of about 5,000 US adults ([S23]) adds survey numbers on agent use and shopping. Everything
  else is anecdote: journalist tests, vendor posts, and Reddit threads.
- **Comet's shares by topic** ([S1], Table 10): productivity 36%, learning 21%, media 16%, shopping 10%,
  job/career 7%, travel 7%. By subtopic, the largest are online courses (12.9% of all agentic queries), goods
  shopping (8.9%), research (7.9%), document and form editing (7.8%), account management (7.4%), social media
  and messaging (6.7%), and email (5.7%). The top 10 of 90 tasks make up 55% of queries, and 55% of queries
  are personal rather than work or school.
- **Searching beats transacting.** In Comet, flights are searched in 93% of flight queries but booked in
  9.5%, lodging is booked in 5.5%, and goods are added to the cart in 20% ([S1]). Journalists and Reddit
  users mostly stop the agent at the cart, the final confirmation, or a login.
- **Early adopters skew technical.** Digital-tech workers are 28% of Comet agent adopters, and students
  12–16% ([S1]). In Menlo's survey, 92% of agent users pay for AI ([S23]). The "everyday" evidence below comes
  mostly from enthusiasts trying everyday chores.
- **The products keep changing.** OpenAI folded Operator into ChatGPT agent in July 2025 ([S11]), and its
  help centre now says agent mode "is no longer available" ([S25]). Amazon won an injunction against Comet
  on Amazon in March 2026, which was vacated in August 2026 ([S32]). Mind2Web found 47% of its crowdsourced
  real-site tasks invalid or outdated within about two years ([S17]), so expect task rot.
- **Coverage gaps.** I found no usable hands-on sources for Opera Neon or Manus. Copilot Mode appears in
  one test only ([S8]).

In the page-behaviour lines, **Reported** means a source describes it. **Expected** is general knowledge of
the site, not from these sources; check it when the task is built.

## 1. Candidate categories

Roughly ordered by strength of evidence.

### Work through a course exercise or quiz on a school site

- **What they do:**
  - Answer a quiz or exercise inside the course site. "Assist exercises" is Comet's single largest task, at
    9.4% of all agentic queries; on Coursera, Cisco NetAcad, Canvas and McGraw Hill Connect
    (learning.mheducation.com) ([S1]).
  - Summarize course materials (3.7%) and navigate courses (3.3%) on the same sites ([S1]).
  - On Canvas, build a three-question multiple-choice quiz in the quiz builder, then take it in student view
    ([S22]).
  - Click Chrome's "homework help" button on Canvas, Blackboard and Cengage quiz pages ([S21]).
  - Watch a mandatory work-training webinar and slides, then pass the final exam ([S13]).
- **Who:** both. Students lean on it hardest: "assist exercises" is 26.5% of student queries and 19.6% of
  educators' ([S1]).
- **Evidence:**
  - [S1] https://arxiv.org/html/2512.07828 — Courses are 12.9% of agentic queries, with three named tasks and
    the top five sites (coursera.org 18%, netacad.com 16%, canvas 13%, McGraw Hill 8%, Google Docs 6%).
  - [S22] https://fullstackeducator.substack.com/p/canvas-meet-comet-the-browser-that — An educator's test:
    Comet fills Canvas's quiz builder, then answers the quiz as a student.
  - [S21] https://www.reddit.com/r/Professors/comments/1neesb9/google_will_now_create_answers_for_any_test_or/
    — Professors report Chrome's answer overlay on LMS quizzes, and online test averages rising from about 85
    to 96.
  - [S13] https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/
    — Claude in Chrome took a mandatory training course and its final exam.
  - [S23] https://menlovc.com/perspective/2026-the-state-of-consumer-ai/ — 56% of people doing school or work
    assignments use AI for them (any AI, not only agents).
  - Strength: 5 independent sources, 2 of them measured ([S1] telemetry, [S23] survey); the rest anecdote.
    This is the strongest measured everyday category.
- **Page behaviour:**
  - Reported: the agent edits the Canvas quiz builder in place, and in student view selects answers one
    question at a time ([S22]). The Chrome overlay sits on top of the quiz page ([S21]).
  - Expected: Canvas is a single-page app (SPA) whose quiz answers autosave over XHR, and timed quizzes run a
    countdown. Publisher tools such as McGraw Hill Connect often run inside an LTI iframe within Canvas.
    Coursera is an SPA with embedded video players.
- **Needs sign-in:** yes: school single sign-on (Canvas, Blackboard), Coursera, NetAcad or publisher accounts.
  For the study, use a course you own, such as a free Canvas teacher account, rather than a real class.

### Summarize a long page, paywalled article or YouTube video

- **What they do:**
  - Summarize or analyse research information, Comet's second-largest task at 6.7%; YouTube is the top site
    for research queries (17.8%) ([S1]).
  - Summarize a paywalled article from MIT Technology Review or the New York Times ([S6], [S7]).
  - Summarize YouTube videos or conference talks ([S4], [S7], [S16]).
  - Summarize across open tabs, such as Google Finance, an earnings transcript and a blog ([S7]).
  - Summarize news pages or the Reddit home page ([S6], [S16]).
- **Who:** both.
- **Evidence:**
  - [S1] https://arxiv.org/html/2512.07828 — Research is 7.9% of queries, split into summarize (85% of
    research queries) and search (76%); video queries are 90% YouTube.
  - [S6] https://www.washingtonpost.com/opinions/interactive/2026/artificial-intelligence-browser-test-chatgpt/
    — Four AI browsers summarized an MIT Technology Review article behind its overlay paywall, and summarized
    the day's news.
  - [S7] https://creatoreconomy.so/p/are-ai-browsers-actually-useful-or-overhyped — Comet summarized a
    paywalled New York Times article, Dia summarized across tabs, plus YouTube summaries.
  - [S4] https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — A user
    had the agent find conference talks on YouTube, transcribe them and summarize them.
  - [S16] https://www.reddit.com/r/perplexity_ai/comments/1m2z5ja/deleted_by_user/ — Comet summarized
    YouTube videos, news sites and the Reddit home page.
  - Strength: 5 sources, 1 measured.
- **Page behaviour:**
  - Reported: overlay paywalls load the full text behind the gate, so the agent reads it without logging in
    ([S6]).
  - Expected: YouTube is an SPA whose transcript panel opens only on a click and whose comments load on
    scroll. News pages are heavy with ads and lazy-load images and embeds.
- **Needs sign-in:** no; YouTube history or Watch Later needs a Google account ([S15], [S16]).

### Search one product, compare it across retailers, and find the best deal or coupon

- **What they do:**
  - Search and filter products (6.4% of all queries) and summarize product information (5.2%). Amazon is 43%
    of goods queries, followed by Flipkart and Alibaba ([S1]).
  - Compare a Samsung Galaxy Book5 Pro with a MacBook Pro in tabs and build a spec table ([S8]).
  - Find men's sneakers under $150 ([S6]).
  - Find the best deal on desktop speakers: open several retailers, try coupons, and stop at Target's login
    ([S31]).
  - Find the cheapest charging cables on Amazon ([S16]).
  - Check where the Nintendo Switch 2 is in stock ([S2]).
  - Build the cheapest grocery basket across Ralphs, Walmart, Target, Sprouts, Vons, Smart & Final and
    Martie.com ([S20]).
- **Who:** everyday people.
- **Evidence:**
  - [S1] https://arxiv.org/html/2512.07828 — In goods shopping, 72% of queries search products, 58% summarize
    them and 10% look for discount codes.
  - [S23] https://menlovc.com/perspective/2026-the-state-of-consumer-ai/ — Of shoppers using AI, 50% compare
    prices, 43% narrow a shortlist and 26% let AI complete a purchase.
  - [S8] https://www.consumerreports.org/electronics/artificial-intelligence/should-you-use-an-ai-browser-a2649165168/
    — The laptop comparison took 2 min 5 s in Atlas. Comet could not reach the makers' pages. Copilot Mode
    asked permission per site and took 6.5 min.
  - [S6] https://www.washingtonpost.com/opinions/interactive/2026/artificial-intelligence-browser-test-chatgpt/
    — A sneaker shopping test; Comet stopped adding to the Amazon cart after Amazon sued.
  - [S31] https://lifehacker.com/tech/i-tested-geminis-auto-browse-feature-in-chrome — Chrome auto browse
    opened tabs, added to cart, entered an address for shipping, and tried coupons.
  - [S16] https://www.reddit.com/r/perplexity_ai/comments/1m2z5ja/deleted_by_user/ — A user had Comet find the
    best Amazon deal on cables.
  - [S2] https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/
    — A Switch 2 stock check took 15 min and came back messy; a visual search found mugs matching a site's
    style.
  - [S20] https://www.cnet.com/tech/services-and-software/meta-muse-and-chatgpt-dots-ai-agents-save-groceries/
    — A cheapest-groceries test across retailers. The agents checked few stores and wrongly said Trader Joe's
    has no online prices.
  - Strength: 8 sources, 2 measured. Strong.
- **Page behaviour:**
  - Reported: retailers block agents, including Amazon's error page, Best Buy, Walmart and Target for
    ChatGPT agent's cloud browser ([S19]), and some grocers ([S20]). The agent opens several tabs ([S31]).
  - Expected: search-as-you-type suggestions, filters that reload results over XHR, infinite scroll or
    pagination, sponsored tiles, product pages that lazy-load reviews, and variant pickers that change price
    in place.
- **Needs sign-in:** no to search; a retailer account to see shipping or local stock, or to apply coupons.

### Fill a grocery cart from a recipe or list for delivery or pickup

- **What they do:**
  - Turn a recipe or a weekly meal plan into a cart on Instacart (Safeway), Walmart, H-E-B, Kroger,
    Whole Foods, BigBasket, a local supermarket, or Stop & Shop, which failed ([S3], [S15], [S18], [S24],
    [S9], [S31], [S13]).
  - "Plan and buy ingredients to make Japanese breakfast for four" ([S12]).
  - Reorder from past purchases on Walmart ([S18]).
  - Restock groceries on Instacart from a saved prompt ([S11]).
- **Who:** everyday people. This is the most-repeated personal chore across sources.
- **Evidence:**
  - [S3] https://www.reddit.com/r/OpenAI/comments/1m9u7e6/agent_mode_ordered_this_grocery_haul/ — A
    supermarket pickup order under $150 took 55 min. The top reply could not reach Stop & Shop's site.
  - [S18] https://www.zdnet.com/article/i-let-chatgpt-atlas-do-my-walmart-shopping-for-me-heres-how-the-ai-browser-agent-did/
    — Atlas on Walmart: a pop-up blocked it, then it needed sign-in for the store; it used order history;
    about 10 min.
  - [S15] https://www.reddit.com/r/perplexity_ai/comments/1lzck0g/best_thing_you_can_do_with_comet/ — A
    weekly meal plan became an H-E-B cart and was delivered.
  - [S24] https://www.reddit.com/r/ChatGPTPro/comments/1mp2qbr/whats_the_most_surprising_thing_youve_done_with/
    — Recipes to a Kroger ClickList order: the agent kept reporting items out of stock that were not.
  - [S13] https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/
    — Claude in Chrome filled a store's pickup cart within a budget.
  - [S31] https://lifehacker.com/tech/i-tested-geminis-auto-browse-feature-in-chrome — A recipe went to a
    BigBasket cart, skipping staples, checking stock for the area, within budget.
  - [S9] https://www.wsj.com/tech/personal-tech/ai-browsers-atlas-gemini-comet-dia-0d16c0a7 — Comet and Atlas
    filled a Whole Foods cart (search snippet; the article is paywalled).
  - [S11] https://openai.com/index/introducing-operator/ — Instacart is a launch partner; restocking groceries
    is the example saved prompt.
  - [S12] https://openai.com/index/introducing-chatgpt-agent/ — The Japanese-breakfast example.
  - [S19] https://www.reddit.com/r/ChatGPT/comments/1m9bv7d/i_tested_openais_20month_agent_so_you_dont_have_to_it_cant_shop_book_or_reserve_anything
    — Replies report Instacart orders working and Walmart working for one user.
  - [S5] https://www.reddit.com/r/ChatGPT/comments/1tolh94/anyone_who_regularly_uses_ai_agents_for_personal/
    — A weekly menu becomes a shopping list, then an Instacart delivery.
  - [S23] https://menlovc.com/perspective/2026-the-state-of-consumer-ai/ — Predicts groceries will be among the
    first categories for agent purchases.
  - Strength: 12 sources (2 vendor, 1 survey prediction); the user and journalist reports are anecdote.
    [S1] measures adding to cart at 20% of goods queries.
- **Page behaviour:**
  - Reported: a language or store pop-up blocks the page; without sign-in there is no store or stock. The
    agent checks stock by area. Checkout needs a delivery window and tip. Items are wrongly shown out of
    stock. Runs take 10–55 min ([S3], [S18], [S24], [S31]).
  - Expected: search-as-you-type, an add-to-cart button that turns into a quantity stepper in place, cart
    count badges and toasts, substitution prompts, and a delivery-slot picker.
- **Needs sign-in:** yes: a store or Instacart account for location, stock and cart. Payment is handed back to
  the user.

### Search a marketplace with filters and add the matches to a cart, wishlist or watchlist

- **What they do:**
  - Find a vintage-style Japanese lamp on Etsy under $200 with free shipping and add five to the cart ([S33]).
  - Order a personalized enamel mug on Etsy ([S11]).
  - Find PS5 games at least 50% off in the PlayStation Store's New Year Deals, sort by best-selling, and add
    them to the wishlist ([S30]).
  - Add 10 films matching criteria to a Mubi watchlist ([S4]).
  - Find party items from a photo and add them to the cart, with discount codes ([S10]).
  - Plan a PC build on Amazon ([S14]).
- **Who:** both.
- **Evidence:**
  - [S33] https://www.theverge.com/ai-artificial-intelligence/710020/openai-review-test-new-release-chatgpt-agent-operator-deep-research-pro-200-subscription
    — The Etsy task took 50 min and applied filters. The agent said it had added five lamps (about $825) to
    the cart, but the cart was in its own virtual browser.
  - [S30] https://arstechnica.com/google/2026/02/tested-how-chromes-auto-browse-agent-handles-common-web-tasks/
    — The PlayStation Store wishlist task took 15 min, with confirmation before each add. It missed PS5
    versus PS4 and stopped before the end of page 2.
  - [S4] https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — A
    curated Mubi watchlist.
  - [S10] https://blog.google/products-and-platforms/products/chrome/gemini-3-auto-browse/ — Google's vendor
    example: party items into the cart, with discount codes.
  - [S11] https://openai.com/index/introducing-operator/ — Vendor example: the Etsy mug.
  - [S14] https://www.reddit.com/r/ClaudeAI/comments/1psk8mw/do_you_actually_use_the_claude_chrome_extension/
    — A PC build on Amazon with Claude in Chrome.
  - Strength: 6 sources (2 of them vendor), anecdote.
- **Page behaviour:**
  - Reported: filter and sort controls, then walking pages one by one, opening detail pages ([S30], [S33]).
    The agent waits for the site to load after each search ([S33]).
  - Expected: Etsy filters reload results without a page load; the PlayStation Store is an SPA with an
    unlabeled sort menu ([S30] mentions closing one); "added to wishlist" shows as a toast.
- **Needs sign-in:** yes for cart or wishlist (Etsy, PlayStation, Mubi, Amazon).

### Search flights and hotels across dates and compare prices

- **What they do:**
  - Search flights on Skyscanner (36% of flight queries), Google Maps, MakeMyTrip, IRCTC or Expedia ([S1]).
  - Search lodging on Booking.com (55%) or Airbnb (20%) ([S1]).
  - Find the cheapest return flights across airline sites ([S31]).
  - Compare hotel and flight costs across several date options ([S10]).
  - Filter live Airbnb listings by price and location into a table ([S24]).
  - Find the cheapest flight that allows a 45 lb checked bag ([S19]).
  - Book the same flight as a friend's confirmation screenshot ([S19]).
  - Find cheap cruise deals ([S2]), or compare hotels across providers for the best week ([S14]).
- **Who:** everyday people.
- **Evidence:**
  - [S1] https://arxiv.org/html/2512.07828 — Travel is 6.7% of queries. Flights are searched in 93% of flight
    queries and booked in 9.5%; lodging is searched in 93% and booked in 5.5%.
  - [S31] https://lifehacker.com/tech/i-tested-geminis-auto-browse-feature-in-chrome — Auto browse found the
    cheapest return flights across airline sites.
  - [S10] https://blog.google/products-and-platforms/products/chrome/gemini-3-auto-browse/ — Google's vendor
    example: hotels and flights across dates.
  - [S24] https://www.reddit.com/r/ChatGPTPro/comments/1mp2qbr/whats_the_most_surprising_thing_youve_done_with/
    — Airbnb listings made into a sorted table; the user took over to log in.
  - [S19] https://www.reddit.com/r/ChatGPT/comments/1m9bv7d/i_tested_openais_20month_agent_so_you_dont_have_to_it_cant_shop_book_or_reserve_anything
    — The original post says travel sites did not work; replies report a flight booked from a screenshot and
    the 45 lb bag search working.
  - [S2] https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/
    — Cruise deals.
  - [S14] https://www.reddit.com/r/ClaudeAI/comments/1psk8mw/do_you_actually_use_the_claude_chrome_extension/
    — Hotels across providers.
  - [S4] https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — Flights to
    specific preferences, bought by the user.
  - Strength: 8 sources, 1 measured.
- **Page behaviour:**
  - Reported: travel was the least "sticky" topic, so users tried it once ([S1]). Airbnb needed a login
    takeover ([S24]).
  - Expected: calendar date pickers, airport and city autocomplete, long server searches where results
    stream in over several seconds, price re-sorts, map views (Airbnb, Booking), and listings that open in a
    new tab.
- **Needs sign-in:** no to search; an account to book.

### Plan a day or trip on a map or itinerary site

- **What they do:**
  - Plan trips on Google Maps, which is 85% of itinerary queries ([S1]).
  - Make a Google Maps list of the best bakeries in Copenhagen, one of ChatGPT agent's own suggested tasks
    ([S33]).
  - Copy a 30-day itinerary from a Google Doc into Wanderlog as map pins ([S14]).
  - Plan a bike route from Portugal to China on a map ([S2]).
  - Plan a route through a Target or Home Depot store ([S2]).
- **Who:** both.
- **Evidence:**
  - [S1] https://arxiv.org/html/2512.07828 — Trip itineraries are 1.7% of queries; maps.google.com is 2.2% of
    all agentic queries.
  - [S33] https://www.theverge.com/ai-artificial-intelligence/710020/openai-review-test-new-release-chatgpt-agent-operator-deep-research-pro-200-subscription
    — Lists the bakeries example.
  - [S14] https://www.reddit.com/r/ClaudeAI/comments/1psk8mw/do_you_actually_use_the_claude_chrome_extension/
    — In Wanderlog, the agent took a shortcut and added notes instead of place pins.
  - [S2] https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/
    — Bike route and store layout.
  - Strength: 4 sources, 1 measured.
- **Page behaviour:**
  - Reported: adding a place means search, select, then add a note, and the agent skipped steps to save time
    ([S14]).
  - Expected: map canvases (pan and zoom have no element to click), place autocomplete, side panels that
    update without navigation, and "save to list" dialogs.
- **Needs sign-in:** Google account for Maps lists; Wanderlog account.

### Book a restaurant table for a party size, date and time

- **What they do:**
  - "Book a table for two at 7 p.m. this Saturday in Tucson, for a Mexican restaurant" on OpenTable ([S8]).
  - Find restaurants on Google Maps (55% of restaurant queries) or OpenTable (6.5%), and book (25% of
    restaurant queries) ([S1]).
  - Keep watching Resy for a hard-to-get table ([S26], [S27]).
  - Find a highly rated Mexican place that delivers a specific dish on Uber Eats ([S4]).
  - Pick a birthday dinner spot ([S24]).
- **Who:** everyday people.
- **Evidence:**
  - [S8] https://www.consumerreports.org/electronics/artificial-intelligence/should-you-use-an-ai-browser-a2649165168/
    — Atlas reached the final OpenTable confirmation in about 90 s. Comet took about 3 min. Copilot Mode
    failed once, then took over 2 min.
  - [S1] https://arxiv.org/html/2512.07828 — Restaurants are 0.4% of queries.
  - [S27] https://www.cnn.com/2026/09/23/tech/ai-agent-restaurant-reservations-instinct-resy-cec — A personal
    agent polled Resy hundreds of times an hour and the account was banned. Another agent booked an
    unrequested table with a 100% cancellation charge.
  - [S26] https://www.reddit.com/r/FoodNYC/comments/1wabpwo/people_are_now_using_ai_agents_to_help_them_get/
    — Discussion of Resy's ban wave; one user was banned for using the plug-in.
  - [S11] https://openai.com/index/introducing-operator/ — OpenTable is a launch partner.
  - [S4] https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — The Uber
    Eats search.
  - Strength: 6 sources, 1 measured (a small share).
- **Page behaviour:**
  - Reported: party, date and time pickers, then slot choice, then a contact-details form at the end ([S8]).
    Resy detects and bans agents ([S26], [S27]).
  - Expected: time slots load over XHR after each picker change, and a modal holds the booking form.
- **Needs sign-in:** an OpenTable or Resy account, or contact details typed at the end.

### Clean up an email inbox: unsubscribe, delete, label or mark read

- **What they do:**
  - Delete or unsubscribe from emails, 31% of email queries; Gmail is 70% of email queries and Outlook 14%
    ([S1]).
  - Unsubscribe from everything in Gmail's Promotions tab ([S24]).
  - Clean up and label the inbox ([S4], [S13]).
  - Unsubscribe from a list overnight ([S14]).
  - Unsubscribe from one newsletter ([S7]), or mark emails as read ([S15], [S16]).
- **Who:** both.
- **Evidence:**
  - [S1] https://arxiv.org/html/2512.07828 — Email is 5.7% of queries: search 49%, create 33%,
    delete/unsubscribe 31%, summarize 23%, send 10%.
  - [S24] https://www.reddit.com/r/ChatGPTPro/comments/1mp2qbr/whats_the_most_surprising_thing_youve_done_with/
    — About 70% of Promotions emails unsubscribed. Another user was blocked by Google's login check on the
    agent's remote browser.
  - [S4] https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — While
    labeling, the agent misclicked "report spam" and "unsubscribe".
  - [S14] https://www.reddit.com/r/ClaudeAI/comments/1psk8mw/do_you_actually_use_the_claude_chrome_extension/
    — Only half the list was done overnight, after 200+ steps.
  - [S13] https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/
    — Cleaned up the inbox, unsubscribed and blocked senders.
  - [S7] https://creatoreconomy.so/p/are-ai-browsers-actually-useful-or-overhyped — Unsubscribing from one
    newsletter "took forever".
  - [S16] https://www.reddit.com/r/perplexity_ai/comments/1m2z5ja/deleted_by_user/ — Marking emails as read.
  - Strength: 7 sources, 1 measured.
- **Page behaviour:**
  - Reported: the agent opens each email in turn and finds the unsubscribe link inside it ([S7]). Row actions
    sit close together, which leads to misclicks ([S4]).
  - Expected: Gmail is an SPA with no full page loads. Row actions appear on hover, and an undo toast follows
    each action. Unsubscribe links open the sender's page in a new tab, with its own confirm form.
- **Needs sign-in:** Gmail or Outlook. Comet and Gemini can use API connectors instead of the web page
  ([S8], [S30]).

### Open and summarize recent emails, or pull their details into a sheet

- **What they do:**
  - Summarize the last five emails in Gmail ([S8]).
  - Summarize all emails from one newsletter sender ([S7]).
  - Summarize daily newsletters across Outlook and Gmail ([S16]).
  - Collect PR contacts from a month of Gmail into a new Google Sheet ([S30]).
  - Brief on upcoming meetings from the calendar plus news ([S12]).
- **Who:** both.
- **Evidence:**
  - [S8] https://www.consumerreports.org/electronics/artificial-intelligence/should-you-use-an-ai-browser-a2649165168/
    — Atlas clicked through five emails in 2.5 min. Comet, over an OAuth connection, took about 40 s.
  - [S7] https://creatoreconomy.so/p/are-ai-browsers-actually-useful-or-overhyped — Comet opened and read
    emails one by one "very slowly".
  - [S30] https://arstechnica.com/google/2026/02/tested-how-chromes-auto-browse-agent-handles-common-web-tasks/
    — The Gmail-to-Sheets task scored 1/10: the agent found two contacts and wrote them into the wrong cells.
  - [S16] https://www.reddit.com/r/perplexity_ai/comments/1m2z5ja/deleted_by_user/ — Newsletter and unread
    summaries.
  - [S12] https://openai.com/index/introducing-chatgpt-agent/ — Vendor example: the calendar briefing.
  - [S1] https://arxiv.org/html/2512.07828 — Search 49% and summarize 23% of email queries.
  - Strength: 6 sources, 1 measured.
- **Page behaviour:**
  - Reported: the agent opens a message, reads it and goes back to the list, once per email ([S7], [S8]).
  - Expected: Gmail keeps the list and message views in one SPA. Long threads collapse earlier messages.
- **Needs sign-in:** Gmail or Outlook.

### Write or edit a Google Doc, Sheet or slide deck

- **What they do:**
  - Create or edit documents and forms, Comet's third-largest task (6.6%); Google Docs is 67% of document
    queries and 79% of spreadsheet queries ([S1]).
  - Make a scatter plot in Google Sheets ([S22]).
  - Enter rows into a Sheet ([S30]).
  - Check and update a spreadsheet of fewer than 50 company websites and emails ([S2]).
  - Tidy Google Drive into folders ([S24]).
  - Make a slide deck in Canva ([S22]).
- **Who:** both; it leans toward work.
- **Evidence:**
  - [S1] https://arxiv.org/html/2512.07828 — Document and form editing is 7.8% of queries and spreadsheets
    4.0%; docs.google.com is the top site overall, at 12%.
  - [S22] https://fullstackeducator.substack.com/p/canvas-meet-comet-the-browser-that — The Sheets scatter
    plot came out correct once the agent was redirected into Sheets; the Canva deck was an incoherent stack
    of text boxes.
  - [S30] https://arstechnica.com/google/2026/02/tested-how-chromes-auto-browse-agent-handles-common-web-tasks/
    — Sheets data entry overwrote fields.
  - [S24] https://www.reddit.com/r/ChatGPTPro/comments/1mp2qbr/whats_the_most_surprising_thing_youve_done_with/
    — Drive cleanup asked permission for each file move, and creating folders was slow; stopped after an
    hour.
  - [S2] https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/
    — Spreadsheet work.
  - [S14] https://www.reddit.com/r/ClaudeAI/comments/1psk8mw/do_you_actually_use_the_claude_chrome_extension/
    — A simple Excel report "failed miserably".
  - Strength: 6 sources, 1 measured.
- **Page behaviour:**
  - Reported: the agent clicked Create, then OK, before naming a Drive folder, then had to find and rename it
    ([S24]).
  - Expected: Docs and Sheets draw on a canvas, so text and cells have few accessible elements. Edits go in by
    keyboard and autosave with a "Saving..." indicator. Canva is a canvas editor.
- **Needs sign-in:** Google, Canva or Microsoft account.

### Add events to a calendar from another list

- **What they do:**
  - Add vacation days to an iCloud calendar ([S24]).
  - Copy appointments from one site into Google Calendar, skipping duplicates ([S14]).
  - Find calendar conflicts and draft emails to move meetings ([S2]).
  - Find a free time in a busy calendar ([S10]).
  - Create a date night in Google Calendar ([S33]).
- **Who:** both.
- **Evidence:**
  - [S1] https://arxiv.org/html/2512.07828 — Calendar is 0.9% of queries; 71% of those create or edit events,
    and calendar.google.com is 50%.
  - [S24] https://www.reddit.com/r/ChatGPTPro/comments/1mp2qbr/whats_the_most_surprising_thing_youve_done_with/
    — Slow, with an approval for every event; the iCloud site crashed partway.
  - [S14] https://www.reddit.com/r/ClaudeAI/comments/1psk8mw/do_you_actually_use_the_claude_chrome_extension/
    — The appointments copy, done with Haiku, worked.
  - [S2] https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/
    — Conflicts found; the agent drafted emails but did not send them.
  - [S10] https://blog.google/products-and-platforms/products/chrome/gemini-3-auto-browse/ — Vendor example.
  - [S33] https://www.theverge.com/ai-artificial-intelligence/710020/openai-review-test-new-release-chatgpt-agent-operator-deep-research-pro-200-subscription
    — One of the agent's suggested tasks.
  - Strength: 6 sources, 1 measured (a small share).
- **Page behaviour:**
  - Reported: an approval prompt for each event, and the iCloud web app crashed mid-task ([S24]).
  - Expected: a modal event editor with date and time pickers; the grid re-renders after each save.
- **Needs sign-in:** Google or iCloud.

### Fill a long web form from a document (registrations, applications, government forms)

- **What they do:**
  - Fill tedious online forms, including from a PDF ([S10]).
  - Renew a driving licence or collect tax documents ([S10]).
  - Fill in a student registration form with radio buttons, dropdowns and text fields ([S31]).
  - File two trademarks in 88 steps ([S13]).
  - Fill application forms from a file of personal details ([S24]).
  - Fill a receipt survey for a free Whopper ([S24]).
  - Register for events or buy tickets ([S16]).
  - Enrol in City of Stockton services ([S11]).
- **Who:** everyday people.
- **Evidence:**
  - [S10] https://blog.google/products-and-platforms/products/chrome/gemini-3-auto-browse/ — Google's testers
    used it for forms, tax documents, licence renewals and expense reports.
  - [S31] https://lifehacker.com/tech/i-tested-geminis-auto-browse-feature-in-chrome — The demo form was
    filled accurately and left unsubmitted; same-page tasks were faster.
  - [S13] https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/
    — Trademark filing, timesheets and "tedious forms".
  - [S24] https://www.reddit.com/r/ChatGPTPro/comments/1mp2qbr/whats_the_most_surprising_thing_youve_done_with/
    — Application forms and the receipt survey.
  - [S16] https://www.reddit.com/r/perplexity_ai/comments/1m2z5ja/deleted_by_user/ — Event registration.
  - [S11] https://openai.com/index/introducing-operator/ — Forms as the first listed use, plus city services.
  - [S17] https://arxiv.org/html/2504.01382 — A measured failure: the agent omits steps such as clicking Submit
    after filling a form.
  - Strength: 7 sources (2 of them vendor); only the failure mode is measured.
- **Page behaviour:**
  - Reported: radio buttons, dropdowns and text fields on one page ([S31]); long multi-step flows ([S13]); the
    final confirmation is left to the user ([S13]).
  - Expected: multi-page wizards, validation on blur, fields that appear after earlier answers, file
    uploads, session timeouts, and a CAPTCHA at submit on government sites.
- **Needs sign-in:** varies; government portals and trademark offices need accounts.

### Search jobs and fill applications (LinkedIn, Indeed, Workday)

- **What they do:**
  - Search jobs on LinkedIn (60% of job-search queries), Naukri, ZipRecruiter, Indeed or Dice, and complete
    applications (66% of job-search queries) ([S1]).
  - Search jobs posted in the past 48 h across several job sites ([S2]).
  - Fill job applications with the resume open in another tab ([S16]).
  - Read LinkedIn job descriptions and compare them with a resume ([S2], [S13]).
  - Auto-apply by picking one of five resumes per job ([S29]).
- **Who:** both; tech users build their own tools.
- **Evidence:**
  - [S1] https://arxiv.org/html/2512.07828 — Job search and application is 3.5% of queries.
  - [S2] https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/
    — Each search across job sites takes 10–15 min; LinkedIn job descriptions were compared with a resume.
  - [S16] https://www.reddit.com/r/perplexity_ai/comments/1m2z5ja/deleted_by_user/ — Comet filled job
    applications.
  - [S28] https://www.reddit.com/r/ClaudeAI/comments/1ulkbg9/trying_to_auto_apply_for_jobs/ — Claude refused,
    citing terms of service. A tool fills the form and the user presses Submit. Workday filters were flagged
    as a problem.
  - [S29] https://www.reddit.com/r/ClaudeHomies/comments/1s3jt5e/how_are_you_guys_actually_using_claude_for_job/
    — Users search LinkedIn with Claude in Chrome or Playwright, apply, and worry about bot detection.
  - [S13] https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/
    — LinkedIn job pages are client-side rendered, so plain fetch fails.
  - Strength: 6 sources, 1 measured.
- **Page behaviour:**
  - Reported: LinkedIn job pages render client-side ([S13]).
  - Expected: LinkedIn's Easy Apply is a multi-step modal. Workday is a multi-page wizard that needs an
    account per employer, parses an uploaded resume to prefill fields (a long server wait), and uses
    typeahead dropdowns.
- **Needs sign-in:** LinkedIn, Indeed, or a Workday account per employer.

### Update a profile or message people on LinkedIn

- **What they do:**
  - Search professional profiles (54% of networking queries) and send connection requests or messages
    (31%); LinkedIn is 93% of these ([S1]).
  - Update a whole LinkedIn profile, photo included ([S13]).
  - Message LinkedIn connections in bulk ([S4]).
  - Write a LinkedIn comment on an article ([S22]).
  - Manage settings and profiles in general, 4.3% of all queries ([S1]).
- **Who:** both; it leans toward work.
- **Evidence:**
  - [S1] https://arxiv.org/html/2512.07828 — Professional networking is 3.6% of queries; linkedin.com is 9.4%
    of all agentic queries.
  - [S13] https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/
    — The profile update, done while the user ate lunch.
  - [S22] https://fullstackeducator.substack.com/p/canvas-meet-comet-the-browser-that — The comment was
    bland and written without reading the article.
  - [S4] https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — A user
    hoped to automate LinkedIn messaging.
  - Strength: 4 sources, 1 measured.
- **Page behaviour:**
  - Expected: an SPA with modals for each profile section, an infinite feed, a rich comment composer, photo
    upload with a crop dialog, and rate limits on connection requests.
- **Needs sign-in:** LinkedIn.

### Read, search or post on social media and messaging

- **What they do:**
  - Search posts or messages on Instagram (21% of social queries), X (18%), WhatsApp (14%) or Facebook (10%)
    ([S1]).
  - Summarize posts (35%), create posts (34%), engage with posts (29%) and send messages (21%) ([S1]).
  - Log into Reddit and post memes ([S2]).
  - Manage Tinder, from swiping to planning a date ([S13]).
  - Summarize a Facebook feed, which the user found not useful ([S16]).
- **Who:** both.
- **Evidence:**
  - [S1] https://arxiv.org/html/2512.07828 — Social media and messaging is 6.7% of queries, the largest
    media subtopic.
  - [S2] https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/
    — Posting memes to Reddit.
  - [S13] https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/
    — Tinder.
  - [S10] https://blog.google/products-and-platforms/products/chrome/gemini-3-auto-browse/ — Auto browse
    pauses before posting to social media.
  - [S16] https://www.reddit.com/r/perplexity_ai/comments/1m2z5ja/deleted_by_user/ — Summarizing a Facebook
    feed was not useful.
  - Strength: 5 sources, 1 measured. Posting is out of bounds for a read-only study; reading and searching
    are fine.
- **Page behaviour:**
  - Expected: infinite scroll, SPAs, rich composers, media uploads, and bot detection and rate limits.
- **Needs sign-in:** yes for all of these.

### Make or transfer a playlist or watchlist on a streaming site

- **What they do:**
  - Search and play music on Spotify (46% of music queries) or YouTube (40%), and manage playlists (26% of
    music queries) ([S1]).
  - Turn a radio station's played-songs page into a playlist ([S30]).
  - Transfer a Spotify playlist to YouTube ([S31]).
  - Build a Spotify playlist from a few artists ([S22], [S31]).
  - Pick a Netflix film using the user's YouTube history ([S15]), or curate a Mubi watchlist ([S4]).
- **Who:** everyday people.
- **Evidence:**
  - [S1] https://arxiv.org/html/2512.07828 — Music is 1.7% of queries and video 3.2%.
  - [S30] https://arstechnica.com/google/2026/02/tested-how-chromes-auto-browse-agent-handles-common-web-tasks/
    — On YouTube Music the agent could not find the buttons; Spotify worked on the first try.
  - [S31] https://lifehacker.com/tech/i-tested-geminis-auto-browse-feature-in-chrome — Both playlist tasks
    worked without a takeover.
  - [S22] https://fullstackeducator.substack.com/p/canvas-meet-comet-the-browser-that — On Spotify, the
    agent made two playlists instead of one.
  - [S15] https://www.reddit.com/r/perplexity_ai/comments/1lzck0g/best_thing_you_can_do_with_comet/ — The
    Netflix pick.
  - [S4] https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — The Mubi
    watchlist.
  - Strength: 6 sources, 1 measured.
- **Page behaviour:**
  - Reported: YouTube Music's controls were not found ([S30]). The agent will not watch a page for an hour
    and takes the list from the played-songs page instead ([S30]).
  - Expected: SPAs whose "..." menus and add buttons appear on hover, long virtualized lists, and media
    players that keep running.
- **Needs sign-in:** Spotify or Google.

### Play a browser game

- **What they do:**
  - Play online games, 76.8% of games queries; on chess.com (33%), Steam, NYT Games (14%), Roblox or
    Human Benchmark ([S1]).
  - Wordle, NYT Mini and Connections ([S22]).
  - 2048 ([S30]).
  - Cookie Clicker, Minesweeper, Sudoku and Minecraft, which failed after 40 min ([S2], [S4]).
- **Who:** everyday people. People try it as a demo; it is not a chore.
- **Evidence:**
  - [S1] https://arxiv.org/html/2512.07828 — Online games are 3.1% of queries.
  - [S22] https://fullstackeducator.substack.com/p/canvas-meet-comet-the-browser-that — Wordle solved; the
    Mini answers scraped from the web; Connections ended in aimless clicks.
  - [S30] https://arstechnica.com/google/2026/02/tested-how-chromes-auto-browse-agent-handles-common-web-tasks/
    — No arrow keys; 20–30 s per move; 149 moves in 20 min.
  - [S4] https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — The
    40-minute failures.
  - [S2] https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/
    — Cookie Clicker.
  - Strength: 5 sources, 1 measured.
- **Page behaviour:**
  - Reported: games need on-screen controls because arrow keys are unsupported ([S30]).
  - Expected: canvas or grid boards with animations after each move.
- **Needs sign-in:** no (NYT Games needs a subscription for some puzzles).

### Use a comparison site's filters to pick a plan or service

- **What they do:**
  - Find a 12–24 month electricity plan on powertochoose.org for a given usage, ZIP code and utility, and
    return its fact sheet ([S30]).
  - Get quotes for plumbers and electricians ([S10]); Thumbtack is an Operator partner ([S11]).
  - Search apartments with filters ([S10], [S27]).
  - Compare flower-delivery services that can deliver by Saturday ([S33]).
- **Who:** everyday people.
- **Evidence:**
  - [S30] https://arstechnica.com/google/2026/02/tested-how-chromes-auto-browse-agent-handles-common-web-tasks/
    — Scored 10/10: dropdowns, filters and sorting worked within a couple of minutes, and OpenAI's agent
    earlier gave a similar answer.
  - [S10] https://blog.google/products-and-platforms/products/chrome/gemini-3-auto-browse/ — Vendor examples:
    quotes and apartments.
  - [S27] https://www.cnn.com/2026/09/23/tech/ai-agent-restaurant-reservations-instinct-resy-cec — People
    use personal agents to find apartments.
  - [S33] https://www.theverge.com/ai-artificial-intelligence/710020/openai-review-test-new-release-chatgpt-agent-operator-deep-research-pro-200-subscription
    — Flowers: the agent leaned on "best of" articles rather than the stores' own sites.
  - Strength: 4 sources, anecdote.
- **Page behaviour:**
  - Reported: filter dropdowns and a sorted results table, then a fact sheet ([S30]).
  - Expected: the fact sheet is a PDF that opens in a new tab or downloads; listing sites have maps and
    paginated results.
- **Needs sign-in:** no.

### Do account chores: cancel subscriptions, delete accounts, check bills, change settings

- **What they do:**
  - Manage settings and profiles (58% of account-management queries) and register or log in (31%) ([S1]).
  - Check whether bills are paid, manage subscriptions, and file expense reports ([S10]).
  - Cancel subscriptions ([S27]).
  - Delete hundreds of old online accounts ([S16]).
  - Analyse investments on TradingView (47% of investment queries); buying or selling stocks is 7.8% of
    investment queries ([S1]).
- **Who:** everyday people.
- **Evidence:**
  - [S1] https://arxiv.org/html/2512.07828 — Account management is 7.4% of queries and investments and
    banking 2.3%.
  - [S10] https://blog.google/products-and-platforms/products/chrome/gemini-3-auto-browse/ — Vendor examples:
    bills, subscriptions and expenses.
  - [S27] https://www.cnn.com/2026/09/23/tech/ai-agent-restaurant-reservations-instinct-resy-cec — People
    cancel subscriptions and make doctor's appointments with agents.
  - [S16] https://www.reddit.com/r/perplexity_ai/comments/1m2z5ja/deleted_by_user/ — Deleting accounts; a
    reply notes subscriptions are made hard to cancel on purpose.
  - [S33] https://www.theverge.com/ai-artificial-intelligence/710020/openai-review-test-new-release-chatgpt-agent-operator-deep-research-pro-200-subscription
    — ChatGPT agent refused to set up a bank transfer.
  - Strength: 5 sources, 1 measured. Most of these acts are prohibited in a read-only study; reading a
    settings or billing page is the testable part.
- **Page behaviour:**
  - Expected: retention flows with several steps and offers before a cancel, confirm dialogs, emailed codes,
    two-factor prompts, and settings pages that save in place.
- **Needs sign-in:** yes for all of these.

### Search a small site's own directory or list

- **What they do:**
  - Search a German town's online lost-and-found for a wallet ([S4]).
  - Go through a clinic's therapists and pick the best fit ([S19]).
  - Find a desk of given dimensions on small furniture sites ([S19]).
  - Walk a store locator state by state ([S24]).
  - Find allergen-free protein bars and local stores that sell them ([S24]).
  - Find specialists and schedule appointments ([S12]).
- **Who:** everyday people.
- **Evidence:**
  - [S4] https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — The agent
    misclicked buttons it said were too small.
  - [S19] https://www.reddit.com/r/ChatGPT/comments/1m9bv7d/i_tested_openais_20month_agent_so_you_dont_have_to_it_cant_shop_book_or_reserve_anything
    — Small sites without bot walls worked, taking up to 20 min with backtracking.
  - [S24] https://www.reddit.com/r/ChatGPTPro/comments/1mp2qbr/whats_the_most_surprising_thing_youve_done_with/
    — The locator task got stuck on a state with no locations (Alaska).
  - [S12] https://openai.com/index/introducing-chatgpt-agent/ — Vendor example: specialists and appointments.
  - Strength: 4 sources, anecdote.
- **Page behaviour:**
  - Reported: small controls and empty results states trip the agent ([S4], [S24]).
  - Expected: paginated directories, store-locator maps, and third-party booking widgets in iframes.
- **Needs sign-in:** no to search; booking may need one.

## 2. Sites named most often

"Sources" counts the 33 sources above that name the site in a task. "Comet share" is the site's share of all
Comet agentic queries ([S1]).

| Site | Sources | Comet share |
|---|---|---|
| Any online grocery store (Instacart, Walmart, H-E-B, Kroger, Whole Foods, BigBasket, Safeway, Stop & Shop) | 11 | n/a |
| Gmail | 10 | email, all providers: 11.2% (Gmail is 70% of email) |
| Amazon | 9 | 3.5% |
| YouTube and YouTube Music | 7 | 7.0% |
| Google Calendar or iCloud Calendar | 7 | about 0.5% |
| LinkedIn | 6 | 9.4% |
| Google Docs, Sheets or Drive | 5 | 12.0% |
| Instacart | 5 | n/a |
| Spotify | 4 | 0.8% |
| Target | 4 | n/a |
| Walmart | 3 (+1 search snippet) | n/a |
| Canvas | 3 (+1 search snippet) | 1.4% |
| Etsy | 2 | n/a |
| OpenTable | 3 | about 0.02% |
| Google Maps | 3 | 2.2% |
| Airbnb | 3 | about 0.4% |
| Outlook | 3 | in the email figure |
| Notion | 3 | 1.1% |
| Resy | 2 | n/a |
| Booking.com | 2 | 1.0% |
| Uber Eats | 2 | about 0.01% |
| Canva | 2 | 1.5% |
| chess.com / NYT Games | 2 | 1.0% / 0.4% |
| Coursera, NetAcad, McGraw Hill Connect | 1 (+1 search snippet) | 2.0% / 1.8% / 1.1% |
| Skyscanner | 1 | 1.0% |
| Instagram, X, WhatsApp, Facebook | 1 (plus the Reddit and Tinder anecdotes) | 2.6%, 2.0%, about 0.9%, 1.8% |

Other sites named once: Mubi, Wanderlog, PlayStation Store, powertochoose.org, Neocities, TradingView,
Kroger, H-E-B, BigBasket, Whole Foods, Stop & Shop, Best Buy, Hipcamp, StubHub, Thumbtack, Priceline,
DoorDash, Netflix, Datawrapper, Elementor, Salesforce, Sora and Hiring.cafe.

## 3. What people say goes wrong

- **Sites block agents.** Amazon's error page, Best Buy, Walmart and Target blocked ChatGPT agent's cloud
  browser, and JavaScript-heavy sites failed ([S19]).
- **Some grocers block AI agents** ([S20]).
- **Google refused Gmail logins** from the agent's remote browser ([S24]).
- **Resy bans accounts** whose agents poll for tables ([S26], [S27]).
- **Legal blocks.** Amazon sued Perplexity and won an injunction keeping Comet off Amazon (March 2026); it was
  vacated in August 2026 ([S32], [S6]).
- **Pop-ups and modals.** Walmart's language pop-up stopped Atlas ([S18]).
- **Not signed in.** Without a Walmart sign-in there was no store and no stock data ([S18]).
- **Hover-only controls are unreachable.** The agent looped on Neocities' hover menu and could not find
  YouTube Music's buttons ([S30]).
- **Small buttons are misclicked**, as on the lost-and-found site ([S4]).
- **Destructive misclicks.** While labeling, the agent hit Gmail's "report spam" and "unsubscribe" ([S4]).
- **Filters and sorting are the top error.** They are 57.7% of Operator's failures in Online-Mind2Web, with
  navigation errors at 19.6% ([S17]).
- **Numbers, dates and constraints are ignored.** Online-Mind2Web measured this ([S17]); the PlayStation test
  missed PS5 versus PS4 ([S30]); the Etsy test used "vintage" instead of "vintage-style" ([S33]).
- **Steps are skipped or the agent stops early.** It does not click Submit, does not open detail pages
  ([S17]), and stops before the end of page 2 ([S30]).
- **False completion.** The agent said lamps were in the user's Etsy cart when they were not ([S33]); Google
  warns of tasks reported done that were not ([S31]).
- **Slow.** Etsy took 50 min ([S33]), groceries 55 min ([S3]), PlayStation 15 min ([S30]), and unsubscribing
  took 200+ steps for half a list ([S14]).
- **It will not wait on a page over time**, such as listening to a live stream for an hour ([S30]).
- **A confirmation before every action is tedious**, as with iCloud events, Drive moves and wishlist adds
  ([S24], [S30]).
- **Spreadsheet entry goes wrong.** Sheets fields were overwritten ([S30]) and an Excel report failed ([S14]).
- **Shortcuts that defeat the goal.** The agent added notes instead of map pins in Wanderlog ([S14]).
- **Wrong stock or price data.** Kroger items were reported out of stock when they were not ([S24]); Trader
  Joe's was said to have no online prices ([S20]).
- **The search is narrow.** The agent checks only well-known retailers or leans on "best of" articles
  ([S20], [S33]).
- **Lost state.** Navigating away lost the conversation ([S33]); extension runs keep no history ([S13]).
- **Usage limits.** Agents burn through usage quickly and loop for 18 min ([S14], [S19]).
- **Unrequested actions.** An agent booked a restaurant with a 100% cancellation charge ([S27]).
- **Prompt injection** can leak data or trigger purchases ([S6], [S31]).
- **Refusals.** Agents refused auto-applying to jobs (terms of service) ([S28]), bank transfers ([S33]), and
  public wiki edits ([S30]).
- **Tasks rot.** 47% of crowdsourced real-site tasks were invalid or outdated after about two years ([S17]).

## 4. Sources read

- [S1] https://arxiv.org/html/2512.07828 — Perplexity and Harvard telemetry on Comet agent use (Dec 2025).
- [S2] https://www.reddit.com/r/OpenAI/comments/1majcf4/what_are_some_good_use_cases_of_agent_mode_that/ —
  r/OpenAI thread on agent use cases (Jul 2025).
- [S3] https://www.reddit.com/r/OpenAI/comments/1m9u7e6/agent_mode_ordered_this_grocery_haul/ — r/OpenAI
  grocery order (Jul 2025).
- [S4] https://www.reddit.com/r/OpenAI/comments/1m85lag/agent_mode_what_are_you_doing_with_it/ — r/OpenAI
  thread "what are you doing with it" (Jul 2025).
- [S5] https://www.reddit.com/r/ChatGPT/comments/1tolh94/anyone_who_regularly_uses_ai_agents_for_personal/ —
  r/ChatGPT thread on personal-life agents; mostly chat uses (May 2026).
- [S6] https://www.washingtonpost.com/opinions/interactive/2026/artificial-intelligence-browser-test-chatgpt/
  — Washington Post test of four AI browsers (Jan 2026).
- [S7] https://creatoreconomy.so/p/are-ai-browsers-actually-useful-or-overhyped — Six-task test of Atlas,
  Comet and Dia; partly paywalled (Nov 2025).
- [S8] https://www.consumerreports.org/electronics/artificial-intelligence/should-you-use-an-ai-browser-a2649165168/
  — Consumer Reports test of Atlas, Comet and Copilot Mode (Nov 2025).
- [S9] https://www.wsj.com/tech/personal-tech/ai-browsers-atlas-gemini-comet-dia-0d16c0a7 — WSJ on AI
  browsers; paywalled, lede and search snippet only (Oct 2025).
- [S10] https://blog.google/products-and-platforms/products/chrome/gemini-3-auto-browse/ — Google's launch of
  Chrome auto browse (Jan 2026; vendor).
- [S11] https://openai.com/index/introducing-operator/ — OpenAI's Operator launch (Jan 2025; vendor).
- [S12] https://openai.com/index/introducing-chatgpt-agent/ — OpenAI's ChatGPT agent launch (Jul 2025;
  vendor).
- [S13] https://www.reddit.com/r/ClaudeAI/comments/1v21gko/what_are_the_best_realworld_uses_for_the_claude/
  — r/ClaudeAI thread on Claude in Chrome uses (2026).
- [S14] https://www.reddit.com/r/ClaudeAI/comments/1psk8mw/do_you_actually_use_the_claude_chrome_extension/ —
  r/ClaudeAI thread "do you actually use it" (Dec 2025).
- [S15] https://www.reddit.com/r/perplexity_ai/comments/1lzck0g/best_thing_you_can_do_with_comet/ —
  r/perplexity_ai Comet uses (Jul 2025).
- [S16] https://www.reddit.com/r/perplexity_ai/comments/1m2z5ja/deleted_by_user/ — r/perplexity_ai "How are
  you guys using Comet?" (Jul 2025).
- [S17] https://arxiv.org/html/2504.01382 — Online-Mind2Web: 300 tasks on 136 real sites, with an error
  analysis.
- [S18] https://www.zdnet.com/article/i-let-chatgpt-atlas-do-my-walmart-shopping-for-me-heres-how-the-ai-browser-agent-did/
  — ZDNET Atlas Walmart test (Oct 2025).
- [S19] https://www.reddit.com/r/ChatGPT/comments/1m9bv7d/i_tested_openais_20month_agent_so_you_dont_have_to_it_cant_shop_book_or_reserve_anything
  — r/ChatGPT critical test and replies (Jul 2025).
- [S20] https://www.cnet.com/tech/services-and-software/meta-muse-and-chatgpt-dots-ai-agents-save-groceries/
  — CNET cheapest-groceries test (Nov 2026).
- [S21] https://www.reddit.com/r/Professors/comments/1neesb9/google_will_now_create_answers_for_any_test_or/ —
  r/Professors on Chrome's answer overlay on quizzes (Sep 2025).
- [S22] https://fullstackeducator.substack.com/p/canvas-meet-comet-the-browser-that — An educator's Comet
  tests, including Canvas (Jul 2025).
- [S23] https://menlovc.com/perspective/2026-the-state-of-consumer-ai/ — Menlo Ventures survey of US adults
  (Sep 2026).
- [S24] https://www.reddit.com/r/ChatGPTPro/comments/1mp2qbr/whats_the_most_surprising_thing_youve_done_with/
  — r/ChatGPTPro "most surprising thing" (Aug 2025).
- [S25] https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex — OpenAI help centre: agent mode
  no longer available (search snippet only).
- [S26] https://www.reddit.com/r/FoodNYC/comments/1wabpwo/people_are_now_using_ai_agents_to_help_them_get/ —
  r/FoodNYC on agents and Resy bans (Sep 2026).
- [S27] https://www.cnn.com/2026/09/23/tech/ai-agent-restaurant-reservations-instinct-resy-cec — CNN on
  personal agents and restaurant reservations (Sep 2026).
- [S28] https://www.reddit.com/r/ClaudeAI/comments/1ulkbg9/trying_to_auto_apply_for_jobs/ — r/ClaudeAI on
  auto-applying to jobs (2026).
- [S29] https://www.reddit.com/r/ClaudeHomies/comments/1s3jt5e/how_are_you_guys_actually_using_claude_for_job/
  — r/ClaudeHomies job-search workflows (2026).
- [S30] https://arstechnica.com/google/2026/02/tested-how-chromes-auto-browse-agent-handles-common-web-tasks/
  — Ars Technica's six-task test of auto browse (Feb 2026).
- [S31] https://lifehacker.com/tech/i-tested-geminis-auto-browse-feature-in-chrome — Lifehacker's test of
  about a dozen auto-browse tasks (Dec 2026).
- [S32] https://ailawsuittracker.com/cases/amazon-com-services-llc-v-perplexity-ai-inc-3-25-cv-09514/ — Amazon
  v. Perplexity: injunction granted Mar 2026; search snippets say the Ninth Circuit vacated it on 2026-08-04.
- [S33] https://www.theverge.com/ai-artificial-intelligence/710020/openai-review-test-new-release-chatgpt-agent-operator-deep-research-pro-200-subscription
  — The Verge's ChatGPT agent shopping test (Jul 2025).
- Read but not used:
  - https://www.wired.com/story/google-chrome-auto-browse/ — paywalled; only reader comments loaded.
- Search-result pages also read: about 13 Google pages and 3 DuckDuckGo pages. Google showed a bot check once;
  I switched to DuckDuckGo and did not answer it.
