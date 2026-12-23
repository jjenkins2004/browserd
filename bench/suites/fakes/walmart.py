"""Walmart's cart for replays: answers walmart.com's cart requests from what the run put in its cart, by editing the
carts the recordings hold. A guest's cart, whose every item goes by shipping, as Walmart sent the recorded one.

What it knows of a product is what the recorded pages the run opened say of it, so only a product one of them listed
with its arrival date and its price's details can be added: a search's results have both, a product page only the date.
The rest is left to the recordings, where it fails: a protection plan, saving for later, switching to pickup or
delivery, two products from a seller who charges for shipping (no page says what two cost), and checkout."""

import dataclasses
import datetime
import json
import re
import urllib.parse
import zoneinfo

from suites import fakes

# The cart operations of Walmart's API, and the key each one's answer holds the cart under.
OPERATIONS = {"MergeAndGetCart": "mergeAndGetCart", "getCart": "cart", "updateItems": "updateItems"}
KINDS = ("SHIPPING", "PICKUP", "DELIVERY")
# Dollars: what Walmart itself ships goes free from MINIMUM up, and for MINIMUM_FEE under it.
MINIMUM, MINIMUM_FEE = 35, 6.99
# With this setting on, the header's cart button first loads a script, and does nothing without it; a recording has the
# script only if its run clicked the button. With it off, the button opens the cart page.
PREFETCH = b'"enableCartParallelFetch":true'


@dataclasses.dataclass
class _Product:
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


def _product(shown):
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
    return _Product(
        offer=shown["offerId"], item=shown["usItemId"], name=shown["name"],
        image=shown["imageInfo"]["thumbnailUrl"].partition("?")[0],
        price=(price.get("currentPrice") or {}).get("price") or shown["price"],
        was=float(was.replace(",", "")) if was else None,
        seller="Walmart" if walmarts else shown["sellerName"], seller_id=shown["sellerId"],
        seller_number=int(shown.get("catalogSellerId") or 0),
        seller_type="WALMART" if walmarts else "MARKETPLACE" if shown["fulfillmentType"] == "MARKETPLACE" else "WFS",
        shipping=float(lines.get("SHIPPING", {}).get("PRICE", 0)),
        arrives=datetime.datetime.fromisoformat(shipped[0]["deliveryDate"]),
        kinds={"SHIPPING"} | {way["fulfillment"] for way in ways if way not in shipped},
        flags=(shown.get("badges") or {}).get("flags") or [])


def _product_id(url):
    found = re.match(r"https://www\.walmart\.com/ip/(?:[^/?]+/)?(\d+)", url)
    return found and found[1]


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
    """One run's cart, empty at first: replay.replaying's fake for a recording of walmart.com. Cart(folder) takes
    the task's recording folder, as every fake does, and reads only how long its product pages took: it learns the
    products from the pages the run opens. A run recorded there must have opened the cart page, or that page fails."""

    def __init__(self, folder):
        self._products = {}  # offer id -> _Product, as the last page that listed it showed it
        self._quantities = {}  # offer id -> how many are in the cart, in the order they were added
        self._template = None  # the recorded cart that answers are made from: its headers and the cart
        self._timed = fakes.page_timer(fakes.entries(folder), _product_id)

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
            data = re.search(rb'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
            products = map(_product, _listed(json.loads(data[1] if data else body)))
            self._products.update({product.offer: product for product in products if product})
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
