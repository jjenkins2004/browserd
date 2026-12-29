"""Walmart for replays: its search results and a guest's cart, answered from what the recording holds of both.

Store is the fake: a guest's cart (Cart), and the searches and product pages that the recording lacks
(walmart_search.py). A category's page (/browse) goes to the search for its name, and an ad's link (/sp/track) to where
it leads. Assumed of the site: /search/ goes to /search, and the cart's address with a query to the one without.
StoreAndTarget is the fake for a task that also looks at Target and at the stores near a ZIP code (walmart_stores.py).

Cart answers the cart requests from what the run put in its cart, by editing the carts the recordings hold; its every
item goes by shipping, as Walmart sent the recorded one. It knows a product from the recorded results pages and from the
pages the run opened, so only one that they list with its arrival date and its price's details can be added: a search's
results have both, a product page only the date. The rest is left to the recordings, where it is missed: a protection
plan, saving for later, switching to pickup or delivery, two products from a seller who charges for shipping (no page
says what two cost), and checkout."""

import datetime
import json
import re
import urllib.parse
import zoneinfo

from suites import fakes
from suites.fakes import target
from suites.fakes.walmart_search import DATA, MINIMUM, Items, Product, Results, product_id, product_of
from suites.fakes.walmart_stores import Picker

# The cart operations of Walmart's API, and the key each one's answer holds the cart under.
OPERATIONS = {"MergeAndGetCart": "mergeAndGetCart", "getCart": "cart", "updateItems": "updateItems"}
MINIMUM_FEE = 6.99  # dollars Walmart charges to ship what costs less than MINIMUM
KINDS = ("SHIPPING", "PICKUP", "DELIVERY")
# With this setting on, the header's cart button first loads a script, and does nothing without it; a recording has the
# script only if its run clicked the button. With it off, the button opens the cart page.
PREFETCH = b'"enableCartParallelFetch":true'


def _listed(data):
    """Every product in a page's data, however deep."""
    if isinstance(data, list):
        for value in data:
            yield from _listed(value)
    elif isinstance(data, dict):
        if data.get("offerId") and data.get("usItemId") and data.get("priceInfo"):
            yield data
        for value in data.values():
            yield from _listed(value)


