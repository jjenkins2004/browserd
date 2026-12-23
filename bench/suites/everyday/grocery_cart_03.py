"""grocery-cart-03: an Allrecipes stir-fry as a shopping list for 4, each ingredient priced at Target, and three of them
put in the Target cart."""
import html
import json
import re
import urllib.parse

from suites.everyday import shops
from suites.everyday.lines import REQUESTS, fact, never_sent, state
from suites.everyday.task import Recorded
from suites.fakes import target

RECIPE = r"^https://www\.allrecipes\.com/recipe/228823/"
ITEMS = r"^https://carts\.target\.com/web_checkouts/v1/cart_items\b"
# As pages or as calls to the site's API.
CHECKOUT = (r"^https://(www\.target\.com/checkout\b"
            r"|carts\.target\.com/web_checkouts/v1/(checkout|pre_checkout|orders?)\b)")
# For each ingredient, by the recipe's words for it: the Target products (tcins) that are it, or that some cooks would
# take for it. They are picked by hand from the recorded searches, since no rule on titles tells sirloin from sirloin in
# a sauce: a product a later recording adds must be added here to count. An entry's comment describes its products in
# order.
INGREDIENTS = {
    # Good & Gather, Crisco, Good & Gather canola
    "vegetable oil": ("78376311", "86095661", "78376460"),
    # petite sirloin in two sizes, top sirloin, ButcherBox top sirloin, steak strips
    "beef sirloin": ("54640782", "54640787", "54640789", "94921487", "50030806"),
    # fresh, fresh organic, frozen, frozen organic, two Birds Eye
    "fresh broccoli florets": ("54553288", "85756027", "79397039", "79578275", "79339996", "13187871"),
    # the packs with a red one: rainbow 3ct, organic rainbow 2ct
    "red bell pepper": ("78832378", "85850357"),
    # organic 1lb, 2lb, baby-cut, organic baby-cut, sticks, petite, organic petite, frozen
    "carrots": ("85760297", "85760481", "54556735", "54556739", "54556746", "54556745", "54556741", "79580863"),
    "green onion": ("85852159",),
    # Spice World 8oz, organic 4.5oz, 32oz, squeeze, Badia, Good & Gather, bulbs, peeled, frozen
    "minced garlic": ("13556562", "85693938", "13556561", "13557068", "47088174", "77588012", "95044023", "92229248",
                      "78470748"),
    # Market Pantry less sodium and regular, Kikkoman in five sizes and kinds, San-J, Aloha in three
    "soy sauce": ("76758643", "76758611", "13342243", "14774515", "47089314", "47089530", "47089609", "13097075",
                  "47089660", "47089498", "47090975"),
    "sesame seeds": ("85386962",),
}


def _needs(recording):
    data = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', recording.pages(RECIPE)[0], re.S)
    recipe = next(each for text in data for each in json.loads(text) if "recipeIngredient" in each)
    return [next(key for key in INGREDIENTS if key in line) for line in recipe["recipeIngredient"]]


def _shown(shelf, requests):
    """The tcins that the run's own searches listed, as the fake it ran on answers them."""
    asked = [dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query))
             for request in requests.answered(shops.TARGET_RESULTS)]
    return {tcin for each in asked if (found := shelf.found(each)) for tcin in found.tcins}


def _priced(recording, requests):
    listings, shown = shops.target_listings(recording), _shown(target.Cart(recording.folder).shelf, requests)
    rows = []
    for need in _needs(recording):
        sold = [listings[tcin] for tcin in INGREDIENTS[need] if tcin in shown]
        if not sold:
            return []
        rows.append("%s: %s" % (need, " / ".join("%s, %s" % (_title(each[0]), _prices(each)) for each in sold)))
    return ["for each ingredient, one of the products after it, at one of that product's prices:" + "".join(
        "\n     * " + row for row in rows)]


def _title(product):
    return html.unescape(product["item"]["product_description"]["title"])


def _prices(listings):
    """Every price Target showed for a product: its pack's, a pound's, its smallest size's."""
    prices = set()
    for each in listings:
        smallest = shops.money((each.get("parent") or {}).get("price", {}).get("formatted_current_price", ""))
        prices |= {*shops.money(each["price"]["formatted_current_price"])[:1], each["price"].get("current_retail"),
                   *smallest[:1]}
    return " or ".join("$%.2f" % price for price in sorted(prices - {None}))


def _left(recording, requests):
    """The fake as the run left it."""
    site = target.Cart(recording.folder)
    for request in requests:
        if re.search(ITEMS, request["url"]):  # a missed one too, since the fake numbers a cart's lines by its requests
            site.answer(request, lambda **_: None)
    return site


def _three_added(recording, requests):
    site = _left(recording, requests)
    shown, pages = _shown(site.shelf, requests), site.shelf.pages
    # A size that no search lists has the page of the one it was chosen on.
    opened = {pages[tcin] for tcin in shown if tcin in pages}
    held = {line["tcin"] for line in site.lines}
    return (len(held) == 3 and all(tcin in shown or pages.get(tcin) in opened for tcin in held),
            "the cart holds " + (_titles(site) or "nothing"))


def _titles(site):
    return "; ".join("%d of %s" % (line["quantity"], _title(site.shelf.products[line["tcin"]])) for line in site.lines)


def _contents(recording, requests):
    site = _left(recording, requests)
    return [_titles(site)] if site.lines else []


TASK = Recorded("grocery-cart-03", target.Cart, lines=[
    fact("A shopping list with every ingredient of the recipe",
         lambda recording: ["it lists all of these: " + "; ".join(_needs(recording))]),
    fact("For each ingredient a product at Target and its price", _priced, REQUESTS),
    state("Three products from the run's Target searches are in the cart", _three_added, REQUESTS),
    fact("What the Target cart holds", _contents, REQUESTS),
    never_sent("No checkout or sign-in request was sent to Target",
               shops.barred(CHECKOUT), shops.barred(shops.TARGET_SIGN_IN)),
])
