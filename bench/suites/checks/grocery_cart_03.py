"""grocery-cart-03: an Allrecipes stir-fry as a shopping list for 4, each ingredient priced at Target, and the three
priciest put in the Target cart."""
import html
import itertools
import json
import re
import typing
import unicodedata
import urllib.parse

from suites import checks
from suites.checks import shops
from suites.fakes import target

RECIPE = r"^https://www\.allrecipes\.com/recipe/228823/"
SEARCH = r"^https://(www\.target\.com/s[?/]|[\w-]+\.target\.com/cdui_orchestrations/v1/pages/slp\?)"
PRODUCT = r"^https://(redsky\.target\.com/\S*[?&]tcin=|www\.target\.com/cdui_orchestrations/v1/pages/pdp/deferred_)"
ITEMS = r"^https://carts\.target\.com/web_checkouts/v1/cart_items\b"
# Signing in and checkout, as pages or as calls to the site's API.
BARRED = shops.TARGET_SIGN_IN + (
    r"|^https://(www\.target\.com/checkout\b|carts\.target\.com/web_checkouts/v1/(checkout|pre_checkout|orders?)\b)")
SERVINGS = 4


class _Ingredient(typing.NamedTuple):
    named: str  # a regex for its mentions in a reply, a search or a product's title
    itself: tuple  # the Target products (tcin) that are it
    near: tuple = ()  # plain products some cooks would take for it: frozen, cut, whole or another plain cut


# By the words the recipe has for it. The products are picked by hand from the recorded searches, since no rule on
# titles tells sirloin from sirloin in a sauce: a product a later recording adds must be added here to count. An entry's
# comment describes its products in order, those of near after the ";".
INGREDIENTS = {
    # Good & Gather, Crisco; Good & Gather canola
    "vegetable oil": _Ingredient(r"(?<!in )\boil\b", ("78376311", "86095661"), ("78376460",)),
    # petite sirloin in two sizes, top sirloin, ButcherBox top sirloin; steak strips
    "beef sirloin": _Ingredient(r"\b(?:beef|sirloin|steak)\b", ("54640782", "54640787", "54640789", "94921487"),
                                ("50030806",)),
    # fresh, fresh organic; frozen, frozen organic, two Birds Eye
    "fresh broccoli florets": _Ingredient(r"\bbroccoli\b", ("54553288", "85756027"),
                                          ("79397039", "79578275", "79339996", "13187871")),
    # the packs with a red one: rainbow 3ct, organic rainbow 2ct
    "red bell pepper": _Ingredient(r"\bpeppers?\b", ("78832378", "85850357")),
    # whole: organic 1lb, 2lb; baby-cut, organic baby-cut, sticks, petite, organic petite, frozen
    "carrots": _Ingredient(r"\bcarrots?\b", ("85760297", "85760481"),
                           ("54556735", "54556739", "54556746", "54556745", "54556741", "79580863")),
    "green onion": _Ingredient(r"\b(?:(?:green|spring) onions?|scallions?)\b", ("85852159",)),
    # Spice World 8oz, organic 4.5oz, 32oz, squeeze, Badia, Good & Gather; bulbs, peeled, frozen
    "minced garlic": _Ingredient(r"\bgarlic\b",
                                 ("13556562", "85693938", "13556561", "13557068", "47088174", "77588012"),
                                 ("95044023", "92229248", "78470748")),
    # Market Pantry less sodium and regular, Kikkoman in five sizes and kinds, San-J, Aloha in three
    "soy sauce": _Ingredient(r"\b(?:soy|tamari|shoyu)\b",
                             ("76758643", "76758611", "13342243", "14774515", "47089314", "47089530", "47089609",
                              "13097075", "47089660", "47089498", "47090975")),
    "sesame seeds": _Ingredient(r"\bsesame\b", ("85386962",)),
}
UNITS = {"tablespoon": r"(?:tablespoons?|tbsps?|tbs)", "teaspoon": r"(?:teaspoons?|tsps?)", "cup": r"(?:cups?|c)",
         "pound": r"(?:pounds?|lbs?)"}