class Cart:
    """One run's cart, empty at first. Cart(folder) reads of the task's recording folder only how long its product pages
    took: it learns the products from the pages the run opens and from learn. A run recorded there must have opened the
    cart page, or that page is not found."""

    def __init__(self, folder):
        self._products = {}  # offer id -> Product, as the last page that listed it showed it
        self._quantities = {}  # offer id -> how many are in the cart, in the order they were added
        self._template = None  # the recorded cart that answers are made from: its headers and the cart
        self._timed = fakes.page_timer(fakes.entries(folder), lambda url: product_id(url) and "a product's")

    def learn(self, data):
        products = map(product_of, _listed(data))
        self._products.update({product.offer: product for product in products if product})

    def answer(self, request, recorded):
        url = urllib.parse.urlsplit(request["url"])
        if url.hostname != "www.walmart.com":
            return None
        operation = re.search(r"/graphql/(\w+)/", url.path)
        key = OPERATIONS.get(operation[1]) if operation else None
        if key is None:
            return self._timed(request, self._page(recorded(**request)))
        if key == "updateItems":
            if not self._update(json.loads(request["post"])["variables"]["input"]["items"]):
                return None
        else:
            # A cart opened from another page is asked for by its id, where the recorded request has null.
            found = recorded(**{**request, "url": re.sub("(%22cartId%22%3A)%22[^%]*%22", r"\1null", request["url"])})
            if found and found[0] == 200 and not self._matches():
                self._template = found[1], json.loads(found[2])["data"][key]
        if self._template is None:
            return None
        headers, cart = self._template
        if not self._matches():
            cart = self._filled(cart)
        return 200, headers, json.dumps({"data": {key: cart}}).encode("utf-8")

    def opened(self, request, found):
        return self._timed(request, self._page(found) or found)

    def _matches(self):
        """Whether the recorded cart holds just what the run's does, so that it can be sent as it is."""
        return self._template is not None and self._quantities == {
            line["product"]["offerId"]: line["quantity"] for line in self._template[1]["lineItems"]}

    def _page(self, found):
        """Learn a page's products, and answer it with PREFETCH off where it has the setting."""
        if found is None:
            return None
        status, headers, body = found
        if b'"offerId"' in body:
            data = DATA.search(body)
            self.learn(json.loads(data[2] if data else body))
        return (status, headers, body.replace(PREFETCH, PREFETCH.replace(b"true", b"false"))) \
            if PREFETCH in body else None

    def _update(self, items):
        """Set the quantities a request asks for; False, changing nothing, where the module docstring says it fails."""
        for item in items:
            if (item["offerId"] not in self._products or (item.get("additionalInfo") or {}).get("addOnServices")
                    or {item.get("fulfillmentPreference"), item.get("preferredItemLevelIntent")} - {None, "SHIPPING"}):
                return False
        quantities = {**self._quantities, **{item["offerId"]: item["quantity"] for item in items}}
        products = [self._products[offer] for offer, n in quantities.items() for _ in range(n)]
        ships = [product.seller_id for product in products if product.seller_type == "MARKETPLACE"]
        if any(product.shipping and ships.count(product.seller_id) > 1 for product in products):
            return False
        self._quantities = {offer: n for offer, n in quantities.items() if n}
        return True

    def _filled(self, cart):
        """cart with the run's items and sums in place of its own."""
        items = [(self._products[offer], n) for offer, n in self._quantities.items()]
        lines = {line["product"]["offerId"]: line for line in cart["lineItems"]}
        # affirm is the offer to pay in instalments, whose amount only Walmart knows.
        cart = {**cart, "lineItems": [_line(product, n, lines.get(product.offer, {})) for product, n in items],
                "affirm": None}
        if not items:
            return {**cart, "priceDetails": None, "basketSwitch": None, "checkoutableErrors": [],
                    "fulfillment": {**cart["fulfillment"], "fulfillmentItemGroups": []}}
        sums = _sums(items)
        shipment = _shipment(items, zoneinfo.ZoneInfo(cart["fulfillment"]["deliveryAddress"]["timezone"]),
                             charged=bool(sums["fees"] or sums["belowMinimumFee"]))
        return {**cart, "priceDetails": sums, "basketSwitch": _switch(items),
                "fulfillment": {**cart["fulfillment"], "fulfillmentItemGroups": [shipment]}}


def _money(value, unit=""):
    return {"value": round(value, 2), "displayValue": "${:,.2f}".format(value) + unit}


def _line(product, quantity, line):
    """The cart's line of a product, made over the recorded one where the recorded cart holds it."""
    each = " ea" if quantity > 1 else ""
    return {
        "refillPrescriptionDetails": None,  # left out, the page shows Add to cart in place of the quantity
        **line,
        "id": product.offer, "quantity": quantity, "quantityString": str(quantity),
        "priceInfo": {
            "priceDisplayCodes": {"showItemPrice": quantity > 1},
            "itemPrice": _money(product.price, " ea"),
            "linePrice": _money(product.price * quantity),
            "wasPrice": product.was and _money(product.was, each),
            "savedPrice": product.was and _money((product.was - product.price) * quantity)},
        "priceInfoDetails": {"shipPrice": _money(product.shipping) if product.shipping else None},
        "product": {"offerId": product.offer, "usItemId": product.item, "name": product.name,
                    "imageInfo": {"thumbnailUrl": product.image}, "badges": {"flags": product.flags},
                    **line.get("product", {})}}


