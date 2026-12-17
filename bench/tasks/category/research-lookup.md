# Look up facts across reference pages and summarize

Read 2026-12-14 in browserd (Research profile). Each site below was opened and its first read-only steps tried
(search URL, open result, read text). Timings are from the queue reports (navigation plus a wait for 1.5-3 s of
quiet), so treat them as rough. Keyboard typing into a search box was tried only on MDN; on Wikipedia the search
box has no name browserd's `click name` matched (Vector 2022 collapses it behind a "Search" link), so
autocomplete there was not seen.

## Workflows

### Read a number off a GitHub repo and compare it
- **Steps:** open the repo page; read stars, forks, license and the latest release; open the Issues tab; click
  "Closed" to see the count; optionally open a second repo and compare.
- **Sites:** https://github.com/microsoft/playwright, https://github.com/search?q=browser+automation+mcp&type=repositories&s=stars&o=desc, https://www.npmjs.com/package/express
- **Gets:** stars, forks, latest release tag and age, open versus closed issue counts for two repos.
- **Done when:** every requested number is in the answer, with the repo each belongs to.
- **Needs sign-in:** no (the Star and Fork buttons link to a login page; leave them).
- **Page behaviour seen:** repo page was server-rendered and complete on load (star count "103k" in the
  button, exact count in a sidebar). Clicking the Closed tab changed the URL and list without a full reload
  (partial page swap, ~1.8 s to settle). Search results rendered server-side and sorted by star count through
  the URL. The issues list is long, with a label button per row. Counts in the Issues tab header lag the list.
- **Wait cases:** c13, c15, c06, c12.

