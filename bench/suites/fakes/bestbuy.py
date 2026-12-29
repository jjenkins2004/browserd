"""Best Buy's search results for a replayed run, and Newegg's beside them (newegg.py): a fake for bench/replay.py's
replaying() that answers the recorded search at its addresses with no other part than id, st, qp and sp, and the call
with which its page lists the products, for the filters and sorts the recording can tell.

A recorded page is served whether or not its address has the id the page adds to it, and at a sort the site does not
have, which it takes for Best Match, as a recorded page shows. The address of any other list that can be answered gets
the plain search's page, with the address's query written into its data and its products taken out, so that the page's
script asks for that list and draws it. Not so a filter with neither On Sale nor a sort: that works by a click on the
page, but its own address, so a reload after the click, is missed.

Every page is told at once that the visitor refuses to share a location, as the recording's Chrome told it: only then
does the site look up the store and ZIP code its calls name. A new Chrome asks the visitor instead, which no run
answers, and an item's page then shows its Add to Cart button as "Unavailable".

A filter on brand, New, Refurbished, 4K UHD, 26.5" - 31.4" or Exclude Out of Stock Items that was not recorded narrows
the recorded list, in the same sort, that has the most of the filters asked for, by what its products' own recorded data
says; two values of one filter show the products of both. Such a list ends where the recorded one does and leaves out a
product with no such data, so it can lack some that the site has, and its count is of the products it shows; the numbers
beside the filters stay the recorded list's. One that would be empty is missed, as the site may have products further
on. Assumed: a product with 4K or UHD in its name is in "4K UHD", one with 27 inches in '26.5" - 31.4"', any
is in stock unless a recorded answer calls it sold out, and the store and ZIP code a call names are the recorded ones.

Left to the recording, so mostly missed: other words, the other sorts, what "Show more" asks for, every other filter
(Open-Box too), the search in all categories and the products' own pages.
"""
import copy
import json
import re
import typing
import urllib.parse

from suites import fakes
from suites.fakes import newegg

PAGE = re.compile(r"https://www\.bestbuy\.com/site/searchpage\.jsp\?")
SITE = "https://www.bestbuy.com/"
CALLS = SITE + "gateway/graphql"
STOCK = CALLS + "/fulfillment"
# The script removes itself: if it stays, the results page sends a call nobody recorded and lacks a row of products.
REFUSED = ("navigator.geolocation.getCurrentPosition = (found, failed) => "
           "setTimeout(failed, 0, {code: 1, PERMISSION_DENIED: 1, message: 'User denied Geolocation'});"
           "document.currentScript.remove();")
INIT, REFRESH, ITEM = "PlpView_ProductList_Init", "PlpView_ProductList_Refresh", "PlpView_ProductListItem_Init"
GRID = re.compile(r'<ul class="product-grid-view-container.*?</ul>', re.S)
BEST_MATCH = "Best-Match"  # the calls name every sort but this one
SEARCH = "pcat17071"  # the id of every search; a category's address has its own
FITS = {
    ("soldout_facet", "Exclude Out of Stock Items"): lambda product: not product["soldOut"],
    ("condition_facet", "New"): lambda product: product["condition"]["type"] == "new",
    ("condition_facet", "Refurbished"): lambda product: product["condition"]["type"].startswith("refurbished"),
    ("monitormaximumresolution_facet", "4K UHD"):
        lambda product: re.search(r"\b(?:4K|UHD)\b", product["name"]["short"]),
    ("monitorscreensizerange_facet", '26.5" - 31.4"'):
        lambda product: re.search(r"\b27(?:\"|”|''|-inch| inch)", product["name"]["short"], re.I),
}


class Asked(typing.NamedTuple):
    words: str
    facets: frozenset
    sort: str


