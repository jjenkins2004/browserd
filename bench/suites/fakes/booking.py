"""Booking.com's hotel results for a replayed run: a fake for bench/replay.py's replaying() that answers a search of the
recorded city, dates and guests, by the site's own order or by price, with the 8+ review score filter, the free
cancellation one, both or neither, in any order an address or a click gives them. It also answers a listing's own page,
where that was recorded, for the recorded dates, guests and rooms, in dollars, whatever else its query says: its link
carries new ids with each results page.

A search with a recorded page gets that page however its address is spelled. Any other gets the recorded page without
filters, emptied of its list and told the address asked, so that it asks for its list by a call, as it does after a
click. The recorded calls answer that one, but for free cancellation alone, which none asked for: its answer is the one
recorded with both filters, with the listings that offer free cancellation in any recorded call's answer in place of
its own; those that only a recorded page lists are left out.

So by price that list starts at the cheapest of them, which may not be the cheapest in Lisbon, and by the site's own
order they come as the recorded calls first show them. Its total is the count the site gives beside that filter; the
counts beside most other filters stay those of the list with both. Left to the recording, so missed where it lacks
them: the call for the list without filters in the site's own order, whose page is answered, other filters and sorts,
any added to an address that names the city by its id, the next 20 results of any list, of which none was recorded, and
most listings' own pages.
"""
import json
import re
import urllib.parse

from suites import fakes

PAGE = "https://www.booking.com/searchresults.html?"
CALL = "https://www.booking.com/dml/graphql?"
HOTEL = "https://www.booking.com/hotel/"
STATE = re.compile(r'(?<=data-capla-store-data="apollo")([^>]*>)(.*?)(?=</script>)', re.S)
ADDRESS = re.compile(r'(?<="basePageUrl":)"[^"]*"')
DRAWN = re.compile(r'(?<=<main id="main")([^>]*>).*?(?=</main>)', re.S)
RATED, FREE = "review_score=80", "fc=2"
ONLY_FREE = {(frozenset({FREE}), None), (frozenset({FREE}), "price")}
NOT_TRIP = {"aid", "label", "lang", "nflt", "order"}
STAY = {"checkin", "checkout", "group_adults", "group_children", "no_rooms", "selected_currency"}
RECORDED_WITH = {("group_children", "0"), ("selected_currency", "USD")}  # what an address may say or leave out


class Results:
    def __init__(self, folder):
        self._pages, self._calls = {}, {}
        free, entries = {}, fakes.entries(folder)
        self._hotels = fakes.known_urls([entry for entry in entries if _is_hotel(entry)], _stay)
        for entry in entries:
            asked = _asked(entry)
            if asked is None or entry["status"] != 200 or not entry.get("body"):
                continue
            if entry["type"] == "Document":
                self._pages.setdefault(asked, _request(entry))
                continue
            self._calls.setdefault(asked, entry)
            search = _search(json.loads(fakes.body(folder, entry)))
            free.update({place["basicPropertyData"]["id"]: place for place in search["results"]
                         if place["policies"]["showFreeCancellation"]})
        self._plain = self._pages[frozenset(), None]
        self._folder, self._free = folder, list(free.values())

    def answer(self, request, recorded):
        if _is_hotel(request):
            known = self._hotels.get(_stay(request["url"]))
            return recorded(**{**request, "url": known}) if known and not recorded(**request) else None
        asked = _asked(request)
        if asked is None or recorded(**request) or _trip(request["url"]) != _trip(self._plain["url"]):
            return None
        if request["type"] == "Document":
            return self._page(asked, request["url"], recorded)
        if asked in self._calls:
            return recorded(**_request(self._calls[asked]))
        return self._free_only(asked[1]) if asked in ONLY_FREE else None

    def _page(self, asked, url, recorded):
        if asked in self._pages:
            return recorded(**self._pages[asked])
        if asked not in self._calls and asked not in ONLY_FREE:
            return None
        status, headers, body = recorded(**self._plain)
        page = STATE.sub(_unsearched, body.decode("utf-8"), count=1)
        page = DRAWN.sub(r"\1", page, count=1)
        page = ADDRESS.sub(lambda _: _script_json(url), page, count=1)
        return status, headers, page.encode("utf-8")

    def _free_only(self, sort):
        entry = self._calls[frozenset({RATED, FREE}), sort]
        answer = json.loads(fakes.body(self._folder, entry))
        search = _search(answer)
        search["results"] = (sorted(self._free, key=_price) if sort else self._free)[:len(search["results"])]
        unfiltered = json.loads(fakes.body(self._folder, self._calls[frozenset(), "price"]))
        total = next(option["count"] for option in _filter_options(unfiltered) if option["urlId"] == FREE)
        search["pagination"]["nbResultsTotal"] = total
        search["searchMeta"]["availabilityInfo"]["totalAvailableNotAutoextended"] = total
        for option in _filter_options(search):
            if option["urlId"] == FREE:
                option["count"] = total
            elif option["urlId"] == RATED:
                option["selected"] = False
        search["appliedFilterOptions"] = [option for option in search["appliedFilterOptions"] if option["selected"]]
        return entry["status"], entry["headers"], json.dumps(answer).encode("utf-8")


def _request(entry):
    return {name: entry[name] for name in ("method", "url", "post", "type")}


def _search(answer):
    return answer["data"]["searchQueries"]["search"]


def _price(place):
    return place["priceDisplayInfoIrene"]["displayPrice"]["amountPerStay"]["amountUnformatted"]


def _filter_options(node):
    if isinstance(node, dict):
        if "urlId" in node:
            yield node
        node = list(node.values())
    for each in node if isinstance(node, list) else []:
        yield from _filter_options(each)


def _script_json(value):
    return json.dumps(value).replace("<", "\\u003c")


def _unsearched(found):
    state = json.loads(found[2])
    searches = state["ROOT_QUERY"]["searchQueries"]
    for name in [name for name in searches if name.startswith("search(")]:
        del searches[name]
    return found[1] + _script_json(state)


def _query(url):
    return dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))


def _trip(url):
    return {name: value for name, value in _query(url).items()
            if name not in NOT_TRIP and (name, value) not in RECORDED_WITH}


def _is_hotel(request):
    return request["method"] == "GET" and request["type"] == "Document" and request["url"].startswith(HOTEL)


def _stay(url):
    return urllib.parse.urlsplit(url).path, frozenset(
        (name, value) for name, value in _query(url).items() if name in STAY and (name, value) not in RECORDED_WITH)


def _asked(request):
    if request["type"] == "Document" and request["url"].startswith(PAGE):
        query = _query(request["url"])
        return frozenset(filter(None, query.get("nflt", "").split(";"))), query.get("order")
    if request["url"].startswith(CALL) and request["method"] == "POST":
        call = json.loads(request["post"])
        if call["operationName"] == "FullSearch" and call["variables"]["input"]["pagination"]["offset"] == 0:
            asked = call["variables"]["input"]
            chosen = asked["filters"].get("selectedFilters", "")
            return frozenset(filter(None, chosen.split(";"))), asked["sorters"]["selectedSorter"]
    return None
