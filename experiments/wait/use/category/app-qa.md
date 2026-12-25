# App QA: check a web app's pages and click through its flows (public demo apps)

Sites marked "tried" were opened and driven read-only in a real Chrome (Research profile). Others are listed from
knowledge and were not opened. Viewport width could not be changed with the available tools, so phone-width checks
are described as a step, not observed.

## Workflows

### 1. Add, complete and filter todos in TodoMVC
- **Steps:** open the app; type "buy milk", press Enter; type "walk dog", press Enter; tick the first item; click Active, then Completed, then All; read the "items left" counter each time.
- **Sites:** https://todomvc.com/examples/react/dist/ (tried), https://demo.playwright.dev/todomvc/ (tried), https://todomvc.com/examples/typescript-react
- **Gets:** the counter text after each filter and the list of visible items per filter.
- **Done when:** all three filters have been read and the counter shows 1 item left.
- **Needs sign-in:** no
- **Page behaviour seen:** the input keeps focus; after Enter the item appears at once and the counter ("2 items left!") and footer appear with no delay. Filter links change only the hash (route change without reload) and the list is replaced instantly. The Playwright copy shows a banner above the app and is otherwise the same. The page-level snapshot of the React copy renders the long description above the app; the list lives below it.
- **Wait cases:** c02, c05, c12, c15

### 2. Edit and delete a todo, then clear completed
- **Steps:** add two todos; double-click one to edit; change the text, press Enter; hover the other and click its delete cross; tick one and click "Clear completed".
- **Sites:** https://demo.playwright.dev/todomvc/ (tried, add and filter only), https://todomvc.com/examples/react/dist/ (tried, add only), https://todomvc.com/examples/vue/dist/
- **Gets:** the final list and counter.
- **Done when:** the list is empty or holds the one expected item.
- **Needs sign-in:** no
- **Page behaviour seen:** state is local; new nodes get new element ids after each add, so earlier references go stale. Edit mode swaps the label for an input without delay. Delete controls show only on hover.
- **Wait cases:** c01, c02, c03, c05

### 3. Browse the Conduit (RealWorld) feed, filter by tag, open an article
- **Steps:** open the home page; read the Global Feed titles; click the tag "javascript" in Popular Tags; read the filtered list; open the first article; read the title, author and comment count; go back.
- **Sites:** https://demo.realworld.show/ (tried; Angular build), https://demo.realworld.show/tag/javascript, other RealWorld frontends listed at https://github.com/gothinkster/realworld
- **Gets:** the 5 article titles on the home page and the 2 titles under the javascript tag.
- **Done when:** the article page's title and author are read.
- **Needs sign-in:** no (Sign in and Sign up exist; do not use them)
- **Page behaviour seen:** the home page arrived with the feed already filled in the snapshot. Clicking a tag changed the URL to /tag/javascript and replaced the list in under a second with no reload (route change, then data). The list shrank from 5 to 2 articles. The demo backend isolates sessions.
- **Wait cases:** c06, c14, c15

### 4. Search-as-you-type autocomplete in a component library docs page
- **Steps:** open the Autocomplete docs; click the "Asynchronous" demo input; read the dropdown; type "The" and read options; pick the second option; read the field value.
- **Sites:** https://mui.com/material-ui/react-autocomplete/ (tried), https://ant.design/components/auto-complete, https://storybook.js.org/docs (tried, site search)
- **Gets:** the list of options shown for a typed prefix and the selected value.
- **Done when:** the field holds the chosen option.
- **Needs sign-in:** no
- **Page behaviour seen:** MUI page is huge (about 1,500 snapshot lines, dozens of comboboxes with near-identical names), so a name search must be exact. Clicking the Asynchronous input opens a popup after a short load (spinner, then options, about 1.5 s). Storybook's docs search opens a dialog on click, and after typing "decorators" the grouped results (about 20 links across 7 groups) filled in under a second. Results come from Algolia.
- **Wait cases:** c03, c11, c14, c22

### 5. Wait for a hidden element to load after Start
- **Steps:** open Dynamic Loading example 1; click Start; wait until "Hello World!" shows; then open example 2 and repeat.
- **Sites:** https://the-internet.herokuapp.com/dynamic_loading/1 (tried), https://the-internet.herokuapp.com/dynamic_loading/2, https://the-internet.herokuapp.com/dynamic_controls
- **Gets:** the text that appears after loading.
- **Done when:** "Hello World!" is visible and the Loading text is gone.
- **Needs sign-in:** no
- **Page behaviour seen:** clicking Start swaps the button for "Loading..." at once; the result arrives after about 4 to 5 s with no network trace the agent can wait on. A fixed 1.5 s still-wait ends too early while Loading is still shown; a wait for the text to go works only if the text was seen in its first 3 s.
- **Wait cases:** c04, c06, c25

