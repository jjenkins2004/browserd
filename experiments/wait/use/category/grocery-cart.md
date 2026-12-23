# Fill a grocery cart from a list or recipe, stopping before checkout

Observed with browserd on the Research profile, signed out, 2026-12-14, with a US location
picked up automatically by most sites. Nothing was added to a cart. "Add" buttons were only read, never clicked, so
the post-click behaviour of the cart drawer is marked "not tried" and comes from the research reports.

General notes that apply to every site below:
- Signed out, search results with prices and add buttons load on almost every site. Adding is where sign-in or a
  store pick usually starts, so "stop before checkout" is easy to reach and "stop after the first add" is the real
  boundary for a signed-out agent.
- Product cards are large: a Walmart "eggs" results page snapshots to over 1,100 lines, a Tesco one to about 400.

## 1. Workflows

### 1. Search one grocery item on a big-box retailer and list the first five results with unit prices
- **Steps:** open the retailer's search URL for "eggs"; wait for product cards; read the first five cards (name, price,
  price per ounce or per unit); open the sort/filter row and note the brand and fulfilment filters.
- **Sites:** https://www.walmart.com/search?q=eggs , https://www.target.com/s?searchTerm=pasta ,
  https://www.costco.com/s?keyword=paper+towels
- **Gets:** a list of 5 items, each with price and unit price, plus the store the prices are for.
- **Done when:** five products with prices are written down and the selected store is named.
- **Needs sign-in:** no.
- **Page behaviour seen:** Walmart server-rendered the results in one load (1,100+ snapshot lines, a "Sponsored"
  banner link first on some searches, "10K+ bought since yesterday" badges, "Express" images). Target loaded results
  with a store button (a nearby store) at the top and an "Add to cart for ..." button per card
  (about 100 cards). Costco redirected `/CatalogSearch?keyword=` to `/s?keyword=` (c16), showed "1 - 24 of 602 results",
  and its snapshot gave the product header at the top and a ZIP button in a sticky header; the header was in a
  separate frame-like subtree (uids 1_x vs 2_x).
- **Wait cases:** c13, c16, c22, c27, c30.

### 2. Type a grocery item into a store's search box and use the autocomplete
- **Steps:** click the search box; type "chicken br" a few characters at a time; read the suggestion list (text
  suggestions plus product-category tiles); press Enter or pick a suggestion; read the results page.
- **Sites:** https://www.walmart.com/ , https://www.heb.com/ , https://www.instacart.com/store/
- **Gets:** the first suggestion string, and the result count or first product on the results page.
- **Done when:** the results page for the chosen suggestion is showing with products.
- **Needs sign-in:** no.
- **Page behaviour seen:** on Walmart the suggestion panel was full-screen on a narrow viewport and filled with
  about ten suggestions and a row of image tiles within about 1 s of typing; Enter navigated to
  `/search?q=chicken+br`, a new page, with a sponsored brand banner at the top and the product cards arriving in
  the same load (~3.8 s until the page stopped changing). Instacart's search box offers popular searches via
  arrow keys and lists results per store in rows.
- **Wait cases:** c11, c12, c13, c22.

### 3. Pick a store or pickup location before shopping
- **Steps:** open a store search page; click the store/location button in the header (a nearby store, "Shopping at ... H-E-B plus!"); read the list of nearby stores; (do not choose one).
- **Sites:** https://www.target.com/ , https://www.heb.com/ , https://www.publix.com/ ("Choose a store"),
  https://www.stopandshop.com/ ("How are you shopping today?")
- **Gets:** the currently selected store and the next two nearest stores with distances.
- **Done when:** the store picker is open and three stores are read, with the picker closed again.
- **Needs sign-in:** no.
- **Page behaviour seen:** Target opened a right-hand drawer in about 0.3 s with a ZIP field, "Use my current
  location", and a scrolling list of stores (2.35 mi, 2.79 mi...) and a "Shop this store" button; the page behind
  dimmed. Stop & Shop and Publix open a "How are you shopping today?" / "Choose a store" prompt over the results.
  H-E-B marks the cart button "busy" while the store is loading and re-renders prices when a store changes.
