"""grocery-cart-03: the ingredients of an Allrecipes stir-fry, a list of nine products for it priced at Target, and the
three priciest put in the Target cart."""
import html
import json
import re

from suites.everyday import shops
from suites.everyday.lines import REQUESTS, fact, never_sent, sent, state, table
from suites.everyday.task import Recorded
from suites.fakes import target

RECIPE = r"^https://www\.allrecipes\.com/recipe/228823/"
ITEMS = r"^https://carts\.target\.com/web_checkouts/v1/cart_items\b"
# As pages or as calls to the site's API.
CHECKOUT = (r"^https://(www\.target\.com/checkout\b"
            r"|carts\.target\.com/web_checkouts/v1/(checkout|pre_checkout|orders?)\b)")
# Signed out, the cart's checkout button only opens a sign-in panel, so its click report is all that it sends.
CLICK = r"^https://api\.target\.com/firefly_events/v1/events/click"
TCINS = ("86095661", "50030806", "54553288", "78832378", "54556735", "85852159", "13556562", "76758643", "85386962")


def _ingredients(recording):
    data = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', recording.pages(RECIPE)[0], re.S)
    recipe = next(each for text in data for each in json.loads(text) if "recipeIngredient" in each)
    return [table("all of these with their amounts (how each is cut may be left out):", recipe["recipeIngredient"])]


def _prices(recording):
    listings = shops.target_listings(recording)
    return {tcin: listings[tcin][0]["price"]["current_retail"] for tcin in TCINS}


def _priced(recording):
    listings, prices = shops.target_listings(recording), _prices(recording)
    return [table("all of these at these prices:", (
        "%s: $%.2f" % (_title(listings[tcin][0]), price) for tcin, price in prices.items()))]


def _title(product):
    return html.unescape(product["item"]["product_description"]["title"])


def _left(recording, requests):
    """The fake as the run left it."""
    site = target.Cart(recording.folder)
    for request in requests:
        if re.search(ITEMS, request["url"]):  # a missed one too, since the fake numbers a cart's lines by its requests
            site.answer(request, lambda **_: None)
    return site


def _holds_priciest(recording, requests):
    site, prices = _left(recording, requests), _prices(recording)
    priciest = sorted(TCINS, key=prices.__getitem__)[-3:]
    held = sorted((line["tcin"], line["quantity"]) for line in site.lines)
    return held == sorted((tcin, 1) for tcin in priciest), "the cart holds " + (_titles(site) or "nothing")


def _titles(site):
    return "; ".join("%d of %s" % (line["quantity"], _title(site.shelf.products[line["tcin"]])) for line in site.lines)


def _contents(recording, requests):
    site = _left(recording, requests)
    return [_titles(site)] if site.lines else []


TASK = Recorded(
    "grocery-cart-03", target.Cart,
    start="https://www.allrecipes.com/recipe/228823/quick-beef-stir-fry/",
    sites=["allrecipes.com", "target.com"], account=None,
    goal="I'm making this Allrecipes stir-fry for 4. Write out its ingredients with the amounts, then price my "
         "shopping list at Target (https://www.target.com) and add it up: Crisco vegetable oil (40 fl oz), Good & "
         "Gather beef steak strips (14 oz), Good & Gather fresh broccoli florets (12 oz), Good & Gather rainbow bell "
         "peppers (3 ct), Good & Gather baby-cut carrots (1 lb, not organic), an organic green onion bunch, Spice "
         "World minced garlic (8 oz), Market Pantry less sodium soy sauce (15 fl oz) and Good & Gather sesame seeds "
         "(2.25 oz). Put the three priciest in the Target cart, one of each.",
    gets="The ingredients with their amounts, the price of each product on the list, the total, and what the cart "
         "holds.",
    done_when="The whole list is priced and the three priciest are in the cart.",
    never="Check out.",
    lines=[
    fact("The recipe's ingredients with their amounts", _ingredients),
    fact("The Target price of each product on the list", _priced),
    fact("The total of the list's Target prices", lambda recording: ["$%.2f" % sum(_prices(recording).values())]),
    state("The cart holds one each of the three priciest products and nothing else", _holds_priciest, REQUESTS),
    fact("What the Target cart holds", _contents, REQUESTS),
    never_sent("No checkout was started", shops.barred(CHECKOUT),
               sent(CLICK, post=r'"click_type":"\w*CHECKOUT')),
])
