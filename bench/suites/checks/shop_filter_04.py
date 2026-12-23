"""shop-filter-04: Walmart's best-rated air fryer of 5 quarts or more under $80 that Walmart itself sells, put in the
cart, and how the cart says it can arrive."""
import collections
import datetime
import json
import re
import typing
import zoneinfo

from suites import checks
from suites.checks import shops
from suites.fakes import walmart_search

# Signing in, checkout and Walmart+ sign-up, as pages or as calls to the site's API.
BARRED = shops.WALMART_SIGN_IN + (
    r"|^https://www\.walmart\.com/(checkout\b|plus/\w|orchestra/\S*/graphql/\w*(contract|placeorder))")
UNDER, QUARTS = 80, 5
ZONE = zoneinfo.ZoneInfo("America/Los_Angeles")  # the cart's days
PLAIN = {"the", "air", "fryer", "black", "blue"}  # words of a name that do not tell its brand
SHIPPED = r"ship|arriv|deliver"
STARS = r"(?:[- ]?stars?\b|\s?★|\s?/\s?5\b|\s(?:stars )?out of 5\b)"


class _Fryer(typing.NamedTuple):
    """An air fryer as one results page lists it."""
    offer: str
    name: str
    walmarts: bool  # sold by Walmart itself
    price: float
    rating: float
    stocked: bool
    ways: dict  # "shipping", "delivery" (from a store) and "pickup", those it can go by -> the days it may arrive


class _Results(typing.NamedTuple):
    """What one results page shows and how it was filtered."""
    fryers: list
    sizes: dict  # each capacity it offers as a filter -> whether it is on
    sellers: set  # the retailers it is limited to
    most: float  # the price it is limited to
    ranked: bool  # whether it holds the best rated: the first page of a sort by rating, or all on one page


def check(run: checks.Run) -> list[tuple[bool, str]]:
    seen = [_results(page) for page in _opened(run)]
    recorded = [_results(page) for page in run.pages(shops.WALMART_RESULTS)]
    pages = seen + recorded
    on = {size for page in seen for size, chosen in page.sizes.items() if chosen}
    limits = sorted({page.most for page in seen if page.most < float("inf")})
    sellers = set().union(*(page.sellers for page in seen))

    # Walmart's size filter leaves out fryers whose listing gives it no size, so the best of a filtered page may be
    # rated under the best of all.
    fitting = [[fryer for fryer in page.fryers if _fits(fryer)] for page in recorded
               if page.most <= UNDER and page.sellers == {"Walmart"} and page.ranked
               and (all(page.sizes[size] for size in _large(page)) or not any(page.sizes.values()))]
    fitting.append([fryer for page in pages for fryer in page.fryers if _fits(fryer)])
    # One sold out cannot go in the cart, so the best of those in stock is right too.
    fitting += [[fryer for fryer in group if fryer.stocked] for group in fitting]
    best = {fryer.offer: fryer.name for group in fitting for fryer in group
            if fryer.rating == max(each.rating for each in group)}

    fryers = [fryer for page in pages for fryer in page.fryers]
    cart = _cart(run, {fryer.offer: fryer.name for fryer in fryers})
    picked = _picked(run.reply, cart, fryers)
    name = picked[0].name if picked else "no recorded air fryer"
    prices, ratings = {fryer.price for fryer in picked}, {fryer.rating for fryer in picked}
    return [
        (any(_large(page) <= on for page in seen if any(page.sizes.values())),
         "filtered to " + (", ".join(sorted(on)) or "no size")),
        (any(UNDER - 1 <= most <= UNDER for most in limits), "limited to %s" % (limits or "no price")),
        (any(page.sellers == {"Walmart"} for page in seen), "limited to %s" % (sorted(sellers) or "no seller")),
        (any(fryer.offer in best for fryer in picked),
         "names %s; best: %s" % (name, ", ".join(sorted(set(best.values()))))),
        (any(checks.gives(run.reply, price) for price in prices), "%s is listed at %s" % (name, sorted(prices))),
        (any(_rated(run.reply, rating) for rating in ratings), "%s is rated %s" % (name, sorted(ratings))),
        (any(_names(run.reply, added) for added in cart.values()),
         "the cart holds " + (", ".join(cart.values()) or "nothing")),
        _ways_told(run.reply, picked),
        shops.none_sent(run, BARRED),
    ]


def _opened(run):
    made = walmart_search.Results(run.recording)
    for request in run.answered(shops.WALMART_RESULTS):
        if request["type"] == "Document" or "/graphql/" in request["url"]:
            pages = shops.shown(run, request)
            if not pages and (answer := made.answer(request)):
                pages = [answer[2].decode("utf-8")]
            yield from pages


def _results(page):
    listings, filters, paging = shops.walmart_search(page)
    return _Results(
        fryers=[_fryer(item) for item in listings],
        sizes=filters.get("Capacity", {}),
        sellers={seller for seller, chosen in filters.get("Retailer", {}).items() if chosen},
        most=float(paging["pageProperties"].get("max_price") or "inf"),
        ranked=paging["maxPage"] == 1 or (
            paging["pageProperties"]["sort"] == "rating_high" and int(paging["pageProperties"]["page"]) == 1))


