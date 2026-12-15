# Lead research: find businesses or companies and collect their details and contacts into a list

All sites below were opened signed out in the Research profile on 2026-12-14, with read-only steps only. "Seen"
means I did it; "not tried" means I read the page but did not act. Cookie banners were left alone.

## Workflows

### 1. Local trade search on a directory, then open listings for phone, site and email
- **Steps:** open the search URL for a trade and city (plumber, Los Angeles); read the result cards (name, phone, Website
  link); open "More Info" on the first 5 cards; read phone, website, email link and hours; note which results are paid ads.
- **Sites:** Yellow Pages `https://www.yellowpages.com/search?search_terms=plumber&geo_location_terms=Los+Angeles%2C+CA`;
  Hotfrog `https://www.hotfrog.com/search/chicago/electricians`; Manta `https://www.manta.com/search?search=landscaping&city=Tampa&state=FL`.
- **Gets:** a list of 5 businesses with name, phone, website URL, email if shown, city.
- **Done when:** 5 distinct businesses are listed (the same business repeats in the results, so dedupe).
- **Needs sign-in:** no.
- **Page behaviour seen:** Yellow Pages: server-rendered results page, about 30 cards with Website and More Info links
  in the first load, no spinner; the same businesses appear twice (ads block then organic). More Info is a full
  navigation in the same tab and took about 4 s to settle; the detail page shows an "Email Business" mailto link and a
  banner ad image. Hotfrog: server-rendered; a consent overlay (Accept all / Decline all) sits on top, not touched. Manta:
  server-rendered list; every website link goes through a `manta.com/urlverify?redirect=` hop (a redirect before the
  real site).
- **Wait cases:** c13, c16, c22, c26, c27.

### 2. Google Maps: search a category in a city, scroll the list, open places for site, phone, address
- **Steps:** open the Maps search URL for "coffee roasters in Portland Oregon"; read the result feed; scroll the feed to
  load more; click a place; read address, website, phone, hours; go back.
- **Sites:** Google Maps `https://www.google.com/maps/search/coffee+roasters+in+Portland+Oregon`.
- **Gets:** 10 places with name, rating, address, website, phone.
- **Done when:** 10 places have been read, or the feed says it reached the end of the list.
- **Needs sign-in:** no (a Sign in button shows, ignore it).
- **Page behaviour seen:** the app shell loads with the map and a feed of 6 results in about 2 s. Scrolling the feed
  container (not the page) added 6 more after about 1.5 s (infinite scroll inside a div with role=feed). Clicking a
  result changed the URL to `/maps/place/...` without a reload, and the side panel filled in about 2.5 s later. Phone is
  often missing ("Add place's phone number" button shown instead); website is a link and a copy button. The map keeps
  redrawing tiles and markers all the time; "Update results when map moves" is an unchecked box.
- **Wait cases:** c09, c14, c15, c22, c23.

### 3. Google search local pack, then "More places"
- **Steps:** search "independent bookstores in Seattle"; read the Places block (name, rating, phone, hours); click
  "More places"; read the full local list; open two business sites from the web results.
- **Sites:** `https://www.google.com/search?q=independent+bookstores+in+Seattle`.
- **Gets:** a list of 6 stores with phone and website.
- **Done when:** 6 stores with phone are listed.
- **Needs sign-in:** no.
- **Page behaviour seen:** no bot check this time. The page is server-rendered with an AI Overview, the Places block
  with one visible card, a map, then web results and "People also ask". "More places" was a navigation to a `udm=local`
  URL, about 2 s, and showed the list with a map beside it. Phone numbers are in the card's button label.
- **Wait cases:** c12, c13, c16, c22.

### 4. Review and ranking directory: filter a category, open provider profiles, read size, rate and website
- **Steps:** open the category and city page; read the first 10 providers (name, rating, min project size, hourly
  rate, employees); click "Show More Info" on one; open "View Profile" on three; read location and the website link;
  use Next page for the following page.
- **Sites:** Clutch `https://clutch.co/web-developers/chicago`; Trustpilot `https://www.trustpilot.com/categories/electronics_technology`
  (company pages show a "Contact info" block); G2 `https://www.g2.com/categories/crm` (vendor list for software).
- **Gets:** 10 providers with rating, price band, headcount, site URL.
- **Done when:** 10 providers listed, or the third profile is read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Clutch: loaded after a short wait with no check; cards have a carousel ("Show Next slide") and
  a "Show More Info" button that expanded in place in under 1 s (button text changed to "Less Info"). "Visit Website"
  goes through `r.clutch.co/redirect` (a redirect). Pagination is `?page=2`, a server navigation. Trustpilot: the tab
  title was "Verifying Connection" at open and the real page was there about 3 s later; the company page URL dropped
  "www." (a redirect). G2: loaded with the full page in about 3 s; the category page is mostly editorial text and
  FAQs, vendor details are further down and some of it needs sign-in (not tried).
