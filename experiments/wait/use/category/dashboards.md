# Read a dashboard or data page and report on it

Tried signed out on the Research profile, 2026-12-14. All pages below loaded without a bot check. Numbers are
what I saw that day; flows should ask for the live value, not these.

## Workflows

### 1. Read a repo's contributor stats for a period
- **Steps:** open the repo's `/graphs/contributors` page; read the top contributors and their commit counts for
  the default period; open the "Period" menu; choose "Last 12 months"; read the top 3 contributors again.
- **Sites:** https://github.com/microsoft/playwright/graphs/contributors , https://github.com/facebook/react/graphs/contributors , https://github.com/vercel/next.js/graphs/contributors
- **Gets:** the top 3 contributors with commit counts for the last 3 months and for the last 12 months.
- **Done when:** the Period button reads "Last 12 months" and the contributor list shows the new counts.
- **Needs sign-in:** no.
- **Page behaviour seen:** the charts are SVG-style "interactive chart" regions whose bars appear in the page tree as images ("Sunday, Dec 6, 2026, 67. Commits."). The Period menu opens at once (menuitemradio list). Choosing an option is a navigation with `?from=` in the URL (a route change, the chart region is replaced, about 1.5 s until the page was still). Per-contributor charts render below the main one, so the list is long.
- **Wait cases:** c03, c06, c15, c13.

### 2. Read a stock quote and switch the chart range
- **Steps:** open the quote page; read price, previous close, market cap; click the "5Y" (or "1M") range tab; read the new range's change figure.
- **Sites:** https://finance.yahoo.com/quote/AAPL/ , https://www.google.com/finance/quote/NVDA:NASDAQ , https://www.investing.com/equities/apple-computer-inc
- **Gets:** price, previous close, market cap, and the percentage change for 5Y (Yahoo) or 1M (Google).
- **Done when:** the selected range tab is marked selected and the chart's description names the new range.
- **Needs sign-in:** no.
- **Page behaviour seen:** Yahoo redirected once (`?guccounter=1`), arrives marked busy with a page of ads (doubleclick links, a Coinbase promo), and loaded in about 1 s of snapshot time. The 5Y click re-rendered the chart in about 3.8 s before the page stayed still; the chart's text description lagged ("1 week" label with a 2021-2027 date range) so text and range disagreed for a while. Google Finance's 1M click is a navigation (`?window=1M`) with a quick re-render (~1 s) and a price that keeps ticking. Investing.com is heavy with ad iframes (pubmatic, etc.); a click on the "Historical Data" tab link did not navigate within 4 s.
- **Wait cases:** c14, c06, c15, c22, c23, c26, c27, c16.

### 3. Screen stocks with filters and page through the result
- **Steps:** open a screener URL with filters preset (large cap, technology, sorted by market cap); read the total count; read the first 5 tickers; click "Next page"; read the first ticker on page 2.
- **Sites:** https://finviz.com/screener.ashx?v=111&f=cap_largeover,sec_technology&o=-marketcap , https://www.screener.in/company/RELIANCE/ (single-company tables)
- **Gets:** the total match count, the first 5 tickers with price and change, and page 2's first ticker.
- **Done when:** the counter reads "#21 / <total> Total".
- **Needs sign-in:** no (finviz shows ads, limited columns).
- **Page behaviour seen:** finviz redirected to `/screener/stocks?...` (one redirect), about 6 ad iframes and ad links dominate the page tree. "Next page" is a normal link navigation, a full server-rendered page in about 1.7 s. The table has about 480 lines in the tree.
- **Wait cases:** c13, c16, c22, c26, c25.