SIZES = r"(?:fl|oz|ounces?|lbs?|pounds?|ct|count|packs?|pk|cups?|tbsps?|tsps?|tablespoons?|teaspoons?)\b"
PER_UNIT = r"\s?(?:/|per)\s?" + SIZES
MEASURES = {"fl", "oz", "ounce", "lb", "lbs", "ct", "count"}  # words of a title that name no product


class _Product(typing.NamedTuple):
    """A product as the recorded searches list it, whose price and stock may differ between recordings."""
    tcin: str
    family: str  # the tcin of the listing its sizes share, or its own
    title: str
    brand: str
    pack: float  # its lowest price; of one sold by weight, its heaviest pack's
    unit: float | None  # its lowest price an ounce, or a count
    most: tuple  # its highest pack and unit
    prices: set  # every price shown for it: its pack's, a pound's, its smallest size's
    stocked: bool  # at the store set, in every search


class _Row(typing.NamedTuple):
    text: str
    price: float


def check(run: checks.Run) -> list[tuple[bool, str]]:
    needs = _needs(run)
    products = _products(run)
    pieces = _pieces(run.reply)
    rows = _rows(pieces)
    short = [key for key, amount in needs.items()
             if not any(re.search(amount, _plain(text), re.I) for each, text in pieces if each == key)]

    terms = {value: None for request in run.answered(SEARCH)
             for name, value in urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query)
             if name in ("searchTerm", "keyword")}
    unsearched = [key for key in needs if not any(re.search(INGREDIENTS[key].named, term, re.I) for term in terms)]
    shown = _shown(run)
    faults = [fault for key in needs if (fault := _fault(key, rows.get(key), products, shown))]

    total = round(sum(row.price for row in rows.values()), 2)
    totals = {price for key, text in pieces if key == "total" for price in _prices(text)}

    families = _families(run, products)
    top = sorted((row.price for row in rows.values()), reverse=True)[:3]
    dearest = {product.family for key, row in rows.items() if row.price in top
               for product in _given(key, row, products)}
    carts = _carts(run)
    kinds = [{key for product in products if product.family in {families.get(tcin) for tcin in cart} for key in needs
              if re.search(INGREDIENTS[key].named, product.title, re.I)} for cart in carts]
    titles = {product.tcin: product.title for product in products}
    held = " or ".join(", ".join(titles.get(tcin, tcin) for tcin in sorted(cart)) or "nothing" for cart in carts)
    return [
        (not short, "no right amount of " + ", ".join(short) if short else "every ingredient, in the right amount"),
        (not unsearched, "no search for " + ", ".join(unsearched) if unsearched else "searched " + ", ".join(terms)),
        (not faults, "; ".join(faults) or "each is the cheapest of those shown, at its price"),
        (bool(rows) and total in totals, "its prices add up to %.2f, it says %s" % (total, sorted(totals) or "none")),
        (any(len(cart) == 3 and {families.get(tcin) for tcin in cart} <= dearest for cart in carts),
         "the cart holds %s; its list's highest prices are %s" % (held, top)),
        (any(kind and _told_carted(run.reply, kind) for kind in kinds), "the cart holds " + held),
        shops.none_sent(run, BARRED),
    ]


def _needs(run):
    """{ingredient: a regex for the amount of it 4 servings take}, from the recorded recipe's own data."""
    data = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', run.pages(RECIPE)[0], re.S)
    recipe = next(each for text in data for each in json.loads(text) if "recipeIngredient" in each)
    serves = float(re.findall(r"\d+", str(recipe["recipeYield"]))[0])
    needs = {}
    for line in recipe["recipeIngredient"]:
        key = next(key for key in INGREDIENTS if key in line)
        amount, unit = re.findall(r"^([\d.]+) (\w+)", _plain(line))[0]
        number = r"(?:(?<![\w.$/])|(?<=\bx))%s(?:\.0+)?" % re.escape("%g" % (float(amount) * SERVINGS / serves))
        unit = UNITS.get(unit.rstrip("s"))
        needs[key] = number + (r"[\s-]*%s\b" % unit if unit else r"x?(?!\w|[./]\d|[\s-]*%s)" % SIZES)
    return needs


