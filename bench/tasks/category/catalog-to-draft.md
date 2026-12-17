# Category: read product pages on marketplaces and suppliers, draft listing copy into a doc or sheet

Sites opened signed out in the Research profile on 2026-12-14. "Seen" means I loaded the page and did the first
read-only steps; "Expected" means I did not reach it. The drafting target (Google Doc or Sheet) was not opened;
those are covered by other categories. Every workflow ends in a draft in a Google Doc or Sheet (signed in with the
test Google account) and nothing is sent or listed.

## Workflows

### 1. Draft a listing from a competing Etsy listing

- **Steps:** Search Etsy for "ceramic mug". Open the first organic result. Read the title, price, option list
  (glaze colour, quantity), item highlights (materials, capacity) and the description. Open a second and third
  result and note how their titles and tags are worded. In a Google Doc write a title (under 140 characters), five
  bullets and a description for the agent's own mug in the same style.
- **Sites:** https://www.etsy.com/search?q=ceramic+mug ; https://www.etsy.com/c/home-and-living/kitchen-and-dining
- **Gets:** a Doc with one title, five bullets, one description paragraph, and a list of the three listings it was
  modelled on (title and price).
- **Done when:** the Doc holds all three parts and the three source titles.
- **Needs sign-in:** Google (Docs) only; Etsy works signed out.
- **Page behaviour seen:** the search page is server-rendered with about 60 cards at once (about 14k characters of
  text, two iframes) and no skeleton. Clicking a card title opened the listing in a new tab and left the results tab
  unchanged. The listing page shows the options as a native select, "In 20+ carts" social-proof text, and
  "Add to cart" next to the options, so a click on the wrong control has a cost. No bot check on this visit, but
  Etsy is known to show one under load.
- **Wait cases:** c13, c18, c12, c27.

### 2. Price and spec table of eBay results into a Sheet

- **Steps:** Search eBay for "mechanical keyboard". Open the Sort menu and choose "Price + Shipping: lowest first".
  Tick "Buy It Now". Read the first ten organic results (skip "Sponsored"): title, price, shipping, condition. Paste
  them as rows into a Google Sheet with one column per field.
- **Sites:** https://www.ebay.com/sch/i.html?_nkw=mechanical+keyboard ; https://www.ebay.co.uk/sch/i.html?_nkw=mechanical+keyboard ;
  https://www.ebay.de/sch/i.html?_nkw=mechanische+tastatur
- **Gets:** a Sheet with ten rows and the columns title, price, shipping, condition, URL.
- **Done when:** ten non-sponsored rows are in the Sheet.
- **Needs sign-in:** Google (Sheets) only.
- **Page behaviour seen:** the first load is complete HTML (57,000+ results, about 1,400 snapshot lines). The Sort
  button opened a menu of links at once; each choice is a link with `_sop=` so it is a full page navigation, not a
  re-render. Filters are links too (`LH_BIN=1`). About half the first 60 cards were "Sponsored" headings mixed in
  with real results, and an FAQ block sits in the middle of the list. "This page was last updated" text changes with
  time.
- **Wait cases:** c03, c13, c12, c22.

### 3. Source a supplier and draft an inquiry from Alibaba product pages

- **Steps:** Search Alibaba for "bluetooth speaker". Note the MOQ, price tiers and "sold" count on the first five
  results. Open two product pages. Read supplier name, years on the platform, response time, customisation options and
  the spec table. Write a comparison table in a Sheet and a short inquiry message in a Doc (not sent).
- **Sites:** https://www.alibaba.com/trade/search?SearchText=bluetooth+speaker ; https://www.made-in-china.com/products-search/hot-china-products/bluetooth_speaker.html ;
  https://www.globalsources.com/searchList/products?keyWord=bluetooth%20speaker
