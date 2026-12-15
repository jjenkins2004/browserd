# Search listings with exact filters

Seen on 2026-12-14 with a signed-out Chrome (Research profile, viewport 720 px wide, so sites showed their mobile
layouts). Every site below loaded without a bot check. Rows marked "tried" were opened and one or two read-only
steps run; "not tried" means only the start page was loaded.

## Workflows

### Rent: 2-bedroom apartments in a price band, on a classifieds site
- **Steps:** open the apartments section for a city, set min and max price and 2+ bedrooms, read the first 10
  results (price, title, area), open the third one and read its description and address.
- **Sites:** https://losangeles.craigslist.org/search/apa (tried), https://www.apartments.com/pasadena-ca/2-bedrooms-under-2500/ (tried), https://www.zillow.com/homes/for_rent/ (tried).
- **Gets:** a list of 10 listings with price, bedrooms and neighbourhood, plus the full text of the third.
- **Done when:** the list matches the price band and 2+ beds, and the detail page of the third result has been read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Craigslist redirected the typed search URL to a different path (/search/area/losangeles) and
  rewrote the hash to a grid view; results were already in the page, about 120 links. Apartments.com loaded
  the filtered list straight from the URL path ("18 Rentals Available"); clicking "All Filters" opened a modal about 2 s later,
  with a live "See 18 Results" button. Zillow showed "934 rentals" with ad tiles mixed into the results; its Price chip opened a popover
  with a histogram and two text boxes within about 0.4 s.
- **Wait cases:** c13, c16, c03, c15, c22.

### Buy: homes for sale with price cap and bedroom minimum
- **Steps:** search a city, set max price and 3+ beds, sort by newest, read the count and the first 5 cards (price,
  beds, baths, area, address), open one.
- **Sites:** https://www.redfin.com/city/11203/CA/Los-Angeles/filter/max-price=900k,min-beds=3 (tried), https://www.realtor.com/realestateandhomes-search/Pasadena_CA/beds-3/price-na-900000 (tried), https://www.zillow.com/ (tried).
- **Gets:** the result count plus 5 listings with price, beds, baths, square feet and address.
- **Done when:** the count reflects both filters (chips show "Max $900K" and "3+ bed") and the 5 cards are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Redfin applies filters from the URL path ("1,419 homes") and put a promotional modal
  ("Travel time has arrived") over the page on load, with a consent banner below. Realtor.com loaded "21 Homes" with filter chips
  already set, a pinned promo strip at the bottom and ad cards between listings. Zillow's search box showed
  typeahead suggestions about 1 s after typing "Austin" (cities, then school districts).
- **Wait cases:** c13, c11, c19, c22, c26, c27.

### Used cars: one model, price cap, distance from a ZIP
- **Steps:** pick used, make and model, enter ZIP and radius, set max price, sort by lowest price, read the first 5 listings (year, trim, miles, price, dealer), open one.
- **Sites:** https://www.cars.com/shopping/results/ (tried), https://www.autotrader.com/cars-for-sale/all-cars/honda/civic (tried), https://www.carvana.com/cars/honda-civic (tried).
- **Gets:** the result count and 5 listings with year, mileage, price and distance.
- **Done when:** the applied-filter chips show the make, model, price cap and radius, and the 5 listings are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Cars.com took the whole query from the URL ("307 results") but placed a consent banner
  over the page bottom; the Filters button opened its panel behind the banner. Autotrader redirected the
  query URL to a canonical path (/cars-under-20000/honda/civic/beverly-hills-ca) and showed a consent banner plus a "Sponsored" dealer
  card first. Carvana loaded 540 cars; its price chip opened a slider dialog with a live count on the "View Results (173)" button; the dialog did not change after waiting 5 s (the count updated as the slider moved, not afterwards).
- **Wait cases:** c13, c16, c03, c05, c06, c22, c27.

### Used cars: classic and enthusiast auctions
- **Steps:** open a model page, read the models count, scroll the listing grid, note each auction's current bid and time left.
- **Sites:** https://bringatrailer.com/porsche/911/ (tried), https://carsandbids.com/ (not tried).
- **Gets:** 10 live auctions with title, current bid and time remaining.
- **Done when:** 10 cards are read after scrolling.
- **Needs sign-in:** no.
- **Page behaviour seen:** Bring a Trailer never settled: a wait for 1 s of no change failed after 8.7 s because countdown
  timers keep updating. The page is very long (about 11,800 px) and loads more cards as you scroll.
- **Wait cases:** c09, c22, c23.

### Tickets: find games for one team and the cheapest price
- **Steps:** search a team name, pick the team page, read the list of games (date, venue, "from" price), narrow to a date range or home games, open the cheapest game.
- **Sites:** https://seatgeek.com/search?search=lakers (tried), https://www.ticketmaster.com/search?q=lakers (tried), https://www.stubhub.com/explore?q=lakers (tried).
- **Gets:** the next 5 home games with date, venue and lowest listed price.
- **Done when:** 5 games are listed with prices and the cheapest is identified.
- **Needs sign-in:** no for search; buying needs an account (never done).
- **Page behaviour seen:** SeatGeek redirected the search to the team page within about 3 s; its Date chip opened a full-screen
  calendar sheet with Today/Tomorrow/This weekend shortcuts and a Clear/Apply bar. Ticketmaster showed "157 Results" with an ad banner at the top; the page was
  marked busy while loading, and the event page took 8.7 s to navigate and opened a "What You Need To Know" terms modal over a seat list ("1051 Results") with a map. StubHub defaulted to "New York" and its Price chip opened a bottom sheet with only $/$$/$$$/$$$$ tiers, not a dollar range.