class Results:
    def __init__(self, folder):
        recorded = [entry for entry in fakes.entries(folder) if entry["status"] == 200 and entry.get("body")]
        self._calls, self._lists, self._products = {}, {}, {}
        for entry in recorded:
            operation, asked = _called(entry)
            if operation in (INIT, REFRESH):
                self._calls[operation] = entry  # the first ones' answers lack a field that later calls ask for
                self._lists.setdefault(asked, json.loads(fakes.body(folder, entry))["data"]["search"])
            elif operation == ITEM:
                product = json.loads(fakes.body(folder, entry))["data"]["productBySkuId"]
                self._products[product["skuId"]] = product
        sold_out = set()
        for entry in recorded:
            if entry["url"].startswith(STOCK):
                states = json.loads(fakes.body(folder, entry))["data"]["fulfillmentOptions"]["buttonStates"]
                sold_out |= {state["skuId"] for state in states if state["buttonState"] == "SOLD_OUT"}
        for sku, product in self._products.items():
            product["soldOut"] = sku in sold_out
        self._sorts = {option["value"] for option in next(iter(self._lists.values()))["sortOptions"]} - {BEST_MATCH}
        self._pages = fakes.known_urls(recorded, self._asked)

    def answer(self, request, recorded):
        if request["type"] == "Document":
            page = self._document(request, recorded) if request["url"].startswith(SITE) else None
            if page is None or b"<head" not in page[2]:  # a call's address opened in a tab
                return None
            return *page[:2], fakes.seeded(page[2], REFUSED)
        operation, asked = _called(request)
        if operation not in (INIT, REFRESH) or recorded(**request):
            return None
        search = self._search(asked)
        if search is None:
            return None
        call = self._calls[operation]
        status, headers, body = recorded(**{name: call[name] for name in ("method", "url", "post", "type")})
        answer = json.loads(body)
        # Not replaced: an Init answer has fields that a list recorded from a Refresh lacks.
        answer["data"]["search"].update(search)
        return status, headers, json.dumps(answer).encode()

    def _document(self, request, recorded):
        if page := recorded(**request):
            return page
        asked = self._asked(request["url"])
        if asked is None:
            return None
        if asked in self._pages:
            return recorded(**{**request, "url": self._pages[asked]})
        plain = Asked(asked.words, frozenset(), "")
        # Opened at a filter, the page draws nothing of the plain list, whose entries are of another type.
        if self._nearest(asked) in (None, plain) or self._search(asked) is None:
            return None
        return self._page(request["url"], self._pages[plain], recorded)

    def _asked(self, url):
        if not PAGE.match(url):
            return None
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        if not {"st"} <= query.keys() <= {"id", "st", "qp", "sp"} or query.get("id", SEARCH) != SEARCH:
            return None
        facets = [facet.partition("=") for facet in query.get("qp", "").split("^") if facet]
        sort = query.get("sp", "")
        return Asked(query["st"].lower(), frozenset((field, value.rpartition("~")[2]) for field, _, value in facets),
                     sort if sort in self._sorts else "")

    def _nearest(self, asked):
        return max((each for each in self._lists if each._replace(facets=asked.facets) == asked
                    and each.facets <= asked.facets), key=lambda each: len(each.facets), default=None)

    def _search(self, asked):
        known = self._nearest(asked)
        if known is None:
            return None
        rest = asked.facets - known.facets
        if not rest:
            return self._lists[known]
        tests = {}
        for field, value in rest:
            tests.setdefault(field, []).append(_test(field, value))
        if any(None in each for each in tests.values()):
            return None
        search = copy.deepcopy(self._lists[known])
        shown = set()
        for placement in search["withBestMedia"]["placements"]:
            if grid := placement["documentsGridView"]:
                # The page adds up what it is told of one id, so the list it was cut from would show through.
                placement["id"] += str(sorted(rest))
                grid["sponsoredDocuments"] = [each for each in grid["sponsoredDocuments"]
                                              if self._fits(each["product"]["skuId"], tests)]
                shown.update(each["product"]["skuId"] for each in grid["sponsoredDocuments"])
        if not shown:
            return None
        info = search["requestInfo"]
        info["appliedFacets"] += [{**info["appliedFacets"][0], "id": field, "values": [value], "autoFacet": "false"}
                                  for field, value in sorted(rest)]
        search["numFound"] = len(shown)
        return search

    def _fits(self, sku, tests):
        product = self._products.get(sku)
        return product and all(any(test(product) for test in each) for each in tests.values())

    def _page(self, url, plain, recorded):
        status, headers, body = recorded("GET", plain, None, "Document")
        page = GRID.sub("", body.decode())
        return status, headers, page.replace(_in_script(plain), _in_script(url)).encode()


class Stores:
    def __init__(self, folder):
        self._stores = Results(folder), newegg.Results(folder)

    def answer(self, request, recorded):
        return next((answer for store in self._stores if (answer := store.answer(request, recorded))), None)


def _test(field, value):
    if field == "brand_facet":
        return lambda product: product["brand"] == value
    return FITS.get((field, value))


def _called(request):
    if request["url"] != CALLS or not request["post"]:
        return None, None
    call = json.loads(request["post"])
    operation = call.get("operationName") if isinstance(call, dict) else None
    if operation not in (INIT, REFRESH):
        return operation, None
    asked = call["variables"]
    if asked["pagination"]["pageNumber"] != 1:
        return None, None
    facets = frozenset((facet["facetField"], facet["value"]) for facet in asked["filter"]["facets"])
    return operation, Asked(asked["input"]["query"].lower(), facets, asked["sort"]["sort"])


def _in_script(url):
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    # The page's data holds the query as JSON inside a script's string.
    return json.dumps(json.dumps(query, separators=(",", ":")))[1:-1]
