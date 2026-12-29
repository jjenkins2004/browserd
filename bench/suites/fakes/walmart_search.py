"""Walmart's search for a replayed run, and the pages of what it finds, out of the products a recording lists.
walmart.Store serves both.

Results answers any search (/search and its graphql/Search call): any words, filters, price range, sort and page. It
finds only the products that the recorded results pages list, some hundreds at most where Walmart has thousands, so its
counts are smaller. A filter goes by what a product's listing says or, where its own page was recorded, by the
specifications there; the size goes by the recorded pages filtered by it, and the retailer Walmart by those as well as
the listing. A condition (New, Restored, Pre-Owned) that no product has finds nothing, as every listing states its
condition. Any other filter that no product is known to pass is missed, also beside one that some pass, as the listings
do not settle it: Gift eligible, Pro Sellers, Clearance, or a brand or feature that no name or specification holds.
Filters that products pass one by one, but none passes together or with the words, find nothing. New Arrivals sorts as
Best Match.

Items answers the page of a listed product by editing the recorded page of another: its name, price, rating, seller,
picture and the days it can come, without specifications, reviews or other colors. Its department path and the ads stay
the other product's."""

import collections
import dataclasses
import datetime
import html
import json
import math
import re
import urllib.parse
import zoneinfo

from suites import fakes

MINIMUM = 35  # dollars from which what Walmart itself ships goes free
# A page's data, which its scripts draw it from: what is before it, and the JSON.
DATA = re.compile(rb'(<script id="__NEXT_DATA__"[^>]*>)(.*?)(?=</script>)', re.S)
ROOT = b'<div id="__next">'  # what a page's scripts draw in
PAGE_SIZE = 40
SHOWN = "values", "popularValues"  # where a filter's data lists its values: the second holds some the first lacks
CAPACITY, RETAILER = "cookware_open_stock_capacity", "retailer_type"  # the types of two filters
CONDITION = "offer_condition_group_codes_filter_v0"
CONDITIONS = {"New": 1, "Restored": 2, "Pre-Owned": 3}
# How the text of a listing's delivery ends, by the speed asked for.
SPEEDS = {"Today": r"(today|mins|\d[ap]m)$", "Tomorrow": r"(today|mins|\d[ap]m|tomorrow)$"}


@dataclasses.dataclass
class Product:
    offer: str
    item: str
    name: str
    image: str
    price: float
    was: float | None
    seller: str
    seller_id: str
    seller_number: int  # in the address of the seller's page; 0 for Walmart, and where a listing leaves it out
    seller_type: str  # WALMART, WFS (sold by another, shipped by Walmart) or MARKETPLACE (shipped by its seller)
    shipping: float  # what a MARKETPLACE seller charges to ship one
    arrives: datetime.datetime
    kinds: set  # the KINDS it can go by
    flags: list  # its badges, such as Best seller


def product_of(shown):
    """The product that a page's data describes, or None where it lacks the arrival date or the price's details."""
    ways = shown.get("fulfillmentSummary") or []
    shipped = [way for way in ways if way["storeId"] == "0"]  # pickup's and delivery's store is a real one
    price = shown["priceInfo"]
    if not shipped or not shipped[0]["deliveryDate"] or not price.get("priceDetails"):
        return None
    lines = {line["lineType"]: {v["key"]: v["value"] for v in line["values"]}
             for line in price["priceDetails"]["priceLines"]}
    was = lines.get("COMPARISON", {}).get("WAS_PRICE")
    walmarts = shown["sellerName"] == "Walmart.com"
    return Product(
        offer=shown["offerId"], item=shown["usItemId"], name=shown["name"],
        image=shown["imageInfo"]["thumbnailUrl"].partition("?")[0],
        price=price_of(shown), was=float(was.replace(",", "")) if was else None,
        seller="Walmart" if walmarts else shown["sellerName"], seller_id=shown["sellerId"],
        seller_number=int(shown.get("catalogSellerId") or 0),
        seller_type="WALMART" if walmarts else "MARKETPLACE" if shown["fulfillmentType"] == "MARKETPLACE" else "WFS",
        shipping=float(lines.get("SHIPPING", {}).get("PRICE", 0)),
        arrives=datetime.datetime.fromisoformat(shipped[0]["deliveryDate"]),
        kinds={"SHIPPING"} | {way["fulfillment"] for way in ways if way not in shipped},
        flags=(shown.get("badges") or {}).get("flags") or [])