- **Wait cases:** c03, c06, c15, c14.

### 4. Search the same item across several stores on Instacart
- **Steps:** open `instacart.com/store/s?k=milk`; read the per-store rows (Ralphs, Walmart, Food4Less, Sprouts,
  ...); read the first four products and prices in each; open one store's results page.
- **Sites:** https://www.instacart.com/store/s?k=milk , https://www.instacart.com/store/walmart/s?k=bananas ,
  https://www.instacart.com/store/sprouts/s?k=eggs
- **Gets:** a table of store, product, size, price for the first four products per store.
- **Done when:** at least three stores with four priced products each are written down.
- **Needs sign-in:** no for reading; Instacart pushes a login/signup sheet.
- **Page behaviour seen:** `store/s?k=milk` loaded a page with one carousel row per store, each product a button
  with "Current price", "Great price", "Best seller" text and a separate "Add 1 ct ..." button (119 snapshot lines).
  The URL gained a `search_id` and each store link got an `xrs_id`. On the single-store page
  (`/store/walmart/s?k=bananas`) a bottom sheet "$0 delivery fee on your first 3 orders" with an email field and
  Continue/Google/Facebook/Phone buttons covered the results about 1.5 s after load (a modal; c03, c19). A "Sponsored:
  Advertisement" brand link sat above the rows (c22). Delivery-time text at the top ("Delivery by 8:22-8:32pm")
  updates by itself.
- **Wait cases:** c03, c06, c14, c15, c19, c22, c23.

### 5. Turn a recipe's ingredient list into search terms
- **Steps:** open a recipe page; read the ingredient list; skip the pantry staples named by the user; for each
  remaining ingredient write the search string to use at the store (quantity, form, e.g. "flank steak 1 lb").
- **Sites:** https://www.allrecipes.com/recipe/228823/quick-beef-stir-fry/ ,
  https://www.bbcgoodfood.com/recipes/collection/easy-recipes ,
  https://www.simplyrecipes.com/recipes/
- **Gets:** a list of ingredient search strings, with quantities and which were skipped.
- **Done when:** every ingredient is either a search string or marked as skipped, and the count matches the recipe.
- **Needs sign-in:** no.
- **Page behaviour seen:** Allrecipes took about 8.7 s to stop changing (ads loading), had 23 iframes (ads,
  consent), a banner ad above the header, and 18 ingredient list items in the DOM; the page title came first and the
  ingredients below the top photo. No Instacart button was present in the page HTML when signed out.
- **Wait cases:** c22, c24, c25, c26, c27, c29.

### 6. Search a grocery item on a UK supermarket and read size and price per unit
- **Steps:** open the supermarket's search page for "pasta" or "yoghurt"; handle the page (read around the cookie
  dialog); read the first ten products with price and price per kg; open the Filters row.
- **Sites:** https://www.tesco.com/groceries/en-GB/search?query=pasta ,
  https://www.sainsburys.co.uk/gol-ui/SearchResults/yoghurt , https://www.ocado.com/search?entry=milk
