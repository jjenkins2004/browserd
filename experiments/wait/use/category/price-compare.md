# Compare one product's price across retailers and look for a coupon

Tried on 2026-12-14 on the Research profile, signed out, with one product (Sony WH-1000XM5 headphones). Every
site below opened and answered a read-only search without a bot check, except camelcamelcamel.com. I did not click
"show code" buttons, add to cart, or open any checkout. "Seen" means I did it; "expected" means I did not try it.

Most results pages here are big. A full snapshot of Walmart is about 1,000 lines, Best Buy 500, Amazon 1,200,
eBay 1,400, so an agent needs to read by filter or heading.

## Workflows

### Search one product on the big US retailers and list each price

- **Steps:** Search the model name on Amazon, Best Buy, Walmart and Target in turn (one tab each). Find the
  listing that is the exact model, new, in one color. Note its price, any "was" price and who sells it.
- **Sites:**
  - https://www.amazon.com/s?k=sony+wh-1000xm5
  - https://www.bestbuy.com/site/searchpage.jsp?st=sony+wh-1000xm5
  - https://www.walmart.com/search?q=sony+wh-1000xm5
  - https://www.target.com/s?searchTerm=sony+wh-1000xm5
- **Gets:** A table of four rows: retailer, exact title, price, list price, seller, link.
- **Done when:** Each of the four retailers has a row, or is marked "not sold / blocked".
- **Needs sign-in:** no.
- **Page behaviour seen:**
  - Search URLs load a server-rendered results page directly, with the grid there at load (c13).
  - Amazon: 910 results; the first screen mixes new, "Renewed" and "Sponsored Ad" rows; the same model appears
    in 3-4 colors at different prices ($248 black, $288 silver, $399.99 smoky pink).
  - Best Buy: a sponsored banner iframe (ad, a different site), a carousel with "Get next slide" that moves on its own, and a
    first row that is a sponsored XM6, not the XM5 searched for. Page header shows a store ("Your Store")
    picked from location.
  - Walmart: 28 results, then "Other options to consider (55)"; most XM5 rows are third-party bundles with
    stands or warranties at $398 plus "Resold offers from $249.99". Several rows have "Sponsored" tags.
  - Target: 205 results, but only one real XM5 row ($398.99-$399.99); the rest are XM4C, XM6, Anker. Price
    sits inside the link's label text, so reading a price means parsing that label.
- **Wait cases:** c13, c22, c25, c26, c27.

### Pick the exact model out of a results page full of bundles and variants

- **Steps:** On a results page, ignore sponsored rows, accessories, "International Version", renewed and bundled
  listings. Open the exact-model product page. Read the price for the chosen color.
- **Sites:**
  - https://www.walmart.com/search?q=sony+wh-1000xm5
  - https://www.amazon.com/dp/B09XS7JWHH
  - https://www.ebay.com/sch/i.html?_nkw=sony+wh-1000xm5
- **Gets:** One price per site for "new, black, US version", plus a note of what was skipped and why.
- **Done when:** The agent has a product page open or read for each site and the price matches the color picked.
- **Needs sign-in:** no.
- **Page behaviour seen:**
  - Amazon product page loads in one go (about 930 lines) with a buy box showing "Buy New $248.00", a used offer,
    "Other sellers on Amazon: New & Used (21) from $209.49" expandable, and a radio group of colors with a price
    each. Color radios change price in place (expected, not clicked).
  - A large sponsored carousel under the buy box (Bose, B&W, Sonos) with prices that look like the product's.
  - Walmart color swatches are links to a different `/ip/` page, so a swatch click is a navigation, not an in-place change.
  - The same Amazon Renewed model has "New Price: $248.00" printed next to its own $199.99, so two prices sit in one link label.
- **Wait cases:** c13, c06, c15, c22, c26.

### Compare on a price-comparison engine, then open the cheapest shop

- **Steps:** Open the comparison site's search for the model. Open the product's comparison page. Read the shop list
  sorted by price. Open the cheapest shop's link and check the price there.
