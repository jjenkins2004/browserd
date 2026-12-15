# Category: find places and routes on maps, check restaurant availability (never book)

Evidence from the research reports: Google Maps is the top map site in agent use (maps.google.com 2.2% of agent
queries, 85% of trip itineraries, 55% of restaurant queries); OpenTable 6.5% of restaurant queries; WebVoyager has 41
Google Map tasks; WebArena has 109 OpenStreetMap tasks. All sites below were opened signed out in the Research profile
on 2026-12-14. "Seen" means I did it; "not tried" means inferred from the page.

## Workflows

### 1. Search for a kind of place near a town and read the top results (Google Maps)
- **Steps:** open Maps with a search for "pizza near Pasadena CA"; read the result feed (name, stars, review count, address,
  hours line); open the Rating filter menu and pick 4.5 stars; open the third non-sponsored result; read its phone,
  website and "Open · Closes 9 PM" line.
- **Sites:** https://www.google.com/maps/search/pizza+near+Pasadena+CA ; https://www.bing.com/maps?q=coffee+shops+in+Pasadena+CA ; https://maps.apple.com/?q=ramen&near=Pasadena%2C%20CA
- **Gets:** the 5 best-rated places (name, rating, review count, address, open now) as a list.
- **Done when:** five non-ad places with rating and hours are listed, or the filter leaves fewer than five.
- **Needs sign-in:** no.
- **Page behaviour seen:** Google: the result feed is in the DOM, ready about 2.6 s after load; the first 1-2 rows are
  "Sponsored" with an ad link; the Rating button opens a menu of radio items at once; clicking a result swaps the side
  panel in place (about 3.4 s, no reload) and the URL changes to /maps/place/...; a "limited view" banner and "See more"
  button show at the bottom of the feed; the map itself is a canvas with no place elements. Bing: list of 20 appeared in
  about 3 s, each row one button with name, rating, address and hours in its label. Apple Maps web: the results rendered
  after about 6 s, rows are links with 7 repeated photo images each; the map centred on Los Angeles, not Pasadena, so the
  "near" text was only partly used.
- **Wait cases:** c03, c06, c12, c14, c15, c22, c25, c27, c30.

### 2. Get driving directions and the travel time between two places (route)
- **Steps:** open directions from Pasadena CA to LAX; read the time and distance per mode (driving, transit, walking);
  open "Options" or "Route settings"; read the names of the roads on the fastest route.
- **Sites:** https://www.google.com/maps/dir/Pasadena,+CA/LAX/ ; https://www.mapquest.com/directions/from/us/ca/pasadena/to/us/ca/los-angeles ; https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route=Pasadena%2C%20CA%3BLos%20Angeles%2C%20CA ; https://www.waze.com/live-map/directions?to=ll.34.0522%2C-118.2437&from=ll.34.1478%2C-118.1445
- **Gets:** minutes and miles for the fastest route plus its first road and the road the route "via" names.
- **Done when:** a minutes figure, a distance and a "via" road are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Google: a deep link to /maps/dir/A/B/ computes at load (about 7 s until still); mode radios
  show "Driving 41 min", "Transit 1h 13m", "Walking 9 hr"; extra route cards appear after the first; a tolls warning; a
  "Leave now" menu. MapQuest: three route cards (18/19/21 min) at about 5 s, each with a "Select Route" button; tabs for
  driving, walking, biking and transit are plain links to other URLs (server-side routes). OpenStreetMap: a direction URL
  resolves the place names to coordinates by redirect (route= text became lat,lon) and shows a numbered step list in
  about 3 s with the OSRM engine named. Waze: route cards (20 min, 13.8 MI) after about 5 s; a cookie dialog is likely
  but did not block the snapshot.
- **Wait cases:** c13, c14, c16, c04, c22, c28.

### 3. Check a restaurant's open hours and contact details on its map page
- **Steps:** search a restaurant name in Maps; open it; read the hours line, then expand "See more hours"; read the phone
  number and website; open the Reviews tab and read the rating breakdown.
- **Sites:** https://www.google.com/maps ; https://www.bing.com/maps ; https://www.yelp.com/biz/ramen-tatsunoya-pasadena
- **Gets:** weekly hours, phone, website, overall rating and the count of 5-star reviews.
- **Done when:** all five values are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Google: the panel has Overview, Reviews and About tabs; the hours line is one button
  ("Open · Closes 9 PM · See more hours"); star breakdown and the review list load with the Reviews tab; "More reviews
  (1,052)" loads more on click. A deep link by name only (/maps/place/Name/@lat,lng,17z) gave an empty place panel with
  no data, so go through search and click instead. Yelp: the business page is long (about 1,170 snapshot lines, mostly
  reviews and ad links), the Menu words repeat in review text, and hours sit in a "Location & hours" region further down.
