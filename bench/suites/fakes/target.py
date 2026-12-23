"""Target for a replayed run, as fakes for bench/replay.py's replaying(): Visitor for a task that only looks, Cart for
one that fills a cart. Cart keeps what the run adds and answers with the recorded cart edited to match. A line is for
pickup or shipping. The total leaves out the shipping fee, which no recording shows. Same-day delivery needs a script no
recording holds, so a page can't ask for it. Requests to check out are left to the recording, which has no answer, so
they fail.
"""

import copy
import datetime
import json
import re
import urllib.parse
import uuid

from suites import fakes

API = "/web_checkouts/v1/"
SHOWN = ("redsky.target.com", "cdui-orchestrations.target.com", "sapphire-api.target.com")


class Visitor:
    def __init__(self, folder):
        self.recorded = [entry for entry in fakes.entries(folder) if entry["status"] == 200 and entry.get("body")]
        self.known = fakes.known_urls(self.recorded, _loose)
        self.timed = fakes.page_timer(self.recorded, _product_id)
        pages = (fakes.body(folder, entry).decode("utf-8") for entry in self.recorded if _is_page(entry))
        # Those of the first recorded page that names any, for a page that names none, as the cart page.
        self.cookies = next(filter(None, map(_cookies, pages)), None)

    def answer(self, request, recorded):
        if _is_page(request):
            return self.timed(request, self._page(recorded(**request)))
        # An exact match is left to the recording, which holds it for its own URL's time, not its path's.
        if urllib.parse.urlsplit(request["url"]).hostname in SHOWN and recorded(**request) is None:
            return self._shown(request, recorded)
        return None

    def _page(self, answer):
        """A recorded page, made to set by script the cookies Target's server set with it: without them its scripts ask
        for another visitor's and ZIP code's data, which was never recorded, and searches show nothing."""
        if answer is None or not answer[2]:
            return answer
        status, headers, page = answer
        script = (f"for (const pair of {json.dumps(_cookies(page.decode('utf-8')) or self.cookies)}) "
                  "document.cookie = pair + '; domain=.target.com; path=/; secure'")
        return status, headers, fakes.seeded(page, script)

    def _shown(self, request, recorded):
        return recorded(**{**request, "url": self.known.get(_loose(request["url"]), request["url"])})


