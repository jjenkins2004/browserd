# Pull rows from paginated or infinite-scroll pages into CSV

Probed 2026-12-14 on the Research profile, signed out. "Tried" means I loaded the page and ran a read-only action
(a scroll, a Next or More click, a link click) with a script and timed what changed. Timings are from that one try.
Earlier research (tech.md, 6 anecdotal sources) names an admin table, a discography, X followers, a conference
schedule and LinkedIn jobs as the usual targets. The sites below are public and work signed out.

## Workflows

### 1. Scroll an infinite list to a target count (startup directory)

- **Steps:** open the YC company directory; filter to a batch or industry; scroll to the bottom; wait for more cards;
  repeat until 100 companies are loaded; read name, one-liner, batch and location for each into CSV.
- **Sites:** https://www.ycombinator.com/companies, https://store.steampowered.com/search/?term=puzzle (same
  pattern for games), https://quotes.toscrape.com/scroll (practice site).
- **Gets:** a CSV of 100 rows with 4 columns, and the count.
- **Done when:** 100 distinct rows are collected, or no new rows appear after a scroll.
- **Needs sign-in:** no.
- **Page behaviour seen:** YC: 40 cards at load, one scroll to the bottom gave 60 within 2 s. Steam: 50 rows at load,
  one scroll gave 100 within 2.5 s, with "showing 1 - 50 of 46433" in the header not updating the same moment.
  Quotes scroll: 10 quotes, then 20 after a 1.5 s scroll. Each scroll is a fetch then an append; the page height grows.
- **Wait cases:** c09, c14, c08, c30.

### 2. Click "More" to append rows (load-more button)

- **Steps:** open a product list; click More; wait for the new rows; repeat until the button is gone; copy
  name, price and rating of every product into CSV.
- **Sites:** https://webscraper.io/test-sites/e-commerce/more/computers/laptops (test site),
  LinkedIn public jobs https://www.linkedin.com/jobs/search?keywords=data%20analyst&location=United%20States
  ("See more jobs" button after the first scroll batch).
- **Gets:** every product on the list as CSV with its count.
- **Done when:** the More button is absent or no new rows appear after a click.
- **Needs sign-in:** no.
- **Page behaviour seen:** webscraper.io: 12 cards, one click gave 24 within 1.5 s, no spinner caught. LinkedIn:
  60 cards at load, a scroll added 10 more in 2.5 s, a show-more button was present and a sign-in modal was already
  in the DOM (it can cover the list and block clicks on it).
- **Wait cases:** c06, c09, c19, c22.

### 3. Page through numbered server-rendered pages

- **Steps:** search a listings site, set a filter (price or location), read the rows, click Next, read the rows
  again, repeat for 5 pages, write rows to CSV.
- **Sites:** https://www.rightmove.co.uk/property-to-rent/find.html?searchType=RENT&locationIdentifier=REGION%5E87490,
  https://news.ycombinator.com/ (More link, 30 rows a page), https://books.toscrape.com/ (Next link, 20 books a page),
  https://openlibrary.org/search?q=machine+learning (20 rows a page).
- **Gets:** about 100 rows over 5 pages, with the title, price or points and link of each.
- **Done when:** 5 pages are read, or the Next link is gone.
- **Needs sign-in:** no.
- **Page behaviour seen:** HN, Books to Scrape and Open Library are plain server-rendered pages: Next is a full
  navigation, no spinner. Rightmove: 50 cards on load, a Next control present; ads sit between cards.
- **Wait cases:** c13, c27, c28, c29, c22.

### 4. Page through a table that re-fetches rows in place (AJAX table)

- **Steps:** open a data table; set rows per page; click Next; wait for the rows to change; read them; repeat;
  type a search term in the table filter and read the filtered rows.
- **Sites:** https://datatables.net/examples/server_side/simple.html (redirects to
  /examples/core/server_side/simple.html), https://www.scrapethissite.com/pages/ajax-javascript/ (Oscar films by year).
