"""Target's shelf for a replayed run: Shelf answers any search from the products the recorded searches list, and the
page of each of those products. target.py serves it.

A recorded search or page is served as it is; every other has only what is known of its products: no banners or
recommendations (a product recorded only as an ad keeps its Sponsored label), and on a product's page no description,
reviews, returns policy or other sizes. A filter that no listed product is known to meet finds nothing. The cart's page
at an address with a query is the one recorded without. Left out: suggestions while typing, a search within one
category, the filters that the listings do not settle (UNTOLD, and those by seller; some listings say "New lower price",
but also where Target does not offer that filter), the stores near a ZIP code whose list was not recorded, and most of a
recorded search's later pages, whose products no recording lists.

At a store other than that of the recorded searches, an answer recorded there for the product is served as it is. Any
other is the one for the recorded store without what that store has: its pickup and stock lines, its count of pieces
left and the recommendations. A product's page says that it can be picked up nearby where a recorded list of stores has
it, and otherwise nothing of pickup. Where a product has such a list, a store near a recorded ZIP code that is on none
of its lists is assumed to be out of it, and the page says so if the recorded store was out of it too. The filters on
pickup and stores find only what such a list says the store has. Assumed too: prices, delivery and shipping are the same
at every store; the sorts by best seller and newest, for which the recording marks only some products, keep the order of
relevance; a filter by stars means that many and up, and Get it today means what same-day delivery brings. A made page,
at any store, leaves off a way to get the product that is offered if no recorded page offers it, and one not offered if
none shows shipping not offered.
"""

import collections
import copy
import html
import itertools
import json
import math
import re
import typing
import urllib.parse

from suites import fakes

LAYOUTS = "/cdui_orchestrations/v1/pages/"
LATE = LAYOUTS + "pdp/deferred_enrichment/modules"  # what a product's page fills in later, its price and stock
FLAGS = "/sapphire/runtime/api/v1/raw/www.target.com"  # the experiments a page is in, before the page's own path
PAGE_SIZE = 24
STORE_FILTERS = {"buy online & pick up", "in stores"}
UNTOLD = {"2-4", "5 - 7", "all deals", "buy and save", "giftcard with purchase", "keto", "lactose free", "new",
          "new lower price", "no certified synthetic colors", "precut", "target brands", "top rated", "weekly ad"}
SORTS = {"relevance": None, "Featured": None, "bestselling": None, "newest": None,
         "PriceLow": lambda tile: _lowest(tile), "PriceHigh": lambda tile: -_lowest(tile),
         "RatingHigh": lambda tile: -_rating(tile["product_summary"])["average"]}
BUY_BOX = {"ProductDetailFulfillment": "three_up_sections", "ProductDetailAddToCart": "add_to_cart_sections"}
# What a results page shows besides its results, each fitted to the words recorded.
EXTRAS = {"GlobalRecommendedProducts", "ListingPageBubbleFilters", "ListingPageDisplayAd",
          "ListingPageInGridContentPoolStory", "ListingPageRecommendedProducts", "ListingPageFireflyEvents"}
# The modules a made product page keeps of the recorded one: those the same for any product, and those rewritten.
KEPT = {"ProductDetailImageGallery", "ProductDetailTitle",
        "ProductDetailReviewsAndQuestions", "ProductDetailPrice", "ProductDetailFulfillment", "ProductDetailAddToCart",
        "ProductDetailAddToRegistry", "ProductDetailAddToList", "ProductDetailAccordion",
        "ProductDetailPriceMatchAndStoreInfo"}
STORE_ONLY = {"GlobalRecommendedProducts", "ProductDetailAvailabilitySneakPeek"}


class _Search(typing.NamedTuple):
    headers: dict
    text: str
    tcins: list


class _Tile(typing.NamedTuple):
    shown: dict  # as the results page draws it
    listed: dict  # the product, as the same answer lists it beside the tiles
    words: str  # the search it is from


class Found(typing.NamedTuple):
    """One page of what a search finds: the tcins (Target's product ids) on it, and its place among the pages."""
    tcins: list
    paging: dict | None  # None for a recorded page, served as it is


