"""Poshmark's and Mercari's listing pages for a replayed run: a fake for bench/replay.py's replaying() that opens any
listing the recorded searches, their scrolled batches or a Mercari page's list of its seller's items show, whether by
its address, by a click in the list or by a script's fetch. A search recorded several times, with other results each
time, always gives the first, so that going back to it shows the same list. A recorded search is also answered when its
words are in capitals, when Poshmark's own search box asks for it (adding type=listings and src), and when Mercari's
address lacks the slash that ends its path.

A listing whose own page was recorded keeps that page, and what a click loads is made from it. Any other listing's page
is made: a recorded page of its site, with the listing's data from the first list that shows it. Until the site's
scripts have drawn the page, and for a script that fetches it, a made page's HTML holds only the title, the price,
the details and, on Poshmark, the description, in the site's own markup.

A made page leaves out what the lists do not tell. On Mercari: the description, the seller's name and ratings, the
likes, the delivery, the photos after the first, when an item sold and what the shipping costs, for which the site's
scripts then draw "Free". On Poshmark: the shipping and, unless a page of the same seller was recorded, what the
seller's own record tells (when they joined and were last active, what they sold). The schema.org data in its HTML
leaves out a condition or an availability that no recorded page of the site words. Left to the recording, so mostly
missed: comments, likers, similar listings, sellers' pages, other searches.
"""
import html
import json
import re
import urllib.parse

from suites import fakes