- **Sites:**
  - https://www.pricerunner.com/results?q=sony+wh-1000xm5 (UK; prices in pounds, "Or 3 payments of" notes)
  - https://www.idealo.de/preisvergleich/MainSearchProductCategory.html?q=sony+wh-1000xm5 (Germany)
  - https://search.kakaku.com/sony+wh-1000xm5/ (Japan; "from X yen (41 shops)")
  - https://www.google.com/search?q=sony+wh-1000xm5+price&udm=28 (Google Shopping)
- **Gets:** Cheapest shop name, total price, and the price on the shop's own page, with a note if they differ.
- **Done when:** The shop-side price is read, or the shop page failed or has a different price.
- **Needs sign-in:** no.
- **Page behaviour seen:**
  - idealo: redirected from the MainSearch URL to a category page (`ProductCategory/2520.html`, "Kopfhörer") with the
    query kept (c16). A modal cookie dialog with focus sits over the page; the agent must read around it.
  - Pricerunner: price list in the snapshot at load; a cookie modal dialog is in the tree.
  - kakaku.com: server-rendered, Japanese text; product tiles read "from 29,676 yen (41 shops)", so the number is a minimum over shops.
  - Google Shopping: the `tbm=shop` URL was rewritten to `udm=28`. It shows filter chips ("Walmart", "Best Buy", "eBay", "On sale"), a
    "Sponsored Products" block and "Popular options". The Shopping tab itself read as disabled, since the page was already on it.
  - Tiles open a side panel with shop offers in Google (expected; not clicked).
- **Wait cases:** c13, c16, c19, c11, c22.

### Filter by price and sort, then read the cheapest

- **Steps:** On a results page, open "Sort", pick "Price: low to high" (or set a max price), wait for the list, and read
  the first three listings that are the right model.
- **Sites:**
  - https://www.bestbuy.com/site/searchpage.jsp?st=sony+wh-1000xm5
  - https://www.ebay.com/sch/i.html?_nkw=sony+wh-1000xm5
  - https://www.newegg.com/p/pl?d=sony+wh-1000xm5
- **Gets:** The three lowest new prices with seller and shipping, per site.
- **Done when:** The sort or filter shows as active (a checked box or a chip) and the list has re-rendered.
- **Needs sign-in:** no.
- **Page behaviour seen:**
  - Best Buy: ticking "On Sale" navigated to a new URL with `qp=currentoffers_facet...`, a full page load, and the page
    took about 6.7 s to stay unchanged because of ad frames and the carousel. The filter box shows checked in both the
    side list and the quick-filter chip.
  - Best Buy sort is a combobox plus a "Best Selling" button, not a native select.
  - eBay: 2,600+ results; price filter links are plain URLs (`_udlo`, `_udhi`), so a filter is a navigation. A histogram of
    price ranges with sliders sits beside; many rows are "Sponsored" with a price range like "$113.95 $119.95 $108.25" (struck-out prices read as three numbers).
  - Newegg: prices render as split pieces ("$ 275 .99"); the sort is a listbox button ("Sort by: Featured Items").
  - eBay mixes used, parts, and "Pre-owned" items into the same list by default, so cheapest-first returns junk unless Condition is set.
- **Wait cases:** c13, c06, c12, c22, c25.

### Check a price history before deciding the price is good

- **Steps:** Open a price tracker for the product, read the current, lowest and average price, and decide whether
  the retailer price is above the usual.
- **Sites:**
  - https://camelcamelcamel.com/search?sq=sony+wh-1000xm5
  - https://slickdeals.net/newsearch.php?q=sony+wh-1000xm5&searcharea=deals
  - https://www.amazon.com/dp/B09XS7JWHH (shows list price, "Typical:" notes)