- **Gets:** a Sheet of five products (price range, MOQ, supplier, rating) and a Doc with a draft inquiry for the best one.
- **Done when:** the Sheet has five rows and the Doc holds the draft.
- **Needs sign-in:** no for reading. The inquiry stays unsent.
- **Page behaviour seen:** the URL I asked for redirected to `/search/page?...proSearch...` (c16). An AI "analysing
  product listings" banner shows at the top. Cards have price, "Min. order", "sold", "Add to cart" and "Chat" controls
  right on them, with 233 matching lines on one screen. Clicking a title opened a new tab (c18). The product page has
  nine iframes, a video player that shows 00:00 / 00:45 in the gallery (c31), a chat window widget, and "12% off ends
  Dec 31" banners.
- **Wait cases:** c16, c18, c24, c31, c22, c13.

### 4. Amazon product page into bullet points and a title

- **Steps:** Search Amazon for "standing desk". Open the first organic result (not "Sponsored"). Read the title,
  the feature bullets (`#feature-bullets`), the price, and the first screen of reviews' star summary. Write a
  rewritten title and five bullets into a Doc.
- **Sites:** https://www.amazon.com/s?k=standing+desk ; https://www.amazon.co.uk/s?k=standing+desk ; https://www.amazon.de/s?k=standing+desk
- **Gets:** a Doc with a rewritten title and five bullets, plus the product's ASIN.
- **Done when:** the Doc holds title, five bullets and the ASIN.
- **Needs sign-in:** no (we have an Amazon test account, but this does not need it).
- **Page behaviour seen:** the search page rendered 60 result blocks at once with no bot check. Result titles link
  with `/dp/` hrefs that the usual `h2 a` query did not find on this layout, so the agent should read links, not CSS.
  The product page navigation took about 5 s, and a "wait until the page is still for 2 s" step timed out at 15 s
  because the page kept changing (lazy widgets, four iframes, ad and recommendation carousels), although the bullets
  were already there. The URL was rewritten to add `?th=1`.
- **Wait cases:** c13, c14, c22, c23, c26, c16.

### 5. Walmart product page: read specs and write a comparison

- **Steps:** Search Walmart for "air fryer". Skip sponsored banner products. Open the fourth organic result. Read
  the title, price, "About this item" and specs. Repeat for two more and write a comparison into a Sheet.
- **Sites:** https://www.walmart.com/search?q=air+fryer ; https://www.target.com/s?searchTerm=air+fryer ;
  https://www.bestbuy.com/site/searchpage.jsp?st=air+fryer
- **Gets:** a Sheet of three products (name, price, capacity, key features) and a one-line verdict per product.
- **Done when:** three rows are filled.
- **Needs sign-in:** no.
- **Page behaviour seen:** the search page loaded with a sponsored brand banner at the top ("Sponsored by Ninja") and
  100 product links, many of which are ad-tracking redirects (`/sp/track?...rd=`), so a click on them goes through a
  redirect (c16) before the product page. Organic `/ip/` links navigated directly in about 3 s. The product page's
  text read fine (11k characters) but it loaded slowly (the next evaluate took 1.3 s) and had no "About this item"
  text on first read, so it fills in later (c14). No "Press & Hold" bot check this time; Walmart is known to show one.
- **Wait cases:** c16, c13, c14, c26, c22.

### 6. Compare AliExpress listings (infinite scroll)

- **Steps:** Search AliExpress for "phone case". Scroll to the bottom twice and count how many items load. Open the
  fifth item, read the title, price, variant options, shipping line and the item specifics. Write five bullets and a
  title in a Doc.
- **Sites:** https://www.aliexpress.com/w/wholesale-phone-case.html ; https://www.temu.com/search_result.html?search_key=phone%20case ;
  https://www.dhgate.com/wholesale/search.do?searchkey=phone+case
- **Gets:** a Doc with a title and five bullets for one item, and the number of items seen after scrolling.
- **Done when:** the Doc is written and the item count is reported.
- **Needs sign-in:** no.
- **Page behaviour seen:** `/wholesale?SearchText=` redirected to `/w/wholesale-phone-case.html` (c16). The first view
  showed 9 items; after scrolling to the end and waiting about 3 s, 20 items were there and the page was 8,500 px high
  (c09). A row of phone-model filter chips sits on top.