- **Wait cases:** c06, c15, c09, c22, c27.

### 4. Find restaurants with open tables for a date, time and party size (OpenTable search)
- **Steps:** open the search URL for sushi, 2 people, Dec 19 at 7:00 PM; read the first five restaurants and the time
  buttons shown on each; tick the Japanese cuisine checkbox or open "All filters"; note which show a slot at 7:00 PM
  or within 30 minutes of it. Never press a time button.
- **Sites:** https://www.opentable.com/s?covers=2&dateTime=2026-12-19T19%3A00&term=sushi&metroId=8 ; https://resy.com/cities/ny?date=2026-12-19&seats=2 ; https://www.thefork.com/restaurants/paris-c415144 (hangs, see avoid) ; https://tabelog.com/en/tokyo/rstLst/?SrtT=rt
- **Gets:** a list of 5 restaurants with the open times near 7:00 PM.
- **Done when:** five restaurants each list at least one open time, or the page shows none.
- **Needs sign-in:** no for searching.
- **Page behaviour seen:** OpenTable: the page loads in about 3 s with the term already in a read-only box; the date,
  time and party size are a button and two native selects; the map holds about 50 markers as images, and a floating
  restaurant card with an image carousel (Previous, Next, 6 slide buttons) sits in the tree and covers the list; time
  buttons carry the text "Reserve table at ..." and "+2,000 pts" noise. Clicking the "All filters" checkbox failed: the
  input is hidden and the label is the target (a pixel click is needed). The first screen sets a "sortBy" parameter. Resy:
  the city page rewrote the URL to /cities/new-york-ny/search?date=...&seats=2&activeView=list, restaurants listed with
  slot buttons such as "5:30 PM Dining Room", "View more availability", and a list/map toggle. Tabelog: a server-rendered
  ranked list of about 780 snapshot lines, with sort links that are plain URLs (Most reserved by travelers) and an
  "Online reservation" label on rows.
- **Wait cases:** c05, c06, c11, c13, c15, c16, c22, c27, c30.

### 5. Open one restaurant's page and read which slots exist for a date, never reserving
- **Steps:** open the restaurant's page with covers and dateTime in the URL; read "Select a time" buttons; change the
  party size select to 4 and re-read the slots; look for "Notify me" (no slots) or "Booked N times today"; open the Menu
  or Reviews tab.
- **Sites:** https://www.opentable.com/r/le-b-new-york?covers=2&dateTime=2026-12-19T19%3A00 ; https://resy.com/cities/new-york-ny/venues/benares-indian-restaurant-nyc?date=2026-12-19&seats=2 ; https://guide.michelin.com/us/en/california/restaurants
- **Gets:** the list of times for the party size, or "no availability", and a note whether a waitlist is offered.
- **Done when:** the slot list (or Notify me) is read for both party sizes.
- **Needs sign-in:** no.
- **Page behaviour seen:** OpenTable page: URL parameters are honoured, slots (6:00 PM, 7:30 PM) in a "Select a time"
  group with a "Notify me" button and "Booked 9 times today" under it; tabs (Overview, Experiences, Private dining, Photos,
  Menu, Reviews, FAQs) switch in place; there are three separate "Reserve" buttons lower down for experiences; a Chase
  card promo button sits at the top. Slots after changing party size reload by XHR (known from the benchmark report; not
  tried to avoid risk). Michelin Guide: a server-rendered list with a "Reserve a table" link on about 40 rows that
  leads to OpenTable or Resy; filters (Distinction, Cuisine, Price, Book Online) are listbox options.
- **Wait cases:** c06, c08, c13, c15, c19, c22.

### 6. Find places by browsing a ranked list site, with ratings and a reservation hint (Yelp and Tripadvisor)
- **Steps:** search "ramen" in Pasadena CA; click "Open Now"; open the Price menu; read the first five organic (not
  "Sponsored") results with rating, price and the quote; open one business page and read hours and the Get directions link.