### 6. Search a table-and-pagination demo and read book details
- **Steps:** open the book store; type "java" in the search box; read the titles left; click the first result; read the ISBN and publisher; go back.
- **Sites:** https://demoqa.com/books (tried), https://demoqa.com/webtables, https://demoqa.com/elements
- **Gets:** the 4 titles that match "java" and the first book's ISBN.
- **Done when:** the detail values are read.
- **Needs sign-in:** no (Login button exists; skip it)
- **Page behaviour seen:** the grid is local-filtered: typing "java" cut the list to 4 rows as typed, with no request. Page ends in rows with disabled Previous and Next. Google ad frames are on the page and the ad content keeps changing. Titles link to a ?search=ISBN URL, not a separate page.
- **Wait cases:** c05, c22, c24, c26

### 7. Search and sort a demo storefront
- **Steps:** open the store; type "phone" in the search box; press Enter; read the product count; change Sort By to Price (Low > High); read the first product and price.
- **Sites:** https://demo.opencart.com/ (tried), https://automationexercise.com/products (tried), https://www.demoblaze.com/
- **Gets:** the product name and price of the first result after sorting.
- **Done when:** the sorted list is read; do not add to cart.
- **Needs sign-in:** no
- **Page behaviour seen:** OpenCart showed a Cloudflare "Just a moment" tab title on first load but the page itself was already filled; Enter navigated to a server-rendered results URL (?route=product/search&search=phone) in about 1 s, "Showing 1 to 1 of 1". Automation Exercise took 5.4 s just to take a typed value (heavy ad frames, RTB House and Google), and Enter in its search box did not navigate; its search needs the button.
- **Wait cases:** c12, c13, c16, c22, c24, c26

### 8. Read a live dashboard and change its time range
- **Steps:** open the Grafana play home; open Dashboards; open "Sample Website Dashboard"; read the title and time range; click "Zoom out time range"; click Refresh.
- **Sites:** https://play.grafana.org/ (tried), https://demo.metabase.com/ (not tried, may need sign-in), https://demo.kibana.elastic.co (not tried)
- **Gets:** the dashboard title, the selected range ("Last 1 hour") and the panel titles.
- **Done when:** the range text changes after Zoom out.
- **Needs sign-in:** no (read-only as guest)
- **Page behaviour seen:** the first load took about 5.6 s to settle; the dashboard page took 12 s before the page stood still, with panels drawing late. A saved URL slug (graphite-templated-dashboard) redirected to a different dashboard (sample-website-dashboard). The dashboard has an about:srcdoc frame. Auto-refresh is off by default but some play dashboards poll.
- **Wait cases:** c14, c16, c23, c32

### 9. Inspect actions on a kitchen-sink page and read the command output
- **Steps:** open Cypress's Actions page; type an email into the "Email address" field; tick Checkbox one; select a fruit in the dropdown; click the "Click to toggle popover" button; read what changed.
- **Sites:** https://example.cypress.io/commands/actions (tried, read only), https://the-internet.herokuapp.com/ , https://webdriveruniversity.com/
- **Gets:** the field value, the checkbox state and the popover text.
- **Done when:** each control's state matches what was set.
- **Needs sign-in:** no
- **Page behaviour seen:** one long page (about 650 snapshot lines); controls do nothing on the server. Several demo buttons are covered, disabled or hidden on purpose (such as "I'm being covered"), which would make a click fail; several scroll containers hold hidden buttons.
- **Wait cases:** c01, c02, c03

### 10. Check the same page at phone width
- **Steps:** open the page at its normal width; read the nav links; set the viewport to a phone width (375 px); look for a menu button; open it; read the links it shows; click one.
- **Sites:** https://demo.realworld.show/ (tried at default width only), https://mui.com/material-ui/react-autocomplete/ (tried at default width only), https://storybook.js.org/docs
- **Gets:** whether the nav collapsed into a menu and the list of links in it.
- **Done when:** the menu's links are read.
- **Needs sign-in:** no
- **Page behaviour seen:** not observed (no viewport tool in the session). At the default width MUI shows a "Search…" button and a notifications menu button; Storybook shows a "Search docs" button and menu buttons.
- **Wait cases:** c03, c27, c28

### 11. Load more on a docs or demo list
- **Steps:** open a long examples list (MUI "Infinite loading" autocomplete demo); open the list; scroll to the bottom of the dropdown; read the new options.
- **Sites:** https://mui.com/material-ui/react-autocomplete/#infinite-loading (opened; scroll step not run), https://the-internet.herokuapp.com/infinite_scroll (not tried)
- **Gets:** the number of options before and after the scroll.
- **Done when:** the count grows.
- **Needs sign-in:** no
- **Page behaviour seen:** not run. The page lists the demo, so it is a candidate for c09.
- **Wait cases:** c09, c14

## Sites to avoid

- **https://www.saucedemo.com/**: opens straight on a login form that lists its test users and password; every flow past it needs a sign-in, which agents here must not do.
- **https://demoqa.com/** and **https://automationexercise.com/**: pages carry Google ad frames that keep changing, so they never settle; automationexercise took 5.4 s on a single fill. Fine as a noise case, a poor choice for a clean timing.
- **https://demo.opencart.com/**: loads behind a Cloudflare interstitial title; it let the page through this time, but a bot check could appear.
- **MUI Autocomplete docs page**: works, but with one page holding dozens of near-identical comboboxes an agent can pick the wrong one.
