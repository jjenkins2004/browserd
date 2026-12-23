# Search flights and hotels for given dates and compare, never booking

Tried on 2026-12-14 with dates 2027-02-10 to 2027-02-15 (flights) and 2027-02-10 to 2027-02-13 (hotels), signed out,
on the Research profile. "Settled" means browserd's `wait still` saw no page change for the stated time. Prices
quoted are only to show what was on the page. Evidence so far: everyday 8, benchmarks 8 + 6 (3 measured), tech 5.

Notes that apply to many flows:
- Deep links with dates in the URL skip the date picker and the airport autocomplete, but several sites need an id
  from the autocomplete: a guessed Trivago id gave a German town and a guessed Hostelworld id gave Cork under a
  "Lisbon" title. Flows that use deep links must say where the id comes from.
- A modal over the results (Expedia's "includes taxes and fees", Kiwi's and Trivago's cookie dialogs) hides the
  page from the accessibility snapshot: Expedia returned 9 lines instead of a results list. The agent has to read
  around it or the flow must expect it.

## 1. Workflows

### 1. Cheapest round-trip flight between two airports for set dates (Google Flights)

- **Steps:** open the search for JFK to LAX, depart 10 Feb, return 15 Feb. Read how many results came back. Open
  the "Cheapest" tab. Open the Stops filter and choose "Nonstop only". Read the cheapest nonstop and its airline and
  times.
- **Sites:** https://www.google.com/travel/flights (also by URL: `?q=Flights to LAX from JFK on 2027-02-10 through 2027-02-15`).
- **Gets:** the cheapest nonstop round-trip price, airline, outbound departure time, and the total number of results.
- **Done when:** the nonstop filter shows and the agent has read the top fare row.
- **Needs sign-in:** no.
- **Page behaviour seen:** the query URL loaded and settled in ~3 s, 28 results, one pass, no spinner kept on the
  screen. The tab label first read "Fetching results" next to the cheapest price. Clicking the "Cheapest" tab changed
  the URL (`/travel/flights/search?tfs=...`), briefly showed "No results returned", then re-rendered the list in
  ~1 s. The Stops button opened a modal dialog with radio buttons (instant, ~0.2 s). Element ids changed after the tab
  click (new page ids), so snapshots must be retaken.
- **Wait cases:** c06, c08, c03, c15, c16, c14.

### 2. Type the route and dates into the search form, with airport autocomplete (Google Flights)

- **Steps:** open the flights home page. Click "Where to?", type "Lisb", read the suggestions, press Enter to take
  the first. Open the Departure field and pick a date. Press Search.
- **Sites:** https://www.google.com/travel/flights.
- **Gets:** the first suggestion's name ("Lisbon, Portugal" came before "Lisbon, Maine"), and the cheapest fare to it.
- **Done when:** the results page shows for the chosen airports and dates.
- **Needs sign-in:** no.
- **Page behaviour seen:** the first click on the field took ~4 s to return (a menu opened and ids were reissued).
  Typing "Lisb" showed a listbox within ~0.5 s with nearby-airport toggles. Pressing Enter on the suggestion changed
  the page URL straight away (route change without a visible reload), then the form showed "Lisbon". The Departure
  field's old id was gone after that, so a fresh snapshot was needed. I did not press Search or open the calendar.
- **Wait cases:** c11, c02, c15, c03.

### 3. Compare the same route on a meta-search site with sponsored rows (Kayak, Cheapflights, Momondo)

- **Steps:** open the search by URL for NYC to LAX, 10 to 15 Feb. Sort by "Cheapest". Read the first three prices
  that are not marked "paid placement". Press "Show more results". Read the cheapest nonstop.
- **Sites:** https://www.kayak.com/flights/NYC-LAX/2027-02-10/2027-02-15, https://www.cheapflights.com/flight-search/NYC-LAX/2027-02-10/2027-02-15,
  https://www.momondo.com/flight-search/NYC-LAX/2027-02-10/2027-02-15 (all three share one template).
- **Gets:** the cheapest and the cheapest-nonstop price with the airline, and which rows are ads.
- **Done when:** the agent has the three prices and has said whether the first row was an ad.
- **Needs sign-in:** no.
- **Page behaviour seen:** `wait still 3 s` never passed in 20-26 s on Kayak and Momondo; Cheapflights settled after
  23 s. Results (921-986) were there from the first snapshot, with a "Best / Cheapest / Cheapest nonstop" summary
  strip, and "Show more results" at the bottom of the first batch. Sponsored cards (Marriott, United, Expedia,
  Justfly) were mixed between the flight rows and said "paid placement" in their description. Hotel cards for the
  destination were rendered below the flights. The URL gained `?sort=bestflight_a` without a visible reload.
- **Wait cases:** c22, c23, c26, c09, c25, c27.

### 4. Flights with hidden-city fares and sort options (Skiplagged)

- **Steps:** open the NYC to LAX search by URL. Read the "Cheapest" tab's first row. Open "More sort options" and read
  the options. Select a nonstop JFK row and read its price.
- **Sites:** https://skiplagged.com/flights/NYC/LAX/2027-02-10/2027-02-15.
- **Gets:** the cheapest price and whether it uses a hidden-city ("Skiplagging") fare; the price of the cheapest
  JFK nonstop.
- **Done when:** the agent has named both fares.
- **Needs sign-in:** no.
- **Page behaviour seen:** the page took ~12 s to settle, then showed results with "Cheapest" pressed. The sort button
  opened a menu with radio items (earliest and latest take-off, earliest and latest landing). The first row was a
  one-stop Frontier at the lowest price; a "Skiplagging - Save $11" badge sat on a United row. Clicking a row
  after the menu was open failed because ids were reissued once the menu closed (stale uid).
- **Wait cases:** c04, c06, c03, c14.

### 5. Airline's own fare calendar and flight list (Ryanair)

- **Steps:** open the select-flights page by URL for STN to DUB, out 10 Feb, back 14 Feb. Read the strip of prices for
  the days around the outbound date. Read each outbound flight's time and price. Click one flight and read the
  fare panel (no continue).
- **Sites:** https://www.ryanair.com/gb/en/trip/flights/select?adults=1&dateOut=2027-02-10&dateIn=2027-02-14&isReturn=true&originIata=STN&destinationIata=DUB.
- **Gets:** the price on each of the 7 outbound flights, the cheapest of the five days shown, and the fare tiers
  offered.
- **Done when:** the agent has the 7 outbound prices and has opened the fare panel for the cheapest.
- **Needs sign-in:** no (a "Log in" button and a newsletter "Sign me up!" are present; leave them).
- **Page behaviour seen:** the page loaded and settled in ~3 s with both the outbound and return lists already in
  the snapshot, no skeleton visible by then. Prices in the day strip are split into separate text pieces
  ("£ 15 . 99"). Clicking a flight took ~2.5 s to return and then ~2 s before the page was still, opening
  an in-page panel with "Basic Fare" blocks.
- **Wait cases:** c14, c06, c13, c03.

### 6. Hotels for set dates, sorted by price (Booking.com)

- **Steps:** open the search for Lisbon, 10 to 13 Feb, 2 adults by URL. Read the "properties found" line. Open the
  sort menu and choose "Price (lowest first)". Read the first five hotels, their price and score. Note which
  prices say "Sign in for this members-only price".
- **Sites:** https://www.booking.com/searchresults.html?ss=Lisbon&checkin=2027-02-10&checkout=2027-02-13&group_adults=2&no_rooms=1,
  https://www.hotels.com/Hotel-Search?destination=Lisbon&startDate=2027-02-10&endDate=2027-02-13&adults=2.
- **Gets:** a list of the 5 cheapest properties with price per stay and review score, and the total count (4,732).
- **Done when:** the heading says it is sorted by lowest price and the agent has the 5 rows.
- **Needs sign-in:** no (some prices are only for members; the agent reads the public one).
- **Page behaviour seen:** loaded and settled in ~3.4 s with full results and no bot check. The sort button opened
  a menu in ~0.3 s; choosing "Price (lowest first)" was a full navigation (URL got `order=price`) and took ~4 s to
  settle. A live region announced "Search results updated... properties found. Sorted by...". Filters
  list is large (about 190 lines in the snapshot). The count shown, 4,732, stayed the same after the sort.
- **Wait cases:** c13, c06, c03, c16, c26.

### 7. Hotels on an app-shell site behind a first-visit modal (Expedia, Hotels.com)

- **Steps:** open the Lisbon search by URL. Read the "Properties in Lisbon" line. Read around the "includes taxes
  and fees" modal (do not accept anything). Read the first three results with total price for the stay.
- **Sites:** https://www.expedia.com/Hotel-Search?destination=Lisbon&startDate=2027-02-10&endDate=2027-02-13&adults=2,
  https://www.hotels.com/Hotel-Search?destination=Lisbon&startDate=2027-02-10&endDate=2027-02-13&adults=2
  (same template and same behaviour).
- **Gets:** the first three hotels with the per-night price and the total with taxes; the property count (503 on
  Expedia, 499 on Hotels.com).
- **Done when:** three hotels with totals are read, or the agent says the modal blocked reading.
- **Needs sign-in:** no ("Sign up" and member prices are shown; ignore).
- **Page behaviour seen:** the page settled in ~2.5-3.5 s. The accessibility snapshot had only 9 lines: the
  heading and the count. A screenshot showed an info modal over the first results, and results behind it with
  prices, a "Map" button and photo carousels. The URL was rewritten to a full destination string with `regionId`
  and `sort=RECOMMENDED` (redirect, c16).
- **Wait cases:** c16, c19, c14, c26.

### 8. Hotels in a Google results list with date and price chips (Google Hotels)

- **Steps:** open the hotels search for Lisbon with dates in the URL. Read "Lisbon · N results". Open "Sort by".
  Open the "Price" chip. Read the first five hotels with their starting price and any "DEAL" badge.
- **Sites:** https://www.google.com/travel/hotels (a search URL like
  `https://www.google.com/travel/search?q=hotels%20in%20Lisbon` redirects to it with a `ts=` date token).