def product_id(url):
    found = re.match(r"https://www\.walmart\.com/ip/(?:[^/?]+/)?(\d+)", url)
    return found and found[1]


@dataclasses.dataclass
class _Search:
    words: str
    facet: str = ""  # the filters as the address holds them: "type:value||type:value"
    least: str = ""  # the lowest price, "" for none
    most: str = ""
    sort: str = "best_match"
    page: int = 1


def _search(request):
    url = urllib.parse.urlsplit(request["url"])
    if url.hostname != "www.walmart.com":
        return None
    given = dict(urllib.parse.parse_qsl(url.query))
    if "/graphql/Search/" in url.path:
        given = json.loads(given["variables"]) if "variables" in given else json.loads(request["post"])["variables"]
    elif url.path != "/search":
        return None
    page = str(given.get("page", ""))
    # The page's call names this filter other than its address does.
    facet = (given.get("facet") or "").replace("fulfillment_method:In-store", "fulfillment_method_in_store:In-store")
    return _Search(words=given.get("q") or given.get("query") or "", facet=facet,
                   least=_dollars(given.get("min_price")), most=_dollars(given.get("max_price")),
                   sort=given.get("sort") or "best_match", page=int(page) if re.fullmatch("[1-9][0-9]*", page) else 1)


def _dollars(text):
    return text if text and re.fullmatch(r"\d+(\.\d+)?", text) else ""


def _chosen(facet):
    filters = {}
    for each in facet.split("||"):
        kind, _, value = each.partition(":")
        filters.setdefault(kind, []).append(value)
    return filters


def _words(text):
    sized = re.sub(r"(\d+(?:\.\d+)?)[\s-]*(?:quarts?|qts?)\b", r" \1qt ", text.lower())
    return {re.sub(r"(?<=[a-z]{3})s$", "", word) for word in re.findall(r"\d+(?:\.\d+)?(?:qt)?|[^\W\d_]+", sized)}


def _within(span, number):
    ends = [float(end) for end in re.findall(r"\d+(?:\.\d+)?", span)]
    if span.startswith("Under"):
        return number < ends[0]
    return number > ends[0] if span.startswith("Above") else ends[0] <= number <= ends[-1]


def _stocked(item):
    return item["availabilityStatusV2"]["value"] == "IN_STOCK"


def price_of(item):
    return (item["priceInfo"].get("currentPrice") or {}).get("price") or item["price"]


class _Template:
    """A recorded page of Walmart's to make others of. Its ready-made HTML is left out, since that shows the recorded
    page until the scripts have drawn the data."""

    def __init__(self, entry, page):
        before, script, self.data, self._after = DATA.split(page, 1)
        self.headers = entry["headers"]
        # The description for search engines (ld+json) is of the recorded page too.
        head = re.sub(rb'<script type="application/ld\+json".*?</script>', b"", before.partition(ROOT)[0], flags=re.S)
        self._before = head + ROOT + b"</div>" + script

    def answer(self, data, title):
        named = b"<title>%s - Walmart.com</title>" % html.escape(title).encode("utf-8")
        script = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c").encode("utf-8")
        return 200, self.headers, (
            re.sub(rb"<title>.*?</title>", lambda _: named, self._before, count=1) + script + self._after)