- **Wait cases:** c12, c16, c03, c14, c19, c22, c17.

### Tickets: pick a section and read resale prices on one event page
- **Steps:** open one game's page, read the result count, sort by lowest price, read the first 5 rows (section, row, price).
- **Sites:** https://www.ticketmaster.com/ (tried, event page), https://seatgeek.com/ (event links tried in list only), https://www.stubhub.com/ (not tried past search).
- **Gets:** 5 cheapest listings with section, row and price.
- **Done when:** the sort control shows lowest price and the first 5 rows are read.
- **Needs sign-in:** no to view; yes to buy.
- **Page behaviour seen:** the Ticketmaster event page showed a consent/terms modal first, then a list on the left (other dates), a seat map, and price rows ("Verified Resale Ticket") that fill after the shell. A "Please review our Terms of Use" strip stays at the bottom. Waiting-room queues are known on hot events but did not appear on this one.
- **Wait cases:** c14, c19, c22, c23, c24.

### Events: free things to do this weekend, by category
- **Steps:** open the city's events page, set date to this weekend and price to free, open the Category menu and pick one, read the first 8 events (title, date, venue).
- **Sites:** https://www.eventbrite.com/d/ca--los-angeles/free--events--this-weekend/ (tried), https://www.meetup.com/find/ (not tried), https://www.ticketmaster.com/ (tried).
- **Gets:** 8 events with title, day and time, and venue.
- **Done when:** the filter chips show the date, free and the chosen category and 8 events are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Eventbrite loaded the date and free filters from the URL ("Filters (2)"). Clicking Category went blank for about 1 s, then a full-screen "Filters" panel with a category list and a "View event results" button appeared (the chips refresh only after pressing it).
- **Wait cases:** c13, c03, c06, c15, c27.

### Insurance and utility plans: compare plans for a ZIP
- **Steps:** enter a ZIP, view results, set usage (1,000 kWh) and contract length, change sort to price or renewable share, read the top 5 plans, open one plan's fact sheet link.
- **Sites:** https://www.powertochoose.org/ (tried), https://www.whistleout.com/ (not tried past the 404 shown for a guessed URL).
- **Gets:** the 5 cheapest plans with company, rate per kWh at 1,000 kWh and term in months.
- **Done when:** the table is sorted as asked and 5 plans are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** an old, server-rendered style site. Filling the ZIP and clicking "View results" navigated to /en-us/Plan/Results with "146" plans in under 2 s. Changing the Sort by dropdown re-sorted the table in place in about 1 s with no reload. Filters sit in a side panel with a "Refresh results" link.
- **Wait cases:** c13, c06, c02.

### Rent abroad: apartments in another country
- **Steps:** open the country's rental portal, search a city or suburb, set bedrooms and price, read the first 10 listings, open one.
- **Sites:** https://www.domain.com.au/rent/?suburb=richmond-vic-3121&bedrooms=2-any&price=0-600 (tried), https://www.idealista.com/en/alquiler-viviendas/madrid-madrid/ (tried), https://www.rightmove.co.uk/property-to-rent.html (tried).
- **Gets:** 10 listings with weekly or monthly rent, bedrooms and address.
- **Done when:** the heading count matches filters and 10 listings are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Domain loaded the URL filters ("2+ Bedroom ... 195 results", chips "Rent", "Under $600", "2+ beds") with no blocker. Idealista loaded "8,858 houses and flats" with a full-width consent banner. Rightmove: a hand-built search URL gave a "page not found" page; the real search needs typing in the box and picking an autocomplete item, and the consent dialog sat on top so typing "Leeds" and Enter changed nothing visible for 3.7 s per step.
- **Wait cases:** c13, c11, c12, c17, c19.

### Watch listings: check a saved search for new items
- **Steps:** open a saved search URL (city, price, beds), sort by newest, read the top 5 listings and compare with the previous run's list.
- **Sites:** https://losangeles.craigslist.org/search/apa (tried), https://www.zillow.com/homes/for_rent/ (tried), https://www.apartments.com/ (tried).
- **Gets:** a list of listings not seen on the previous run.
- **Done when:** the top 5 are read after the sort is confirmed as newest.
- **Needs sign-in:** no.
- **Page behaviour seen:** see the rental workflow; Zillow mixes ads and sponsored tiles that change between loads, so the same URL gives different tiles.
- **Wait cases:** c13, c22, c23, c27.

## Sites to avoid for agents

- **Rightmove** (when not signed in or banner not handled): a hand-built search URL returns "page not found", and the consent dialog covers the search box. Slow for an agent that may not click banners.
- **Cookie and consent walls** on Autotrader, Cars.com, Idealista, Rightmove, WhistleOut: every filter and menu is behind a banner at the bottom or over the page. The task rule is to leave banners alone, so these are doable only for pages where the content loads under the banner.
- **Bring a Trailer** for any "wait until the page is still" logic: live countdowns never stop.
- **Ticketmaster event pages**: slow navigation (8.7 s), a terms modal, and a seat map in a canvas; buying needs sign-in.
- **Not seen blocked in this pass:** no bot check, CAPTCHA or sign-in wall appeared on any site tried, but Realtor.com, Zillow, Apartments.com and Ticketmaster are known to use them and may behave differently on repeat visits or from other networks.