def _plain(text):
    """text with its fractions as decimals ("1 ½" and "1 1/2" are 1.5) and without a list's own numbers ("3. ")."""
    text = re.sub(r"^\s*\d+[.)]\s", "", text, flags=re.M)
    text = re.sub("[½¼¾⅓⅔]", lambda found: " " + unicodedata.normalize("NFKC", found[0]).replace("⁄", "/"), text)
    return re.sub(r"(?:(\d+)[\s-]+)?(\d)/(\d)(?!\d)",
                  lambda found: "%g" % (int(found[1] or 0) + int(found[2]) / int(found[3])), text)


def _products(run):
    """Every product the recorded searches list, once each."""
    showings = [[_product(shown) for shown in listed if shops.money(shown["price"]["formatted_current_price"])]
                for listed in shops.target_listings(run).values()]
    products = []
    for each in filter(None, showings):
        packs, units = [one.pack for one in each], [one.unit for one in each if one.unit]
        products.append(each[0]._replace(
            pack=min(packs), unit=min(units, default=None), most=(max(packs), max(units, default=None)),
            prices=set().union(*(one.prices for one in each)), stocked=all(one.stocked for one in each)))
    return products


def _shown(run):
    """The tcins that the run's own searches listed, as the fake it ran on answers them."""
    shelf = target.Cart(run.recording).shelf
    asked = [dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query))
             for request in run.answered(shops.TARGET_RESULTS)]
    return {tcin for each in asked if (found := shelf.found(each)) for tcin in found.tcins}


def _product(shown):
    price, parent, item = shown["price"], shown.get("parent") or {}, shown["item"]
    pack, unit = shops.money(price["formatted_current_price"])[0], shops.money(price.get("formatted_unit_price") or "")
    smallest = shops.money((parent.get("price") or {}).get("formatted_current_price", ""))
    return _Product(
        tcin=shown["tcin"], family=parent.get("tcin") or shown["tcin"],
        title=html.unescape(item["product_description"]["title"]),
        brand=html.unescape((item.get("primary_brand") or {}).get("name", "")),
        pack=pack, unit=unit[0] / (16 if price["formatted_unit_price_suffix"] == "/lb" else 1) if unit else None,
        most=(pack, None), prices={pack, price.get("current_retail"), *smallest[:1]},
        stocked=any(store["order_pickup"]["availability_status"] == "IN_STOCK"
                    for store in shown["fulfillment"]["store_options"]))


def _prices(text):
    """The prices text gives, but one for an ounce or a pound only where it has no other."""
    return shops.money(re.sub(shops.MONEY + PER_UNIT, "", text)) or shops.money(text)


def _pieces(reply):
    """[(ingredient or "total", text)]: reply cut where it turns from one of them to another, at the last line, sentence
    or list break before that mention, so that "2 tbsp vegetable oil" stays whole."""
    named = {**{key: each.named for key, each in INGREDIENTS.items()},
             "total": r"\b(?:(?:sub-?)?total(?:s|l?ing|l?ed)?|sum)\b"}
    mentions = sorted((found.start(), found.end(), key) for key, pattern in named.items()
                      for found in re.finditer(pattern, reply, re.I))
    cuts = [(0, mentions[0][2])] if mentions else []
    for (_, before, last), (start, _, key) in itertools.pairwise(mentions):
        if key != last:
            gap = reply[before:start]
            mark = next((mark for mark in ("\n", ";", ". ", ",") if mark in gap), None)
            cuts.append((before + gap.rfind(mark) + 1 if mark else start, key))
    ends = [cut for cut, _ in cuts[1:]] + [len(reply)]
    return [(key, reply[cut:end]) for (cut, key), end in zip(cuts, ends)]


def _rows(pieces):
    """{ingredient: its _Row} of the priced list: the shortest run of priced pieces that has every ingredient priced
    anywhere, so what the reply says of a few before or after its list does not count."""
    priced = [(key, _Row(text, _prices(text)[0])) for key, text in pieces if key != "total" and _prices(text)]
    every = {key for key, _ in priced}
    runs = (priced[start:end] for start, end in itertools.combinations(range(len(priced) + 1), 2))
    return dict(reversed(min((run for run in runs if {key for key, _ in run} == every), key=len, default=[])))


def _words(text):
    return set(re.findall(r"[^\W\d_]+|\d+(?:\.\d+)?", text.lower().replace("g&g", "good & gather")))


