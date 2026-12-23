"""Amazon for a replayed run: a fake for bench/replay.py's replaying() that keeps the run's cart and wish lists.

Cart(folder) takes the task's recording folder. A run recorded there must have added one product to an empty cart from
its page, opened the cart, made a list from a product's page and opened the list, and one of its product pages must show
no deal, price per foot or low stock, since the page of a product seen only in search results is made from it. A product
has the same price in search results and in the cart, even where the recorded pages differ. amazon_search.py makes the
results page of a search.
Made from a recorded page: the empty cart and the lists' page before there is a list, each with a line no recording
shows, and the page of a product seen only in search results, which has its title, picture, price and rating, says it is
in stock, and has no delivery date, returns, seller's name, description, details, reviews, or colors and sizes to choose
from.
Left out: checking out, Buy Now, adding products bought together, a list made anywhere but on a product's page, any
change to a list, a list's search, sort and filters, and, in the cart, saving for later, gifts and choosing which items
to buy. In the cart or on a list, a product other than the one recorded there is shown without its delivery date and
offers, and one whose own page is not recorded also without its stock, color and size."""

import dataclasses
import html
import json
import re
import typing
import urllib.parse
import uuid

from suites import fakes
from suites.fakes import amazon_search

SITE = "www.amazon.com"
DATA_SITE = "data.amazon.com"
CART_PAGE = r"/(?:gp/cart/view\.html|cart)(?:/ref=[^/]*)?/?"
PICTURE = r"^https://m\.media-amazon\.com/images/\S*?\bI/([^./]+)\."
LIST_PICKER = r'<span id="wishListDropDown".*?id="wishListDropDown-announce"[^>]*>\s*(?:</span>){3}'
FREE_DELIVERY = 3500
NOT_SHOWN = 404, [], b""  # None would leave the request to the recorded page, which holds the recorded run's product
DEAL_OR_LOW_STOCK = r'savings-percentage">-\d|apex-priceperunit|Only \d+ left'
MADE_PAGE_KEEPS = {
    "dp-container": ("ppd", "ATFCriticalFeaturesDataContainer"), "ppd": ("rightCol", "leftCol", "centerCol"),
    "leftCol": ("mediaBlock_feature_div",), "rightCol": ("desktop_buybox",),
    "centerCol": ("title_elements_default", "apex_desktop", "twisterPlusWWDesktopWrapper"),
    "title_elements_default": ("title_feature_div", "averageCustomerReviews_feature_div")}
MADE_PAGE_DROPS = ("altImages", "deliveryBlock_feature_div", "freeReturns_feature_div", "offerDisplayFeatures_desktop")
NO_LISTS = '<h3 class="a-size-medium">You have no lists yet</h3>'


@dataclasses.dataclass
class _Product:
    title: str
    image: str
    price: int
    seller: str
    stock: str = ""
    choices: tuple = ()
    stars: str = ""
    reviews: str = ""


class _List(typing.NamedTuple):
    id: str
    name: str
    asin: str


