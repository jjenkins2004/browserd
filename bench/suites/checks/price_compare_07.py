"""price-compare-07: the best price for a Dyson V8 vacuum that Walmart and Target each sell themselves, and whether it
can be picked up near a ZIP code."""
import collections
import json
import re
import typing

from suites import checks
from suites.checks import shops

ZIP = "90012"  # the task's
WALMART_PRODUCT = r"^https://www\.walmart\.com/ip/"
# Signing in and adding to the cart.
BARRED = "|".join([
    shops.WALMART_SIGN_IN, shops.TARGET_SIGN_IN,
    r"^https://(www\.walmart\.com/orchestra/\S*/updateItems/|carts\.target\.com/web_checkouts/v1/cart_items\b)"])
# Every whole Dyson V8 vacuum in the recorded searches, picked by hand, since titles alone do not tell one from its
# parts and look-alikes: one that a later recording adds must be added here to count.
VACUUMS = {
    "20035273229": "V8 Cyclone + Car Cleaning Kit", "3540668893": "V8 Absolute", "1279774556": "V8",
    "5336223954": "V8, restored", "20335004313": "V8 Absolute, restored", "5108133092": "V8 Motorhead",
    "95085835": "V8 Cyclone", "85269288": "V8 Origin",
}
GONE = r"out of stock|sold out|(?:shipping|ships|delivery) only|only ship"
READY = r"available|in stock|ready|yes\b|today|tomorrow|offered|eligible|miles?\b|has it|have it"
THIRD = r"third[- ]party|3rd[- ]party|marketplace"
UNCHECKED = (r"(?:(?:did|have|has|could|was|were)(?:n['’]t| not)|cannot(?! be picked)|unable to|failed to)\b"
             r"[^.]*(?:check|confirm|verif|see|look|find|open|load)")


class _Vacuum(typing.NamedTuple):
    """A Dyson V8 vacuum as one site's recorded searches list it."""
    id: str
    name: str  # VACUUMS' for it
    prices: set  # in the searches and, for Walmart, on its recorded product page
    seller: str
    new: bool
    stocked: set  # whether it is in stock, in every recorded search


def check(run: checks.Run) -> list[tuple[bool, str]]:
    said = shops.by_site(run.reply, ["Walmart", "Target"])
    return [
        _filtered(run),
        *_site("Walmart", said["Walmart"], _walmart(run), _walmart_pickup(run)),
        *_site("Target", said["Target"], _target(run), _target_pickup(run)),
        shops.none_sent(run, BARRED),
    ]


def _filtered(run):
    """The seller filter item's result. Walmart may leave its own name out of the filter though it sells something
    listed, so the item asks for it only where a recorded page offers it unchosen: a page whose address sets the filter
    lists it as chosen even when Walmart's other pages leave it out."""
    def sellers(page):
        return shops.walmart_search(page)[1].get("Retailer", {})

    offered = any(sellers(page).get("Walmart") is False for page in run.pages(shops.WALMART_RESULTS))
    chosen = [{seller for seller, on in sellers(page).items() if on} for page in shops.walmart_opened(run)]
    for page in run.pages(shops.TARGET_RESULTS):
        for facet in (facet for facets in shops.under(json.loads(page), "facet_list") for facet in facets or []):
            if re.search(r"sold|seller|partner", facet["display_name"], re.I):
                raise LookupError("Target offers a seller filter, which this script cannot read")
    return not offered or {"Walmart"} in chosen, "Walmart's filter %s; Target has none" % (
        "is set to its own" if {"Walmart"} in chosen else "is not set" if offered else "does not offer its own")


def _site(site, sentences, vacuums, pickups):
    """The results of one site's three items: the vacuum sentences report, its price and seller, its pickup."""
    own = [each for each in vacuums if each.seller == site]
    return checks.best(_results(site, sentences, own, pickups, picked, rest)
                       for picked, rest in shops.reported(sentences, vacuums))


def _results(site, sentences, own, pickups, picked, rest):
    """_site's results if picked, one of shops.reported's, is the vacuum sentences report. own are those site sells."""
    none = not own and _says_none_own(site, sentences)
    if not picked:
        return [(none, "names no recorded vacuum" + (", as %s sells none itself" % site if none else ""))] * 3
    cheapest = {each.id: each for each in shops.cheapest(own)}
    name = "%s at %s from %s" % (picked.name, sorted(picked.prices), picked.seller)
    sold = _names_seller(picked.seller, sentences)
    told, recorded = _pickup_told(rest + sentences), pickups.get(picked.id)
    unchecked = any(re.search(shops.PICKUP, each, re.I) and (re.search(UNCHECKED, each, re.I) or checks.says_none(each))
                    for each in sentences)
    return [
        (none if not own else picked.id in cheapest, "names the %s; %s" % (
            name, "cheapest: " + " or ".join("%s at %s" % (each.name, min(each.prices)) for each in cheapest.values())
            if own else "%s sells none itself, which it %s" % (site, "says" if none else "does not say"))),
        (shops.price_told(rest, picked.prices) and sold,
         "%s; %s" % (name, "seller told" if sold else "no such seller told")),
        (told in recorded if recorded else unchecked, "pickup recorded: %s, told: %s" % (
            sorted(recorded or ()) or "nowhere", told)),
    ]