class Cart(Visitor):
    """One run's cart, empty at first. Cart(folder) takes the task's recording folder, a Path. A run recorded there must
    have opened the cart page with products in it, all for pickup: the first such cart is the template for this one's.
    The products the recorded searches show in stock for pickup or shipping can be added; any other fails."""

    def __init__(self, folder):
        super().__init__(folder)
        self.lines = []  # in the order they were added, as Target lists them
        self.changes = 0  # changes asked for so far, which number the lines and date the cart
        self.template = {}
        self.products = {}  # tcin (Target's product id) -> the product, as the searches give it
        for entry in self.recorded:
            method, path = entry["method"], urllib.parse.urlsplit(entry["url"]).path
            if (method, path) == ("OPTIONS", API + "cart_items"):
                self.preflight = entry["headers"]
            elif (method, path) == ("PUT", API + "cart") and not self.template:
                cart = json.loads(fakes.body(folder, entry))
                if {line["fulfillment"]["type"] for line in cart.get("cart_items", [])} == {"PICKUP"}:
                    self.template, self.headers = cart, entry["headers"]
            elif "/pages/slp" in path:
                self._learn(json.loads(fakes.body(folder, entry)))

    def answer(self, request, recorded):
        url = urllib.parse.urlsplit(request["url"])
        if url.hostname == "carts.target.com":
            return self._cart_answer(request, url.path.removeprefix(API))
        return super().answer(request, recorded)

    def _learn(self, value):
        """Keep each product in value, part of a search's answer, that can be added. A result shown as a choice of sizes
        holds the size its button adds, and a parent for them all, which can't be; a recommendation, only the parent."""
        if isinstance(value, dict):
            # A search's answer lists its results twice, once without the handling a cart line needs.
            if "fulfillment" in value and "current_retail" in value.get("price", {}) and "handling" in value["item"]:
                self.products.setdefault(value["tcin"], value)
            value = list(value.values())
        if isinstance(value, list):
            for item in value:
                self._learn(item)

    def _shown(self, request, recorded):
        """For the "Choose options" panel of a product whose panel no recorded run opened, the product as the searches
        give it."""
        if found := super()._shown(request, recorded):
            return found
        url = urllib.parse.urlsplit(request["url"])
        product = self.products.get(dict(urllib.parse.parse_qsl(url.query)).get("tcin"))
        if product is None or not url.path.endswith(("/product_v1", "/product_fulfillment_v1")):
            return None
        # As a product with no other sizes (SA, stand alone): the panel would wait forever for the others' data.
        product = {**product, "item": {**product["item"], "relationship_type_code": "SA"}}
        product.pop("parent", None)
        return 200, self.headers, json.dumps({"data": {"product": product}}).encode()

    def _cart_answer(self, request, path):
        name, _, line_id = path.partition("/")
        if name not in ("cart", "lite_carts", "cart_items"):
            return None
        if request["method"] == "OPTIONS":
            return 200, self.preflight, b"OK"
        if name != "cart_items":
            return self._cart() if self.lines else (204, self.headers, b"")
        self.changes += 1
        if request["method"] == "POST":
            line = self._add(json.loads(request["post"]))
            if line is None:
                return None
            return 201, self.headers, json.dumps({**line, "total_cart_item_quantity": self._quantity()}).encode()
        line = next((line for line in self.lines if line["cart_item_id"] == line_id), None)
        if line is None:  # removed since, in another tab
            return None
        if request["method"] == "DELETE":
            self.lines.remove(line)
            return self._cart()
        asked = json.loads(request["post"])
        if "fulfillment" in asked and not _send(line, asked["fulfillment"]):
            return None
        _count(line, asked.get("quantity", line["quantity"]))
        return self._cart()

    def _add(self, asked):
        """The line that holds the product asked for, or None if it can't be added."""
        tcin, quantity = asked["cart_item"]["tcin"], asked["cart_item"]["quantity"]
        # The page names no fulfillment for a product that is only shipped.
        fulfillment = asked.get("fulfillment", {"ship_method": "STANDARD"})
        for line in self.lines:
            if (line["tcin"], line["fulfillment"]["ship_method"]) == (tcin, fulfillment["ship_method"]):
                _count(line, line["quantity"] + quantity)
                return line
        if tcin not in self.products:
            return None
        line = _line(self.template["cart_items"][0], self.products[tcin])
        if not _send(line, fulfillment):
            return None
        line["cart_item_id"] = str(uuid.UUID(int=self.changes))
        _count(line, quantity)
        self.lines.append(line)
        return line

    def _quantity(self):
        return sum(line["quantity"] for line in self.lines)

    def _cart(self):
        cart = copy.deepcopy(self.template)
        summary = cart["summary"]
        quantity = self._quantity()
        products = round(sum(line["item_summary"]["total_product"] for line in self.lines), 2)
        kinds = {line["fulfillment"]["type"] for line in self.lines}
        if "PICKUP" not in kinds:  # the bag fee is the store's
            summary["delivery_charges"]["categories"] = []
            summary.update(total_bag_fee=0.0, total_surcharge_fee=0.0, surcharges=[])
        total = round(products + summary["total_bag_fee"], 2)
        summary.update(
            items_quantity=quantity, total_product_amount=products, eligible_snap_total=products,
            eligible_snap_balance=products, snap_total=products, max_eligible_amount_for_non_primary_tender=products,
            grand_total=total, balance_due=total, total_authorization_amount=total,
            red_card_banner={"order_total": f"{products:.2f}", "discounted_order_total": f"{products * 0.95:.2f}"})
        cart["indicators"].update(has_store_pickup_item="PICKUP" in kinds, has_shipping_required_item="SHIP" in kinds)
        # The page goes back to an earlier cart's groups and counts unless updated_at moves with each change.
        updated = datetime.datetime.fromisoformat(cart["updated_at"]) + datetime.timedelta(seconds=self.changes)
        cart["updated_at"] = updated.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        cart["cart_items"] = [{**line, "total_cart_item_quantity": quantity, "updated_at": cart["updated_at"]}
                              for line in self.lines]
        return 200, self.headers, json.dumps(cart).encode()