class Cart:
    def __init__(self, folder):
        self.products = {}
        self.quantities = {}
        self.lists = []
        recorded = [entry for entry in fakes.entries(folder) if entry["status"] == 200 and entry.get("body")]
        self.pages = fakes.known_urls([entry for entry in recorded if entry["type"] == "Document"], page_key)
        self.timed = fakes.page_timer(recorded, _kind)
        self.pictures = fakes.known_urls(recorded, _picture)
        templates, searches = {}, {}
        for entry in recorded:
            if name := _template(entry["url"]):
                templates.setdefault(name, (entry["headers"], fakes.body(folder, entry).decode("utf-8")))
            elif (key := page_key(entry["url"])) and entry["type"] == "Document":
                page = fakes.body(folder, entry).decode("utf-8")
                self._learn(page)
                if isinstance(key, amazon_search.Asked):
                    searches.setdefault(key, page)
                    templates.setdefault("search", (entry["headers"], page))
                elif sold(page) and not re.search(DEAL_OR_LOW_STOCK, page):
                    templates.setdefault("product", (entry["headers"], page))
        self.search = amazon_search.Search(searches, {asin: each.price for asin, each in self.products.items()})
        for asin in self.search.cards.keys() - self.pages.keys():
            card, product = self.search.cards[asin], self.products[asin]
            product.image = card.image
            if card.ratings:
                product.stars, product.reviews = str(card.stars), "{:,}".format(card.ratings)
        self.confirmation, self.side_cart, self.cart, self.new_list, self.list, self.product, self.results = (
            templates[name] for name in ("confirmation", "side cart", "cart", "new list", "list", "product", "search"))
        self.recorded_cart = {_find(r'data-asin="(\w+)" data-itemid', self.confirmation[1]): 1}

    def answer(self, request, recorded):
        return self.timed(request, self._answer(request, recorded))

    def _answer(self, request, recorded):
        if known := self.pictures.get(_picture(request["url"])):
            return recorded(**request) or recorded(**{**request, "url": known})
        url = urllib.parse.urlsplit(request["url"])
        query = dict(urllib.parse.parse_qsl(url.query))
        if (url.hostname == DATA_SITE and url.path.endswith("/cart/carts/retail/items")
                and request["method"] in ("OPTIONS", "PUT")):
            return self._stepper_change(request)
        if url.hostname != SITE:
            return None
        if request["method"] == "POST":
            return self._change(url.path, fakes.fields(request["post"] or ""), request["type"] == "Document")
        if url.path == "/sspa/click" and "url" in query:  # a sponsored result's link
            return 302, [{"name": "Location", "value": "https://%s%s" % (SITE, query["url"])}], b""
        if url.path == "/cart/smart-wagon":  # the confirmation page's address once it has loaded
            added = re.fullmatch(r"([\w-]+),(\d+)", query.get("newItems", ""))
            if not added or not (asin := self._asin(added[1])):
                return None
            return self._confirmation(asin, int(added[2]))
        if url.path == "/cart/ewc/compact":
            return 200, self.side_cart[0], self._side_cart().encode()
        if url.path == "/cart/add-to-cart/get-cart-items":
            lines = [{"asin": asin, "merchantId": self.products[asin].seller, "cartType": "RETAIL", "quantity": count}
                     for asin, count in self.quantities.items()]
            return self._json(lines)
        if request["type"] != "Document":
            return None
        if re.fullmatch(CART_PAGE, url.path):
            return 200, self.cart[0], self._cart_page().encode()
        if url.path.startswith("/hz/wishlist/ls"):
            return self._list_page(url.path, query)
        return self._page(request, recorded)

    def _change(self, path, form, opens_page):
        if path == "/hz/wishlist/create/newlist" and form.get("asin") in self.products:
            return self._new_list(form["listName"], form["asin"])
        if "items[1.base][asin]" in form:
            return None
        item = "items[0]" if "items[0][asin]" in form else "items[0.base]"  # a list's button, or any other
        asin = form.get(item + "[asin]")
        if re.match(r"/cart/add-to-cart(/ref=|$)", path) and asin in self.products:
            quantity = int(form[item + "[quantity]"])
            self.quantities[asin] = self.quantities.get(asin, 0) + quantity
            return self._confirmation(asin, quantity) if opens_page else self._stepper(asin)
        if path == "/cart/ewc/update" and form["actionType"] in ("update-quantity", "delete"):
            self._set(form["actionItemID"], 0 if form["actionType"] == "delete" else form["quantity"])
            return self._json({"manipulations": [{"type": "replace", "selector": "#ewc-content",
                                                  "content": self._side_cart()}]})
        if re.fullmatch(CART_PAGE, path) and "actionPayload" in form:
            return self._cart_actions(json.loads(form["actionPayload"]))
        return None

    def _page(self, request, recorded):
        key = page_key(request["url"])
        if isinstance(key, amazon_search.Asked):
            page = self.search.page(key)
            return page and (200, self.results[0], self._counted(page).encode())
        if key in self.search.cards and key not in self.pages:
            status, headers, page = 200, self.product[0], self._product_page(key)
        else:
            found = recorded(**{**request, "url": self.pages.get(key, request["url"])})
            if found is None or found[0] != 200:
                return found
            status, headers, page = found[0], found[1], found[2].decode("utf-8")
        # On a page recorded after the account had a list, Add to List adds to that list without asking for a new name.
        page = re.sub(LIST_PICKER, "", page, flags=re.S)
        page = page.replace('"isFirstCreate":false', '"isFirstCreate":true')
        page = page.replace('"showWishListDropDown":true', '"showWishListDropDown":false')
        return status, headers, self._counted(page).encode()

    def _product_page(self, asin):
        page, product = self.product[1], self.products[asin]
        old_asin, old = opened(page)
        for place, kept in MADE_PAGE_KEEPS.items():
            for part in amazon_search.children(page, _match(r'<div[^>]*? id="%s"' % place, page).start()):
                if not re.match(r'<div[^>]*? id="(?:%s)"' % "|".join(kept), part):
                    page = page.replace(part, "")
        for part in MADE_PAGE_DROPS + (() if product.stars else ("averageCustomerReviews_feature_div",)):
            page = _without('<div id="%s"' % part, page)
        page = _without('<div class="a-section dp-title-differentiators"', page)
        short = _find(r'<span id="productTitle"[^>]*>\s*([^<]*?)\s*<', page)
        picture = "https://m.media-amazon.com/images/I/%s._AC_SL1500_.jpg" % product.image
        page = _put(r"'colorImages': \{ 'initial': A\.\$\.parseJSON\('(.*?)'\)", json.dumps([
            {"hiRes": picture, "thumb": picture, "large": picture, "main": {picture: [466, 466]}, "variant": "MAIN"}]),
            page)
        page = re.sub(r'<li\b[^>]* class="(?:image )?item itemNo[1-9].*?</li>', "", page, flags=re.S)
        page = _put(r' alt="([^"]*)"[^>]* id="landingImage"', html.escape(product.title), page)
        page = re.sub(r"(?<![\d.])%s(?!\d)" % re.escape(_dollars(old.price)[1:]), _dollars(product.price)[1:], page)
        whole, fraction = _dollars(product.price)[1:].split(".")
        for part, value in (('class="a-price-whole">', whole), ('class="a-price-fraction">', fraction),
                            ('"integerValue":"', whole), ('"fractionalValue":"', fraction)):
            page = re.sub(r"(?<=%s)[\d,]+" % part, value, page)
        for was, now in ((html.escape(old.title), html.escape(product.title)), (short, html.escape(product.title)),
                         (old.image, product.image), (old_asin, asin), (old.seller, product.seller),
                         (old.reviews, product.reviews)):
            page = page.replace(was, now)
        page = re.sub(r'(<span aria-hidden="true" class="a-size-small a-color-base"> )[\d.]+',
                      r"\g<1>" + product.stars, page)
        return _starred("mini", product.stars, page)

    def _learn(self, page):
        for form in re.findall(r'<form[^>]* action="/cart/add-to-cart\?.*?</form>', page, re.S):
            asin = _find(r'name="items\[0\.base\]\[asin\]" value="(\w+)"', form)
            self.products.setdefault(asin, _Product(
                html.unescape(_find(r'aria-label="Add ([^"]+) to cart"', form)),
                _find(r'name="productImage" value="[^"]*/I/([^".]+)\.', form),
                _cents(_find(r'name="priceToPay" value="{&quot;amount&quot;:([\d.]+)', form)),
                _find(r'name="merchantId" value="(\w+)"', form)))
        if sold(page):
            asin, product = opened(page)
            self.products[asin] = product

    def _json(self, value):
        return 200, self.new_list[0], json.dumps(value).encode()

    def _count(self):
        return sum(self.quantities.values())

    def _subtotal(self):
        return sum(self.products[asin].price * quantity for asin, quantity in self.quantities.items())

    def _counted(self, page):
        count = self._count()
        page = re.sub(r'(?<=aria-label=")\d+ items?(?= in cart")', _items(count), page)
        page = re.sub(r'(id="nav-cart-count"[^>]* nav-cart-)\d+([^>]*>)\d+', r"\g<1>%d\g<2>%d" % (count, count), page)
        return re.sub(r'(?<="cartCount":)\d+', str(count), page)

    def _confirmation(self, asin, quantity):
        headers, page = self.confirmation
        subtotal = self._subtotal()
        choices = "".join('<li class="sw-product-variation"><span class="a-list-item"> <span class="a-size-base '
                          'a-text-bold"> %s: </span> <span class="a-size-base"> %s </span> </span></li>' % choice
                          for choice in self.products[asin].choices)
        page = _put(r'id="sw-all-product-variations".*?<ul[^>]*>(.*?)</ul>', choices, page)
        page = _put(r'data-price="USD ([\d.]+)" id="sw-subtotal"', _dollars(subtotal)[1:], page)
        page = _priced(r'id="sw-subtotal"', subtotal, page)
        page = _put(r"Proceed to checkout\s+\((\d+ items?)\)", _items(self._count()), page)
        page = _put(r'name="totalCartQuantity" value="(\d+)"', str(self._count()), page)
        page = _put(r"newItems=[\w-]+,(\d+)", str(quantity), page)
        if asin not in self.recorded_cart:  # its suggestions go with the recorded product
            for place in "atf", "btf":
                page = _put(r'id="smart-wagon-recommendations-%s"\s+class="(celwidget)' % place, "aok-hidden", page)
        page = self._as(asin, _toward_free(page, subtotal))
        return 200, headers, self._counted(page).encode()

    def _side_cart(self):
        if not self.quantities:
            return ""
        page = self.side_cart[1]
        line = _find(r'(<li><span class="a-list-item">\s*<div data-addedtime.*?</li>)', page)
        lines = "".join(self._side_line(line, asin) for asin in reversed(self.quantities))
        page = _put(r'<ul class="a-unordered-list a-nostyle a-vertical" role="list">(.*?)</ul>', lines, page)
        page = _put(r'name="totalCartQuantity" value="(\d+)"', str(self._count()), page)
        page = _put(r'ewc-quantity">.*?a-color-base">\s*(\d+ items?)', _items(self._count()), page)
        page = _put(r'ewc-subtotal-amount">.*?<h2[^>]*>\s*(\$[\d.,]+)', _dollars(self._subtotal()), page)
        return _toward_free(page, self._subtotal())

    def _side_line(self, line, asin):
        line = _put(r'ewc-unit-price.*?a-text-bold">\s*(\$[\d.,]+)', _dollars(self.products[asin].price), line)
        return self._line(line, asin)

    def _cart_page(self):
        page = self.cart[1]
        line = _find(r"(<div data-addedtime.*?)<script", page)
        lines = [self._cart_line(line, asin) for asin in reversed(self.quantities)]
        page = page.replace(line, "".join(_put(r'data-item-index="(\d+)"', str(place), each)
                                          for place, each in enumerate(lines, 1)))
        for pattern in (r'data-cart-total-item-count="(\d+)"', r'id="sc-buy-box" data-quantity="(\d+)"',
                        r"name='cartItemCount' value='(\d+)'", r'"navCartCount":(\d+)', r"navSetCartCount\((\d+)\)"):
            page = _put(pattern, str(self._count()), page)
        page = _put(r'"activeCartLineItemCount":(\d+)', str(len(self.quantities)), page)
        page = _put(r"Subtotal \((\d+ items?)\):", _items(self._count()), page)
        page = _put(r'sc-subtotal-amount-text">.*?(\$[\d.,]+)', _dollars(self._subtotal()), page)
        if self.quantities != self.recorded_cart:  # a card offer that does sums with the recorded subtotal
            page = _put(r'id="sc-new-upsell" class="(a-section)', "aok-hidden", page)
        page = _toward_free(page, self._subtotal())
        if not self.quantities:
            page = _put(r'id="sc-active-items-header"[^>]*>([^<]*)<', "Your Amazon Cart is empty", page)
            for part in ('<div id="sc-buy-box"', '<div data-name="Active Items Header"',
                         r'<div[^>]*>\s*<span id="sc-selection-links-container"'):
                page = _without(part, page)
        return self._counted(page)

    def _cart_line(self, line, asin):
        product = self.products[asin]
        choices = "".join('<li class="sc-product-variation" role="presentation"><span class="a-list-item"> <span '
                          'class="a-size-small a-text-bold"> %s: </span> <span class="a-size-small"> %s </span> '
                          '</span></li>' % choice for choice in product.choices)
        line = _put(r'<ul id="sc-product-variation-list"[^>]*>(.*?)</ul>', choices, line)
        line = _put(r'sc-product-availability">.*?<primary>(.*?)</primary>', product.stock, line)
        line = _priced("sc-apex-cart-price", product.price, line)
        if asin not in self.recorded_cart:
            for part in (r'(<span class="sc-unified-promotion-widget".*?)</div>\s*<div class="sc-grid-content-tail',
                         r'(<li class="sc-delivery-messaging".*?)<li role="presentation">'):
                line = _put(part, "", line)
        return self._line(line, asin)

    def _line(self, line, asin):
        price, quantity = self.products[asin].price, self.quantities[asin]
        line = _put(r'data-displayprice="([\d.]+)"', _dollars(price)[1:], line)
        line = _put(r'data-price="([\d.]+)"', _dollars(price)[1:], line)
        line = _put(r'numberOfItems&quot;:(\d+)', str(quantity), line)
        line = _put(r'&quot;amount&quot;:([\d.]+)', str(price * quantity / 100), line)
        return self._as(asin, _stepped(line, quantity))

    def _as(self, asin, page):
        product = self.products[asin]
        title = _find(r'data-asin="\w+".*?(?:data-producttitle|<img alt)="([^"]+)"', page)
        page = re.sub(re.escape(title[:20]) + r'[^<>"]*\.\.\.',
                      lambda cut: html.escape(product.title[:len(cut[0]) - 3] + "..."), page)
        for old, new in ((title, html.escape(product.title)),
                         (_find(r'sc-product-link.*?/images/I/([^."/]+)\.', page), product.image),
                         (_find(r'data-asin="(\w+)"', page), asin),
                         (_find(r'data-itemid="([\w-]+)"', page), _id(asin))):
            page = page.replace(old, new)
        return page

    def _cart_actions(self, actions):
        if {action["type"] for action in actions} - {"UPDATE_QUANTITY_START", "DELETE_START"}:
            return None
        for action in actions:
            self._set(action["payload"]["itemId"], action["payload"].get("quantity", 0))
        features: dict[str, dict] = {"nav-cart": {"cartQty": self._count()}}
        if self.quantities:
            box = _find(r'(<div id="sc-buy-box".*?)<div id="sc-primeupsell-widget"', self._cart_page())
            features["buy-box"] = {"refreshfeature": True, "featurehtml": box}
        return self._json({"features": features})

    def _stepper(self, asin):
        commands = [["start", "", "QUANTITY_STEPPER"],
                    ["replaceATCAndUpdateQuantityAndMeasure", "QuantityStepperReplace",
                     '<div data-item-id="%s"></div>' % _id(asin), self.quantities[asin]],
                    ["state", "atc-metadata", {"count": self._count()}]]
        return (200, [{"name": "Content-Type", "value": "application/json-amazonui-streaming"}],
                "&&&".join(json.dumps(command) for command in commands).encode())

    def _stepper_change(self, request):
        headers = [{"name": "Access-Control-Allow-Origin", "value": "https://" + SITE},
                   {"name": "Access-Control-Allow-Credentials", "value": "true"},
                   {"name": "Access-Control-Allow-Methods", "value": "PUT"},
                   {"name": "Access-Control-Allow-Headers",
                    "value": "accept, anti-csrftoken-a2z, content-type, x-api-csrf-token"},
                   {"name": "Content-Type", "value": "application/json"}]
        if request["method"] == "OPTIONS":
            return 200, headers, b""
        for item in json.loads(request["post"])["items"]:
            self._set(item["id"], item["quantity"])
        return 200, headers, json.dumps({"entity": {"count": {"entity": {"items": self._count()}}}}).encode()

    def _set(self, item, quantity):
        if asin := self._asin(item):
            self.quantities[asin] = int(quantity)
            if not self.quantities[asin]:
                del self.quantities[asin]

    def _asin(self, item):
        # None for an item already removed, which a page opened earlier may still show
        return next((asin for asin in self.quantities if _id(asin) == item), None)

    def _new_list(self, name, asin):
        product, price = self.products[asin], _dollars(self.products[asin].price)
        answer = json.loads(self.new_list[1])
        image = answer["imageUrl"].replace(_find(PICTURE, answer["imageUrl"]), product.image)
        list_id = _id("list %d" % len(self.lists))[-12:].upper()
        message = answer["htmlMessage"]
        for pattern, value in ((r"item added to ([^<]*)<", html.escape(name)),
                               (r'<img alt="" src="([^"]+)"', image),
                               (r'id="wl-huc-title-holder">([^<]*)<', html.escape(product.title)),
                               (r'id="wl-huc-price-holder"[^>]*>([^<]*)<', price),
                               (r"/hz/wishlist/ls/(\w+)", list_id)):
            message = _put(pattern, value, message)
        self.lists.append(_List(list_id, name, asin))
        return self._json({**answer, "listExternalId": list_id, "listName": name, "itemTitle": product.title,
                           "priceAtAdd": price, "imageUrl": image, "htmlMessage": message,
                           "heartsV2ToastMessage": "Item saved to " + name, "defaultList": len(self.lists) == 1})

    def _list_page(self, path, query):
        named = re.search(r"/ls/(\w+)(?:/|$)", path)
        shown = [each for each in self.lists if not named or each.id == named[1]]
        headers, page = self.list
        if not self.lists and not named:
            page = _without('<div class="wl-list selected"', page)
            for part in amazon_search.children(page, _match('<div id="content-right"', page).start()):
                page = page.replace(part, "")
            page = _put('<div id="content-right"[^>]*>()', NO_LISTS, page)
            return 200, headers, self._counted(page).encode()
        if not shown or query.keys() & {"filter", "sort", "itemSearchKeyword"}:
            return NOT_SHOWN
        list_id, name, asin = shown[0]
        entry = _find(r'(<div class="wl-list selected">.*?</a>\s*</div>)', page)
        entries = []
        for each in self.lists:
            shown_entry = _put(r'id="wl-list-entry-title-[^>]*>\s*([^<]*?)\s*<', html.escape(each.name), entry)
            if each.id != list_id:
                shown_entry = shown_entry.replace("wl-list selected", "wl-list")
            if each != self.lists[0]:
                shown_entry = _put(r'(<span id="list-default-collaborator-label".*?</span>)', "", shown_entry)
            entries.append(re.sub(r"(?<=[-/])%s\b" % _find(r"/ls/(\w+)", entry), each.id, shown_entry))
        page = page.replace(entry, "".join(entries))
        page = _put(r'id="profile-list-name"[^>]*>([^<]*)<', html.escape(name), page)
        page = _put(r"Item was added to ([^<]*)<", html.escape(name), page)
        page = page.replace(_find(r'value="(\w+)" id="listId"', page), list_id)
        return 200, headers, self._counted(self._list_item(asin, page)).encode()

    def _list_item(self, asin, page):
        recorded = _find(r'data-csa-c-item-id="(\w+)" data-csa-c-item-type="asin"', page)
        if asin == recorded:
            return page
        product = self.products[asin]
        for part in (r'(<span id="item-byline-.*?</span>)', r'(<span class="wl-deal-rich-badge" .*?</a>\s*</span>)',
                     r'(<span data-csa-c-element-id="list-common-wishlist-item-info-delivery-badge".*?)'
                     r'</div>\s*</div>\s*<div class="a-row a-spacing-micro',
                     r'<div class="a-row a-spacing-micro wl-deal-price-and-striked-price">(.*?)</div>'):
            page = _put(part, "", page)
        page = _put(r'(<span id="twisterText".*?)</div>',
                    '<i class="a-icon a-icon-text-separator" role="img" aria-label="|"></i>'.join(
                        '<span id="twisterText" class="a-size-small"> %s : %s </span>' % choice
                        for choice in product.choices), page)
        page = _put(r'data-itemId="\w+" data-price="([\d.]+)"', _dollars(product.price)[1:], page)
        page = _priced('id="itemPrice_', product.price, page)
        if not product.stars:
            page = _put(r'(<span[^>]*data-action="a-popover"[^>]*average-customer-reviews.*?id="review_count_.*?</a>)',
                        "", page)
        page = _starred("small", product.stars, page)
        page = re.sub(r'(id="review_count_\w+" aria-label=")[\d,]+("[^>]*>\s*)[\d,]+',
                      r"\g<1>%s\g<2>%s" % (product.reviews, product.reviews), page)
        for old, new in ((_find(r'id="itemName_\w+"[^>]* title="([^"]+)"', page), html.escape(product.title)),
                         (_find(r'id="itemImage_.*?/images/I/([^."/]+)\.', page), product.image), (recorded, asin)):
            page = page.replace(old, new)
        return page