class Shelf:
    def __init__(self, folder, recorded):
        self.searches = {}  # the words of a search -> its _Search
        self.tiles = {}  # tcin -> its _Tile, one that is no ad if there is one
        self.options = {}  # a filter's id -> (its group's id, its name)
        self.boxes = {}  # (module, way to get a product, whether offered) -> a recorded buy box's part for it
        self.products = {}  # tcin -> a product that can be added to a cart, as a search or a product's page gives it
        self.pages = {}  # tcin, or the parent of its sizes -> the address of the recorded page that shows it
        self.late = collections.defaultdict(dict)  # page context -> {place in the page: the module filled in there}
        self.sold_at = {}  # (tcin, store) -> the headers and answer recorded for the product's page at the store
        self.stocked = collections.defaultdict(set)  # tcin -> the stores that a recorded list says have it for pickup
        self.near = {}  # a ZIP code -> the address that the list of the stores near it was recorded at
        self.stores = {}  # a store's id -> the headers of such a list, and the store as it gives it
        self.flags = {}  # "/s" or "/p", the kind of a page -> an address its flags were recorded at
        drawn = []  # the answers the recorded product pages came with
        for entry in recorded:
            url = urllib.parse.urlsplit(entry["url"])
            path, asked = url.path, dict(urllib.parse.parse_qsl(url.query))
            if is_page(entry) and path == "/s":
                self.results_page = entry["url"]
            elif is_page(entry) and path.startswith("/p/"):
                self.product_page = entry["url"]
                drawn.append(_embedded(fakes.body(folder, entry).decode()))
                product = _core(drawn[-1])
                for each in (product, *product.get("children", ())):
                    self.pages.setdefault(each["tcin"], entry["url"])
            elif path.startswith(FLAGS):
                self.flags.setdefault(path.removeprefix(FLAGS)[:2], entry["url"])
            elif path.startswith(LAYOUTS + "slp"):  # a search, or what its page fills in later
                text = fakes.body(folder, entry).decode()
                if path == LAYOUTS + "slp":
                    self.store = asked["store_id"]
                    self._learn_search(entry["headers"], text)
                self._learn_products(json.loads(text))
            elif path in (LAYOUTS + "pdp", LATE):
                answer = json.loads(fakes.body(folder, entry))
                self._learn_boxes(answer)
                if path == LATE:
                    late = self.late[json.loads(entry["post"])["page_context"]]
                    for module in answer["modules"]:
                        late.setdefault(module["module_placement_id"], module)
                else:
                    self.sold_at[asked["tcin"], asked["store_id"]] = entry["headers"], answer
            elif path.endswith("/fiats_v1"):
                self.stocked[asked["tcin"]] |= {
                    store["location_id"] for store in json.loads(fakes.body(folder, entry))["data"][
                        "fulfillment_fiats"]["locations"] if _in_stock(store["order_pickup"])}
            elif path.endswith("/nearby_stores_v1"):
                self.near[asked["place"][:5]] = entry["url"]
                for store in json.loads(fakes.body(folder, entry))["data"]["nearby_stores"]["stores"]:
                    self.stores[store["store_id"]] = entry["headers"], store
        self.chosen = self.store
        self.product_answer = [answer for (_, store), answer in self.sold_at.items() if store == self.store][-1]
        self.store_name = next(store["store"]["location_name"] for tile in self.tiles.values()
                               for store in tile.shown["product_summary"]["fulfillment"]["store_options"]
                               if store["location_id"] == self.store)
        for answer in drawn:
            self._learn_sizes(answer)
        self.words = {tcin: _words(tile.shown["product_summary"]["item"]["product_description"]["title"])
                      for tcin, tile in self.tiles.items()}
        for words, search in self.searches.items():  # so "scallion bunch" finds the green onions
            for tcin in [tcin for tcin in search.tcins if not _is_ad(self.tiles[tcin].shown)][:5]:
                self.words[tcin] |= _words(words)
        self.spread = collections.Counter(word for words in self.words.values() for word in words)

    def _learn_search(self, headers, text):
        answer = json.loads(text)
        found = _found(answer)
        words = found["search_response"]["metadata"]["keyword"].lower()
        tiles = _module(answer, "ListingPageProductGrid")["items"]
        self.searches.setdefault(words, _Search(headers, text, list(dict.fromkeys(tile["tcin"] for tile in tiles))))
        for tile, product in zip(tiles, found["products"], strict=True):
            tcin = tile["tcin"]
            if tcin not in self.tiles or _is_ad(self.tiles[tcin].shown) and not _is_ad(tile):
                self.tiles[tcin] = _Tile(tile, product, words)
        for group in _module(answer, "ListingPageFilterBar")["available_facet_list"]:
            for option in group["options"]:
                if "id" in option:
                    self.options[option["id"]] = group["facet_id"], html.unescape(option["display_name"])

    def _learn_products(self, answer):
        for each in _dicts(answer):
            # An answer lists its results twice, once without the handling a cart line needs. A seller's own product has
            # no dpci, Target's own item number, and no recording shows a cart line without one.
            if ("fulfillment" in each and "current_retail" in each.get("price", {})
                    and {"handling", "dpci"} <= each["item"].keys()):
                self.products.setdefault(each["tcin"], each)

    def _learn_boxes(self, answer):
        for module in _modules(answer):
            if sections := BUY_BOX.get(module["module_type"]):
                for box in module["module_data"]["data_by_tcin"]:
                    for part in box[sections]:
                        button = part.get("add_to_cart_element", {}).get("element_type")
                        offered = part["enabled"] if "enabled" in part else button == "ADD_TO_CART_BUTTON"
                        if "Available near you" in _lines(part):  # at other stores than the one set
                            continue
                        self.boxes.setdefault((module["module_type"], part["fulfillment_type"], offered), part)

    def _learn_sizes(self, answer):
        sizes = collections.defaultdict(dict)
        for module in _modules(answer) + list(self.late.get(answer["page_context"], {}).values()):
            if module["module_type"].startswith("ProductDetailWebDatasource"):
                for each in _dicts(module["module_data"]):
                    if each.get("__typename") == "Product":
                        sizes[each["tcin"]].update(each)
        for tcin, size in sizes.items():
            if "fulfillment" in size and "current_retail" in size.get("price", {}):
                self.products.setdefault(tcin, size)

    def page(self, request, recorded):
        """The page at an address of a search or a product that was not recorded there: another's, in whose data its
        words or its product stand instead, so that its scripts ask for the right results or product."""
        url = urllib.parse.urlsplit(request["url"])
        if url.path == "/cart":
            return recorded(**{**request, "url": url._replace(query="").geturl()})
        query = dict(urllib.parse.parse_qsl(url.query))
        if url.path == "/s" and "searchTerm" in query:
            status, headers, page = recorded(**{**request, "url": self.results_page})
            return status, headers, _results_page(page.decode(), query).encode()
        if not (address := product_id(request["url"])):
            return None
        parent = address.removeprefix("A-")
        shown = query.get("preselect") or parent
        if known := self.pages.get(shown) or self.pages.get(parent):
            status, headers, page = recorded(**{**request, "url": known})
            return status, headers, _addressed(page.decode(), url.path, query).encode()
        tcin = self.sold_as(shown)
        if tcin is None:
            return None
        status, headers, page = recorded(**{**request, "url": self.product_page})
        return status, headers, _product_page(page.decode(), url.path, query, self.title(tcin)).encode()

    def note_store(self, url):
        url = urllib.parse.urlsplit(url)
        if url.path.startswith(LAYOUTS):
            self.chosen = dict(urllib.parse.parse_qsl(url.query)).get("store_id", self.chosen)

    def call(self, request, recorded):
        url = urllib.parse.urlsplit(request["url"])
        # A product's page may first name no store.
        asked = {"store_id": self.chosen, **dict(urllib.parse.parse_qsl(url.query))}
        if url.path.endswith("/nearby_stores_v1") and (near := self.near.get(asked.get("place", "")[:5])):
            return recorded(**{**request, "url": near})
        if url.path.endswith("/store_location_v1") and asked["store_id"] in self.stores:
            headers, store = self.stores[asked["store_id"]]
            return 200, headers, json.dumps({"data": {"store": store}}).encode()
        if url.path == LATE and request["method"] == "POST":
            return self._late_modules(json.loads(request["post"]), asked["tcin"], asked["store_id"])
        if url.path == LAYOUTS + "slp":
            return self._results(asked)
        if url.path == LAYOUTS + "pdp":
            return self._at_store(asked["tcin"], asked["store_id"], recorded)
        if url.path.startswith(FLAGS):
            return recorded(**{**request, "url": self.flags.get(url.path.removeprefix(FLAGS)[:2], request["url"])})
        return None

    def _late_modules(self, asked, tcin, store):
        # A page asks for its modules in other groups each time it loads.
        known = self.late.get(asked["page_context"], {})
        if store != self.store:
            known = {place: self._elsewhere(module, tcin, store) for place, module in known.items()
                     if module["module_type"] not in STORE_ONLY}
            if there := self.sold_at.get((tcin, store)):
                known.update({module["module_placement_id"]: module for module in _modules(there[1])})
        modules = [known[each["module_placement_id"]] for each in asked["modules"]
                   if each["module_placement_id"] in known]
        if not modules:
            return None
        return 200, self.product_answer[0], json.dumps({"modules": modules, "extensions": {}}).encode()

    def _at_store(self, sold_id, store, recorded):
        if there := self.sold_at.get((sold_id, store)):
            return 200, there[0], json.dumps(there[1]).encode()
        if sold_id in self.pages:
            page = recorded(method="GET", url=self.pages[sold_id], post=None, type="Document")[2].decode()
            answer = _embedded(page)
        else:
            answer = self._product(sold_id)
        if answer is None:
            return None
        if store != self.store:
            for modules in _groups(answer):
                modules[:] = [self._elsewhere(module, sold_id, store) for module in modules
                              if module["module_type"] not in STORE_ONLY]
            answer["data_source_modules"] = [self._elsewhere(module, sold_id, store)
                                             for module in answer["data_source_modules"]]
        return 200, self.product_answer[0], json.dumps(answer).encode()

    def _elsewhere(self, module, tcin, store):
        module, kind = copy.deepcopy(module), module["module_type"]
        if not module.get("module_data"):
            return module
        if kind.endswith("FulfillmentAndVariations"):
            _leave_store(module["module_data"]["data"]["product"])
        stocked = self.stocked.get(tcin)
        known_out = stocked and store in self.stores and store not in stocked
        for box in module["module_data"]["data_by_tcin"] if kind in BUY_BOX else ():
            parts = box[BUY_BOX[kind]] = [part for part in box[BUY_BOX[kind]]
                                          if part["fulfillment_type"] != "PICKUP" or stocked]
            for part in parts:
                if "cta_lines" in part:
                    for line in part["cta_lines"]:
                        if known_out and _line(line) == "Out of stock at " + self.store_name:
                            line["contents"][0]["insert"]["text"] = (
                                "Out of stock at " + self.stores[store][1]["location_name"])
                    part["cta_lines"] = [line for line in part["cta_lines"] if self.store_name not in _line(line)
                                         and not re.fullmatch(r"Only \d+ left", _line(line))]
            if box.get("default_fulfillment_type") == "PICKUP" and not stocked:
                box["default_fulfillment_type"] = "SHIPPING"
        return module

    def _tile(self, tcin, store):
        tile = self.tiles[tcin]
        if store == self.store:
            return tile
        tile = copy.deepcopy(tile)
        for node in _dicts(tile.shown["sections"]):
            if isinstance(node.get("content"), list):
                node["content"] = [each for each in node["content"] if not each["__typename"] == "ProductListingText"
                                   or not self._names_store(_line(each["label"]))]
        _leave_store(tile.shown["product_summary"])
        _leave_store(tile.listed)
        return tile

    def _names_store(self, text):
        return text.startswith(("Pickup ", "Visit store")) or self.store_name in text

    def found(self, asked):
        """What a search finds, asked being its call's parameters; None for a sort, filter or category that can't be
        told from what is known of the products."""
        words = asked["keyword"].strip().lower()
        sort, start, filters = asked.get("sort_by_option", "relevance"), int(asked["offset"]), _filters(asked)
        # A search in all categories may name them, as 0|All|matchallpartial|all categories.
        if not asked.get("category", "0").startswith("0"):
            return None
        store = asked.get("store_id", self.store)
        if sort not in SORTS or not all(map(self._told, filters)):
            return None
        recorded = self.searches.get(words) if sort == "relevance" and not filters else None
        if recorded and not start and store == self.store:
            return Found(recorded.tcins, None)
        groups = collections.defaultdict(list)
        for each in filters:
            groups[self.options[each][0]].append(each)
        tcins = [tcin for tcin in self._ranked(words)
                 if all(any(self._meets(tcin, each, store) for each in group) for group in groups.values())]
        if SORTS[sort]:
            tcins.sort(key=lambda tcin: SORTS[sort](self.tiles[tcin].shown))
        # A recorded search's first page keeps the length it was recorded with, ads included.
        first = len(recorded.tcins) if recorded else PAGE_SIZE
        page = start // PAGE_SIZE
        end = first + page * PAGE_SIZE
        return Found(tcins[end - PAGE_SIZE if page else 0:end], {
            "count": PAGE_SIZE, "current_page": page + 1, "offset": start,
            "total_pages": 1 + math.ceil(max(0, len(tcins) - first) / PAGE_SIZE), "total_results": len(tcins)})

    def _told(self, option):
        if option not in self.options:
            return False
        group, name = self.options[option]
        return group != "d_sellers_all" and name.lower() not in UNTOLD

    def _filters_store(self, option):
        return option in self.options and self.options[option][1].lower() in STORE_FILTERS

    def _results(self, asked):
        found = self.found(asked)
        if found is None:
            return None
        words = asked["keyword"].strip().lower()
        pool = self._ranked(words)
        nearest = self.tiles[pool[0]].words if pool else next(iter(self.searches))
        like = self.searches.get(words) or self.searches[nearest]
        if found.paging is None:
            return 200, like.headers, like.text.encode()
        return 200, like.headers, json.dumps(self._listing(json.loads(like.text), asked, pool, found)).encode()

    def _ranked(self, words):
        """The tcins a search finds: those recorded for it, in Target's order, then those whose titles hold the words,
        a rare word counting up to twice as much as a common one, down to half of the best match."""
        asked = _words(words)
        scores = {tcin: sum(2 - math.log(self.spread[word], len(self.words)) for word in asked & held)
                  for tcin, held in self.words.items()}
        best = max(scores.values())
        matches = [tcin for tcin in sorted(scores, key=lambda tcin: -scores[tcin]) if scores[tcin] >= best / 2 > 0]
        return list(dict.fromkeys((self.searches[words].tcins if words in self.searches else []) + matches))

    def _meets(self, tcin, option, store=None):
        if option not in self.options:
            return False
        if self._filters_store(option) and store not in (None, self.store):
            return store in self.stocked.get(tcin, ())
        group, name = self.options[option]
        name = name.lower()
        tile = self.tiles[tcin].shown
        product = tile["product_summary"]
        if group.startswith("d_price"):
            low, *high = map(float, re.findall(r"[\d.]+", name))
            return low <= _lowest(tile) <= (high[0] if high else math.inf)
        if group == "d_rating":
            return _rating(product)["average"] >= int(name)
        offers = _offers(product)
        ways = {"buy online & pick up": offers["PICKUP"], "same day delivery": offers["DELIVERY"],
                "get it today": offers["DELIVERY"],
                "shipping": offers["SHIPPING"],
                "in stores": product["fulfillment"]["store_options"][0]["in_store_only"]}
        if group == "d_channel":
            return name == "include out of stock" or _in_stock(ways.get(name))
        item = product["item"]
        known = {value["name"].lower() for each in item.get("merchandise_type_attributes", ())
                 for value in each["values"] if "name" in value}
        known.add(html.unescape(item.get("primary_brand", {}).get("name", "")).lower())
        known.add("eligible" if item["compliance"].get("is_snap_eligible") else "")
        known.add(product["price"]["formatted_current_price_type"])
        return name in known

    def _listing(self, answer, asked, pool, found):
        words, sort, filters = asked["keyword"], asked.get("sort_by_option", "relevance"), _filters(asked)
        store = asked.get("store_id", self.store)
        tiles, paging = [self._tile(tcin, store) for tcin in found.tcins], found.paging
        for modules in _groups(answer):
            modules[:] = [module for module in modules if module["module_type"] not in EXTRAS]
        title = _module(answer, "ListingPageTitle")
        title["title"] = title["breadcrumbs"][-1]["title"] = words
        _module(answer, "ListingPageResultsCount")["message_lines"][1:] = []
        count, about = _module(answer, "ListingPageResultsCount")["message_lines"][0]["contents"]
        count["insert"]["text"] = "%d result%s" % (paging["total_results"], "" if paging["total_results"] == 1 else "s")
        about["insert"]["text"] = " for “%s”" % words
        pagination = _module(answer, "ListingPagePagination")
        pagination.update({name: paging[name] for name in pagination})
        _module(answer, "ListingPageProductGrid").update(
            index_of_first_non_sponsored_item=0,
            items=[{**tile.shown, "index": index} for index, tile in enumerate(tiles)])
        for module in _modules(answer):
            if module["module_type"] == "ListingPageFilterBar":
                self._offer_filters(module["module_data"], sort, filters, pool, store)
        listing = _found(answer)
        listing["products"] = [tile.listed for tile in tiles]
        listing["search_response"]["metadata"].update(paging, keyword=words, sort_by=sort)
        listing["search_response"]["facet_list"] = [
            group for group in listing["search_response"]["facet_list"]
            if any(self._meets(tcin, option.get("id")) for option in group["options"] for tcin in pool)]
        return answer

    def _offer_filters(self, bar, sort, filters, pool, store):
        for group in bar["available_facet_list"]:
            group["options"] = [option for option in group["options"]
                                if any(self._meets(tcin, option.get("id"), store) for tcin in pool)]
        bar["available_facet_list"] = [group for group in bar["available_facet_list"] if group["options"]]
        left = {group["facet_id"] for group in bar["available_facet_list"]}
        bar["other_facets"] = [group for group in bar["other_facets"] if group["id"] in left]
        applied = [(option, *self.options[option]) for option in filters]
        bar.update(
            sort_by=sort, applied_filter_count=len(filters),
            applied_fulfillment_facet_id=next((option for option, group, _ in applied if group == "d_channel"), None),
            bread_box_list=[{"facet_id": group, "values": [{"id": option, "label": name}]}
                            for option, group, name in applied])
        bar["row_2"]["applied_facet_list"] = [{"id": option, "group_id": group, "label": name}
                                              for option, group, name in applied if group != "d_channel"]
        bar["row_1"]["facet_options"] = [option for option in bar["row_1"]["facet_options"]
                                         if store == self.store or not self._filters_store(option["id"])
                                         or option["id"] in filters
                                         or any(self._meets(tcin, option["id"], store) for tcin in pool)]
        for option in bar["row_1"]["facet_options"]:
            option["applied"] = option["id"] in filters

    def _product(self, sold_id):
        tcin = self.sold_as(sold_id)
        if tcin is None:
            return None
        answer = copy.deepcopy(self.product_answer[1])
        product = self.tiles[tcin].shown["product_summary"]
        item, title = product["item"], product["item"]["product_description"]["title"]
        for modules in _groups(answer):
            modules[:] = [module for module in modules if module["module_type"] in KEPT]
        base = {"__typename": "Product", "tcin": tcin}
        sources = {
            "Core": {"fast_selling": product["fast_selling"], "ornaments": product.get("ornaments", []),
                     "ratings_and_reviews": {"statistics": {"rating": _rating(product)}},
                     # As a product with no other sizes (SA, stand alone), since the others' prices aren't known.
                     "item": {**item, "relationship_type_code": "SA"}},
            "FulfillmentAndVariations": {"fulfillment": {**product["fulfillment"], "product_id": tcin},
                                         "store_positions": product.get("store_positions", [])},
            "WithStore": {"price": product["price"], "free_shipping": product["free_shipping"]},
            "Personalized": {"promotions": [], "marketing_events": []}, "CircleOffers": {}}
        images = item["enrichment"]["image_info"]
        gallery = [{"__typename": "ProductGalleryAssetImage", "url": image["url"],
                    "alternate_text": image.get("alt_text", "")}
                   for image in [images["primary_image"], *images.get("alternate_images", [])]]
        shown = {"ProductDetailTitle": {"title": title},
                 "ProductDetailPrice": {"data_by_tcin": [{"tcin": tcin, "price_display": _price(product["price"])}]},
                 "ProductDetailFulfillment": {"data_by_tcin": [self._box("ProductDetailFulfillment", tcin)]},
                 "ProductDetailAddToCart": {"data_by_tcin": [self._box("ProductDetailAddToCart", tcin)]}}
        for name, data in sources.items():
            shown["ProductDetailWebDatasource" + name] = {"data": {"product": {**base, **data}}}
        for module in _modules(answer):
            data = module.get("module_data")
            if module["module_type"] in shown:
                data.update(shown[module["module_type"]])
            elif module["module_type"] == "ProductDetailImageGallery":
                data["data_by_tcin"][0]["tcin"] = tcin
                data["data_by_tcin"][0]["product_gallery"].update(assets=gallery, accessibility_label=title)
            elif module["module_type"] == "ProductDetailReviewsAndQuestions":
                _rate(data, tcin, product)
        return answer

    def _box(self, module, tcin):
        tile = self.tiles[tcin].shown
        lines = [[part["insert"].get("text", "") for part in node["contents"]] for node in _dicts(tile["sections"])
                 if node.get("__typename") == "TextQuill"]
        when = {line[0].strip().upper(): line[1] for line in lines if len(line) == 2}  # PICKUP: "ready within 2 hours"
        offers = _offers(tile["product_summary"])
        parts = []
        for way, offer in offers.items():
            offered = _in_stock(offer)
            # Shipping's is the only part not offered that is plainly off: the others' ask to sign in or for a store.
            if (recorded := self.boxes.get((module, way if offered else "SHIPPING", offered))) is None:
                continue
            part = copy.deepcopy(recorded)
            part["fulfillment_type"] = way
            if element := part.get("add_to_cart_element"):
                element["tcin"] = tcin
                button = element.get("add_to_cart_button") or element["call_to_action_component"]
                button["accessibility_label"] = "Add to cart " + self.title(tcin)
            else:
                for cell in (part["selected_cell"], part["unselected_cell"]):
                    cell["title"]["contents"][0]["insert"]["text"] = way.capitalize()
                    if offered:
                        cell["tagline"]["contents"][0]["insert"]["text"] = _sentence(when.get(way, "available"))
                if offered:
                    part["cta_lines"][1]["contents"][0]["insert"]["text"] = _sentence(when.get(way, "available"))
            parts.append(part)
        box = {"tcin": tcin, BUY_BOX[module]: parts}
        if module == "ProductDetailFulfillment":
            first = next((part["fulfillment_type"] for part in parts if part["enabled"]), "PICKUP")
            return {**box, "default_fulfillment_type": first}
        return {**box, "show_find_alternative": False}

    def title(self, tcin):
        return html.unescape(self.tiles[tcin].shown["product_summary"]["item"]["product_description"]["title"])

    def sold_as(self, sold_id):
        """The tcin of the product with this id, or of the size listed of the product whose sizes share it."""
        if sold_id in self.tiles:
            return sold_id
        return next((tcin for tcin, tile in self.tiles.items()
                     if tile.shown["product_summary"].get("parent", {}).get("tcin") == sold_id), None)