- **Gets:** five hotels with the price from, star rating and the "% less than usual" tag where shown.
- **Done when:** the agent has five rows and said how many results the page counts (2,068 here).
- **Needs sign-in:** no.
- **Page behaviour seen:** settled in ~2.7 s. 18 results per page ("Showing results 1 - 18 of 2,068"), with
  prices "starting from" and amenities text in each link. The date fields showed Feb 10 and Feb 13. Not tried:
  the Sort and Price menus, the map.
- **Wait cases:** c14, c06, c13.

### 9. Compare hotel prices across booking sites for one hotel (Trivago)

- **Steps:** search for a city, sort by "Rating: 8.5+" or price, click "See prices from N sites" on the first result,
  read the list of sites and prices in the panel.
- **Sites:** https://www.trivago.com (start from the home page, because the `srl?search=` ids must come from the
  autocomplete).
- **Gets:** for one hotel, each booking site's price for the dates, and the cheapest.
- **Done when:** the agent has at least three site/price pairs.
- **Needs sign-in:** no.
- **Page behaviour seen:** the guessed id `200-2080` showed hotels in Gerach, Germany, not Lisbon. The page settled
  in ~3.5 s with ~30 result cards and "See prices from 12 sites From $110" buttons. A cookie modal ("Let's talk
  cookies!") sat over the page. A click on a result button did not open the price panel (a date-picker button
  showed expanded instead), most likely because of the modal. I did not push further.
