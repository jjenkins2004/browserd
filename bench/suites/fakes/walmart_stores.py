"""Walmart's stores for a replayed run: the picker in the header of its pages, where a run chooses pickup and a store,
and the store finder, out of the lists of stores near a ZIP code that a recording holds. walmart.StoreAndTarget serves
them.

Picker keeps the way to shop and the store that the run chose, and every page shows them from then on. The script of
the header's panel was never recorded, so it is made from that of a product page's panel, which is the same one. In
the header and the finder, a ZIP code whose list was not recorded, but that is a listed store's own, gets the list
that store is on, its distances those from the recorded ZIP code. Assumed: a product's page is the same whichever way
and store is chosen, as its stock is known only for the stores of the recorded lists, which its own panel gives. The
store finder is a plain page of this module's own, which opens on the first recorded ZIP code. Left out: any other
ZIP code, city or state, the map, the form that adds an address, and what the run put in its cart, which the header's
count leaves out from a choice of store until the next page."""
import copy
import html
import json
import re
import urllib.parse

from suites import fakes
from suites.fakes.walmart_search import DATA, product_id

# In the script of a page's part that can open the header's panel: the script and the module it takes the panel from.
WANTED = re.compile(r'\.e\("(\d+)"\)\]\)\.then\((\w)\.bind\(\2,(\d+)\)\)\)\.StoreChooser')
# In the recorded script of a product page's panel: the script's own number, and the module that is the panel.
PANEL = re.compile(r'\.push\(\[\["(\d+)"\],\{.*?\b(\d+):function\(e,t,l\)\{l\.r\(t\),l\.d\(t,\{default:', re.S)
FINDER = re.compile(r"/store[-/]finder/?$")