def is_page(entry):
    return entry["type"] == "Document" and urllib.parse.urlsplit(entry["url"]).hostname == "www.target.com"


def product_id(url):
    found = re.match(r"https://www\.target\.com/p/[^?]*-/(A-\d+)", url)
    return found and found[1]


def _filters(asked):
    return [each for each in re.split(r"[Z,]", asked.get("applied_facets", "")) if each]


def _offers(product):
    offered = product["fulfillment"]
    return {"PICKUP": offered["store_options"][0]["order_pickup"], "DELIVERY": offered["scheduled_delivery"],
            "SHIPPING": offered["shipping_options"]}


def _dicts(value):
    """Every dict in value, itself included, however deep."""
    if isinstance(value, dict):
        yield value
        value = list(value.values())
    if isinstance(value, list):
        for item in value:
            yield from _dicts(item)


def _groups(answer):
    return [group["modules"] for zone in answer["layout"]["zones"] for group in zone["module_groups"]]


def _modules(answer):
    modules = answer.get("modules") or [*answer["data_source_modules"], *itertools.chain(*_groups(answer))]
    return [module for module in modules if module.get("module_data")]


def _module(answer, name):
    return next(module["module_data"] for module in _modules(answer) if module["module_type"] == name)


def _found(answer):
    return _module(answer, "SearchWebDataSource")["search_response"]


