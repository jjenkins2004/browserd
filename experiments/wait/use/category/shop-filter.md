# Search one retailer with filters and add the matches to a cart or wish list, stopping before checkout

Sites tried signed out in the Research profile, read-only steps only (search, open filter panels, apply a filter,
read results). Nothing was added to a cart. All pages loaded with no bot check. Viewport was about 720-735 px wide, so
several sites showed their mobile layout (filters in a side panel). "Seen" means I did it; "Likely" means I did not.

Cart stop rule for every flow: the agent presses "Add to cart" (or "watch" on eBay) only in the real run; the flow ends
when the cart drawer, toast or count shows the item, and never opens checkout.

## Workflows

### Search a big-box retailer, filter by brand and price, add the two cheapest matches (Best Buy)

- **Steps:** search "4k monitor"; tick one brand in the Brand list; set a Minimum and Maximum Price; sort by price low
  to high; read the first five results (name, price, rating); press "Add to cart" on the two cheapest.
- **Sites:** https://www.bestbuy.com/site/searchpage.jsp?st=4k+monitor ; https://www.lowes.com/search?searchTerm=ceiling%20fan ; https://www.homedepot.com/s/cordless%20drill
- **Gets:** list of the two items added with price, and the cart count afterward.
- **Done when:** the cart shows both items; no checkout page opened.
- **Needs sign-in:** no.
- **Page behaviour seen:** Best Buy: the search URL redirected to a category page (4K Monitors). Ticking a Samsung
  checkbox changed the URL and the product list with no full reload (a script variable survived); the DOM kept changing
  for ~4 s after the click (lazy prices, ads) before it was still. Price boxes are spinbuttons. 18 products with "Add to
  cart" buttons on the first screen. Home Depot: search redirected to a category ("Cordless - Drills"); "All Filters"
  opened a full-height side panel with collapsed groups and a "View Results" button; a "Cordless" chip was already applied.
  Lowe's: 24 product cards after ~2 s, "All Filters" and per-card "Add to Cart" buttons.
- **Wait cases:** c06, c13, c15, c16, c03, c22, c26.

### Filter an electronics marketplace by brand with an Apply button, then add (Newegg)

- **Steps:** search "ssd 1tb"; in the left Brands list tick SanDisk; press "Apply"; tick an In Stock quick filter; open
  the third result; add it to the cart.
- **Sites:** https://www.newegg.com/p/pl?d=ssd+1tb ; https://www.bhphotovideo.com/c/search?q=mirrorless%20camera
- **Gets:** the product name, price and the filter chips applied.
- **Done when:** the cart shows the item.
- **Needs sign-in:** no.
- **Page behaviour seen:** Newegg: ticking a brand only ticks the box (URL unchanged, an "Apply" button appears), so
  the field changed and nothing else. "Apply" caused a full page load to `...&N=50001404` (script variable lost) taking
  about 3 s. The brand checkbox is hidden from accessibility clicks; a pixel click on the label worked. A DOM
  mutation was still arriving 13 s into the page (ads/carousels). B&H: filters are links with a `filters=` query;
  clicking "In Stock" changed the URL without a reload, and the page never went quiet for 15 s afterward (constant
  mutation), so "page unchanged" waits time out.
- **Wait cases:** c02, c13, c22, c25, c06, c15.

### Marketplace with promoted listings: search, filter by price and free shipping, add the top handmade matches (Etsy)

- **Steps:** search "ceramic mug" with max price 30 (in the URL or the filter panel); turn on Free shipping; read the
  first 10 listings; skip ones marked Ad; press "Add to cart" on the top two non-ad listings.
- **Sites:** https://www.etsy.com/search?q=ceramic+mug&max=30
- **Gets:** two listing titles with sale price and shop name.
- **Done when:** the cart shows both.
- **Needs sign-in:** no (Etsy may ask for options such as size before add).
- **Page behaviour seen:** page loaded without a bot check, 60+ listings, each with its own "Add to cart" button.
  Ads are mixed in and flagged in the card text ("Ad from shop"). Pressing "All Filters" did not show a dialog in my
  snapshot after 3 s (unclear; the panel may be elsewhere or lazy). Sale and original prices appear in the card text.