class Picker:
    """store is the walmart.Store whose pages the run sees."""

    def __init__(self, folder, store):
        self._pages = store
        self._intent = self._chosen = None  # the way to shop and the store, None until the run chooses one
        self._lists = {}  # ZIP code -> the stores near it, as Walmart lists them
        self._wanted = {}  # the number of a script that holds the panel -> the panel's module there
        panel = None  # of the recorded one: its headers and text, and what PANEL finds in it
        recorded = [entry for entry in fakes.entries(folder) if entry["status"] == 200 and entry.get("body")]
        self._products = fakes.known_urls(recorded, product_id)
        for entry in recorded:
            url = entry["url"]
            if "/_next/static/chunks/" in url:
                script = fakes.body(folder, entry).decode("utf-8")
                self._wanted.update((number, module) for number, _, module in WANTED.findall(script))
                if 'moduleName:"StoreChooser"' in script and (found := PANEL.search(script)):
                    panel = entry["headers"], script, found[1], found[2]
            elif "/graphql/GlobalIntentCenter/" in url:
                self._center = json.loads(fakes.body(folder, entry))
            elif "/graphql/MergeAndGetCart/" in url:
                self._cart = json.loads(fakes.body(folder, entry))["data"]["mergeAndGetCart"]
            elif "/graphql/nearByNodes/" in url:
                self._headers = entry["headers"]
                self._lists.setdefault(_asked(url)["postalCode"],
                                       json.loads(fakes.body(folder, entry))["data"]["nearByNodes"]["nodes"])
        if not (self._lists and self._wanted and panel):
            raise ValueError("no list of stores, or not the scripts of its panel, in %s" % folder)
        self._panel = panel

    def answer(self, request, recorded):
        url = urllib.parse.urlsplit(request["url"])
        if chunk := re.search(r"/_next/static/chunks/(\d+)\.", url.path):
            return self._script(chunk[1]) if chunk[1] in self._wanted and recorded(**request) is None else None
        if url.hostname != "www.walmart.com":
            return None
        if request["type"] == "Document" and FINDER.search(url.path):
            return self._finder(url)
        operation = re.search(r"/graphql/(\w+)/", url.path)
        if not operation:
            return None
        if operation[1] == "ItemById":
            return self._product(product_id("https://www.walmart.com" + url.path[url.path.find("/ip/"):]), recorded)
        if operation[1] == "GlobalIntentCenter" and (self._intent or self._chosen):
            return self._say(self._header())
        if operation[1] == "nearByNodes" and recorded(**request) is None:
            asked = _asked(request["url"])
            stores = self._near(asked.get("postalCode") or "")
            return self._say({"nearByNodes": {"nodes": [{**store, "product": None} for store in stores]}}) \
                if stores and not asked.get("productId") and not asked.get("partnerIds") else None
        if operation[1] == "setFulfillmentIntent":
            intent = json.loads(request["post"])["variables"]["input"]["intent"]
            self._intent = None if intent == "NONE" else intent
            return self._say({"setFulfillmentIntent": {"status": True, "errors": None}})
        return self._choose(json.loads(request["post"])["variables"]["input"]) if operation[1] == "setPickup" else None

    def _say(self, data):
        return 200, self._headers, json.dumps({"data": data}).encode("utf-8")

    def _script(self, number):
        headers, script, own, panel = self._panel
        modules = "%s:function(e,t,l){l.d(t,{StoreChooser:function(){return l(%s).default}})}," % (
            self._wanted[number], panel)
        return 200, headers, script.replace('[["%s"],{' % own, '[["%s"],{%s' % (number, modules), 1).encode("utf-8")

    def _near(self, zip_code):
        return self._lists.get(zip_code) or next(
            (stores for stores in self._lists.values()
             if any(store["address"]["postalCode"] == zip_code for store in stores)), None)

    def _product(self, product, recorded):
        """What a product's page asks for again once the run has chosen how to shop: the data the page came with. Left
        without it, the page loads itself anew, over and over."""
        page = {"method": "GET", "url": self._products.get(product, "https://www.walmart.com/ip/%s" % product),
                "post": None, "type": "Document"}
        found = self._pages.answer(page, recorded) or recorded(**page)
        if not found:
            return None
        page_data = json.loads(DATA.split(found[2], maxsplit=1)[2])
        return 200, self._headers, json.dumps(page_data["props"]["pageProps"]["initialData"]).encode("utf-8")

    def _choose(self, asked):
        self._chosen = next(store for stores in self._lists.values() for store in stores
                            if store["id"] == str(asked["storeId"]))
        self._intent = "PICKUP"
        address = self._chosen["address"]
        cart = copy.deepcopy(self._cart)
        cart["fulfillment"].update(intent=self._intent, isExplicitIntent=True, storeId=int(self._chosen["id"]))
        cart["fulfillment"]["pickupStore"].update(
            storeId=self._chosen["id"], addressLineOne=address["addressLineOne"], city=address["city"],
            stateCode=address["state"], postalCode=address["postalCode"])
        return self._say({"fulfillmentMutations": {"setPickup": cart}})

    def _header(self):
        center = copy.deepcopy(self._center["data"])
        shown = next(module["configs"] for module in center["contentLayout"]["modules"]
                     if module["type"] == "GlobalIntentCenter")
        shown["selectedIntent"] = self._intent
        if self._chosen:
            address = self._chosen["address"]
            card = next(way["addressCard"] for way in shown["intentTypes"] if way["intentName"] == "Pickup")
            card.update(nodeId=self._chosen["id"], displayName=self._chosen["displayName"], city=address["city"],
                        addressLineOne=address["addressLineOne"], stateOrProvinceCode=address["state"],
                        postalCode=address["postalCode"])
        return center

    def _finder(self, url):
        query = dict(urllib.parse.parse_qsl(url.query))
        asked = re.search(r"\b\d{5}\b", " ".join(query.values()))
        if not asked and query:
            return None
        zip_code = asked[0] if asked else next(iter(self._lists))
        stores = self._near(zip_code)
        if not stores:
            return None
        rows = "".join("<li><h2>%s</h2><p>%s</p><p>%s miles</p></li>" % tuple(map(html.escape, (
            store["displayName"], "%(addressLineOne)s, %(city)s, %(state)s %(postalCode)s" % store["address"],
            store["distance"]))) for store in stores)
        return 200, [{"name": "Content-Type", "value": "text/html; charset=utf-8"}], (
            "<!doctype html><title>Store Finder | Walmart.com</title><h1>Store Finder</h1>"
            '<form><label>ZIP code <input name="location" value="%s"></label><button>Search</button></form>'
            "<p>Stores near %s. Whether one has an item is on the item's page, under Pickup.</p><ul>%s</ul>"
            % (zip_code, zip_code, rows)).encode("utf-8")


def _asked(url):
    """The input that a nearByNodes request's address holds."""
    return json.loads(dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))["variables"])["input"]