- **Wait cases:** c19, c11, c06, c18.

### 10. Whole-trip flight plus hotel comparison across dates (Google Flights, Booking.com)

- **Steps:** on Google Flights, price the same route with 10 Feb and 11 Feb outbound and read the cheapest price for
  each. On Booking.com, price the hotel for 10 to 13 Feb and 11 to 14 Feb and read the cheapest of the first five.
  Add the flight and hotel totals per date option.
- **Sites:** https://www.google.com/travel/flights, https://www.booking.com, https://www.kiwi.com (its search results
  page shows a strip of date pairs with prices: "9 Feb - 14 Feb $375", "10 Feb - 15 Feb $415", "11 Feb - 16 Feb $335").
- **Gets:** a table of two or three date options with flight, hotel and total, and the cheapest option.
- **Done when:** every date option has both numbers.
- **Needs sign-in:** no.
- **Page behaviour seen:** from workflows 1 and 6: each search is a separate navigation. On Kiwi, the page settled in
  ~3.8 s on a narrow layout with a privacy modal ("Your privacy, your choice": Customize, Reject all, Accept) over the
  first itinerary, and the date strip was readable from the snapshot.
- **Wait cases:** c13, c08, c19, c15.

### 11. Private rentals and hostels by dates and guests, with price per stay (Airbnb, Hostelworld)

- **Steps:** open the Lisbon search with dates and 2 adults. Read the first 10 listings and their price for the
  stay. Press "Show more homes" or "Next page" and read the next page's first listing. (Hostelworld: read dorm and
  private prices for the first three.)