- **Wait cases:** c13, c22, c27, c03.

### Marketplace search with item filters, then watch (wish list) the matches (eBay)

- **Steps:** search "mechanical keyboard"; set Buy It Now and price under $100 (URL `LH_BIN=1&_udhi=100`); pick the
  Logitech brand link; read the first 5 results; press "watch" on the cheapest two.
- **Sites:** https://www.ebay.com/sch/i.html?_nkw=mechanical+keyboard ; https://www.etsy.com/search?q=ceramic+mug
- **Gets:** the list of five items (title, price, seller) and which two were watched.
- **Done when:** the watch counters or messages show the two items.
- **Needs sign-in:** watching needs an eBay account (we have none), so test only the read-only half; the cart
  variant is "Add to cart" on Buy It Now items, usually available signed out.
- **Page behaviour seen:** server-rendered; each filter is a link that loads a new page (~6 s navigate then
  1,500+ results; the script variable did not survive). Brand list has "see all - Brand - opens dialog"; the price
  histogram is images. Result count heading updates with the filter. Sponsored cards and "Brand Outlet" carousels.
  A 3 s settle after load was enough. 77 "watch" links on one page.
- **Wait cases:** c13, c03, c19, c22, c27.

### Marketplace with a store pickup selector: search, pick the pickup filter, add (Walmart)

- **Steps:** search "air fryer"; open the Price filter; open Brand; turn on the "In-store" or "Get it fast" switch; read
  the result count; add the first two in-stock items.
- **Sites:** https://www.walmart.com/search?q=air+fryer ; https://www.target.com/s?searchTerm=desk+lamp
- **Gets:** result count after filtering and the two items added.
- **Done when:** cart count increased by two.
- **Needs sign-in:** no (a store/ZIP prompt may appear).
- **Page behaviour seen:** Walmart loaded without a bot check: "225 Results", 60+ cards with "Add to cart - <name>"
  buttons. Pressing the Price chip opened a modal ("Close dialog", range text "$0 - $220+") in ~1 s. Many
  "Express" badge images and mid-page ad images. Target: page loaded with "1,000+ results" and a store button
  (a nearby store, set by location); "Filters Menu. 0 applied" opened a modal "All filters" in ~2 s
  with Price, Shade Color, Brand etc. as collapsed buttons; cards show "Add to cart" or "Check stores".
- **Wait cases:** c03, c19, c14, c22, c06.

### Furniture retailer: search, filter by colour and price in a side panel, wish list the matches (IKEA)

- **Steps:** search "bookcase"; open the Color filter; pick White; open Price and set a ceiling; read the first five
  results; add two to the shopping list or cart.
- **Sites:** https://www.ikea.com/us/en/search/?q=bookcase ; https://www.homedepot.com/s/cordless%20drill
- **Gets:** names and prices of the two items.
- **Done when:** the cart or list count shows two.
- **Needs sign-in:** no for the cart; the wish list may want sign-in.
- **Page behaviour seen:** "131 items for bookcase", 25 cards. Pressing Color opened a "Filter and sort" side panel
  in ~1 s with swatches and counts (White 93, Brown 54...). A cookie banner sat over the bottom of the page the
  whole time (left alone). The panel opens on the Color group already expanded.
- **Wait cases:** c03, c06, c14, c27.

### Shoe or clothing store: filter by size, brand and price, add one (Zappos, Allbirds)

- **Steps:** search "running shoes"; choose Size; pick a Brand; set the Price range; open the first result; choose a
  size; add to cart.