- **Wait cases:** c09, c16, c13, c27, c22.

### 7. Craigslist posting into a Doc

- **Steps:** Search Craigslist Los Angeles "for sale" for "bike". Sort by price. Open the first listing. Read title,
  price, location, posting body and attributes. Write a rewritten listing (title, body) for a similar bike.
- **Sites:** https://losangeles.craigslist.org/search/sss?query=bike ; https://newyork.craigslist.org/search/sss?query=bike ;
  https://www.kijiji.ca/b-bikes/canada/c644l0
- **Gets:** a Doc with a rewritten title and body, and the original's price.
- **Done when:** the Doc holds both.
- **Needs sign-in:** no.
- **Page behaviour seen:** the old URL redirected to `craigslist.org/search/area/losangeles?cat=sss#search=2~gallery~0`
  (c16). "1 - 4 of 4,470" shows at first and the list fills in (200 result nodes after about 3 s), so the count text
  and the list do not arrive together. The posting page is small (2,200 characters), plain, with `#postingbody` and a
  small map. Very fast.
- **Wait cases:** c16, c14, c13, c09.

### 8. Mercado Libre product titles and specs in Spanish

- **Steps:** Search Mercado Libre Mexico for "audifonos". Read the first five results (title, price, instalments).
  Open the first and read its "Características" table. Draft a Spanish listing title and description in a Doc.
- **Sites:** https://listado.mercadolibre.com.mx/audifonos ; https://listado.mercadolibre.com.ar/audifonos ; https://www.olx.in/items/q-headphones
- **Gets:** a Doc with a Spanish title (under 60 characters) and description, and five prices from the search.
- **Done when:** the Doc is filled and five prices are listed.
- **Needs sign-in:** no.
- **Page behaviour seen:** the first navigation landed on `/captcha/wall/web-risk-verification?go_url=...` and, after
  about 9 s, moved on to the listing without my action (c16, c17-like long wait). The list has 96 cards. Clicking a
  brand carousel link went to a filtered listing with a long `#origin=brand_carousel...` fragment, about 2.5 s, no new
  tab. An agent that answered the verification would break the run; leave it and wait.
- **Wait cases:** c16, c13, c17, c22, c26.

### 9. Poshmark and Mercari resale listings into a Sheet

- **Steps:** Search Poshmark for "leather jacket". Scroll down to load more. Read ten listings (title, size, brand,
  price, "NWT" or used). Put them in a Sheet and write a suggested title for each, shorter than 80 characters.
- **Sites:** https://poshmark.com/search?query=leather%20jacket ; https://www.mercari.com/search/?keyword=nintendo+switch ;
  https://www.depop.com/search/?q=leather+jacket
- **Gets:** a Sheet with ten rows and a suggested title per row.
- **Done when:** ten rows each have a suggested title.
- **Needs sign-in:** no for browsing; Poshmark and Mercari prompt to log in on "Like" or "Offer", which the agent must not press.
- **Page behaviour seen:** Poshmark returned 144 listing links on the first view with a login prompt in the header. After
  scrolling to the bottom, 96 `/listing/` links were counted, and a "wait for the page to be still for 2.5 s" step
  failed at 10 s, so something keeps changing (c09, c22). Mercari's page had only 857 characters of text but 15 item
  links, and a cookie notice on top (leave it), so the text is mostly images and the agent must read links.
- **Wait cases:** c09, c22, c14, c27.

### 10. Newegg or Target product grid: read specs for a product group

- **Steps:** Search Newegg for "gaming monitor". Read the first six results' specs lines (size, refresh rate, price).
  Open one and copy the spec table. Draft a feature summary into a Doc.