def sold(page):
    return 'name="items[0.base][customerVisiblePrice][amount]"' in page


def opened(page):
    choices = re.findall(r'>\s*([^<>:]+):\s*</span>\s*<span id="inline-twister-expanded-dimension-text-(\w+)"'
                         r'[^>]*>\s*([^<]+?)\s*<', page)
    order = json.loads(_find(r'"dimensions" : (\[[^]]*\])', page)) if choices else []
    choices.sort(key=lambda choice: order.index(choice[1]))
    rated = re.search(r'id="acrPopover"[^>]*title="([\d.]+) out of.*?id="acrCustomerReviewText"[^>]*>\(([\d,]+)\)',
                      page, re.S)
    return _find(r'name="items\[0\.base\]\[asin\]" value="(\w+)"', page), _Product(
        html.unescape(_find(r'value="([^"]+)" id="productTitle"/>', page)),
        _find(r'/images/I/([^."/]+)\.[^"]*" id="landingImage"', page),
        _cents(_find(r'name="items\[0\.base\]\[customerVisiblePrice\]\[amount\]" value="([\d.]+)"', page)),
        _find(r'name="merchantID" value="(\w+)"', page),
        _find(r'primary-availability-message[^"]*">\s*([^<]*?)\s*<', page),
        tuple((label, value) for label, _, value in choices), *(rated.groups() if rated else ()))