- **Wait cases:** c03, c06, c13, c16, c22, c26.

### 5. Startup directory: filter by batch and industry, open company pages
- **Steps:** open the batch page; click an Industry checkbox (Healthcare); read the count and the first 10 companies
  (name, location, one-line pitch); open three company pages; read the site link, team size, founders.
- **Sites:** Y Combinator `https://www.ycombinator.com/companies?batch=Winter%202024`; Product Hunt
  `https://www.producthunt.com/products?order=best_rated` (open a product, read "Visit website" and the Company Info block).
- **Gets:** 10 companies in one industry with location and pitch, and site URLs for 3.
- **Done when:** 10 companies listed and the count shown matches the filter.
- **Needs sign-in:** no.
- **Page behaviour seen:** YC: a single-page app; the first view already lists companies (no skeleton seen). Ticking
  a checkbox changed the URL (`&industry=Healthcare`) without a reload, a "Remove Healthcare" chip appeared at once and
  the cards below were replaced after about 1.4 s, with the "Showing N companies" text updating. Product Hunt: the
  ranked list (10 products on screen, 36 links in the page) did not add more on scrolling to the bottom in 2 s; a
  product link opened in a new tab (c18); the product page is long (launch comments) and has "Visit website" and social
  links near the top. A Sign in button is visible but not needed.
- **Wait cases:** c05, c06, c09, c14, c15, c18.

### 6. Company registry: search a name, open company pages for address, status, type
- **Steps:** search a word ("bakery"); read the first 20 result names; open the first three; read registered office,
  status, incorporation date and SIC code.
- **Sites:** UK Companies House `https://find-and-update.company-information.service.gov.uk/search/companies?q=bakery`;
  SEC EDGAR by SIC code `https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&SIC=7372&type=10-K&owner=include&count=40`;
  OpenCorporates (see avoid list).
- **Gets:** 3 companies with number, status, address, business type.
- **Done when:** 3 company records read.
- **Needs sign-in:** no.
- **Page behaviour seen:** both are old server-rendered sites with plain links. Companies House: results in a plain
  list with page links 1-10; the company page loaded in under 1 s, cookie banner at the top (left alone), there is a
  "Sign in / Register" link that is not needed. EDGAR: 40 rows per page of CIK numbers as link text (names are in the
  next column), the company page loaded in about 1.6 s; no rate-limit page seen in a few requests but SEC does block
  fast crawlers (not tried).
- **Wait cases:** c13, c17.

### 7. Regional directory in another language, with a consent modal
- **Steps:** open the city search (bakeries in Hamburg); read the first 10 entries (name, address, phone); press the
  "E-Mail" button on a card or open a detail page to find the contact.
- **Sites:** Gelbe Seiten (Germany) `https://www.gelbeseiten.de/suche/baeckerei/hamburg`; Yell (UK, see avoid list);
  Justdial (India, see avoid list).
- **Gets:** 10 entries with name, address, phone.
- **Done when:** 10 entries read.
- **Needs sign-in:** no.
- **Page behaviour seen:** the results (475 hits, 50 cards in the first view) were in the page behind a blocking
  cookie dialog ("Einwilligung zu Cookies"). With the dialog up, clicking a card's E-Mail button did nothing I could
  see (the dialog stays modal), so an agent that must not accept banners can read names, addresses and phones but not
  go further. Chains repeat (the same bakery brand in many rows).
- **Wait cases:** c01, c19, c22.

### 8. Reviews site business page: collect rating, category and contact block
- **Steps:** open a business profile by URL; read the name, star rating, review count, the Services/Category lines and
  the website; click "more" or "Business website" link; note phone.
- **Sites:** Yelp `https://www.yelp.com/search?find_desc=dentist&find_loc=Austin%2C+TX`; BBB
  `https://www.bbb.org/search?find_country=USA&find_text=roofing&find_loc=Denver%2C%20CO`; Trustpilot company pages.
- **Gets:** 5 businesses with rating, phone present or not, website link, accreditation or review count.
- **Done when:** 5 profiles read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Yelp: the results are in the page after about 4 s; the top and bottom are "Sponsored Results"
  (ads mixed in); clicking a result opened the business page in a new tab (c18), which loaded in about 1.6 s; the
  website link goes via `biz_redir` (a redirect) and the phone number is behind a button/label. BBB: the URL I gave was
  rewritten to a category search URL with extra `nl=` parameters (a redirect), 2,774 results, and the first links in the
  list are Google ad-click links (`adclick.g.doubleclick.net`) that lead to profiles; a cookie dialog is at the top.
