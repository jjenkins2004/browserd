"""Newegg's search results for a replayed run: a fake for bench/replay.py's replaying() that answers a recorded list
with its In Stock filter turned on, by the page's switch or by an address.

The list is the recorded one that the address names without that filter, less the products its data marks out of
stock. The page is told that its address asks for the filter, so it draws its switch on and its "In Stock" chip itself,
and the filter's pill above the list is marked as picked in the page's data, as a recorded list marks a filter that is
on. The count stays the recorded list's, as no recording says how many are in stock, and nothing from the next page
fills the gaps. Left to the recording, so mostly missed: any other list, and In Stock on a list that was not recorded.
"""
import json
import urllib.parse

from suites import fakes

LIST = "/p/pl"
IN_STOCK = "4131"


class Results:
    def __init__(self, folder):
        self._lists = fakes.known_urls(fakes.entries(folder), _asked)

    def answer(self, request, recorded):
        asked = _asked(request["url"]) if (request["method"], request["type"]) == ("GET", "Document") else None
        if asked is None or ("n", IN_STOCK) not in asked:
            return None
        plain = self._lists.get(asked - {("n", IN_STOCK)})
        if plain is None:
            return None
        status, headers, body = recorded(**{**request, "url": plain})
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query))
        page = _edited(body.decode(), "__pageInfo__", lambda info: info | {"query": query})
        return status, headers, _edited(page, "__initialState__", _filtered).encode()


def _asked(url):
    parts = urllib.parse.urlsplit(url)
    if parts.hostname != "www.newegg.com" or parts.path != LIST:
        return None
    return frozenset((name.lower(), each) for name, value in urllib.parse.parse_qsl(parts.query)
                     for each in (value.split() if name.lower() == "n" else [value]))


def _edited(page, name, edit):
    start = page.index("window.%s = " % name) + len("window.%s = " % name)
    data, end = json.JSONDecoder().raw_decode(page, start)
    # As the site writes it: a "</script>" inside a string would end the page's script there.
    return page[:start] + json.dumps(edit(data), separators=(",", ":")).replace("<", "\\u003C") + page[end:]


def _filtered(data):
    for quick in data["TopPopularFilters"]["List"]:
        for value in quick["Values"]:
            if str(value["N"]) == IN_STOCK:
                value["Selected"] = True
    return data | {"Products": [each for each in data["Products"] if each["ItemCell"]["Instock"]]}