class Results:
    def __init__(self, folder):
        self.items = {}  # product id -> its listing
        self._sizes = collections.defaultdict(set)  # product id -> the CAPACITY values it is found under
        self._walmarts = set()  # the products found under Walmart as RETAILER
        self._sellers = []  # product ids in the order of the pages sorted by best seller
        self._specified = {}
        entries = fakes.entries(folder)
        plain, size_pages = None, []
        for entry in entries:
            if entry["type"] != "Document" or entry["status"] != 200:
                continue
            if product := product_id(entry["url"]):
                self._specified[product] = _specifications(fakes.body(folder, entry))
            search = _search(entry)
            if not search:
                continue
            page = _Template(entry, fakes.body(folder, entry))
            if plain is None and search == _Search(search.words):
                plain = page
            filters = _chosen(search.facet)
            for stack in json.loads(page.data)["props"]["pageProps"]["initialData"]["searchResult"]["itemStacks"]:
                items = {item["usItemId"]: item for item in stack["items"] if item.get("offerId")}
                for product, item in items.items():
                    if product not in self.items or self.items[product]["isSponsoredFlag"]:
                        self.items[product] = item
                if stack["meta"]["subType"] != "EXACT_MATCH":  # what the others list may not pass the filters
                    continue
                if CAPACITY in filters:
                    size_pages.append((frozenset(filters[CAPACITY]), items))
                if "Walmart" in filters.get(RETAILER, []):
                    self._walmarts |= items.keys()
                if search.sort == "best_seller":
                    self._sellers += items
        self._learn_sizes(size_pages)
        self._recorded_sizes = frozenset().union(*(values for values, _ in size_pages))
        if plain is None:
            raise ValueError("no results page without a filter in %s" % folder)
        self._template = plain
        site = [entry for entry in entries if entry["url"].startswith("https://www.walmart.com/")]
        self._api_headers = next(entry["headers"] for entry in site if "/graphql/" in entry["url"])
        self._check_headers = next(entry["headers"] for entry in site if entry["status"] == 204)
        self._words = {product: _words("%(name)s %(catalogProductType)s" % item)
                       for product, item in self.items.items()}
        self._offered = {facet["type"]: {value["name"] for key in SHOWN for value in facet[key] or []}
                         for facet in _facets(json.loads(self._template.data)["props"]["pageProps"]["initialData"])}
        # Walmart applies this value also where the page does not list it.
        self._offered[RETAILER].add("Walmart")

    def _learn_sizes(self, pages):
        """Read the products' sizes off pages, the (CAPACITY values, products) of each recorded page. A product found
        under some values, but not under a recorded choice of fewer of them, has one of the rest. Its name does not
        tell: Walmart's filter leaves out many a fryer whose name gives its size."""
        pages.sort(key=lambda page: len(page[0]))
        for values, products in pages:
            fewer = [each for each, _ in pages if each < values]
            for product in products:
                if not self._sizes[product] & values:
                    self._sizes[product] |= values.difference(*fewer) or values

    def answer(self, request):
        search = _search(request)
        if not search or not search.words:
            return None
        if request["type"] == "XHR" and "/graphql/" not in request["url"]:
            # The page's own address, asked for before the call that searches: a check for bots, passed.
            return 204, self._check_headers, b""
        filters = self._filters(search)
        if any(kind != CONDITION and not self._passing({kind: [value]})
               for kind, values in filters.items() for value in values):
            return None
        data = json.loads(self._template.data)
        props = data["props"]["pageProps"]
        initial = props["initialData"]
        self._fill(initial["searchResult"], search, filters)
        for facet in _facets(initial):
            self._set(facet, search, filters)
        if "/graphql/" in request["url"]:
            stack = initial["searchResult"]["itemStacks"][0]
            stack["itemsV2"] = stack.pop("items")
            return 200, self._api_headers, json.dumps({"data": {
                "search": {"query": search.words, "searchResult": initial["searchResult"]},
                "contentLayout": initial["contentLayout"]}}).encode("utf-8")
        data["query"] = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query))
        asked = {"query": search.words, "facet": search.facet}
        variables = props["initialSearchQueryVariables"]
        for each in (variables, variables["searchParams"], variables["fitmentSearchParams"]):
            each.update(asked, rawFacet=search.facet, sort=search.sort, min_price=search.least, max_price=search.most,
                        page=search.page)
            each["searchArgs"].update(asked)
        return self._template.answer(data, search.words)

    def _filters(self, search):
        """{type: values} of search's filters, without those the page does not offer, such as seller:Walmart.com:
        Walmart takes no notice of them."""
        filters = {}
        for kind, values in _chosen(search.facet).items():
            offered = self._offered.get(kind)
            known = [value for value in values if value and (not offered or value in offered)]
            if offered is not None and known:
                filters[kind] = known
        return filters

    def _passing(self, filters, least="", most=""):
        return [product for product, item in self.items.items()
                if float(least or 0) <= price_of(item) <= float(most or "inf")
                and all(any(self._passes(product, kind, value) for value in values)
                        for kind, values in filters.items())]

    def _passes(self, product, kind, value):
        item = self.items[product]
        if kind == CAPACITY:
            if value in self._recorded_sizes:
                return value in self._sizes[product]
            quarts = re.search(r"([\d.]+)qt", " ".join(self._words[product]))
            return not self._sizes[product] and quarts is not None and _within(value, float(quarts[1]))
        if kind == RETAILER:
            walmarts = item["sellerName"] == "Walmart.com" or product in self._walmarts
            return walmarts if value == "Walmart" else (
                value.endswith("fulfilled by Walmart") and not walmarts and item["fulfillmentType"] == "FC")
        if kind.startswith("customer_rating"):
            return _within(value, item["averageRating"] or 0)
        if kind == "exclude_oos":
            return _stocked(item)
        if kind == "fulfillment_method_in_store":
            return any(way["fulfillment"] == "PICKUP" for way in item["fulfillmentSummary"] or [])
        if kind == "fulfillment_speed":
            told = [" ".join(part["value"] or "" for part in member["content"])
                    for group in item["badges"]["groupsV2"] or [] for member in group["members"]]
            return any(re.search(SPEEDS.get(value, "$^"), each) for each in told)
        if kind == CONDITION:
            return item["conditionV2"]["groupCode"] == CONDITIONS[value]
        if kind in ("special_offers", "all_deals"):
            flags = {flag["text"] for flag in item["badges"]["flags"] or []}
            return bool(flags & ({"Deal", "Rollback"} if kind == "all_deals" else {value}))
        return (_words(value) <= self._words[product]
                or value in self._specified.get(product, {}).get(kind, "").split(", "))

    def _ordered(self, search, products):
        asked = _words(search.words)
        shared = {product: len(asked & self._words[product]) for product in products}
        # Walmart shows what fits the words in part too.
        least = max(1, max((len(asked & words) for words in self._words.values()), default=0) / 2)

        def key(product):
            item = self.items[product]
            if search.sort == "rating_high":  # with fewer than 5 reviews, after the rest
                order = (item["numberOfReviews"] or 0) < 5, -(item["averageRating"] or 0)
            elif search.sort in ("price_low", "price_high"):
                order = price_of(item) * (1 if search.sort == "price_low" else -1),
            elif search.sort == "best_seller":
                order = self._sellers.index(product) if product in self._sellers else math.inf,
            else:
                order = -shared[product],
            return not _stocked(item), *order

        return sorted((product for product in products if shared[product] >= least), key=key)

    def _fill(self, result, search, filters):
        found = self._ordered(search, self._passing(filters, search.least, search.most))
        shown = [self.items[product] for product in found[(search.page - 1) * PAGE_SIZE:search.page * PAGE_SIZE]]
        told = {"title": 'Results for "%s"' % search.words, "queryUsedForSearchResults": search.words,
                "totalItemCountDisplay": "(%d)" % len(found)}
        stack = result["itemStacks"][0]
        stack.update(told, count=len(found), items=shown)
        stack["meta"].update(told, query=search.words, totalItemCount=len(found))
        paging = result["paginationV2"]
        asked = {"facet": search.facet, "min_price": search.least, "max_price": search.most}
        paging["maxPage"] = max(1, math.ceil(len(found) / PAGE_SIZE))
        paging["pageProperties"].update(
            {name: value for name, value in asked.items() if value}, query=search.words, sort=search.sort,
            page=search.page, itemStacks={item["usItemId"]: {"usItemId": item["usItemId"]} for item in shown},
            itemStacksInterleavePosition=[{"stackId": 0}],
            primaryStacksToMatch=[{"isPrimaryStack": True, "matchIndex": 0}])
        result["pageMetadata"]["title"] = result["catInfo"]["name"] = search.words
        result.update(title=told["title"], aggregatedCount=len(found), itemStacks=[stack], count=len(shown),
                      gridItemsCount=len(shown))

    def _set(self, facet, search, filters):
        kind, chosen = facet["type"], search.facet.split("||") if search.facet else []
        passing = {}  # a filter's type -> the products that pass the others

        def is_on(value):
            return value["name"] in filters.get(value.get("type") or kind, [])

        def point(value):
            name = "%s:%s" % (value.get("type") or kind, value["name"])
            on = is_on(value)
            value.update(isSelected=on or None, url=_link(
                value["url"], search, [each for each in chosen if each != name] if on else [*chosen, name]))

        def keeps(value):
            of = value.get("type") or kind  # the suggested values are of several types
            if of not in passing:
                others = {each: values for each, values in filters.items() if each != of}
                passing[of] = self._passing(others, search.least, search.most)
            return is_on(value) or any(self._passes(product, of, value["name"]) for product in passing[of])

        if kind == "price":
            facet.update(selectedMin=float(search.least) if search.least else None,
                         selectedMax=float(search.most) if search.most else None)
        elif kind == "sort":
            for value in facet["values"]:
                value.update(isSelected=value["id"] == search.sort or None,
                             url=_link(value["url"], search, [*chosen, "sort:" + value["name"]]))
        elif facet["url"]:  # a button, of one value, which only its address names and the page itself takes out again
            name = urllib.parse.parse_qs(facet["url"])["facet"][0]
            facet.update(isSelected=name in chosen or None,
                         url=_link(facet["url"], search, list(dict.fromkeys([*chosen, name]))))
        elif kind != "cat_id":  # a department leads to a page of its own
            for key in SHOWN:
                facet[key] = [value for value in facet[key] or [] if keeps(value)]
                for value in facet[key]:
                    point(value)