- **Sites:** https://www.airbnb.com/s/Lisbon--Portugal/homes?checkin=2027-02-10&checkout=2027-02-13&adults=2,
  https://www.hostelworld.com (start from the home page: a guessed `id=1` gave Cork results under a Lisbon title).
- **Gets:** a list of 10 listings with total price for the stay and original price where marked, and the average
  line ("Most stays cost more than $223 per night").
- **Done when:** ten listings are read and the count of nights per listing is noted (it varies: 2, 3 or 4 nights).
- **Needs sign-in:** no for search (a user in the evidence report needed to log in for Airbnb; not seen on search).
- **Page behaviour seen:** Airbnb took ~7 s to settle, then showed about 25 cards with "Next photo" carousels and
  price buttons ("$274 for 3 nights, originally $324"). A "Show more homes" link sat in the middle of the list and a
  "Next page" link at the bottom. Some listings priced 2 or 4 nights, not 3. Hostelworld settled after ~7.7 s;
  "Privates From $83 / Dorms From $27" per hostel, then a second block of partner hotels on another host
  (tpi.hostelworld.com) loaded after the first.
- **Wait cases:** c14, c09, c27, c22, c18.

### 12. Hotels in India or Asia on a regional site with progressive loading (Agoda, ixigo, MakeMyTrip)

- **Steps:** open the Bangkok search with dates by URL. Read the heading with the property count. Read the first
  five results. Open the sort combobox and choose price.
- **Sites:** https://www.agoda.com/search?city=9395&checkIn=2027-02-10&los=3&rooms=1&adults=2 (9395 is Bangkok),
  https://www.ixigo.com/flights, https://www.makemytrip.com/flights/.
- **Gets:** the count of properties, and the five cheapest with price.
- **Done when:** a sorted list of five is read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Agoda never settled in 25 s (the stillness check failed), yet the first snapshot showed
  "Bangkok: 6,354 properties" and a live message "Search results updated. 49 properties found." so the count
  grew as results loaded. ixigo's flight search by URL answered with a "No flights found!" page within 3 s (the
  date format I guessed, `10022027`, may be wrong, so it is not a reliable test). MakeMyTrip redirected to
  `makemytrip.global` and returned a bare "200-OK" text page.
- **Wait cases:** c23, c22, c08, c17.

### 13. Compare transport options for one trip, not just flights (Rome2Rio)

- **Steps:** open the Lisbon to Porto page. Read each way of getting there with time and price range. Name the
  cheapest and the fastest.
- **Sites:** https://www.rome2rio.com/map/Lisbon/Porto.
- **Gets:** a table of six options (train, bus, drive, fly, bus via airport, rideshare) with duration and price range,
  and the ones marked BEST, FASTEST and CHEAPEST.
- **Done when:** all six rows are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** the page was marked busy at the first snapshot and settled in ~3.6 s. The URL gained
  `?accom_comparison=true`. An embedded map and several Google ad blocks (links to doubleclick and syndicatedsearch)
  sat beside the list; the ad links were in the snapshot beside real results.
- **Wait cases:** c22, c24, c26, c14.

## 2. Sites to avoid

- **Skyscanner**: the flight search URL redirected to a "Are you a person or a robot?" press-and-hold check at once.
  Do not try to answer it.
- **MakeMyTrip**: redirected to a `.global` host and returned a bare "200-OK" page with no search.
- **Kayak, Momondo, Cheapflights**: they work, but the page never stays still for 3 s (20 to 26 s of changes) and
  ads from partners sit between the flights. Use them only for flows that test long, noisy pages.
- **Expedia and Hotels.com**: the first-visit modal hides the result list from the accessibility snapshot, so
  an agent that cannot dismiss modals sees nothing.
- **Trivago, Kiwi**: cookie or privacy dialogs sit over the page and the agent is told to leave banners alone, so
  reading is limited. Trivago also needs the autocomplete to get the right destination id.
- **ixigo**: answered with "No flights found!" for a plain by-URL search, so results are not reproducible.
- **Trainline**: the guessed deep link returned "Oops! We can't find the page"; a flow would have to start from the
  home page, which I did not try.
- Not tried: airline sites other than Ryanair (Southwest, Delta, United), Priceline, Opodo, eDreams, IRCTC.