### 4. Read a company's quarterly results from a fundamentals page
- **Steps:** open the company page; read market cap, P/E and ROCE from the top ratios; scroll to "Quarterly Results"; click the "Quarterly" button in the Profit & Loss section (switches the table to quarterly); read the latest quarter's sales and net profit.
- **Sites:** https://www.screener.in/company/RELIANCE/ , https://finance.yahoo.com/quote/AAPL/key-statistics/
- **Gets:** market cap, P/E, and the latest quarter's sales and net profit.
- **Done when:** the table's column headers end in the latest quarter (Dec 2025 on the day I looked at the P&L table).
- **Needs sign-in:** no (login links are shown but not needed).
- **Page behaviour seen:** server-rendered, 870 tree lines, light page. The "Quarterly" button swaps a table in place; one "Quarterly" button was disabled (already active) and a second copy further down was clickable, so the name matches two controls. Settled in about 1.6 s.
- **Wait cases:** c05, c06, c15 (no route change).

### 5. Check a status page and report incidents and component health
- **Steps:** open the status page; read the headline ("All Systems Operational" or "We're currently experiencing issues"); read any ongoing incident title and duration; expand a component group ("15 components"); open "View history" or "Uptime" and read last month's uptime figure.
- **Sites:** https://www.githubstatus.com/ , https://status.openai.com/ , https://www.cloudflarestatus.com/
- **Gets:** current overall status, the open incident (if any) and how long it has run, and the uptime percentage for the last full month.
- **Done when:** the uptime page lists month headings with a percentage under each.
- **Needs sign-in:** no.
- **Page behaviour seen:** githubstatus is server-rendered with about 90 day-tab elements per component (long tree); the uptime link is a navigation (3.4 s), page marked busy while it loaded (99.98% October, 99.99% November on the day). status.openai.com is a single-page app that took about 1.7 s to show content; clicking a group header expanded 15 components in place, but the click took 2.6 s and the page took another ~4 s to settle. Incident text says "Ongoing for 4 hours" and updates by itself.
- **Wait cases:** c13, c14, c06, c23, c04.

### 6. Read a package's download stats
- **Steps:** open the package stats page; read downloads last day, week and month; (on the npm page) read the weekly-downloads figure and the Versions and Dependents tab counts.
- **Sites:** https://pypistats.org/packages/requests , https://www.npmjs.com/package/react , https://www.npmtrends.com/react
- **Gets:** last day, last week and last month download counts, and the number of versions and dependents.
- **Done when:** all of the figures are read; the chart section (Date/Downloads axes) has rendered.
- **Needs sign-in:** no.
- **Page behaviour seen:** pypistats is a small server-rendered page; the counts were in the text at once, charts follow with axis labels (many one-word StaticText lines). npmjs served the package page without a bot check; its tabs show counts ("3,043 Versions", "214729 Dependents") and a "Showing weekly downloads" button.
- **Wait cases:** c13, c14, c28.

### 7. Read a live counter or crypto market table and report the top rows
- **Steps:** open the page; read the headline stats (global market cap, BTC dominance, Fear and Greed); read the top 5 rows of the coin table; click "next" (or page 2); read the first coin on page 2.
- **Sites:** https://www.coingecko.com/ , https://www.worldometers.info/world-population/ , https://steamcharts.com/top
- **Gets:** headline stats and the top 5 coins (name, price, 24h change); for steamcharts, the top 5 games by current players and page 2's first game; for worldometers, births today and deaths today.
- **Done when:** the page indicator shows page 2 (`?page=2`, `/top/p.2`).
- **Needs sign-in:** no.
- **Page behaviour seen:** CoinGecko is a long server-rendered table (1,900 tree lines, "Showing 1 to 100 of 9495") with 7-day sparkline images and a news feed; page links are plain navigations. Worldometers counters tick all the time (births today went 295,337 to 295,349 in about 3 s), so a "page unchanged" wait never settles. Steamcharts' "Next" click took about 3 s and the page took 5 s to settle because of ads (it pulled in ad-network text).
- **Wait cases:** c13, c22, c23, c25, c26, c27.