- **Gets:** all rows of the table for one year or filter as CSV.
- **Done when:** the last page's Next button is disabled, or the year's films are all read.
- **Needs sign-in:** no.
- **Page behaviour seen:** DataTables: Next click replaced the first row's text after 262 ms with a "processing"
  indicator. Scrapethissite: clicking a year gave 16 film rows after about 1.7 s, a loading indicator first, and
  the URL got a hash (#2015) with no reload.
- **Wait cases:** c06, c11, c14, c15, c05.

### 5. Read a long list that arrives in one page (local sort and filter)

- **Steps:** open a ranking page or a Wikipedia table; sort by a column or filter; read all rows; write the
  columns asked for.
- **Sites:** https://www.imdb.com/chart/top/ (250 rows), https://en.wikipedia.org/wiki/List_of_largest_companies_by_revenue
  (two wikitables, 52 and 14 rows, both sortable), https://arxiv.org/list/cs.AI/recent?skip=0&show=100.
- **Gets:** the top 50 rows as CSV; or all 100 arXiv entries with ID and title.
- **Done when:** the row count matches the page's stated total.
- **Needs sign-in:** no.
- **Page behaviour seen:** IMDb: all 250 items in the DOM after a 2.3 s settle, with sponsored blocks around;
  Wikipedia and arXiv: static, no change after load. Sorting a Wikipedia column reorders in place instantly.
- **Wait cases:** c01, c05, c22, c27.

### 6. Job listings across pages (job board)

- **Steps:** search "data analyst" in a location; set a date-posted or remote filter; read the cards; click Next
  or scroll for more; open the first posting from a card; copy title, company, pay and location into CSV.
- **Sites:** https://www.indeed.com/jobs?q=data+analyst&l=Remote, https://au.seek.com/data-analyst-jobs,
  LinkedIn public jobs (see 2).
- **Gets:** 30 job rows with title, company, pay and location.
- **Done when:** 30 rows are collected.
- **Needs sign-in:** no, but each board may show sign-in prompts.
- **Page behaviour seen:** Indeed: 16 cards after load, a Next link present, and a dialog element already in the
  page. Seek: 32 cards, no Next link by that selector (it may be a different control); the redirect from
  seek.com.au to au.seek.com is a regional redirect.
- **Wait cases:** c13, c06, c16, c19, c22.

### 7. Rental or classified listings with a virtualized or hash-routed pager

- **Steps:** open a city's classified search; set a max price; read the visible results; click next; read again;
  write each listing's title, price and area to CSV.
- **Sites:** https://sfbay.craigslist.org/search/apa?max_price=3000, https://www.kijiji.ca/b-bikes/city-of-toronto/c644l1700273,
  https://www.zillow.com/homes/for_rent/Austin,-TX_rb/.
- **Gets:** 30 listings with title and price.
- **Done when:** 30 rows are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Craigslist redirected to craigslist.org/search/area/sfbay and its hash changed
  (#search=1~gallery to #search=2~grid~357) after my scroll; the header read "358 - 367 of 9,294", so it
  windows results by scroll position rather than adding to the list, and my card selector found none. Kijiji: header
  "4,665 results" in the text, no card matched my selector, so the cards use other markup. Zillow loaded
  ("23,695 rentals") signed out this time.
- **Wait cases:** c14, c15, c16, c22, c09.

### 8. Product Hunt or news leaderboard by day

- **Steps:** open one day's leaderboard; scroll to load the rest; read rank, name, tagline and votes; go to the
  previous day; repeat for 3 days.
- **Sites:** https://www.producthunt.com/leaderboard/daily/2026/12/10, https://news.ycombinator.com/front?day=2026-12-10.
- **Gets:** a CSV of the top 30 per day for 3 days.
- **Done when:** 3 days of 30 rows are collected.
- **Needs sign-in:** no.
- **Page behaviour seen:** Product Hunt's tab title was "Just a moment..." at open (an interstitial), then settled
  to the real page within about 4 s without my input; 43 links at load, 61 after one scroll in 2 s. HN is static.
- **Wait cases:** c26, c09, c15, c16, c22.

### 9. Search results with a result count, then export top N (repository or package search)

- **Steps:** search "mcp server" in repositories; read the result count; set a language or sort filter; read the
  first page; open page 2; copy name, description, language, stars and updated time into CSV.
- **Sites:** https://github.com/search?q=mcp+server&type=repositories, https://www.npmjs.com/search?q=mcp,
  https://pypi.org/search/?q=mcp.
- **Gets:** 20 rows and the total count ("216k").
- **Done when:** 20 rows are read.
- **Needs sign-in:** no (GitHub's search is open signed out for repositories).
- **Page behaviour seen:** GitHub: the text was ready after about 2.4 s; "216k results" and "Updated 3 hours ago"
  already in; the page is a single-page app that swaps results on filter without a reload. npm and PyPI not tried.
- **Wait cases:** c12, c14, c15, c06.

### 10. Collect detail-page fields for each row (list, then open each)

- **Steps:** open a category list; for the first 10 items, open each item page; read the price, stock and
  description; go back; write one CSV row per item.
- **Sites:** https://books.toscrape.com/catalogue/category/books/travel_2/index.html, https://openlibrary.org/search?q=machine+learning,
  https://www.scrapethissite.com/pages/forms/ (team stats table, pager).
- **Gets:** 10 rows, each with list and detail fields.
- **Done when:** 10 items are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Books to Scrape: 50 category links in the side list, 20 book links per page, each book a
  full page load with images (a late image shifts layout on the list). Navigating back restores the list at the
  prior scroll.
- **Wait cases:** c13, c27, c22.

### 11. Filter-then-collect on a listings site (filter widgets that refetch)

- **Steps:** open a search with a filter bar; set price, then another filter; wait for the list to refresh; read
  the count in the header; read the first 20 rows.
- **Sites:** https://store.steampowered.com/search/?term=puzzle (price slider, tags), https://www.rightmove.co.uk/ (price, beds),
  https://au.seek.com/data-analyst-jobs (salary, work type).
- **Gets:** the filtered count and 20 rows.
- **Done when:** the header count matches the filter and 20 rows are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** on Steam the header count ("46433") sits in the page before and after; I did not click a
  filter. Filter clicks were not tried here; the lists above re-render in place per their markup.
- **Wait cases:** c06, c08, c14, c22.

## Sites to avoid

- **Indeed:** it loaded signed out for me, but job boards like it commonly escalate to a bot check on repeat visits; keep to one page.
- **Craigslist:** a hash-routed, scroll-windowed list makes "all rows" ambiguous; use only for a single viewport count.
- **LinkedIn:** a sign-in modal is in the page from load, and deeper pages lead to a login wall.
- **Product Hunt:** the first paint is an interstitial titled "Just a moment..."; do not click it; wait for it to clear.
- **X.com, Zillow after several visits:** known to block or require sign-in (the research reports and Reddit threads say so); I did not
  reach X.
- **Kijiji, Seek:** load fine, but the list markup is custom, so reading rows by text is more reliable than by selector.