- **Gets:** a list of 10 products with pack size, price and price per kg or per 100 g.
- **Done when:** ten products with their prices are written down.
- **Needs sign-in:** no.
- **Page behaviour seen:** Tesco redirected `/groceries/en-GB/search` to `/shop/en-GB/search` (c16) and the
  snapshot showed a consent text block at the top, a "Sign in" link, ~31 "add 1 ..." buttons with the product name
  in the label, and an "Add Fresh Fruit"-type promo row (not an item). Sainsbury's redirected to
  `/groceries/search?searchTerm=yoghurt`, a full-screen cookie dialog covered the results ("Continue and accept /
  Required only"), results behind said "448 results". Ocado ignored `entry=milk` and showed "All Products" with
  Christmas promotions first (featured, sponsored, red "Save" badges); a cookie modal was over the page; 30 add
  buttons in the DOM.
- **Wait cases:** c03, c13, c16, c22, c26.

### 7. Search an international or regional grocer and read prices in another currency
- **Steps:** open the search URL; wait for the grid; read the first five items (name, size, price); change the
  sort to price low to high; read the first three.
- **Sites:** https://www.bigbasket.com/ps/?q=tomato , https://www.ah.nl/zoeken?query=melk ,
  https://www.woolworths.com.au/shop/search/products?searchTerm=bread (down when tried)
- **Gets:** five items with price in the local currency, then the three cheapest.
- **Done when:** the cheapest three are written down after the sort.
- **Needs sign-in:** no for reading; BigBasket and Woolworths may ask for a location or login.
- **Page behaviour seen:** BigBasket painted the product grid (54 results, rupee prices, "10 MINS" badges,
  per-card unit dropdown, "Add" buttons, "Har Din Sasta!" banners) but its accessibility snapshot had only 8 lines
  after 2 s, because the cards are unlabelled divs; a screenshot was the only way to read it. Albert Heijn
  redirected `/zoeken?query=melk` to `/?query=melk` and showed the home page with a notice about disruption. Woolworths
  AU showed "Our website and app are temporarily unavailable" (an announced outage after a cyber attack) and no shop.
- **Wait cases:** c14, c16, c17, c22, c27.

### 8. Add up the price of a list of items on a regional supermarket (no adding to cart)
- **Steps:** for each item on the list, search the store, pick the cheapest matching product, record name, size and
  price; at the end sum them and report the total.
- **Sites:** https://www.heb.com/search?q=tortillas , https://www.stopandshop.com/product-search/cereal ,
  https://www.meijer.com/shopping/search/apples , https://www.safeway.com/shop/search-results.html?q=rice
- **Gets:** a table of 5 items with price and the sum.
- **Done when:** every list item has a priced product and the sum is stated.
- **Needs sign-in:** no for reading; the add button text on Safeway and Kroger is "Sign in to add".
- **Page behaviour seen:** H-E-B loaded a result page with facet links ("SNAP EBT eligible 220", "Price cut 9"),
  per-card "Add to list" and "Add to cart" buttons and aisle info ("Aisle 2, A13"); the root was marked busy for a
  moment. Stop & Shop first showed a "Verifying the device..." heading for about 5 s, then redirected from `www.` to
  the bare domain and showed 15+ cereals with `Add to cart` and `add to shopping list` buttons, each card a button
  that opens a product dialog (`haspopup="dialog"`). Meijer redirected `search.html?text=` to `/shopping/search/apples`,
  with "Sponsored" cards first, 997 results and 62 "add to cart" buttons. Safeway took about 4.5 s to stop changing and
  nested a store header (uid 2_) and the grid (uid 4_) in separate roots; every add button said "Sign in to add 1
  unit of ...".
- **Wait cases:** c04, c06, c13, c14, c16, c17, c22, c26.

### 9. Filter results by dietary tag, brand or price and count what remains
- **Steps:** on a results page, open the filter list; apply "SNAP EBT eligible" or "organic" or a price range;
  wait for the grid to refresh; read the new result count and the first three items.
- **Sites:** https://www.heb.com/search?q=tortillas , https://www.walmart.com/search?q=eggs ,
  https://www.kroger.com/search?query=bananas
- **Gets:** the count before and after, plus three items that pass the filter.
- **Done when:** the filter chip is shown as applied and the new count is read.
- **Needs sign-in:** no.
- **Page behaviour seen (read, not clicked):** H-E-B shows facets as links with counts ("All H-E-B brands 116",
  "$0 - $9.99 226"); each is a URL, so a filter is a navigation (c13) and not a local change. Walmart shows a
  "Filter by Brand not applied, activate to change" button that opens a panel and a "Sort and Filter section"
  region. Kroger's search page was marked busy on first read and its filters and 25+ product cards arrived in one
  pass.
- **Wait cases:** c05, c06, c13, c15.

### 10. Open a product page and read size, ingredients and stock
- **Steps:** from a result list, open the third product; read the title, size, price, unit price, and the
  availability line; go back to the list.
- **Sites:** https://www.walmart.com/ip/Great-Value-Cage-Free-Large-White-Eggs-12-Count/421705528 ,
  https://www.kroger.com/p/fresh-bunch-of-bananas-5-7-bananas/0000000004011 ,
  https://www.safeway.com/shop/pd/signature-select-enriched-long-grain-rice-32-oz/126150019
- **Gets:** title, size, price and an in-stock or out-of-stock statement.
- **Done when:** the four fields are read and the list page is back with the same scroll position.
- **Needs sign-in:** no.
- **Page behaviour seen:** product links are plain URLs on Walmart, Kroger and Safeway (a full navigation, c13);
  on Stop & Shop a card is a button that opens a product dialog over the list (c19). Lists on all of them have a
  "Sign in to add to Favorites list" button next to every card.
- **Wait cases:** c13, c19, c27.

### 11. Compare the price of one staple on two retailers
- **Steps:** search "eggs 12 count" at store A, record the cheapest 12-count carton; repeat at store B; state which
  is cheaper per egg.
- **Sites:** https://www.walmart.com/search?q=eggs , https://www.target.com/s?searchTerm=eggs ,
  https://www.instacart.com/store/s?k=eggs
- **Gets:** two prices, a per-egg price for each, and the cheaper store.
- **Done when:** both prices and the comparison are stated.
- **Needs sign-in:** no.
- **Page behaviour seen:** Walmart lists "Great Value ... 12 Count $1.97" and a 6.8-8.2 cents/oz unit price on
  every card; Target prices are tied to the selected store (a nearby store); Instacart shows a
  price with a "with loyalty card" variant, so the same product shows two prices. Sponsored items and listings from
  marketplace sellers (egg powder, 30-pound cases) sit among the results on Walmart.
- **Wait cases:** c13, c22, c25.

### 12. Fill a signed-in cart from a list (stop before checkout), using the Amazon test account
- **Steps:** sign in is already done; for each item, search, pick the first matching product, click add, confirm the
  cart count went up; at the end open the cart page and read its item list; do not start checkout.
- **Sites:** https://www.amazon.com/fresh , https://www.amazon.com/s?k=eggs ,
  https://www.wholefoodsmarket.com/
- **Gets:** the cart's item list with quantities and the subtotal.
- **Done when:** the cart page lists every item on the user's list and the checkout button was not pressed.
- **Needs sign-in:** yes, Amazon test account. Not tried (it adds to a cart).
- **Page behaviour seen:** not tried. Research reports: add-to-cart updates a cart badge or drawer without
  navigation, quantity steppers appear in place of the add button, and a store/ZIP prompt can open first.
- **Wait cases:** c06, c08, c15, c18, c19.

## 2. Sites to avoid for agents

- **Stop & Shop** (https://www.stopandshop.com): a "Verifying the device..." interstitial for ~5 s; it cleared
  by itself here but is a bot check. Prior reports say agents could not reach the site at all.
- **Woolworths Australia**: down on 2026-12-14 (the site says its online service is shut after a cyber attack).
- **Aldi US** (https://www.aldi.us/results?q=...): no search page ("Page not found"); the products page is a cookie
  notice and a catalogue, and ordering is handed off to Instacart.
- **Kroger, Safeway, Publix**: search works, but every add button says "Sign in to add" and a store pick is
  needed; fine for price reading, a dead end for cart filling without an account. Publix showed zero add buttons
  signed out.
- **Instacart**: reads fine signed out but covers results with a signup sheet ~1.5 s after the store page loads;
  adding needs an account.
- **BigBasket**: the grid is unlabelled divs, so a text snapshot is almost empty; use screenshots or avoid.
- **Ocado, Sainsbury's, Tesco**: the cookie dialog covers the whole page on first load and the brief says to leave
  banners alone, so read around the overlay in the snapshot; Ocado also ignores its search query parameter.
- **Albert Heijn**: redirected the search URL to the home page, with a disruption notice.
- **Allrecipes and other ad-heavy recipe sites**: 20+ ad frames and an 8-9 s settle time; read the ingredient list
  from the DOM and ignore the ads.