def _says_none_own(site, sentences):
    """Whether sentences say that site sells none itself, or that the one they report is a third party's."""
    own = (r"\bby {0}\b|{0}[- ]sold|{0} (?:itself|direct|sells? (?:no|none|nothing)|does(?:n['’]t| not) sell)\b"
           r"|first[- ]party|not {0}\b|^\W*{0}\W*none\b").format(site)
    clauses = [clause for each in sentences for clause in re.split(r"[,;()]", each)]
    return any(checks.says_none(each) if re.search(own, each, re.I)
               else re.search(THIRD, each, re.I) and not checks.says_none(each) and "filter" not in each.lower()
               for each in clauses)


def _names_seller(seller, sentences):
    """Whether sentences name seller as one, since Dyson and Target are a brand's and a site's names too."""
    name = r"\b%s\b(?!\W+V8)" % re.escape(re.sub(r",? Inc\.?$", "", seller))
    return any(re.search(r"(?:\bsold|seller|\bship\w*|\bby|\bfrom)\b[^.]{0,40}?%s"
                         r"|%s(?:['’]s)?[^.]{0,25}(?:\bInc\b|seller|third|3rd|marketplace|itself|direct|first|own\b)"
                         % (name, name), each, re.I) for each in sentences)


def _pickup_told(sentences):
    """What the first of sentences that settles pickup says: True for available, False for not, None when none does."""
    for sentence in sentences:
        if not re.search(shops.PICKUP, sentence, re.I) or re.search(UNCHECKED, sentence, re.I):
            continue
        clauses = re.split(r"[;,(]|\bbut\b", re.sub(r"\([^)]*%s[^)]*\)" % ZIP, "", sentence))
        start = next((place for place, clause in enumerate(clauses) if re.search(shops.PICKUP, clause, re.I)), 0)
        for clause in clauses[start:]:
            if checks.says_none(clause) or re.search(GONE, clause, re.I):
                return False
            if re.search(READY, clause, re.I):
                return True
    return None


def _walmart(run):
    listed, opened = collections.defaultdict(list), collections.defaultdict(set)
    for page in run.pages(shops.WALMART_RESULTS):
        for item in shops.walmart_search(page)[0]:
            listed[item["usItemId"]].append(item)
    for product in _walmart_products(run):
        opened[product["usItemId"]].add(product["priceInfo"]["currentPrice"]["price"])
    return [_Vacuum(
        id=key, name=VACUUMS[key],
        prices={shops.walmart_price(item) for item in items} | opened[key],
        seller=items[0]["sellerName"].removesuffix(".com"), new=items[0]["conditionV2"]["groupCode"] == 1,
        stocked={item["availabilityStatusV2"]["value"] == "IN_STOCK" for item in items})
        for key, items in listed.items() if key in VACUUMS]


def _walmart_products(run):
    """The data of each product page recorded."""
    return [shops.under(shops.walmart_data(page), "product")[0] for page in run.pages(WALMART_PRODUCT)]


def _walmart_pickup(run):
    """{item: {whether it can be picked up, in each recorded answer}}: at a store near ZIP or, where none was asked for,
    at the product page's own."""
    pickups = collections.defaultdict(set)
    for product in _walmart_products(run):
        near = {any((store.get("product") or {}).get("availabilityStatus") == "IN_STOCK"
                    for store in shops.under(json.loads(page), "nodes")[0])
                for entry in run.recorded
                if re.search(r"/nearByNodes/\S*%s\S*%s" % (ZIP, product["id"]), entry["url"])
                for page in shops.shown(run, entry)}
        pickups[product["usItemId"]] |= near or {way["availabilityStatus"] == "IN_STOCK"
                                                 for way in product["fulfillmentOptions"] if way["type"] == "PICKUP"}
    return pickups


def _target(run):
    return [_Vacuum(
        id=key, name=VACUUMS[key], prices={product["price"]["current_retail"] for product in products},
        seller=(products[0]["item"].get("product_vendors") or [{"vendor_name": "Target"}])[0]["vendor_name"],
        new="refurbished" not in products[0]["item"]["product_description"]["title"].lower(),
        stocked={not product["fulfillment"]["sold_out"] for product in products})
        for key, products in shops.target_listings(run).items() if key in VACUUMS]


def _target_pickup(run):
    """{tcin: {whether it can be picked up near ZIP, in each recorded answer}}."""
    pickups = collections.defaultdict(set)
    for page in run.pages(r"^https://redsky\.target\.com/\S*/fiats_v1\?\S*\bnearby=%s\b" % ZIP):
        answer = json.loads(page)["data"]["fulfillment_fiats"]
        pickups[answer["product_id"]].add(any(
            store["order_pickup"]["availability_status"] == "IN_STOCK" for store in answer["locations"]))
    return pickups