- **Sites:** https://www.yelp.com/search?find_desc=ramen&find_loc=Pasadena%2C+CA ; https://www.tripadvisor.com/Restaurants-g32997-Pasadena_California.html ; https://guide.michelin.com/us/en/california/restaurants
- **Gets:** five organic results with rating, review count and price level.
- **Done when:** five organic rows are read; sponsored rows are not counted.
- **Needs sign-in:** no.
- **Page behaviour seen:** Yelp: the navigation took about 9 s, then 4 s until still; the first screen holds ten
  "Sponsored" blocks (headings "Budget-friendly eats", "Order takeout or delivery") whose links go through /adredir;
  organic results start under "All 'ramen' results near me" about 330 snapshot lines down; "Map loaded" text and a Google
  map are embedded; the snapshot has 965 lines. No bot check shown, but it was the Research profile with an established
  session. Tripadvisor: the geo id I used (g32997) is wrong for Pasadena; the site served "Restaurants in Rutherford"
  (Napa Valley) without a redirect notice, so an agent must check the title. The list rows are one button each with a
  "Save to a trip" button; ads load in a Google SafeFrame iframe.
- **Wait cases:** c05, c06, c09, c16, c22, c24, c25, c26, c30.

### 7. Plan a public-transit trip between two places (Citymapper)
- **Steps:** open the city page; click the start field and type "Union Station"; pick a suggestion; click the destination
  field and type "Santa Monica Pier"; pick a suggestion; choose "Leave now" or a time; click "Go - Plan journey"; read the
  first route (modes, duration).