### 8. Read a time series on a statistics site and change the range
- **Steps:** open the series page; read the title, units and latest observation; click the "5Y" range; confirm the chart says it has fewer points; open the "Download" menu and read its options (do not download).
- **Sites:** https://fred.stlouisfed.org/series/UNRATE , https://ourworldindata.org/grapher/co2-emissions-per-capita , https://data.worldbank.org/indicator/NY.GDP.MKTP.CD
- **Gets:** series title, units, latest value and date, and the range the chart now shows.
- **Done when:** the 5Y control is selected and the chart region's point count has changed (from 947 points on FRED's max view).
- **Needs sign-in:** no.
- **Page behaviour seen:** FRED is an app shell then chart: still after about 1.9 s; the range click redrew in place in about 1 s with no URL change. Our World in Data is a single-page app: tabs Table, Map, Line, Bar, Slope. Clicking Table changed the URL (`?tab=table&time=latest`, no reload) and about 300 rows appeared within 1 s; the Map tab took about 1 s as well. A cookie banner sits at the bottom the whole time ("Accept optional cookies") and was left alone.
- **Wait cases:** c14, c15, c06, c29, c28.

### 9. Read a list of outage reports and pick the most reported problem
- **Steps:** open the service's page; read the headline ("User reports show possible problems"); read the peak report count in the last 24 hours; read the "Most reported problems" percentages; open the country list.
- **Sites:** https://downdetector.com/status/github/ , https://downdetector.co.uk/status/github/ , https://downdetector.in/status/github/
- **Gets:** whether problems are reported, the peak count and the top problem type with its share.
- **Done when:** the three problem categories with percentages have been read.
- **Needs sign-in:** no.
- **Page behaviour seen:** no bot check this time, though the site is known for them. The chart is a labelled image ("peak of 33 reports, status: possible problems"), so numbers must come from labels, not the picture. About 100 links to country sites follow. Recent tweets are embedded and show relative times ("40 minutes ago").
- **Wait cases:** c13, c22, c30, c18.

### 10. Read an exchange quote page with a live intraday chart
- **Steps:** open the stock's quote page; read the last price, previous close and the intraday chart's latest point; wait and read the price again.
- **Sites:** https://www.nseindia.com/get-quotes/equity?symbol=RELIANCE (redirected to nseindia.in) , https://www.screener.in/company/RELIANCE/
- **Gets:** the last price, previous close, and the time of the latest chart point.
- **Done when:** the chart's last point has a timestamp from today (the chart labels read like "Tuesday, 15 Dec, 09:03:05, 1,283.70. Pre Open").
- **Needs sign-in:** no.
- **Page behaviour seen:** redirected to another domain (.com to .in), app shell then data after about 2.3 s; the chart adds a point every minute, so the page keeps changing; pre-open hours show a "Pre Open" tag.
- **Wait cases:** c16, c14, c23, c22.

### 11. Read a repository's star growth chart
- **Steps:** open the star history page for a repo; read the latest star count and global rank; read the chart's axis range.
- **Sites:** https://star-history.com/#microsoft/playwright&Date , https://github.com/microsoft/playwright (stars on the repo page)
- **Gets:** current stars and the rank badge ("Global Rank #143" on the day).
- **Done when:** the rank badge text is in the page.
- **Needs sign-in:** no.
- **Page behaviour seen:** redirect from `#` form to `?type=date&repos=...`; the chart drew after about 2.3 s; the chart is mostly canvas or SVG with axis labels only, so counts come from the badge.
- **Wait cases:** c16, c14, c28.

## Sites to avoid

- **Investing.com:** loads, but heavy on ad iframes and the "Historical Data" tab click did not navigate in 4 s; an agent that waits for a quiet page will wait long.
- **Worldometers:** counters tick forever, so no "page is still" check works there; fine for a read, bad as a readiness test unless the flow expects that.
- **finviz free tier:** ad iframes dominate the page tree (about 6 ad frames plus ad links); screening works but results are mixed with ads.
- **Yahoo Finance:** works signed out, but with a redirect, promos and a slow chart redraw; "Plus" score links lead to sign-up pages.
- **Screener.in, FRED customise and similar:** the "customize" boxes and "LOGIN" links lead to sign-in; stay on read paths.
- **Not seen blocked:** none of the 14 sites showed a bot check, CAPTCHA or sign-in wall on first load. Downdetector, NSE and Investing.com are the ones to expect them on from other people's reports, so a flow on them may fail later.