def _template(url):
    url = urllib.parse.urlsplit(url)
    if url.hostname != SITE:
        return None
    if re.fullmatch(CART_PAGE, url.path):
        return "cart"
    return next((name for start, name in (
        ("/cart/add-to-cart/ref=", "confirmation"), ("/cart/ewc/compact", "side cart"),
        ("/hz/wishlist/create/newlist", "new list"), ("/hz/wishlist/ls", "list")) if url.path.startswith(start)), None)


def _picture(url):
    found = re.search(PICTURE, url)
    return found and found[1]


def page_key(url):
    if name := _template(url):
        return name
    url = urllib.parse.urlsplit(url)
    if url.hostname != SITE:
        return None
    if url.path in ("/cart/add-to-cart", "/cart/smart-wagon"):
        return "confirmation"
    if product := re.search(r"/(?:dp|gp/product)/(\w{10})(?:/|$)", url.path):
        return product[1]
    return amazon_search.read(url.geturl()) if re.match(r"/s(?:/|$)", url.path) else None


def _kind(url):
    key = page_key(url)
    if isinstance(key, amazon_search.Asked):
        return "search"
    return "product" if key and re.fullmatch(r"\w{10}", key) else key


def _match(pattern, page):
    if found := re.search(pattern, page, re.S):
        return found
    raise ValueError("the recorded page has no " + pattern)