def _core(answer):
    return _module(answer, "ProductDetailWebDatasourceCore")["data"]["product"]


def _line(quill):
    return "".join(part["insert"].get("text", "") for part in quill["contents"])


def _lines(part):
    return [_line(line) for line in part.get("cta_lines", ())]


def _leave_store(product):
    for each in (product, *product.get("children", ())):  # a product with sizes has these only on each size
        if "fulfillment" in each:
            each["fulfillment"]["store_options"] = []
        each.pop("store_positions", None)


def _is_ad(tile):
    return tile["product_summary"].get("is_sponsored_sku", False)


def _words(text):
    """The words of text, singular, with a number and its unit apart, as "14oz" is 14 and oz."""
    found = re.findall(r"[^\W\d_]+|\d+(?:\.\d+)?", html.unescape(text).lower())
    return {re.sub(r"(?<=[^s]{2}[^s])s$", "", word) for word in found}


def _in_stock(offer):
    return bool(offer) and offer.get("availability_status") == "IN_STOCK"


def _sentence(text):
    return text[0].upper() + text[1:]


def _lowest(tile):
    """The first price a tile shows, the lowest where it gives a range for its sizes."""
    shown = next(part for part in _dicts(tile["sections"]) if part.get("__typename") == "ProductListingPrice")
    return float(re.findall(r"\$([\d.]+)", json.dumps(shown))[0])