def _specifications(page):
    shown = json.loads(DATA.split(page, 1)[2])["props"]["pageProps"]["initialData"]["data"]["idml"]["specifications"]
    return {each["name"].lower().replace(" ", "_"): each["value"] for each in shown}


def _facets(initial):
    return [facet for module in initial["contentLayout"]["modules"] if module["type"] == "SearchSortFilterModule"
            for key in ("allSortAndFilterFacets", "topNavFacets") for facet in module["configs"][key]]


def _link(url, search, facets):
    asked = {**dict(urllib.parse.parse_qsl(url)), "query": search.words, "sort": search.sort,
             "min_price": search.least, "max_price": search.most, "facet": "||".join(facets)}
    return urllib.parse.urlencode({name: value for name, value in asked.items() if value},
                                  quote_via=urllib.parse.quote, safe=":/")


class Items:
    def __init__(self, folder, items):
        self._items = items
        for entry in fakes.entries(folder):
            if entry["type"] != "Document" or entry["status"] != 200 or not product_id(entry["url"]):
                continue
            self._template = _Template(entry, fakes.body(folder, entry))
            self._product = json.loads(self._template.data)["props"]["pageProps"]["initialData"]["data"]["product"]
            if self._product["availabilityStatus"] == "IN_STOCK" and not self._product["variantsMap"]:
                return
        raise ValueError("no page of a product in stock and without variants in %s" % folder)

    def answer(self, request):
        item = self._items.get(product_id(request["url"]))
        if not item or request["type"] != "Document":
            return None
        own, text = self._product, self._template.data.decode("utf-8")
        canonical = item["canonicalUrl"].partition("?")[0]
        for old, new in ((own["canonicalUrl"], canonical), (own["canonicalUrl"].split("/")[2], canonical.split("/")[2]),
                         (own["usItemId"], item["usItemId"]), (own["offerId"], item["offerId"]),
                         (json.dumps(own["name"], ensure_ascii=False)[1:-1], json.dumps(item["name"])[1:-1])):
            text = text.replace(old, new)
        data = json.loads(text)
        shown = data["props"]["pageProps"]["initialData"]["data"]
        self._describe(shown["product"], item)
        shown["seoItemMetaData"].update(brand=None, metaTitle=item["name"], metaDescription=None)
        shown["idml"] = {name: None for name in shown["idml"]}
        shown["reviews"] = {
            **{name: [] if isinstance(value, list) else None for name, value in shown["reviews"].items()},
            "averageOverallRating": item["averageRating"], "roundedAverageOverallRating": item["averageRating"],
            "totalReviewCount": item["numberOfReviews"],
            "reviewAndRatingCountAsString": {"totalReviewsCountAsString": str(item["numberOfReviews"] or 0)}}
        return self._template.answer(data, item["name"])

    def _describe(self, product, item):
        status, known = item["availabilityStatusV2"], product_of(item)
        price, was = price_of(item), known and known.was
        image = item["imageInfo"]["thumbnailUrl"].partition("?")[0]
        product.update(
            id=item["id"], averageRating=item["averageRating"], numberOfReviews=item["numberOfReviews"],
            sellerId=item["sellerId"], sellerName=item["sellerName"], sellerDisplayName=item["sellerName"],
            catalogSellerId=item.get("catalogSellerId"), fulfillmentType=item["fulfillmentType"],
            sellerType="INTERNAL" if item["sellerName"] == "Walmart.com" else "EXTERNAL",
            availabilityStatus=status["value"], availabilityStatusV2=status, itemPageAvailabilityStatus=status["value"],
            shortDescription=item["shortDescription"], badges=item["badges"], conditionV2=item["conditionV2"],
            returnPolicy=item["returnPolicy"], fulfillmentSummary=item["fulfillmentSummary"], secondaryOfferPrice=None,
            imageInfo={"thumbnailUrl": image, "allImages": [{"id": "1", "url": image, "zoomable": True}]},
            brand=None, brandUrl=None, model=None, manufacturerProductId=None, upc=None, conditionOffers=[],
            promoData=[], addOnServices=None)
        product["priceInfo"].update(
            currentPrice={**product["priceInfo"]["currentPrice"], "price": price, "priceString": "$%.2f" % price,
                          "variantPriceString": "$%.2f" % price, "priceDisplay": "$%.2f" % price},
            wasPrice=was and {"price": was, "priceString": "$%.2f" % was}, unitPrice=None, additionalFees=None,
            savingsAmount=was and {"amount": round(was - price, 2), "priceString": "SAVE $%.2f" % (was - price)})
        self._offer_ways(product, item, known)

    def _offer_ways(self, product, item, known):
        days = {"SHIPPING": known and known.arrives}
        for way in item["fulfillmentSummary"] or []:
            if way["storeId"] != "0" and way["deliveryDate"]:
                day = datetime.datetime.fromisoformat(way["deliveryDate"])
                days[way["fulfillment"]] = min(day, days.get(way["fulfillment"], day))
        speed = product["fulfillmentOptions"][0]["speedDetails"]
        zone = zoneinfo.ZoneInfo(speed["storeTimezone"])
        shipped_free = known and not known.shipping and (known.seller_type == "MARKETPLACE" or known.price >= MINIMUM)
        for option in product["fulfillmentOptions"]:
            day = days.get(option["type"])
            option.update(
                availabilityStatus="IN_STOCK" if day else "NOT_AVAILABLE" if _stocked(item) else "OUT_OF_STOCK",
                speedDetails=day and {
                    **speed, "deliveryDate": day.isoformat(), "storeDeliveryDate": day.astimezone(zone).isoformat(),
                    "slaDayEnum": "LATER", "fulfillmentBadge": None, "orderCutoffTime": None,
                    "freeFulfillment": option["type"] == "PICKUP" or option["type"] == "SHIPPING" and shipped_free})
        if not known:
            product.update(fulfillmentLabel=[], shippingOption=None)
            return
        cost = "Free shipping" if shipped_free else "Shipping"
        arrives = "arrives by {0:%a}, {0:%b} {0.day}".format(known.arrives.astimezone(zone))
        product["shippingOption"]["deliveryDate"] = known.arrives.isoformat()
        for label in product["fulfillmentLabel"]:
            label.update(message="%s, %s to %s" % (cost, arrives, label["locationText"]), shippingText=cost,
                         fulfillmentText=arrives)