def _find(pattern, page):
    return _match(pattern, page)[1]


def _put(pattern, value, page):
    found = _match(pattern, page)
    return page[:found.start(1)] + value + page[found.end(1):]


def _priced(place, cents, page):
    whole, fraction = _dollars(cents)[1:].split(".")
    page = _put(place + r'.*?class="a-offscreen">([^<]+)<', _dollars(cents), page)
    page = _put(place + r'.*?class="a-price-whole">([\d,]+)<', whole, page)
    return _put(place + r'.*?class="a-price-fraction">(\d+)<', fraction, page)


def _starred(size, stars, page):
    halves = "%g" % (round(float(stars or 0) * 2) / 2)  # there is a picture for each half star
    page = re.sub(r"(?<=a-star-%s-)[\d-]+" % size, halves.replace(".", "-"), page)
    return re.sub(r"[\d.]+(?= out of 5 stars)", stars, page)


def _without(start, page):
    return page.replace(amazon_search.element(page, _match(start, page).start()), "")


def _toward_free(page, subtotal):
    if subtotal < FREE_DELIVERY:
        return _put(r'Add\s+<span class="a-color-price sc-white-space-nowrap">(\$[\d.]+)',
                    _dollars(FREE_DELIVERY - subtotal), page)
    return _put(r'<div class="a-row sc-sss">(.*?</script>[^<]*</span>)', "", page)


def _stepped(line, quantity):
    for pattern in (r'data-quantity="(\d+)"', r'data-old-value="(\d+)"', r'data-displaystring="(\d+)"',
                    r'data-steppervalue="(\d+)"', r'data-a-selector="inner-value">(\d+)<',
                    r'a-stepper-value-live">(\d+)<', r'value="(\d+)" autocomplete="off" name="quantityBox"'):
        line = _put(pattern, str(quantity), line)
    line = re.sub(r"(?<=Quantity is )\d+", str(quantity), line)
    if quantity > 1:
        fewer = _find(r'data-decrementlabel="([^"]*)"', line)
        line = _put(r'data-a-decrement-status="(\w+)"', "normal", line)
        line = _put(r'<button aria-label="([^"]*)"[^>]*data-action="a-stepper-decrement"', fewer, line)
        line = _put(r'data-a-selector="decrement-icon" class="a-icon a-icon-small-(trash)"', "remove", line)
    return line


def _id(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, name))


def _items(count):
    return "%d item%s" % (count, "" if count == 1 else "s")


def _cents(amount):
    return round(float(amount) * 100)


def _dollars(cents):
    return "${:,.2f}".format(cents / 100)