def _rating(product):
    rated = {**product, **product.get("parent", {})}.get("ratings_and_reviews")
    return rated["statistics"]["rating"] if rated else {"average": 0, "count": 0}


def _rate(module, tcin, product):
    rating = _rating(product)
    average, count = rating["average"], rating["count"]
    module.update(tcin=tcin, ratings_and_reviews=rating, review_count=0, question_count=0, hide_ratings=not count,
                  ribbons=product["item"].get("ribbons", []), buy_url=product["item"]["enrichment"]["buy_url"])
    for name, texts in (("rating_stars", [f"{count:,}"]),
                        ("rating_stars_extended", [f"{average:.1f}", f"{count} guest ratings"])):
        stars = module[name]
        stars["accessibility_label"] = f"Average customer rating is {average:.1f} out of 5 stars with {count} reviews."
        for part in stars["component_list"]:
            if part["__typename"] == "RatingDisplay":
                part["rating"] = average
            else:
                part["contents"][0]["insert"]["text"] = texts.pop(0)


def _price(price):
    def text(words, color="color.text.subdued", size="font.body.md", **style):
        return {"attributes": {"color": color, "fontsize": size, **style}, "insert": {"text": words}}

    line = [text(price["formatted_current_price"], "color.text.base", "font.headline.xl", bold=True)]
    if suffix := price.get("formatted_current_price_suffix"):
        line.append(text(" " + suffix, "color.text.base", bold=True))
    if before := price.get("formatted_comparison_price"):
        line += [text(" " + price["formatted_comparison_price_type"] + " "),
                 text(before + price.get("formatted_comparison_price_suffix", ""), strike=True)]
    if unit := price.get("formatted_unit_price"):
        line.append(text(f" ({unit}{price['formatted_unit_price_suffix']})"))
    rows = [line]
    if "save_dollar" in price:
        rows.append([text(f"save ${price['save_dollar']:.2f} ({price['save_percent']:.0f}% reduction)")])
    if "formatted_max_item_price" in price:
        rows.append([text("Final price based on weight", size="font.caption")])
    return {"__typename": "PriceBlock",
            "rows": [{"text": {"__typename": "TextQuill", "contents": row}} for row in rows]}