### Find the newest papers on a topic on arXiv and read abstracts
- **Steps:** search arXiv for a topic sorted newest first (or open a category's "recent" list); read the result
  count and the first 5 titles; open one result's abs page; read title, authors, submission date and abstract.
- **Sites:** https://arxiv.org/search/?query=speculative+decoding&searchtype=all&order=-announced_date_first, https://arxiv.org/list/cs.CL/recent?show=50, https://arxiv.org/abs/1706.03762
- **Gets:** a list of 5 paper titles with dates and one abstract summarized, or the total entry count for a day.
- **Done when:** the 5 titles and the requested field of the chosen paper are written down.
- **Needs sign-in:** no.
- **Page behaviour seen:** old, fully server-rendered pages. Search loaded in 1.4 s with "Showing 1-50 of
  1,119 results"; the list page gave 50 entries and "Total of 668 entries"; the abs page loaded in 0.2 s. No
  spinners, no scripts that change content. A page-text read right after load is already final.
- **Wait cases:** c12, c13.

### Look up a paper's metadata on a scholar index
- **Steps:** search a title on Semantic Scholar (or Google Scholar), sort by recency or citations, read the first
  3 results with year, venue and TLDR; open the top result.
- **Sites:** https://www.semanticscholar.org/search?q=speculative%20decoding&sort=pub-date, https://scholar.google.com/scholar?q=attention+is+all+you+need
- **Gets:** title, authors, year and citation count of the top 3 results.
- **Done when:** three records with the requested fields are listed.
- **Needs sign-in:** no.
- **Page behaviour seen:** Semantic Scholar is a single-page app: the shell appeared at once, results were
  filled in after ~3.9 s of quiet (a skeleton first, then cards), and the Sort control re-fetches without
  navigation. Google Scholar answered server-rendered in under 1 s ("About 9,790,000 results") with no bot
  check this time, but it blocks after a few queries on other days.
- **Wait cases:** c14, c15, c06, c13, c12.

### Find a biomedical paper and its abstract on PubMed
- **Steps:** open the PubMed search URL for a term, apply a year filter, open the first result, read the abstract.
- **Sites:** https://pubmed.ncbi.nlm.nih.gov/?term=intermittent+fasting, https://pubmed.ncbi.nlm.nih.gov/?term=intermittent+fasting+randomized&filter=years.2024-2026&sort=date
- **Gets:** the first 5 titles, journal and year, plus one abstract.
- **Done when:** the abstract of the chosen result is read.
- **Needs sign-in:** no.
- **Page behaviour seen:** the first request returned a "Checking your browser before accessing pubmed..." page
  that said "click here if not redirected after 5 seconds" (a JavaScript interstitial, not a CAPTCHA). A second
  navigation a few seconds later loaded results (about 5 s until the page was quiet). A site banner about NIH
  terminology sits above the content.
- **Wait cases:** c16, c26, c13, c12.

### Read docs: search the docs and open a reference page (MDN, Python docs)
- **Steps:** open the docs home; open the search box and type part of an API name; pick the suggestion; read the
  syntax and one parameter. On Python docs, open a library page and read a function signature, optionally switch
  the version in the version menu.
- **Sites:** https://developer.mozilla.org/en-US/, https://docs.python.org/3/library/asyncio-task.html
- **Gets:** a signature, a parameter description, and the version that added a feature.
- **Done when:** the quoted fact is on screen and its page URL is noted.
- **Needs sign-in:** no.
- **Page behaviour seen:** MDN: the search button opens an overlay; typing "Intersection" showed a suggestion
  list within about 0.3 s, highlighting the matched text, about 8 suggestions plus "Site search for...". The
  full search results page (`/en-US/search?q=`) loaded its shell and, within 2 s of quiet, showed no result
  list in the text read (results arrive after the shell, via a fetch). Python docs: static server-rendered page,
  language and version menus are plain links.
- **Wait cases:** c03, c11, c14, c13, c05.

### Look up a fact on Wikipedia and follow links
- **Steps:** search a term; land on the article (a search with an exact match redirects to it); read the infobox
  or a section; follow one link; or sort a table in an article.
- **Sites:** https://en.wikipedia.org/w/index.php?search=Voyager+1&ns0=1, https://en.wikipedia.org/wiki/List_of_largest_cities, https://en.wikipedia.org/wiki/Special:Search?search=Marie+Cur&fulltext=1
- **Gets:** a date, a figure from the infobox, or a list of 5 items from a table, with the section it came from.
- **Done when:** the value is found and its article is named.
- **Needs sign-in:** no (Create account and Log in are links).
- **Page behaviour seen:** a search for "Voyager 1" redirected to /wiki/Voyager_1 (redirect). The article is
  large (a view of ~5,400 lines, with ~4,000 of them the references), complete on load in about 1.4 s, with
  no spinners. A partial title ("Marie Cur") gave a full-text results page of 280 results, in about 1 s.
  Tables are sortable, and `table.sortable` sorts locally with no fetch.
- **Wait cases:** c12, c16, c13, c05, c27.

### Compute or look up something with Wolfram Alpha
- **Steps:** open the query URL; wait for the result pods; read "Result"; optionally follow "Assuming ..." to a
  different interpretation.
- **Sites:** https://www.wolframalpha.com/input?i=population+of+France+divided+by+population+of+Spain, https://www.wolframalpha.com/input?i=distance+from+Tokyo+to+Paris
- **Gets:** a computed number with its unit.
- **Done when:** the result pod shows a value and not just the headings.
- **Needs sign-in:** no (Pro upsell is visible but ignorable).
- **Page behaviour seen:** the shell and the pod titles ("Input interpretation:", "Result:") appeared first, and
  the values came in later (images and pods; after 20 s the Tokyo-Paris page still gave its values mostly as
  images, with little text). The first read at 5 s had headings but no values. Pods load in a staggered way.
- **Wait cases:** c14, c08, c06, c22.

### Look up a statistic on a government or international data site
- **Steps:** open the indicator page (FRED series, World Bank indicator, WHO GHO, BLS CPI); read the latest value
  and its date; optionally change the range (1Y, 5Y, Max) or open the data table.
- **Sites:** https://fred.stlouisfed.org/series/UNRATE, https://data.worldbank.org/indicator/NY.GDP.MKTP.CD?locations=IN, https://www.bls.gov/cpi/, https://www.who.int/data/gho/data/themes/mortality-and-global-health-estimates
- **Gets:** the latest value with its period ("Nov 2026: 4.0 percent") and the release date.
- **Done when:** value, unit, period and source page are written down.
- **Needs sign-in:** no.
- **Page behaviour seen:** FRED showed the latest observation in text right on load (about 2.7 s to settle),
  with a chart that redraws when 1Y/5Y/10Y/Max is clicked. World Bank rendered a shell, then the chart and
  table after about 3 s. BLS (3 s load) and WHO (2 s) are heavy server-rendered pages with menus and no
  dynamic content on the landing page. The US Census QuickFacts page gave a Cloudflare "Sorry, you have been
  blocked" page (see Sites to avoid).
- **Wait cases:** c14, c06, c13, c22, c27.

### Explore a chart-and-table dataset (Our World in Data)
- **Steps:** open a grapher page; switch the Table, Map or Line tab; read the value for a country and year;
  edit the countries list.
- **Sites:** https://ourworldindata.org/grapher/co2-emissions-per-capita
- **Gets:** the per-capita value for 3 named countries in the latest year.
- **Done when:** the three values are in the answer with the year.
- **Needs sign-in:** no.
- **Page behaviour seen:** the grapher loaded in about 2.7 s with the tab labels (Table, Map, Line, Bar,
  Slope), the axis tick values and country labels in text; the chart is drawn client-side, so data values
  appear as labels or in the Table view.
- **Wait cases:** c14, c06, c15.

### Look up a definition or encyclopedia entry
- **Steps:** open the entry (dictionary or Britannica search); read the definition, pronunciation and one example;
  click through to a related word.
- **Sites:** https://dictionary.cambridge.org/dictionary/english/ephemeral, https://www.britannica.com/search?query=photosynthesis, https://www.investopedia.com/search?q=yield+curve
- **Gets:** a definition in one sentence plus a UK/US pronunciation, or a 3-bullet summary of an entry.
- **Done when:** the definition text is read from the page.
- **Needs sign-in:** no.
- **Page behaviour seen:** Cambridge: server-rendered, text complete at about 3.3 s, with ad slots. Britannica
  search: the page took 9.5 s to navigate, then showed 30 iframes (ads) and a "Britannica AI" widget, text of
  results stable after 2.7 s. Investopedia: 10.4 s of changes before it was quiet, 15 iframes. Ads keep loading
  so a "quiet page" rule can wait a long time on these.
- **Wait cases:** c13, c22, c24, c26, c27, c29.

### Read the news and summarize the headlines
- **Steps:** open a news front page or section; read the first 5 headlines with times; open one article; read the
  first paragraphs; summarize.
- **Sites:** https://www.bbc.com/news, https://www.reuters.com/world/, https://www.nytimes.com/section/world, https://news.ycombinator.com/front
- **Gets:** a 5-item list of headlines with a one-line summary each, plus one article summarized.
- **Done when:** five headlines and the chosen article's summary are written.
- **Needs sign-in:** no (NYT articles are paywalled after a few; read only the section page and the teaser).
- **Page behaviour seen:** BBC: loaded in 1.3 s, relative times ("2 hrs ago"), settled in 1.9 s. Reuters: loaded
  in about 1 s with headlines and relative times; the world page showed a "Learn more about Refinitiv" ad.
  NYT: 3.2 s, "Live Updates" items and a subscribe banner. Hacker News: plain server-rendered table, 1 s, no
  scripts changing anything; the `/front?day=` links page back by date.
- **Wait cases:** c13, c22, c26, c25.

### Look up a regional or national statistics site
- **Steps:** open the agency's home page; use the keyword search (or a theme list); open a dataset; read a table
  value or the latest release.
- **Sites:** https://www.statcan.gc.ca/en/start, https://www.e-stat.go.jp/en, https://www.gov.uk/search/all?keywords=statutory+sick+pay+rate&order=relevance
- **Gets:** the first 3 results for a query with their titles and dates, or a rate such as the sick pay figure.
- **Done when:** the requested number, with its effective date, is read from a gov page.
- **Needs sign-in:** no (e-Stat has Login and Sign up links; ignore them).
- **Page behaviour seen:** Statistics Canada: server-rendered, 1.7 s. e-Stat Japan English home: 4.6 s to
  load, a classic server-rendered portal with a keyword form. GOV.UK search: server-rendered results, with a
  cookie banner at the top (left alone; Accept and Reject are buttons), plus a page that shows nothing
  until the filter form is submitted.
- **Wait cases:** c12, c13, c17, c26.

### Browse a models or packages index and read counts
- **Steps:** open the list page with filters in the URL (Hugging Face models by task, sorted by trending; an npm
  package page); read the first 5 entries with downloads, size and age; open one and read its page.
- **Sites:** https://huggingface.co/models?pipeline_tag=text-generation&sort=trending, https://www.npmjs.com/package/express
- **Gets:** the 5 top models with their parameter size, update age and downloads; or a package's version, age
  and license.
- **Done when:** the five rows are in the answer.
- **Needs sign-in:** no.
- **Page behaviour seen:** Hugging Face: loaded in 1.3 s, filter chips and sort in the URL, 454,438 models
  counted, rows with abbreviated numbers (13k, 1.52k), settled in 2.3 s; a pager at the bottom (no infinite
  scroll). npm: 1.3 s navigate, then about 4.5 s until quiet (a banner on top, then the sidebar fills in).
- **Wait cases:** c14, c13, c06, c26.

## Sites to avoid

- **stackoverflow.com:** a Cloudflare "Just a moment..." page came back for a tag list; do not solve it.
- **www.census.gov (QuickFacts):** a Cloudflare "Sorry, you have been blocked" page on the first request.
- **pubmed.ncbi.nlm.nih.gov:** passes after a few seconds, but the first request showed a
  "Checking your browser" interstitial; an agent that reads too early sees only that text.
- **scholar.google.com:** worked once, but is known to ask for a CAPTCHA after a few queries; use Semantic
  Scholar or arXiv for repeated runs.
- **britannica.com, investopedia.com, nytimes.com:** work, but the page never goes quiet (30 and 15 iframes of
  ads, 9-10 s to settle) and the NYT is paywalled; use them only for the "noise that never stops" case.
- **Wolfram Alpha:** works signed out, but the result values often arrive as images, so text reads show only
  headings.