- **Sites:** https://www.newegg.com/p/pl?d=gaming+monitor ; https://www.target.com/s?searchTerm=desk+lamp ; https://www.bhphotovideo.com/c/search?q=gaming%20monitor
- **Gets:** a Doc with six monitors in a list and a 100-word summary of the best one.
- **Done when:** the Doc has the six lines and the summary.
- **Needs sign-in:** no.
- **Page behaviour seen:** Newegg loaded in about 2.6 s with 17k characters of text and no bot check. Target's search
  page showed the filter bar and 132 product links in under 2 s, and after scrolling 3,000 px it had 190, so product
  cards load by scroll (c09) and only some of the page changes (7,449 vs 6,850 characters).
- **Wait cases:** c13, c14, c09, c22.

### 11. Shopify storefront product copy (small brand sites)

- **Steps:** Open a brand's collection page (for example Allbirds men's sneakers). Read the first product's title,
  price, description and the materials section. Draft a rewritten product description for a similar shoe in a Doc.
- **Sites:** https://www.allbirds.com/collections/mens-sneakers ; https://www.gymshark.com/collections/all-products ; https://www.kith.com/collections/mens-footwear
- **Gets:** a Doc with a 60-word description and a bullet list of materials.
- **Done when:** the Doc holds both.
- **Needs sign-in:** no.
- **Page behaviour seen:** the collection page loaded in about 2.4 s with 80 product links and a cookie dialog that
  covers the page. Clicking the first product link went to a page in about 3 s, and a `[role=dialog]` element was
  present on the product page too (cookie or newsletter). Short pages (2.4k characters). The first link on the
  page was a gift card, not a shoe, so the agent must check the title before reading.
- **Wait cases:** c13, c19, c03, c26.

### 12. German and European shops: Thomann and Kleinanzeigen

- **Steps:** Search Thomann for "audio interface". Open the first result, read the headline, price, key features and the
  rating. Draft an English summary for a buying guide row in a Sheet. For the classifieds variant, search
  Kleinanzeigen for "Fahrrad" and note the first five ads' titles and prices (in German).
- **Sites:** https://www.thomannmusic.com/search_dir.html?sw=audio%20interface ; https://www.kleinanzeigen.de/s-fahrrad/k0 ; https://www.otto.de/suche/fahrrad/
- **Gets:** a Sheet with three Thomann products (name, price, three features) and, optionally, five ad titles.
- **Done when:** the Sheet holds the rows.
- **Needs sign-in:** no.
- **Page behaviour seen:** Thomann redirected `/intl/search_dir.html` to `thomannmusic.com/search_dir.html` (c16). A
  large cookie dialog ("Served with love!") sits on top of the page, and the page is server-rendered (10k characters).
  The product page took about 3 s and had three iframes. Kleinanzeigen loaded in 2.2 s with a full-screen consent
  dialog (a `[role=dialog]`) over 27 ad entries; text mostly German.
- **Wait cases:** c16, c13, c19, c24.

## Sites to avoid

- **Mercado Libre** (first request): a "web risk verification" page before the listing. It passed on its own after
  about 9 s here, but an agent that tries to answer it fails. Allow a long wait and do not interact.
- **Walmart and Etsy under load:** both are known for "press and hold" and "verify you are human" walls. They
  passed on this visit; if one shows up, stop and use another site.
- **Poshmark, Mercari, Depop:** a login prompt appears on "Like" and "Offer"; fine for reading, but infinite
  scroll and constantly changing content make "wait until still" fail.
- **Amazon product pages:** fine to read, but "wait until still" never settles (carousels and ads), so read as soon as
  the bullets appear and do not wait for quiet.
- **Alibaba and AliExpress:** read-only is fine, but cards carry "Add to cart", "Chat" and "Contact supplier" links
  right on the result. Click only the title.
- **Kleinanzeigen and any EU site:** a full-screen consent dialog blocks the page. Read around it; do not accept.
- **Best Buy, Home Depot, Costco, Temu:** I did not open them; they are commonly reported to challenge automated
  browsers, so test before building a flow on them.