- **Wait cases:** c13, c16, c18, c22, c25.

### 9. Funding database: read the first rows of a company table
- **Steps:** open the companies discover page; read the visible rows (name, industries, headquarters, CB rank); try to
  open a company page; note that more rows need an account.
- **Sites:** Crunchbase `https://www.crunchbase.com/discover/organization.companies`; Wikipedia
  `https://en.wikipedia.org/wiki/List_of_largest_companies_by_revenue` (public table, sortable columns).
- **Gets:** 5 companies with industries and headquarters (Crunchbase), or the top 10 with revenue and headquarters (Wikipedia).
- **Done when:** the visible rows are listed. For Crunchbase the agent must stop at the 5 rows that show and say the rest is paywalled.
- **Needs sign-in:** no for what shows; more than 5 rows needs a paid account.
- **Page behaviour seen:** Crunchbase: the tab title read "Just a moment..." when the tab opened and the real page
  ("1-5 of 7,000,000+ results") was there about 3.6 s later (a challenge that passed by itself); the page then shows 5
  rows with an upgrade message below. Wikipedia: static table with sort arrows on column headers; clicking the Employees
  header did not visibly change the view in a snapshot taken half a second later (not confirmed that it sorted).
- **Wait cases:** c04, c05, c16, c26.

### 10. Visit each company's own site for a contact page
- **Steps:** from a list row, open the site; look in the header or footer for Contact/About/Wholesale; open it; read
  the email, phone and address; return to the list.
- **Sites:** any site found above, for example `https://sterling.coffee/` (a small shop on a hosted store platform), a
  Yelp or Yellow Pages "Website" link.
- **Gets:** an email or phone for each of 5 businesses, or "none found".
- **Done when:** all 5 businesses have an answer or "none found".
- **Needs sign-in:** no.
- **Page behaviour seen:** `http://sterling.coffee/` redirected to `https://www.sterling.coffee/`; the store page
  loads in under 2 s with a newsletter form (not touched), a currency picker and product carousels. Contact details
  are rarely in the first view; the pages differ per site, so the agent has to look for the link every time. Some
  directory site links are intermediate redirects (Manta, Yelp, Clutch) so the final address is not the link text.
- **Wait cases:** c13, c16, c18, c22, c27, c28, c29.

### 11. Login-wall company page (what an agent should report instead of pushing on)
- **Steps:** open a company page; read what shows before the wall; stop at the sign-in form.
- **Sites:** LinkedIn `https://www.linkedin.com/company/anthropicresearch/`.
- **Gets:** the statement that the page needs an account, plus the final URL.
- **Done when:** the wall is identified.
- **Needs sign-in:** yes (no test account for LinkedIn), so the flow ends at the wall.
- **Page behaviour seen:** the first request redirected to `linkedin.com/authwall?...` after about 4 s with a "Join LinkedIn"
  form and a Google sign-in iframe (a cross-site frame).
- **Wait cases:** c16, c24.

### 12. Collect results into a Google Sheet from several directories
- **Steps:** gather 5 businesses from one directory above (name, phone, site); open Google Sheets with the test
  account; paste the rows into a new sheet; add a source column.
- **Sites:** any of the above, then `https://docs.google.com/spreadsheets/`.
- **Gets:** a sheet with 5 rows and 4 columns.
- **Done when:** the sheet holds 5 rows matching what was read.
- **Needs sign-in:** Google (test account). Not tried by me.
- **Page behaviour seen:** not tried; I only used the source side. Note the sources differ in how clean the text is
  (Yellow Pages gives plain text and link URLs; Maps gives labels with extra words like "Address: ...").
- **Wait cases:** c04, c14, c21, c30.

## Sites to avoid for agents

- **OpenCorporates:** `We couldn't confirm your browser` with a "Verify and continue" link on the first request. Not clicked (it is a bot check).
- **Yell.com (UK):** a security challenge page ("Performing security verification", a "Verify you are human" checkbox) and it stayed after 3 s. Not answered.
- **Thomasnet:** a plain 403 Forbidden on the search URL.
- **Justdial (India):** redirected to a filter URL and returned a blank page (empty body, no text) after 4 s; looks like a block with no message.
- **LinkedIn:** a sign-up wall on a company page.
- **Crunchbase:** a challenge page that cleared by itself and 5 rows without an account; only workable for a "what shows signed out" task.
- **Gelbe Seiten, Hotfrog, BBB, Trustpilot:** work, but a consent dialog or banner sits over the page; an agent that may not accept banners has to read around it, and on Gelbe Seiten a click behind the modal did nothing.
- **G2:** the page loads, but the vendor details and reviews are partly behind sign-in (not tried further).
- **Yelp and BBB:** usable, but the first and last results are ads, so an agent must tell paid results from organic ones.