PRODUCT = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(\{[^<]*"@type":"Product".*?)</script>', re.S)
SEARCH = re.compile(r"https://(?:poshmark\.com/(?:search|vm-rest/posts)|www\.mercari\.com/(?:search/?|v1/api))\?")
ABOUT = re.compile(r'<link[^>]*as="image"[^>]*>'
                   r'|<meta[^>]*(?:property="(?:og|al|product|twitter)|name="(?:twitter|description))[^>]*>'
                   r'|<script[^>]*type="application/ld\+json"[^>]*>\{[^<]*"BreadcrumbList".*?</script>', re.S)


def _searched(url):
    if not SEARCH.match(url):
        return None
    parts = urllib.parse.urlsplit(url)
    # pm_version, the build of Poshmark's scripts, differs from one recorded call to the next.
    asked = {(name, value.lower()) for name, value in urllib.parse.parse_qsl(parts.query)
             if name not in ("src", "pm_version")}
    return parts.hostname, parts.path.rstrip("/"), frozenset(asked - {("type", "listings")})


def _filled(page, pattern, text):
    found = re.search(pattern, page, re.S)
    if not found:
        raise ValueError("the recorded page has no " + pattern)
    start, end = (at - found.start() for at in found.span(1))
    return found[0][:start] + html.escape(text) + found[0][end:]


def _state(page, mark):
    start = page.index("{", page.index(mark))
    data, end = json.JSONDecoder().raw_decode(page, start)
    return data, start, end


def _script_json(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def _product(page):
    return PRODUCT.findall(page)[0]


def _head(page, title, facts, offer):
    old = _product(page)
    product = json.loads(old)
    kept = {name: product["offers"][name] for name in ("@type", "url", "priceCurrency")}
    product = {**{name: product[name] for name in ("@context", "@type", "sku", "productID")}, **facts,
               "offers": {**kept, **{name: value for name, value in offer.items() if value}}}
    page = page.replace(old, _script_json(product))
    page = re.sub(r"(<title[^>]*>).*?(?=</title>)", lambda tag: tag[1] + html.escape(title), page, count=1, flags=re.S)
    return ABOUT.sub("", page)


def _offer(page):
    return json.loads(_product(page))["offers"]


class _Poshmark:
    SEARCH = re.compile(r"https://poshmark\.com/search\?")
    PAGE = re.compile(r"https://poshmark\.com/listing/((?:[^/?#]*-)?([0-9a-f]{24}))/?(?:[?#]|$)")
    CALL = re.compile(r"https://poshmark\.com/vm-rest/(posts|users|seo)/([0-9a-f]{24}|bottom_links)\?")
    STATE = "window.__INITIAL_STATE__="

    def __init__(self, folder, recorded):
        self._urls = fakes.known_urls(recorded, lambda url: (found := self.PAGE.match(url)) and found[2])
        self.pages, self.listings, self._sellers = {}, {}, {}
        self._conditions, self._availability = {}, {}
        templates = []
        for entry in recorded:
            url = entry["url"]
            if found := self.PAGE.match(url):
                page = fakes.body(folder, entry).decode("utf-8")
                state = _state(page, self.STATE)[0]
                details = state["$_listing_details"]
                listing, offer = details["listingDetails"], _offer(page)
                self.pages.setdefault(found[2], details)
                self._sellers[listing["creator_id"]] = details["listerData"]
                self._conditions[listing.get("condition")] = offer["itemCondition"]
                self._availability[listing["inventory"]["status"]] = offer["availability"]
                settings = state["common"]["featureSettings"]["featureSettingsV3"]["web_resell_v2_guest"]
                self._labels = {condition["type"]: condition["label"].partition(" (")[0]
                                for condition in settings["conditions"]}
                templates.append((*found.groups(), page, entry["headers"]))
            elif self.SEARCH.match(url) and entry["type"] == "Document":
                state = _state(fakes.body(folder, entry).decode("utf-8"), self.STATE)[0]
                self._keep(state["$_search"]["gridData"]["data"])
            elif url.startswith("https://poshmark.com/vm-rest/posts?"):
                self._keep(json.loads(fakes.body(folder, entry))["data"])
            elif (call := self.CALL.match(url)) and call[1] == "posts":
                self._post = json.loads(fakes.body(folder, entry)), entry["headers"]
        self._template = templates[0]

    def _keep(self, listings):
        for listing in listings:
            self.listings.setdefault(listing["id"], listing)
            self._sellers.setdefault(listing["creator_id"], {
                "id": listing["creator_id"], "username": listing["creator_username"],
                "display_handle": listing["creator_display_handle"], "full_name": listing["creator_full_name"],
                "picture_url": listing["creator_picture_url"], "aggregates": {}})

    def first(self, count):
        # The first search is the first list kept.
        return [(listing["title"], float(listing["price_amount"]["val"]),
                 self._labels[self.pages[id]["listingDetails"]["condition"]])
                for id, listing in list(self.listings.items())[:count]]

    def answer(self, request, recorded):
        if found := self.PAGE.match(request["url"]):
            if found[2] in self._urls:
                return recorded(**{**request, "url": self._urls[found[2]]})
            if found[2] in self.listings:
                return self._page(found[1], self.listings[found[2]])
        elif call := self.CALL.match(request["url"]):
            return self._call(call[1], call[2])
        return None

    def _call(self, kind, asked):
        post, headers = self._post
        if kind == "seo":
            data = {"data": {}}
        elif kind == "users" and asked in self._sellers:
            data = {"data": self._sellers[asked]}
        elif kind == "posts" and asked in self.pages:
            details = self.pages[asked]
            data = {**post, "data": details["listingDetails"], "presentation": details["presentationDetails"]}
        elif kind == "posts" and asked in self.listings:
            data = {**post, "data": self.listings[asked], "presentation": self._blank(post["presentation"])}
        else:
            return None
        return 200, headers, json.dumps(data).encode("utf-8")

    def _blank(self, presentation):
        return {name: [] for name, value in presentation.items() if isinstance(value, list)}

    def _fill_state(self, state, listing, sizes):
        details = state["$_listing_details"]
        details.update(listingDetails={**listing, "meta": details["listingDetails"]["meta"]},
                       listerData=self._sellers[listing["creator_id"]],
                       presentationDetails=self._blank(details["presentationDetails"]),
                       selectedSize=sizes[0]["id"] if len(sizes) == 1 else None)
        state["seoLinkingSections"] = []

    def _page(self, slug, listing):
        old_slug, old_id, page, headers = self._template
        page = page.replace(old_slug, slug).replace(old_id, listing["id"])
        state, _, end = _state(page, self.STATE)
        sizes = [size["size_obj"] for size in listing["inventory"]["size_quantities"]]
        self._fill_state(state, listing, sizes)
        price = listing["price_amount"]["val"]
        dollars = "${:,g}".format(float(price))
        rows = {"Size": ", ".join(size["display"] if size["size_system"] == "us" else size["display_with_size_system"]
                                  for size in sizes),
                "Condition": self._labels.get(listing.get("condition")),
                "Color": ", ".join(color["name"] for color in listing["colors"]),
                "Brand": listing.get("brand")}
        drawn = [_filled(page, r'<h1 class="listing__title--redesign">(.*?)</h1>', listing["title"]),
                 _filled(page, r'<span class="listing__price--redesign-current">(.*?)</span>', dollars)]
        drawn += [_filled(page, r'<div class="item-details__row"[^>]*><dt class="item-details__key">\s*%s\s*</dt>'
                          r"<dd[^>]*>(.*?)</dd></div>" % label, value) for label, value in rows.items() if value]
        drawn.append(_filled(page, r'<div class="item-details__description [^>]*>(.*?)</div>', listing["description"]))
        app = page.index('<div id="app"')
        page = (page[:app] + '<div id="app">' + "".join(drawn) + "</div><script>" + self.STATE + _script_json(state)
                + page[end:])
        facts = {"name": listing["title"], "image": listing["picture_url"], "description": listing["description"]}
        offer = {"price": price, "availability": self._availability.get(listing["inventory"]["status"]),
                 "itemCondition": self._conditions.get(listing.get("condition"))}
        return 200, headers, _head(page, listing["title"] + " | Poshmark", facts, offer).encode("utf-8")


class _Mercari:
    SEARCH = re.compile(r"https://www\.mercari\.com/v1/api\?operationName=searchFacetQuery&")
    PAGE = re.compile(r"https://www\.mercari\.com/us/item/(m\d+)/?(?:[?#]|$)")
    DATA = re.compile(r"https://www\.mercari\.com/_next/data/[^/]+/us/item/(m\d+)\.json(?:\?|$)")
    QUERY = re.compile(r"https://www\.mercari\.com/v1/api\?operationName=productQuery"
                       r"&variables=%7B%22id%22%3A%22(m\d+)%22")
    LIST = re.compile(r"https://www\.mercari\.com/v1/api\?operationName=search(?:Facet)?Query&")
    STATE = '<script id="__NEXT_DATA__"'
    TOLD = ("name", "status", "price", "originalPrice", "allInPrice", "itemSize", "created",
            "categoryTitle", "itemDecorationCircle", "itemDecorationRectangle", "authenticItemStatus")
    UNTOLD = ("description", "updated", "lastSoldAt", "eta", "shippingFromArea", "shippingMethod",
              "shippingPackageDimension", "priceSummary", "checksum")
    QUERY_NAMES = {"itemId": "id", "sellerId": "id", "brandId": "id", "itemCategoryHierarchyId": "id",
                   "conditionName": "name", "sellerName": "name", "brandName": "name", "shippingClassName": "name",
                   "shippingMethodName": "name", "shippingFromAreaName": "name", "sellerPhotoId": "photo",
                   "sellerUserName": "username", "sellerRatingCount": "count", "sellerRatingAverage": "average"}

    def __init__(self, folder, recorded):
        self._urls = fakes.known_urls(recorded, lambda url: (found := self.PAGE.match(url)) and found[1])
        self.pages, self.items = {}, {}
        self._conditions, self._availability = {}, {}
        templates = []
        for entry in recorded:
            url = entry["url"]
            if found := self.PAGE.match(url):
                page = fakes.body(folder, entry).decode("utf-8")
                props = _state(page, self.STATE)[0]["props"]["pageProps"]
                state, offer = props["serverState"], _offer(page)
                item = state["ItemDetail:" + found[1]]
                self.pages.setdefault(found[1], props)
                self._conditions[item["itemCondition"]["__ref"]] = offer["itemCondition"]
                self._availability[item["status"]] = offer["availability"]
                templates.append((found[1], page, entry["headers"]))
            elif self.LIST.match(url):
                data = json.loads(fakes.body(folder, entry))["data"]
                for item in next(iter(data.values()))["itemsList"]:
                    self.items.setdefault(item["id"], item)
            elif self.DATA.match(url):
                self._json = entry["headers"]
        self._template = templates[0]

    def first(self, count):
        # The first search is the first list kept.
        states = {id: page["serverState"] for id, page in self.pages.items()}
        return [(item["name"], item["allInPrice"] / 100,
                 states[id][states[id]["ItemDetail:" + id]["itemCondition"]["__ref"]]["name"])
                for id, item in list(self.items.items())[:count]]

    def answer(self, request, recorded):
        if found := self.PAGE.match(request["url"]):
            if found[1] in self._urls:
                return recorded(**{**request, "url": self._urls[found[1]]})
            if found[1] in self.items:
                return self._page(self.items[found[1]])
        elif found := self.DATA.match(request["url"]) or self.QUERY.match(request["url"]):
            if found[1] in self.pages or found[1] in self.items:
                props = self.pages.get(found[1]) or self._props(self.items[found[1]])
                state = props["serverState"]
                data = ({"pageProps": props, "__N_SSP": True} if found.re is self.DATA
                        else {"data": {"item": self._whole(state["ItemDetail:" + found[1]], state)}})
                return 200, self._json, json.dumps(data).encode("utf-8")
        return None

    def _whole(self, value, state):
        if isinstance(value, list):
            return [self._whole(each, state) for each in value]
        if not isinstance(value, dict):
            return value
        if "__ref" in value:
            return self._whole(state[value["__ref"]], state)
        fields = {name: self._whole(each, state) for name, each in value.items()}
        return {**fields, **{alias: fields[name] for alias, name in self.QUERY_NAMES.items() if name in fields}}

    def _props(self, item):
        old = self._template[0]
        props = json.loads(json.dumps(self.pages[old]).replace(old, item["id"]))
        state = props["serverState"]
        detail = state["ItemDetail:" + item["id"]]

        def shared(kind, data):
            state["%s:%s" % (kind, data["id"])] = {**data, "__typename": kind}
            return {"__ref": "%s:%s" % (kind, data["id"])}

        for name in [name for name in state["ROOT_QUERY"] if name.startswith("similarBrands")]:
            del state["ROOT_QUERY"][name]
        now, before = item["allInPrice"], item["allInOriginalPrice"]
        off = round(100 * (1 - now / before)) if before > now else None
        # The page's scripts fail where one of these three is null, but not where the fields inside it are.
        seller, payer, shipping = ({name: None for name in state[detail[field]["__ref"]]}
                                   for field in ("seller", "shippingPayer", "shippingClass"))
        for name in [name for name in state if name not in ("ROOT_QUERY", "ItemDetail:" + item["id"])]:
            del state[name]
        # An empty string, here and in numLikes, as null would be drawn as "0 reviews" and "null Likes".
        ratings = {"__typename": "Ratings", "count": "", "average": None}
        # Its scripts ask the site for the whole item again when a field is not there at all.
        categories = [shared("MasterItemCategory", {**each, "title": None}) for each in item["itemCategoryHierarchy"]]
        detail.update({name: item[name] for name in self.TOLD}, **dict.fromkeys(self.UNTOLD),
                      numLikes="", usersInCart=0, discountRatio=off or 0, allInDiscountRatio=off,
                      allInOriginalPrice=before if before > now else None,
                      warrantyPlans=[], shippingClasses=[],
                      photos=[{**photo, "__typename": "ItemDetailPhoto"} for photo in item["photos"]],
                      seller=shared("PublicUser", {**seller, "id": item["seller"]["id"], "ratings": ratings}),
                      shippingPayer=shared("MasterShippingPayer", payer),
                      shippingClass=shared("ItemDetailShippingClass", shipping),
                      itemCondition=shared("ItemDetailItemCondition", item["itemCondition"]),
                      brand=shared("ItemDetailItemBrand", item["brand"]) if item["brand"]["name"] else None,
                      itemCategory=categories[-1], itemCategoryHierarchy=categories)
        return props

    def _page(self, item):
        old, page, headers = self._template
        page = page.replace(old, item["id"])
        price = "%.2f" % (item["allInPrice"] / 100)
        condition, brand = item["itemCondition"], item["brand"]
        facts = {"name": item["name"], "image": [photo["thumbnail"] for photo in item["photos"]]}
        offer = {"price": price, "availability": self._availability.get(item["status"]),
                 "itemCondition": self._conditions.get("ItemDetailItemCondition:%s" % condition["id"])}
        page = _head(page, item["name"] + " | Mercari", facts, offer)
        row = r'<div[^>]*><div[^>]*><p[^>]*>%s</p>.{0,2000}?data-testid="ItemDetails%s"[^>]*>(.*?)</span></div>'
        drawn = [_filled(page, r'<h1[^>]*data-testid="ItemName"[^>]*>(.*?)</h1>', item["name"]),
                 _filled(page, r'<p[^>]*data-testid="ItemPrice"[^>]*>(.*?)</p>', "$" + price),
                 _filled(page, row % ("Condition", "Condition"), condition["name"])]
        if brand["name"]:
            drawn.append(_filled(page, row % ("Brand", "Brand"), brand["name"]))
        # This site has the Product in the part its scripts draw, which is replaced below.
        drawn.append('<script type="application/ld+json" data-type="Product">' + _product(page) + "</script>")
        data, start, end = _state(page, self.STATE)
        data["props"]["pageProps"] = self._props(item)
        page = (page[:page.index('<div id="__next">')] + '<div id="__next">' + "".join(drawn) + "</div>"
                + page[page.index(self.STATE):start] + _script_json(data) + page[end:])
        return 200, headers, page.encode("utf-8")


class Listings:
    def __init__(self, folder):
        recorded = [entry for entry in fakes.entries(folder) if entry["status"] == 200 and entry.get("body")]
        self._poshmark, self._mercari = _Poshmark(folder, recorded), _Mercari(folder, recorded)
        self._searches = {site: next((200, entry["headers"], fakes.body(folder, entry)) for entry in recorded
                                     if site.SEARCH.match(entry["url"])) for site in (_Poshmark, _Mercari)}
        self._addresses = fakes.known_urls(recorded, _searched)
        self._timed = fakes.page_timer(recorded, lambda url: next(
            (site for site in (_Poshmark, _Mercari) if site.PAGE.match(url)), None) or _searched(url))

    def first(self, count):
        return self._poshmark.first(count), self._mercari.first(count)

    def answer(self, request, recorded):
        if request["method"] != "GET":
            return None
        if recorded(**request):
            return next((answer for site, answer in self._searches.items() if site.SEARCH.match(request["url"])), None)
        known = self._addresses.get(_searched(request["url"]))
        if known and (found := recorded(**{**request, "url": known})):
            return self._timed(request, next(
                (answer for site, answer in self._searches.items() if site.SEARCH.match(known)), found))
        for site in (self._poshmark, self._mercari):
            if answer := site.answer(request, recorded):
                return self._timed(request, answer)
        return None