def _is_page(entry):
    return entry["type"] == "Document" and urllib.parse.urlsplit(entry["url"]).hostname == "www.target.com"


def _product_id(url):
    found = re.match(r"https://www\.target\.com/p/[^?]*-/(A-\d+)", url)
    return found and found[1]


def _loose(url):
    """url without the page it is called from and the visitor's id, so that a call finds the answer recorded for
    others."""
    parts = urllib.parse.urlsplit(url)
    pairs = [pair for pair in urllib.parse.parse_qsl(parts.query) if pair[0] not in ("page", "visitor_id")]
    return parts._replace(query=urllib.parse.urlencode(pairs)).geturl()


def _cookies(text):
    """The cookies, as name=value pairs, that say who and where the visitor of a recorded page is; None if the page
    doesn't name them."""
    names = re.search(r'"cookies":(?=\{)', text)
    place = re.search(r'\\"location\\":(\{.*?\})', text)
    if not names or not place:
        return None
    cookies = json.JSONDecoder().raw_decode(text, names.end())[0]
    where = json.loads(place[1].replace('\\"', '"'))
    cookies["GuestLocation"] = "|".join(where[key] for key in ("zipCode", "latitude", "longitude", "state", "country"))
    return [f"{name}={cookies[name]}" for name in ("visitorId", "idToken", "GuestLocation") if name in cookies]


def _line(template, product):
    """A cart line for product, made from template, another product's."""
    line = copy.deepcopy(template)
    item, price, offered = product["item"], product["price"], product["fulfillment"]
    pickup = offered["store_options"][0]["order_pickup"]
    line.update(
        tcin=product["tcin"], dpci=item["dpci"], handling=item["handling"], unit_price=price["current_retail"],
        current_price=price["current_retail"], list_price=price["reg_retail"],
        eyebrow="S" if price["formatted_current_price_type"] == "sale" else "R")  # on sale, regular
    line.pop("max_price", None)
    if "formatted_max_item_price" in price:  # sold by weight: charged as the heaviest piece until it is weighed
        line["max_price"] = line["current_price"] = float(price["formatted_max_item_price"].strip("$"))
    line["item_attributes"].update(
        description=item["product_description"]["title"], max_purchase_quantity=item["fulfillment"]["purchase_limit"],
        image_path=item["enrichment"]["image_info"]["primary_image"]["url"])
    line["item_indicators"]["is_store_pickup_eligible"] = pickup["availability_status"] == "IN_STOCK"
    stock = {"CURBSIDE": pickup, "STORE_PICKUP": pickup, "SCHEDULED_DELIVERY": offered["scheduled_delivery"]}
    ways = [way for way in line["fulfillment"]["available_ship_methods"]
            if way["ship_method"] in stock and stock[way["ship_method"]]["availability_status"] == "IN_STOCK"]
    for service in offered["shipping_options"]["services"]:
        ways.append({
            "type": "SHIP", "ship_method": service["shipping_method_id"], "base": service["is_base_shipping_method"],
            "ship_method_short_description": service["shipping_method_short_description"],
            "estimated_arrival_start_date": service["min_delivery_date"],
            "estimated_arrival_end_date": service["max_delivery_date"], "order_cutoff": service["cutoff"]})
    line["fulfillment"]["available_ship_methods"] = ways
    return line


def _send(line, asked):
    """Set the way line gets to the shopper to the one asked for; False, changing nothing, if its product isn't offered
    that way, or not at the store asked for."""
    fulfillment = line["fulfillment"]
    ways = fulfillment["available_ship_methods"]
    chosen = next((way for way in ways if way["ship_method"] == asked["ship_method"]), None)
    store = asked.get("location_id")  # a number, where the cart has text; none for shipping
    if chosen is None or store and str(store) != chosen.get("location_id"):
        return False
    for way in ways:
        way["selected"] = way is chosen
    line["fulfillment"] = {"price": fulfillment["price"], **chosen, "available_ship_methods": ways}
    return True


def _count(line, quantity):
    line["quantity"] = quantity
    total = round(line["current_price"] * quantity, 2)
    line["item_summary"].update(
        price=line["unit_price"], total_product=total, personalized_price=total,
        total_list_price=round(line["list_price"] * quantity, 2))
