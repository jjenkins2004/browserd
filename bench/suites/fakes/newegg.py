"""Newegg's search results for a replayed run: a fake for bench/replay.py's replaying() that answers a recorded list
at the other addresses of its first page, and with the filters turned on that its products tell of: In Stock, New and a
department, by the page's switch, its links or an address. An item's recorded page also answers its address without
?Item=, which names an offer; the recorded offer is assumed to be the one the site shows there.

These parts of an address are ignored: page=1, which the link to the first page adds; isdeptsrh, which a department's
link adds; Order=0 ("Featured Items"); N=100 ("Any Category"), unless a department is beside it; and PageSize, so a
list keeps its recorded length whatever size is asked.

A filtered list is made from the recorded list that needs the fewest of those filters added, less the products that do
not fit. The page is told that its address asks for the filter, so it draws the switch of In Stock or New on, and In
Stock's chip; New and a department get no chip. In Stock's and New's pills above the list are marked as picked in the
page's data, as a recorded list marks a filter that is on; a department has none. The count stays the recorded list's,
as no recording says how many fit, and nothing from the next page fills the gaps. Left to the recording, so mostly
missed: any other list, a later page, another sort, two departments at once and every other filter.
"""
import json
import re
import urllib.parse

from suites import fakes

LIST = "/p/pl"
OFFER = re.compile(r"https://www\.newegg\.com/[^/?]+/p/[^/?]+(?=\?Item=[^&]+$)")
IN_STOCK, NEW, ANY_CATEGORY = "4131", "4814", "100"
USED = "9U"  # the prefix of a used item's number
SAME = {("page", "1"), ("order", "0")}


class Results:
    def __init__(self, folder):
        recorded = fakes.entries(folder)
        self._lists = fakes.known_urls(recorded, _asked)
        self._items = fakes.known_urls(recorded, lambda url: (item := OFFER.match(url)) and item[0])
        first = next(entry for entry in recorded if entry["url"] in self._lists.values())
        departments = _read(fakes.body(folder, first).decode(), "__initialState__")[0]["NavigationList"][0]["Children"]
        self._names = {str(each["NValue"]): each["Name"] for each in departments}

    def answer(self, request, recorded):
        if item := self._items.get(request["url"]):
            return recorded(**{**request, "url": item})
        asked = _asked(request["url"]) if (request["method"], request["type"]) == ("GET", "Document") else None
        if asked is None or recorded(**request) or sum(("n", each) in asked for each in self._names) > 1:
            return None
        told = {("n", value) for value in (IN_STOCK, NEW, *self._names)}
        plain = max((known for known in self._lists if known <= asked and asked - known <= told), key=len, default=None)
        if plain is None:
            return None
        picked = {value for _, value in asked - plain} - {ANY_CATEGORY}
        status, headers, body = recorded(**{**request, "url": self._lists[plain]})
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query))
        page = _edited(body.decode(), "__pageInfo__", lambda info: info | {"query": query})
        return status, headers, _edited(page, "__initialState__", lambda data: self._filtered(data, picked)).encode()

    def _filtered(self, data, picked):
        for quick in data["TopPopularFilters"]["List"]:
            for value in quick["Values"]:
                if str(value["N"]) in picked:
                    value["Selected"] = True
        return data | {"Products": [each for each in data["Products"]
                                    if all(self._fits(each["ItemCell"], value) for value in picked)]}

    def _fits(self, item, value):
        if value == IN_STOCK:
            return item["Instock"]
        if value == NEW:
            return not (item["Feature"]["IsRefurbished"] or item["Feature"]["IsOpenBoxed"]
                        or item["Item"].startswith(USED))
        return item["Subcategory"]["SubcategoryDescription"] == self._names[value]


def _asked(url):
    parts = urllib.parse.urlsplit(url)
    if parts.hostname != "www.newegg.com" or parts.path != LIST:
        return None
    return frozenset((name.lower(), each) for name, value in urllib.parse.parse_qsl(parts.query)
                     if name.lower() not in ("pagesize", "isdeptsrh")
                     for each in (value.split() if name.lower() == "n" else [value])) - SAME


def _read(page, name):
    start = page.index("window.%s = " % name) + len("window.%s = " % name)
    data, end = json.JSONDecoder().raw_decode(page, start)
    return data, start, end


def _edited(page, name, edit):
    data, start, end = _read(page, name)
    # As the site writes it: a "</script>" inside a string would end the page's script there.
    return page[:start] + json.dumps(edit(data), separators=(",", ":")).replace("<", "\\u003C") + page[end:]