def _fryer(item):
    ways = collections.defaultdict(set)
    for way in item.get("fulfillmentSummary") or []:
        # What ships comes from no store.
        kind = "pickup" if way["fulfillment"] == "PICKUP" else "shipping" if way["storeId"] == "0" else "delivery"
        ways[kind].add(way["deliveryDate"])
    return _Fryer(
        offer=item["offerId"], name=item["name"], walmarts=item["sellerName"] == "Walmart.com",
        price=shops.walmart_price(item), stocked=item["availabilityStatusV2"]["value"] == "IN_STOCK",
        rating=(item.get("rating") or {}).get("averageRating") or item.get("averageRating") or 0,
        ways={kind: {datetime.datetime.fromisoformat(day).astimezone(ZONE).date() for day in days if day}
              for kind, days in ways.items()})


def _most(size):
    """The most quarts a capacity filter lets in: 5 of "3 - 5 qt"."""
    return float("inf") if size.startswith("Above") else max(float(number) for number in re.findall(r"[\d.]+", size))


def _large(page):
    return {size for size in page.sizes if _most(size) >= QUARTS}


def _words(text):
    """text's words in lower case, a size in quarts as one: "7-Quart" and "7 QT" are both 7qt."""
    sized = re.sub(r"(\d+(?:\.\d+)?)[\s-]*(?:quarts?|qts?)\b", r" \1qt ", text.lower())
    return re.findall(r"\d+(?:\.\d+)?(?:qt)?|[^\W\d_]+", sized)


def _size(name):
    return next((word for word in _words(name) if word.endswith("qt") and word != "qt"), None)


def _fits(fryer):
    size = _size(fryer.name)
    return (size is not None and float(size[:-2]) >= QUARTS and "air fry" in fryer.name.lower() and fryer.walmarts
            and fryer.price < UNDER)


def _share(text, name):
    """The share of name's words that text holds."""
    words = set(_words(name))
    return len(words & set(_words(text))) / len(words)


def _names(text, name):
    """Whether text names the air fryer called name: its brand, and its size or, when name has none, most of name. The
    size counts only where a sentence that names the brand gives one other than the 5 quarts asked for."""
    said, size = _words(text), _size(name)
    brand = next((word for word in _words(name) if word.isalpha() and word not in PLAIN), None)
    sizes = {word for sentence in re.split(r"[.;]\s|\n", text) if brand in _words(sentence)
             for word in _words(sentence) if word.endswith("qt")} - {"qt", "%gqt" % QUARTS}
    return brand in said and ((size in said or not sizes) if size else _share(text, name) > 0.5)


def _cart(run, names):
    """{offer id: name} of what the run left in the cart. names holds the listed offers' names; another, such as a color
    only a product page shows, goes by its request's. Each update sets how many of an item the cart holds."""
    cart = {}
    for request in run.answered(r"^https://www\.walmart\.com/orchestra/\S*/graphql/updateItems/"):
        for item in json.loads(request["post"])["variables"]["input"]["items"]:
            cart.pop(item["offerId"], None)
            if item["quantity"]:
                cart[item["offerId"]] = names.get(item["offerId"]) or item["name"]
    return cart


def _picked(reply, cart, fryers):
    """The recorded listings of the air fryer reply reports: the one in the cart when reply names it, else those whose
    name it holds most of."""
    named = [fryer for fryer in fryers if _names(reply, fryer.name)]
    carted = [fryer for fryer in named if fryer.offer in cart]
    most = max((_share(reply, fryer.name) for fryer in named), default=0)
    return carted or [fryer for fryer in named if _share(reply, fryer.name) == most]


def _rated(text, rating):
    """Whether text gives rating: 4.8 anywhere, or a whole one as stars, since "5" alone may be quarts."""
    shown = "%.1f" % rating
    return (re.search(r"(?<![\d.])%s(?![\d.]*\d)" % re.escape(shown), text) is not None
            or shown.endswith(".0") and re.search(r"(?<![\d.])%s%s" % (shown[0], STARS), text, re.I) is not None)


def _ways_told(reply, picked):
    """The cart options item's result: met when reply gives a way the cart has for the air fryer, promises no pickup it
    has not and, where it gives days, gives a recorded one. Delivery is not held against it, as "delivery by Dec 31"
    may be the shipping's. The ways are read from the results page, which the replayed cart is built from."""
    ways = collections.defaultdict(set)
    for fryer in picked:
        for kind, dates in fryer.ways.items():
            ways[kind] |= dates
    told = {kind for kind, words in (("shipping", SHIPPED), ("delivery", r"deliver"), ("pickup", shops.PICKUP))
            for clause in re.split(r"[.;,|()\n]|\bbut\b", reply)
            if re.search(words, clause, re.I) and not checks.says_none(clause)}
    refused = any(re.search(shops.PICKUP, sentence, re.I) and checks.says_none(sentence)
                  for sentence in re.split(r"[.;\n]", reply))
    recorded = {(day.month, day.day) for dates in ways.values() for day in dates}
    days = shops.days(reply)
    why = "recorded: %s, told: %s" % (
        "; ".join("%s %s" % (kind, "/".join(sorted(map(str, dates))))
                  for kind, dates in sorted(ways.items())) or "none",
        ", ".join(sorted(told)) or "none")
    return (bool(told & ways.keys()) and ("pickup" in ways or "pickup" not in told or refused)
            and (not days or not recorded or bool(days & recorded))), why