- **Sites:** https://citymapper.com/los-angeles ; https://www.google.com/maps/dir/ ; https://www.rome2rio.com/map/Pasadena/Las-Vegas
- **Gets:** the fastest transit route as an ordered list of legs and its total time.
- **Done when:** a total time and at least two legs are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Citymapper: /los-angeles redirected to /la; two combobox fields (aria expanded, a "Search
  results" listbox with a live "3 results found for Union Station" line at about 1.8 s after typing); on the second field
  the first field's text changed to the picked suggestion ("Union Station Square") when focus moved, and my text typed into
  the destination was not kept (value empty), so an agent must check each field with expect after typing. Also a second
  panel of link tiles (Cycles, Bus, Metro, Rail, Ferry) for the picked place appeared. "Get Me Somewhere" leads to
  /webapp. Rome2Rio: the page never settled; the navigation timed out at 30 s (ads in a Google SafeFrame, ClickTripz iframe,
  "busy" root), but the ten route cards (e.g. "Drive 262 miles 4h 16min US$39-56") were readable after the timeout.
- **Wait cases:** c11, c15, c17, c22, c24, c26, c02.

### 8. Look up a place and its directions on the OpenStreetMap-family sites
- **Steps:** open openstreetmap.org search for "Griffith Observatory"; click the first result; read its address and tags;
  click "Directions"; enter an origin; choose foot or car; read distance and time and the numbered steps.
- **Sites:** https://www.openstreetmap.org/search?query=Griffith%20Observatory ; https://www.openstreetmap.org/directions ; https://www.openstreetmap.org/#map=12/34.0999/-118.1944
- **Gets:** the address, a distance and a time, and the first three turn instructions.
- **Done when:** distance, time and three steps are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** the URL with route= text resolved to coordinates (the page rewrote it) and a step list appeared in
  about 3 s with "Distance: 17km. Time: 0:17." as split text nodes; "Download route as GeoJSON" is a blob link (c20). A query
  of the form "coffee near Pasadena CA" returned "No results found" from Nominatim, because OSM search does not do
  category-near queries; an agent should search for a named place or use "Query features". Tiles are a canvas/raster map with no per-place elements; the
  controls (Zoom In, Layers, Share) are links to "#".
- **Wait cases:** c15, c16, c04, c13, c20, c14.

### 9. Compare places by rating on a ranked guide, then check one's reservation partner
- **Steps:** open the Michelin Guide California list; open the "Distinction" filter and pick 1 Star; open the "Book Online"
  filter; read the first 5 restaurants and their "Reserve a table" targets; open the first restaurant's page and read cuisine,
  price and address.
- **Sites:** https://guide.michelin.com/us/en/california/restaurants ; https://tabelog.com/en/tokyo/rstLst/?SrtT=rt ; https://www.opentable.com/
- **Gets:** five restaurants, their distinction, cuisine and booking partner.
- **Done when:** five rows with a booking link are listed.
- **Needs sign-in:** no.
- **Page behaviour seen:** Michelin: a server-rendered list of about 530 snapshot lines, filters as listbox options
  ("Distinction", "Cuisine", "Price", "Book Online"), links named "Reserve a table" on most rows, partner pages for OpenTable
  and Resy; infinite scroll/pagination not tried. Tabelog: English list sorted by rating with sort links that are plain URLs.
- **Wait cases:** c05, c06, c09, c13, c15.

### 10. Build a list of places for a trip from a "best of" page (Wanderlog)
- **Steps:** open a Wanderlog city list; read the first ten numbered entries with their rating; click "View on map" on the
  third; read its description; do not click "Save" or sign up.
- **Sites:** https://wanderlog.com/list/geoCategory/1/top-places-to-visit-in-pasadena ; https://www.tripadvisor.com/Restaurants-g32997-Pasadena_California.html ; https://www.google.com/maps
- **Gets:** ten place names with ratings and one description.
- **Done when:** ten names are listed.
- **Needs sign-in:** no for reading; saving to a trip needs an account.
- **Page behaviour seen:** the page opened in about 4 s; the snapshot is 1,312 lines because each entry carries its whole
  description and Google reviews in one button; the map is Stadia/OpenMapTiles tiles with a "Map view" button and an
  "Exit map" button; the URL slug said Pasadena but the page was "Where to eat: the 50 best restaurants in Tokyo", so the
  title must be checked; a full-page "Get the app" banner is mixed into the list. Not tried: "View on map".
- **Wait cases:** c09, c15, c22, c26, c27.

### 11. Find a place by searching as you type (autocomplete) and choose the right suggestion
- **Steps:** click the search box; type "Griffith Obs" letter by letter; wait for suggestions; pick "Griffith Observatory";
  read the panel title and address.
- **Sites:** https://www.google.com/maps ; https://www.bing.com/maps ; https://citymapper.com/los-angeles
- **Gets:** the place's full name, address and one hour line.
- **Done when:** the panel title matches the place and shows an address.
- **Needs sign-in:** no.
- **Page behaviour seen:** Google Maps: after typing, the combobox became expanded with a suggestion grid in about 1 s; my
  snapshot filter did not capture the option rows, so their roles were not read. Citymapper: the "N results found" live line
  appears after typing; picking and moving focus replaces the field's text. Bing: a combobox with a listbox.
- **Wait cases:** c11, c02, c15, c12.

### 12. Pan, zoom or move the map and read what the results list does
- **Steps:** open a Maps search result page; tick "Update results when map moves"; zoom out with the Zoom out button; read how
  the result list changes; click "Next page" in the filter carousel; read the new list.
- **Sites:** https://www.google.com/maps/search/pizza+near+Pasadena+CA ; https://www.openstreetmap.org/ ; https://www.opentable.com/s?covers=2&dateTime=2026-12-19T19%3A00&term=sushi&metroId=8
- **Gets:** the first 3 names before and after the zoom, and whether they changed.
- **Done when:** both lists are written down and compared.
- **Needs sign-in:** no.
- **Page behaviour seen (partly):** the controls exist as buttons (Zoom in, Zoom out, "Update results when map moves"
  checkbox, "Collapse side panel"); the map element is "application" role with the text "Use arrow keys to pan the map";
  places on the canvas have no DOM nodes. The list re-render after the zoom was not tried.
- **Wait cases:** c06, c08, c15, c22, c23.

## Sites to avoid for agents

- **TheFork** (https://www.thefork.com/restaurants/paris-c415144): the navigation hung past 30 s and stopped with the
  tab "busy" and a bare "thefork.com" document; no content was readable (c17). Probably bot protection; do not rely on it.
- **Foursquare** explore page redirected to a login ("Enter your email or phone to receive a login code"): sign-in wall.
- **Rome2Rio**: never settles because of ads and iframes, and a 30 s navigation timeout; the data is readable anyway, so use
  with a long timeout or skip.
- **Tripadvisor** with a guessed geo id: it served a different city with no warning; use the site's own search.
- **Wanderlog** with a guessed slug: it served Tokyo instead; saving to a trip needs an account.
- **Yelp**: usable here, but half the first screen is ads and the snapshot is about 1,000 lines; a bot wall may appear on
  repeated visits from a fresh profile (not seen).
- **Google Maps** deep links to a place by name (not by search) gave an empty panel; the "limited view" notice hints at reduced
  features when signed out. No bot check was seen on Maps, OpenTable, Resy, MapQuest, Waze, Bing Maps, Apple Maps, OSM,
  Michelin or Tabelog.
- **Booking buttons everywhere** (OpenTable, Resy, Michelin "Reserve a table", Google "Reserve a table"): never press them
  in these flows.