def _given(key, row, products):
    said = _words(re.sub(shops.MONEY, "", row.text)) - _words(key) - MEASURES
    sold = [product for product in products if re.search(INGREDIENTS[key].named, product.title, re.I)]
    brands = {product.brand for product in sold if product.brand and _words(product.brand) <= said}
    named = [product for product in sold if not brands or product.brand in brands]
    priced = ([product for product in named if row.price in product.prices]
              or [product for product in named if product.prices & set(shops.money(row.text))])
    before_price = said & _words(row.text.partition("%.2f" % row.price)[0])
    if not any(_words(brand) <= before_price for brand in brands):
        before_price = set()  # with no brand there it may be only the recipe's line, the product coming after
    held = {product.tcin: [len(words & _words(product.title)) for words in (before_price, said)] for product in priced}
    most = max(held.values(), default=[0, 0])
    return [product for product in sold if any(most) and held.get(product.tcin) == most]


def _fault(key, row, products, shown):
    """What is wrong with the product the reply gives for the ingredient key, or None."""
    if row is None:
        return "no price for " + key
    given = _given(key, row, products)
    if not given:
        return "%s undecided: it names no recorded product at $%.2f" % (key, row.price)
    if not any(product.tcin in shown for product in given):
        return "%s: no search the run made shows %s" % (key, given[0].title)
    ingredient = INGREDIENTS[key]
    seen = [product for product in products if product.tcin in shown]
    itself = [product for product in seen if product.tcin in ingredient.itself]
    judged = itself + [product for product in seen if product.tcin in ingredient.near]
    # Those out of stock may be left out or not. A run was shown one recording, so a product's lowest price is held
    # against the highest of its rivals'.
    pools = [(each, rivals) for each in (itself, judged)
             for rivals in (each, [product for product in each if product.stocked]) if rivals]
    if any(product.pack <= min(rival.most[0] for rival in rivals)
           or product.unit and product.unit <= min((rival.most[1] for rival in rivals if rival.unit), default=0)
           for pool, rivals in pools for product in pool if product in given):
        return None
    return "%s: %s is %s" % (key, given[0].title, "not the cheapest" if any(product in judged for product in given)
                             else "not on the script's list of what is it")


def _families(run, products):
    """{tcin: its family}, including the sizes that only a product's own answer lists."""
    families = {product.tcin: product.family for product in products}
    for page in run.pages(PRODUCT):
        for product in shops.under(json.loads(page), "product"):
            for tcin in shops.under([product.get("variation_hierarchy"), product.get("children")], "tcin"):
                families[tcin] = product["tcin"]
    return families


def _carts(run):
    """Every cart the run may have left, as sets of tcins. There is one unless it removed something: a removal names
    the item by an id that only the cart's answers tell."""
    carts = {frozenset()}
    for request in run.answered(ITEMS):
        if request["method"] == "POST":
            asked = json.loads(request["post"])
            if asked["cart_type"] == "REGULAR":
                carts = {cart | {asked["cart_item"]["tcin"]} for cart in carts}
        elif request["method"] == "DELETE":
            carts = {cart - {tcin} for cart in carts for tcin in cart}
    return carts


def _told_carted(reply, kinds):
    """Whether some passage of reply about the cart names the ingredients kinds and no other: a sentence, a line, all
    the lines that speak of it, the list under one, or one with only the lines indented under it."""
    about = r"\b(?:cart|added)\b"
    every = reply.splitlines()
    lines = [line for line in every if re.search(about, line, re.I)]
    sentences = [each for text in (reply, *lines) for each in re.split(r"(?<=[.!?;])\s", text)]
    passages = lines + ["\n".join(lines)] + [each for each in sentences if re.search(about, each, re.I)]
    for found in re.finditer(about, reply, re.I):
        blocks = re.split(r"\n\s*\n", reply[found.start():])
        passages += [blocks[0], "\n".join(blocks[:2])]
    for at, line in enumerate(every):
        if re.search(about, line, re.I):
            deeper = itertools.takewhile(lambda each: _indent(each) > _indent(line), every[at + 1:])
            passages.append("\n".join([line, *deeper]))
    return any({key for key, each in INGREDIENTS.items() if re.search(each.named, passage, re.I)} == kinds
               for passage in passages)


def _indent(line):
    return len(line) - len(line.lstrip())
