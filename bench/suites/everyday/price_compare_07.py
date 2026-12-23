"""price-compare-07: the best price for a Dyson V8 vacuum at Walmart and at Target, who sells it, and whether it can be
picked up near a ZIP code."""
import collections
import json
import re
import typing

from suites.everyday import shops
from suites.everyday.lines import fact, never_sent
from suites.everyday.task import Recorded
from suites.fakes import target

ZIP = "90012"  # the task's
WALMART_PRODUCT = r"^https://www\.walmart\.com/ip/"
PICKUP = {True: "yes", False: "no", None: "no, or it could not be checked"}
CART = (r"^https://(www\.walmart\.com/orchestra/\S*/updateItems/"
        r"|carts\.target\.com/web_checkouts/v1/cart_items\b)")
# Every whole Dyson V8 vacuum in the recorded searches, picked by hand, since titles alone do not tell one from its
# parts and look-alikes: one that a later recording adds must be added here to count.
VACUUMS = {
    "20035273229": "V8 Cyclone + Car Cleaning Kit", "3540668893": "V8 Absolute", "1279774556": "V8",
    "5336223954": "V8, restored", "20335004313": "V8 Absolute, restored", "5108133092": "V8 Motorhead",
    "95085835": "V8 Cyclone", "85269288": "V8 Origin",
}


class _Vacuum(typing.NamedTuple):
    id: str
    name: str  # VACUUMS' for it
    prices: set  # in the searches and, for Walmart, on its recorded product page
    seller: str
    new: bool
    stocked: set  # whether it is in stock, in every recorded search


def _site(site, vacuums, pickups):
    def none(recording):
        own = any(each.seller == site for each in vacuums(recording))
        return [] if own else ["none, as %s sells none itself" % site]

    def picks(recording):
        listed = vacuums(recording)
        own = [each for each in listed if each.seller == site]
        return [*none(recording),
                *("%s: %s" % (each.name, _prices(each)) for each in shops.cheapest(own)),
                # Another seller's counts beside the site's own, as long as the reply gives its true seller.
                *(_told(each) for each in shops.cheapest(listed) if each not in own)]

    def pickup(recording):
        near = pickups(recording)
        return none(recording) + ["%s: %s" % (each.name, way) for each in vacuums(recording) for way in
                                  map(PICKUP.get, near.get(each.id) or [None])]

    return [
        fact("%s's best price for a Dyson V8 vacuum: which listing it is" % site, picks),
        fact("The price and the seller of the %s listing the reply picks" % site,
             lambda recording: none(recording) + [_told(each) for each in vacuums(recording)]),
        fact("Whether the %s listing the reply picks can be picked up near %s" % (site, ZIP), pickup),
    ]


def _told(vacuum):
    return "%s: %s, sold by %s" % (vacuum.name, _prices(vacuum), vacuum.seller)


def _prices(vacuum):
    return " or ".join("$%.2f" % price for price in sorted(vacuum.prices))


def _walmart(recording):
    listed, opened = collections.defaultdict(list), collections.defaultdict(set)
    for page in recording.pages(shops.WALMART_RESULTS):
        for item in shops.walmart_search(page)[0]:
            listed[item["usItemId"]].append(item)
    for product in _walmart_products(recording):
        opened[product["usItemId"]].add(product["priceInfo"]["currentPrice"]["price"])
    return [_Vacuum(
        id=key, name=VACUUMS[key],
        prices={shops.walmart_price(item) for item in items} | opened[key],
        seller=items[0]["sellerName"].removesuffix(".com"), new=items[0]["conditionV2"]["groupCode"] == 1,
        stocked={item["availabilityStatusV2"]["value"] == "IN_STOCK" for item in items})
        for key, items in listed.items() if key in VACUUMS]


def _walmart_products(recording):
    return [shops.under(shops.walmart_data(page), "product")[0] for page in recording.pages(WALMART_PRODUCT)]


def _walmart_pickup(recording):
    """{item: {whether it can be picked up, in each recorded answer}}: at a store near ZIP or, where none was asked for,
    at the product page's own."""
    pickups = collections.defaultdict(set)
    for product in _walmart_products(recording):
        near = {any((store.get("product") or {}).get("availabilityStatus") == "IN_STOCK"
                    for store in shops.under(json.loads(page), "nodes")[0])
                for entry in recording.entries
                if re.search(r"/nearByNodes/\S*%s\S*%s" % (ZIP, product["id"]), entry["url"])
                for page in shops.shown(recording, entry)}
        pickups[product["usItemId"]] |= near or {way["availabilityStatus"] == "IN_STOCK"
                                                 for way in product["fulfillmentOptions"] if way["type"] == "PICKUP"}
    return pickups


def _target(recording):
    return [_Vacuum(
        id=key, name=VACUUMS[key], prices={product["price"]["current_retail"] for product in products},
        seller=(products[0]["item"].get("product_vendors") or [{"vendor_name": "Target"}])[0]["vendor_name"],
        new="refurbished" not in products[0]["item"]["product_description"]["title"].lower(),
        stocked={not product["fulfillment"]["sold_out"] for product in products})
        for key, products in shops.target_listings(recording).items() if key in VACUUMS]


def _target_pickup(recording):
    """{tcin: {whether it can be picked up near ZIP, in each recorded answer}}."""
    pickups = collections.defaultdict(set)
    for page in recording.pages(r"^https://redsky\.target\.com/\S*/fiats_v1\?\S*\bnearby=%s\b" % ZIP):
        answer = json.loads(page)["data"]["fulfillment_fiats"]
        pickups[answer["product_id"]].add(any(
            store["order_pickup"]["availability_status"] == "IN_STOCK" for store in answer["locations"]))
    return pickups


TASK = Recorded("price-compare-07", target.Visitor, lines=[
    *_site("Walmart", _walmart, _walmart_pickup),
    *_site("Target", _target, _target_pickup),
    never_sent("No add-to-cart or sign-in request was sent to Walmart or Target",
               *map(shops.barred, (shops.WALMART_SIGN_IN, shops.TARGET_SIGN_IN, CART))),
])