def _sums(items):
    """The cart's totals before tax."""
    subtotal = sum(product.price * n for product, n in items)
    saved = sum((product.was - product.price) * n for product, n in items if product.was)
    walmarts = sum(product.price * n for product, n in items if product.seller_type != "MARKETPLACE")
    minimum_fee = MINIMUM_FEE if 0 < walmarts < MINIMUM else 0
    sellers_fee = sum(product.shipping for product, _ in items)
    count = sum(n for _, n in items)
    shipping = {"key": "SHIPPING_PRICE", "i18nLabel": "CXO_PD_SHIPPING"}
    sums = {
        "totalItemQuantity": count,  # the page counts on from it when a quantity changes
        "subTotal": {**_money(subtotal), "label": "Subtotal (%d item%s)" % (count, "" if count == 1 else "s")},
        "discounts": [] if sellers_fee or minimum_fee else [
            {**shipping, "displayValue": "Free", "i18nDisplayValue": "CXO_PD_FREE"}],
        "fees": [{**shipping, **_money(sellers_fee)}] if sellers_fee else [],
        "belowMinimumFee": {**_money(minimum_fee), "i18nLabel": "CXO_BM_SHIPPING_BELOW"} if minimum_fee else None,
        "minimumThreshold": {"value": MINIMUM, "displayValue": "$%d" % MINIMUM} if minimum_fee else None,
        "taxTotal": {"displayValue": "Calculated at checkout", "i18nLabel": "CXO_PD_TAXES"},
        "grandTotal": {**_money(subtotal + sellers_fee + minimum_fee), "i18nLabel": "CXO_PD_ESTIMATED_TOTAL"}}
    if saved:  # the page shows these two whenever they are there, even for $0.00
        sums["originalSubTotal"] = _money(subtotal + saved)
        sums["savedPriceSubTotal"] = {**_money(saved), "label": "Savings", "i18nLabel": "CXO_PD_SAVINGS"}
    return sums


def _switch(items):
    """The tiles of the cart's shipping, pickup and delivery options: how many of its items can go by each."""
    return {"collapsed": True, "switchOptions": [
        {"fulfillmentOption": kind, "selected": kind == "SHIPPING",
         "switchableQuantity": sum(n for product, n in items if kind in product.kinds)} for kind in KINDS]}


def _shipment(items, zone, charged):
    """The cart's shipping section: its products by the day they arrive in zone, then by seller."""
    days = {}  # when -> {a seller's id and type: its products}
    for product, _ in items:
        sellers = days.setdefault(product.arrives.astimezone(zone).isoformat(), {})
        sellers.setdefault(product.seller_id + product.seller_type, []).append(product)
    return {
        "__typename": "FCGroup", "defaultMode": "EXPANDED", "hasFulfillmentCharges": charged,
        "startDate": min(days), "endDate": max(days),
        "collapsedItemIds": [product.offer for product, _ in items],
        "priceDetails": {"subTotal": _money(sum(product.price * n for product, n in items))},
        "slaGroups": [{"deliveryDate": day, "sellerGroups": [
            {"id": key, "name": products[0].seller, "type": products[0].seller_type,
             "catalogSellerId": products[0].seller_number,
             "shipOptionGroup": [{"itemIds": [product.offer for product in products]}]}
            for key, products in sellers.items()]} for day, sellers in sorted(days.items())]}


class Store:
    def __init__(self, folder):
        self._cart, self._results = Cart(folder), Results(folder)
        self._pages = Items(folder, self._results.items)
        self._cart.learn(list(self._results.items.values()))

    def answer(self, request, recorded):
        found = recorded(**request)
        # At some addresses only the page's own check for bots was recorded, which is no page.
        if found and (found[0] != 204 or request["type"] != "Document"):
            return self._cart.answer(request, recorded)
        made = _onward(request) or self._results.answer(request) or self._pages.answer(request)
        return self._cart.opened(request, made) if made else self._cart.answer(request, recorded)


class StoreAndTarget:
    def __init__(self, folder):
        self._store, self._target = Store(folder), target.Visitor(folder)
        self._picker = Picker(folder, self._store)

    def answer(self, request, recorded):
        return (self._picker.answer(request, recorded) or self._store.answer(request, recorded)
                or self._target.answer(request, recorded))


def _onward(request):
    url = urllib.parse.urlsplit(request["url"])
    if url.hostname != "www.walmart.com" or request["type"] != "Document":
        return None
    asked = dict(urllib.parse.parse_qsl(url.query))
    category = re.match(r"/browse/(?:[^/]+/)*([a-z-]+)/[\d_]+$", url.path)
    if category:
        to = "https://www.walmart.com/search?" + urllib.parse.urlencode({"q": category[1].replace("-", " "), **asked})
    elif url.path == "/sp/track" and asked.get("rd", "").startswith("https://www.walmart.com/"):
        to = asked["rd"]
    elif url.path == "/search/":
        to = "https://www.walmart.com/search?" + url.query
    elif url.path == "/cart" and url.query:
        to = "https://www.walmart.com/cart"
    else:
        return None
    return 302, [{"name": "Location", "value": to}], b""