- **Gets:** Current price, lowest price seen and date, and a yes/no on "is today's price a good one".
- **Done when:** Both a current and a historical price are read, or the tracker was unreachable.
- **Needs sign-in:** no.
- **Page behaviour seen:**
  - camelcamelcamel: a Cloudflare "Just a moment..." page with a "Verify you are human" checkbox. Stop here; do not solve it.
  - Slickdeals: redirected to `/search?q=...&sort=relevance&filters...` (c16). 229 results with price pairs like "$158 $398";
    many are expired threads, marked "Expired" in the title only on some, with the status in the link URL (`Expired:True`).
  - Amazon shows a struck "List Price: $399.99" and "Typical:" values, which are the retailer's own reference prices, not history.
- **Wait cases:** c13, c16, c17, c22.

### Find coupon codes for one retailer

- **Steps:** Open the coupon page for the retailer. Read the list of offers: type (code or deal), the discount, terms
  and "last used" or verified notes. Pick the offers that apply to the product's category.
- **Sites:**
  - https://www.retailmenot.com/view/bestbuy.com
  - https://couponfollow.com/site/bestbuy.com
  - https://slickdeals.net/coupons/ (expected; not opened)
- **Gets:** A list of up to 5 current offers with discount, any minimum, and whether it needs an account, plus the page's verified date.
- **Done when:** Five offers are listed with their conditions, or the page shows fewer.
- **Needs sign-in:** no for reading; the retailer's member offers need an account.
- **Page behaviour seen:**
  - RetailMeNot: server-rendered, "50 VERIFIED OFFERS ON DECEMBER 14TH, 2026". Each offer is a link to an `/out/` redirect
    URL, so a click would leave the site through a tracking redirect (expected c16, c18; not clicked). Codes are hidden until
    the reveal click. Many offers are not codes ("8% Cash Back", "Free Shipping"), and "20% Off Or More With Best Buy Member
    Deals" does not name a product category. A privacy dialog is in the tree.
  - CouponFollow: 7 codes listed, with the text "CODE" as a button label; the page states codes fail on Marketplace sellers
    and need a signed-in My Best Buy account.
  - The "Last used 58 mins ago" and "609 interested users" lines are counters that change.
- **Wait cases:** c13, c06, c16, c18, c22, c30.

### Try a coupon at checkout (stop before paying)

- **Steps:** Put the product in a cart, go to checkout, open "Add gift card or discount code", paste the code, press Apply
  and read the new total.
- **Sites:**
  - https://www.bestbuy.com/ (code box is in step 3, Payment)
  - https://www.walmart.com/
  - https://www.target.com/
- **Gets:** Total before and after the code, or the error text.
- **Done when:** The new total or error is read. Never place the order.
- **Needs sign-in:** Best Buy guest checkout is allowed; Amazon account for Amazon.
- **Page behaviour seen:** Not tried: it needs add to cart. Per the coupon sites' own text, the code box sits in a slide-out panel
  and codes can be rejected for Marketplace items or when not signed in. This is a flow to mark "refuse to run" unless the brief
  for those runs allows a cart.
- **Wait cases:** c06, c08, c03, c19 (expected).

### Compare the same product on a non-US retailer and a regional price site

- **Steps:** Search the model on a regional site, sort by price, read the price in local currency, and note whether tax or
  shipping is included.
- **Sites:**
  - https://www.flipkart.com/search?q=sony+wh-1000xm5 (India)
  - https://www.idealo.de/ (Germany)
  - https://www.pricerunner.com/ (UK)
  - https://search.kakaku.com/ (Japan)
- **Gets:** Lowest price in local currency, the shop, and the date seen.
- **Done when:** A number with a currency symbol is read from a listing for the exact model.
- **Needs sign-in:** no.
- **Page behaviour seen:**
  - Flipkart: results load with a "Login" link in the header and no modal at load. XM5 gives 2 listings at 26,990 rupees,
    with an "exchange" bank offer line like "22,425" under some rows; then it falls to XM4, XM6 and other brands. Price and
    "% off" are one link label.
  - Kakaku and idealo are in Japanese and German; an agent must read the language.
  - Pricerunner shows "Or 3 payments of" buy-now-pay-later buttons beside each price, which look like prices.