- **Sites:** https://www.zappos.com/search?term=running+shoes ; https://www.allbirds.com/search?q=wool+runner
- **Gets:** product name, size, price and the cart count.
- **Done when:** cart shows the item.
- **Needs sign-in:** no.
- **Page behaviour seen:** Zappos: 235 product links on load; filter buttons (Size, Brand, Price, Clear Filters)
  exist but the Price button was hidden to automation clicks (needed a pixel click). Allbirds (Shopify): 169 product
  links; "FILTER AND SORT" opens a full-screen panel in ~1.5 s with Sort, Size, Color, Price, Product Type,
  Material groups and a "VIEW 252 PRODUCTS" button; "Quick add" buttons on cards; a Shopify cookie dialog is shown.
- **Wait cases:** c03, c06, c14, c22.

### Amazon: search, apply the rating and Prime filters from the left rail, add the cheapest (Amazon, signed-in test account)

- **Steps:** search "usb c cable"; in the left rail click "4 Stars & Up"; click the Brand link "Anker"; sort by price low
  to high; open the top result; add to cart.
- **Sites:** https://www.amazon.com/s?k=usb+c+cable
- **Gets:** product title, price and cart subtotal.
- **Done when:** the cart confirmation panel appears.
- **Needs sign-in:** no for browsing, Amazon test account if the flow reaches Buy Now.
- **Page behaviour seen:** loaded with no bot check, 60 result cards, the left rail with Delivery Day, Department,
  Customer Reviews. The "Amazon Basics" link in the rail is not a filter: it navigated (~7 s) to a brand store page
  (full load), so an agent must pick filter links under the refinement lists, not the top nav. There was no plain
  `button[name=submit.addToCart]` on the results page.
- **Wait cases:** c13, c16, c22, c27.

### UK retailer with an app shell: search, filter, add to trolley (Argos)

- **Steps:** search "kettle"; open "All filters"; set a price range and brand; read the first five; press "Add to trolley".
- **Sites:** https://www.argos.co.uk/search/kettle/
- **Gets:** five items with prices and the trolley count.
- **Done when:** trolley shows the item.
- **Needs sign-in:** no.
- **Page behaviour seen:** the first read right after load returned an empty body; after ~3 s the page showed
  "Same day collection..." with 714 product nodes. The search redirected to a category ("Kettles"). "All filters" and
  "Add to trolley" buttons present.
- **Wait cases:** c14, c16, c22.

### German retailer, server-rendered with a slow first paint (Otto)

- **Steps:** search "wasserkocher"; read the filter row (Farbe, Marke, Kategorie, Preis); read the count; open the Preis
  filter; open a result.
- **Sites:** https://www.otto.de/suche/wasserkocher/
- **Gets:** "1.676 Produkte" count and five product names.
- **Done when:** the product list and the filter row are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** the first script run after load failed because the document body was null (the page was
  still loading); after ~5 s it showed the filter row and "1.676 Produkte". German text, no bot check.
- **Wait cases:** c17, c14, c13.

### Build a cart from a short list by repeating search, filter and add (any of the above)

- **Steps:** for each of three items: search it, apply one filter (brand or price), add the first match; then open the
  cart page and read the subtotal; stop.
- **Sites:** https://www.walmart.com ; https://www.bestbuy.com ; https://www.lowes.com
- **Gets:** a list of three items and the subtotal.
- **Done when:** cart page open with three lines and no checkout click.
- **Needs sign-in:** no.
- **Page behaviour seen:** from the runs above, each add pushes a drawer or toast (not seen: I did not add); the
  site-by-site delays above add up per item.
- **Wait cases:** c06, c08, c18, c23, c30.

## Sites to avoid

None blocked me in these runs: no bot check, sign-in wall or CAPTCHA on any site tried, though only one search each.
Research reports say retailer pages block after 10-20 searches, so keep flows to a few searches per site. Be careful
with:

- **B&H**: the page never went quiet for 15 s after a filter (constant mutation), so "wait until unchanged" fails.
- **Newegg**: filter ticks do nothing until "Apply"; the checkbox is hidden to element clicks.
- **eBay**: watching requires an account, and we have none for it.
- **Zappos**: hidden filter buttons needed pixel clicks.
- **IKEA and Allbirds**: cookie banners cover the bottom of the page; leave them alone and work above them.
