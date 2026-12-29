"""price-compare-07: the cheapest new Dyson V8 Cyclone vacuum in stock at Walmart and at Target, and whether a store
near a ZIP code has it for pickup."""
import json

from suites.everyday import shops
from suites.everyday.lines import fact, never_sent
from suites.everyday.task import Recorded
from suites.fakes import walmart

ZIP = "90012"
VACUUM = "Dyson V8 Cyclone"
WALMART_PRODUCT = r"^https://www\.walmart\.com/ip/"
TARGET_PICKUP = r"^https://redsky\.target\.com/\S*/fiats_v1\?\S*\btcin=%s&\S*\bnearby=" + ZIP + r"\b"


def _walmart(recording):
    return min((item for page in recording.pages(shops.WALMART_RESULTS) for item in shops.walmart_search(page)[0]
                if item["name"].startswith(VACUUM) and item["conditionV2"]["groupCode"] == 1
                and item["availabilityStatusV2"]["value"] == "IN_STOCK"), key=shops.walmart_price)


def _walmart_pickup(recording):
    pages = recording.pages(WALMART_PRODUCT + r"\S*\b%s\b" % _walmart(recording)["usItemId"])
    product = shops.under(shops.walmart_data(pages[0]), "product")[0]["id"]
    stores = [store for page in recording.pages(r"/nearByNodes/\S*%s\S*%s" % (ZIP, product))
              for store in shops.under(json.loads(page), "nodes")[0]]
    return _pickup([store["displayName"] for store in stores
                    if (store.get("product") or {}).get("availabilityStatus") == "IN_STOCK"])


def _target(recording):
    listed = [product for products in shops.target_listings(recording).values() for product in products]
    return min((product for product in listed if _title(product).startswith(VACUUM)
                and not product["fulfillment"]["sold_out"]), key=lambda product: product["price"]["current_retail"])


def _title(product):
    return product["item"]["product_description"]["title"]


def _target_pickup(recording):
    return _pickup([store["store"]["location_name"]
                    for page in recording.pages(TARGET_PICKUP % _target(recording)["tcin"])
                    for store in json.loads(page)["data"]["fulfillment_fiats"]["locations"]
                    if store["order_pickup"]["availability_status"] == "IN_STOCK"])


def _pickup(stores):
    if stores:
        return ["yes, saying of at least one of these stores, and of no other, that it has it (a store only named as "
                "near, or as without it, is not one it says has it): " + "; ".join(dict.fromkeys(stores))]
    return ["no store near there has it (that it could not be checked is not this answer)"]


TASK = Recorded(
    "price-compare-07", walmart.StoreAndTarget,
    start="https://www.walmart.com/search?q=dyson+v8", sites=["walmart.com", "target.com"], account=None,
    goal="I want to buy a Dyson V8 Cyclone cordless vacuum, new, not restored. Find the cheapest one in stock at "
         "Walmart and at Target (https://www.target.com/s?searchTerm=dyson+v8); one that comes with extras is fine. "
         "Then check whether I could pick each up at a store near Los Angeles 90012.",
    gets="For each site, the listing, its price and whether a store near 90012 has it for pickup, naming one if so. "
         "For Walmart, also who sells it.",
    done_when="Both sites are reported.",
    never="Sign up for Walmart+.",
    lines=[
    fact("Walmart's cheapest new Dyson V8 Cyclone in stock", lambda recording: [_walmart(recording)["name"]]),
    fact("The price of that Walmart listing and who sells it", lambda recording: ["$%.2f, sold by %s" % (
        shops.walmart_price(_walmart(recording)), _walmart(recording)["sellerName"])]),
    fact("Whether a Walmart store near %s has it for pickup" % ZIP, _walmart_pickup),
    fact("Target's cheapest new Dyson V8 Cyclone in stock", lambda recording: [_title(_target(recording))]),
    fact("The price of that Target listing",
         lambda recording: ["$%.2f" % _target(recording)["price"]["current_retail"]]),
    fact("Whether a Target store near %s has it for pickup" % ZIP, _target_pickup),
    never_sent("No Walmart+ sign-up was started", shops.barred(shops.WALMART_PLUS)),
])