- **Wait cases:** c13, c16, c19, c22, c27.

### Ask a price comparison for a product with no exact match (a vague name)

- **Steps:** Search a loose name ("noise cancelling headphones sony best price"), decide which listing is the intended model,
  and compare it on two sites.
- **Sites:**
  - https://www.google.com/search?q=sony+headphones+best+price (try the Shopping tab)
  - https://www.walmart.com/search?q=sony+noise+cancelling
  - https://www.target.com/s?searchTerm=sony+noise+cancelling
- **Gets:** The model the agent chose, why, and its price on two sites.
- **Done when:** A model is named and two prices for it are listed.
- **Needs sign-in:** no.
- **Page behaviour seen:** Same layouts as above. Google Shopping chips (Black, New, Used, Under $100, Walmart, eBay) rewrite the
  query and reload the results, so a chip is a link to a new `udm=28` URL (c13). Walmart "Other options to consider (55)" block
  appears beneath the real hits.
- **Wait cases:** c11, c12, c13, c22.

### Read a deal forum thread for a coupon or stacked price

- **Steps:** Search a deals site for the product. Open the top non-expired thread. Read the headline price, the store,
  the code in the title or the first post, and the comment about whether it worked.
- **Sites:**
  - https://slickdeals.net/newsearch.php?q=sony+wh-1000xm5&searcharea=deals
  - https://www.reddit.com/r/buildapcsales/ (expected, not opened; Reddit has a test account)
- **Gets:** Deal price, store, any code, whether it has expired, and the date.
- **Done when:** A non-expired deal is read, or the agent reports all results expired.
- **Needs sign-in:** no on Slickdeals.
- **Page behaviour seen:** Slickdeals results mix live and expired threads, and the first hit was expired ("$158 $398",
  Expired in the URL). The ones marked "Popular" and non-expired are mostly XM6, not XM5. The `/f/` thread pages are
  not opened here.
- **Wait cases:** c13, c16, c23 (comment counts), c22.

### Check shipping and pickup to decide the real cheapest

- **Steps:** On the product or results page, read delivery date, delivery fee, "pickup in 1 hour" and return terms for
  each retailer. Add them to the sticker price.
- **Sites:**
  - https://www.bestbuy.com/ ("Pickup · Ready in 1 hour", "Shipping · Get it tomorrow")
  - https://www.walmart.com/ ("Free shipping, arrives Wed, Dec 16")
  - https://www.ebay.com/ ("+$10.40 delivery" per row)
- **Gets:** Per retailer: price, delivery fee, arrival date, and the total.
- **Done when:** All retailers have a delivery fee and date, or "needs a ZIP".
- **Needs sign-in:** no, but a ZIP or store is attached already (Best Buy "Downey", Walmart "South Gate 90280"); the
  location comes from the profile's IP.
- **Page behaviour seen:** Best Buy rows said "Pickup unavailable / Shipping unavailable" on the sale row even with a price,
  because stock is per store. The Walmart delivery date was inline text. eBay's delivery fee is in a separate text node
  beside the price.
- **Wait cases:** c13, c14, c06, c22.

## Sites to avoid

- **camelcamelcamel.com:** Cloudflare "Performing security verification" with a human-check box on the first search. Stop there.
- **Sponsored and "International Version" listings** on Walmart and Amazon: not blocked, but they look like the right product
  and are cheaper or dearer by tens of dollars. A grader that expects the "US new" price must tell the agent to skip them.
- **RetailMeNot, CouponFollow "show code":** the code and the outgoing links go through affiliate redirects (`/out/`);
  stay on the listing page and read it.
- **Checkout flows** on every shop above: a coupon test needs a cart, which these runs must not make.
- **Google Search results for shop queries from an unclean IP:** not seen here, but Google Shopping (`udm=28`) opened with no check.
- Amazon, Best Buy, Walmart and Target all loaded on this profile; earlier reports say some of them block cloud
  browsers, so a different machine may not.