def _data(page):
    start = re.search(r'<script id="__NEXT_DATA__"[^>]*>', page)
    if start is None:
        raise ValueError("the recorded page holds no data of its own")
    return start.end(), page.index("</script>", start.end())


def _embedded(page):
    data = json.loads(page[slice(*_data(page))])
    return next(query["state"]["data"]["data"] for query in data["props"]["dehydratedState"]["queries"]
                if query["queryKey"][0].endswith("/fetch-cdui-layout-v1"))


def _with_data(page, data):
    start, end = _data(page)
    return page[:start] + json.dumps(data).replace("<", "\\u003c") + page[end:]


def _results_page(page, query):
    """A recorded results page as that of the search that query, its address's, asks for."""
    data = json.loads(page[slice(*_data(page))])
    old, new = data["query"]["searchTerm"], query["searchTerm"]

    def said(value: typing.Any) -> typing.Any:
        if isinstance(value, dict):
            # A key as text is JSON inside JSON, so its words are escaped once more.
            return {name: each.replace(json.dumps(old)[1:-1], json.dumps(new)[1:-1]) if name == "queryHash"
                    else said(each) for name, each in value.items()}
        if isinstance(value, list):
            return [said(each) for each in value]
        if isinstance(value, str):
            return value.replace(old, new).replace(urllib.parse.quote_plus(old), urllib.parse.quote_plus(new))
        return value

    start, end = _data(page)
    around = [part.replace(old, html.escape(new)).replace(urllib.parse.quote_plus(old), urllib.parse.quote_plus(new))
              for part in (page[:start], page[end:])]
    data = said(data)
    data["query"] = query
    return _with_data(around[0] + page[start:end] + around[1], data)


def _addressed(page, path, query):
    """A recorded product's page as it is at another address, from which its scripts tell the size to show."""
    data = json.loads(page[slice(*_data(page))])
    data["query"] = {**query, "subpath": path.split("/")[2:]}
    return _with_data(page, data)


def _product_page(page, path, query, title):
    """A recorded product's page with nothing of that product, which its scripts then ask for by the page's address."""
    data = json.loads(page[slice(*_data(page))])
    state = data["props"]["dehydratedState"]
    state["queries"] = [each for each in state["queries"] if "tcin" not in json.dumps(each["queryKey"]).lower()]
    page = _addressed(_with_data(page, data), path, query)
    page = re.sub(r"(<title[^>]*>).*?(?=</title>)", lambda tag: f"{tag[1]}{html.escape(title)} : Target", page, count=1)
    return re.sub(r'(<div id="__next">).*?(?=<script id="__NEXT_DATA__")', r"\1</div>", page, count=1, flags=re.S)
