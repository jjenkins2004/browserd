"""Expedia's hotel results for a replayed run: a fake for bench/replay.py's replaying() that answers a search of the
recorded city, dates and guests for any mix of the filters and sorts below, from the listings the recording holds. A
request the recording holds exactly is left to it, and a search with a recorded page gets that page however its address
is spelled. Any other page or call is made from that of the search nearest to it, with its own hotels, those with a
price, in its own order, and its own filters ticked. "Show more" goes on from the hotels the run was shown until the
recorded listings run out.

What the site was never seen to answer is assumed: that a guest rating of 8 or 80 means 40 ("Very good 8+"), that the
lowest known one of several ratings holds, that hotels tied in a sort keep the order the recording shows them in, and
that one whose stars it never shows comes last in the sort by stars. A comma parts two values, as the page's own script
has it. A list by kind ("Hotels", "Hotel") holds only listings the recording shows in a list of that kind, and one by
stars only those whose stars it shows. Left to the recording, so missed where it lacks them: the other filters, stars
below four, which no listing shows, and the sort by distance. A page that is made keeps the nearest search's map and the
counts beside its filters.
"""
import json
import math
import re
import typing
import urllib.parse

from suites import fakes

PAGE = "https://www.expedia.com/Hotel-Search?"
API = "https://www.expedia.com/graphql"
OPERATIONS = {"SearchResultsAndFilters", "RemainderListings", "RemainderListingsPriceResolved"}
FIRST = 100  # the place in a list where "Show more" goes on, however few listings its first part has
MORE = 50  # how many listings "Show more" gets when it names no number
SHOWN = 3  # the listings a page brings itself, asking for the rest of the first part
STATE = re.compile(r'(?<=__APOLLO_STATE__ = JSON\.parse\()"(?:[^"\\]|\\.)*"(?=\))')
# What a page's state names its data by: where, and the filters and sort.
PLACE = re.compile(r'(?<="destination":)\{[^}]*\}')
SELECTIONS = re.compile(r'(?<="selections":)\[[^]]*\]')
ORDER = ("sort", "star", "guestRating", "lodging", "categorySearch")  # the search form's; the results go by name
# A page's state has the fields under their own names, a call's answer under those its query gives them.
ALIASES = {"badgeSize": "size", "badgeText": "text", "badgeTheme": "theme", "cardBackgroundTheme": "backgroundTheme",
           "defaultOption": "default", "dropdownOptions": "options", "fieldId": "id",
           "productPriceSummary": 'productPriceSummary({"input":{}})',
           "rangeField": "range", "selectedFiltersFieldAccessiblity": "accessibility"}
STARS = {"4": "40", "5": "50", "40": "40", "50": "50"}
GUESTS = {"7": "35", "8": "40", "9": "45", "70": "35", "80": "40", "90": "45", "35": "35", "40": "40", "45": "45"}
LOWEST = {"": 0, "35": 7, "40": 8, "45": 9}  # the guest rating each filter starts at
KINDS = {("categorySearch", "hotels_option"), ("lodging", "HOTEL")}
UNSET = {("categorySearch", "any_option"), ("guestRating", "ANY")}
# The part of an address that is the trip; the rest is filters and the sort.
WHERE = {"destination", "regionId", "startDate", "endDate", "adults", "rooms"}
SORTS = {"RECOMMENDED": lambda hotel, stars: 0, "PRICE_LOW_TO_HIGH": lambda hotel, stars: hotel.price,
         "PRICE_HIGH_TO_LOW": lambda hotel, stars: -hotel.price, "REVIEW_RELEVANT": lambda hotel, stars: -hotel.guests,
         "PROPERTY_CLASS": lambda hotel, stars: -stars}


class Search(typing.NamedTuple):
    """What a results page is filtered and sorted by, in the site's own values. guests is "" for any rating."""
    sort: str
    stars: frozenset[str]
    guests: str
    kinds: frozenset[tuple[str, str]]

    def filters(self) -> list[tuple[str, str]]:
        guests = [("guestRating", self.guests)] if self.guests else []
        return sorted([*self.kinds, *guests, *(("star", star) for star in self.stars)])

    def distance(self, other: "Search") -> tuple:
        """How far other's filters are from these, then whether its sort is another."""
        return (len(self.kinds ^ other.kinds), len(self.stars ^ other.stars),
                (self.guests != other.guests) + (bool(self.guests) != bool(other.guests)), self.sort != other.sort)


class Trip(typing.NamedTuple):
    """Where and when a search is for. region is None where an address gives none."""
    place: tuple[str, ...]
    region: str | None
    stay: tuple

    def fits(self, recorded: "Trip") -> bool:
        """Whether this is the recorded trip, its place perhaps named in fewer words."""
        return (self.stay == recorded.stay and self.region in (None, recorded.region)
                and self.place[0] == recorded.place[0] and set(self.place) <= set(recorded.place))


class Hotel(typing.NamedTuple):
    """A listing: its card, its total for the stay and its guest rating, 0 where nobody rated it."""
    card: dict
    price: float
    guests: float


class Results:
    def __init__(self, folder):
        self._folder = folder
        self._pages = {}  # Search: the URL of its recorded page, one that names the region where there is one
        self._answers = {operation: {} for operation in OPERATIONS}  # each {Search: the entry of a recorded answer}
        self._hotels = {}  # a listing's id: its Hotel, the newest recorded
        self._classes = {}  # a listing's id: the star rating its card shows, only in a list filtered by stars
        self._kinds = {}  # a listing's id: the kinds of the lists it is in
        self._lists = {}  # Search: the ids in its recorded list, in order
        self._counts = {}  # a search's filters: how many properties its recorded list says there are
        self._served = {}  # Search: {start: the cards the run was last shown of its list from there on}
        trip = more = pill = None
        for entry in fakes.entries(folder):
            asked = _asked(entry)
            search = asked and asked.search
            if entry["status"] != 200 or not entry.get("body") or asked is None or search is None:
                continue
            body = fakes.body(folder, entry)
            cards = _shown(entry, body)
            if entry["type"] == "Document":
                if "regionId=" not in self._pages.get(search, ""):
                    self._pages[search] = entry["url"]
            else:
                results = _data(json.loads(body))
                self._answers[asked.operation].setdefault(search, entry)
                self._counts[tuple(search.filters())] = results["summary"]["matchedPropertiesSize"]
                trip = trip or asked.trip
                more = more or results["pagination"]
                pill = pill or next(iter(results["universalSortAndFilter"]["filtersApplied"] or []), None)
                self._learn(cards)
            self._lists.setdefault(search, {}).update(dict.fromkeys(card["id"] for card in cards))
            for card in cards:
                self._kinds.setdefault(card["id"], set()).update(search.kinds)
        if not (trip and more and pill and all(self._answers.values())):
            raise ValueError("%s lacks Expedia's hotel results" % folder)
        self._trip = trip
        self._more = more  # the "Show more" button of a recorded list
        self._pill = pill  # one of the filters shown above a recorded list

    def _learn(self, cards):
        for card in cards:
            if hotel := _hotel(card):
                self._hotels[card["id"]] = hotel
            if rating := card["headingSection"]["productRating"]:
                self._classes[card["id"]] = rating

    def listed(self, search: Search) -> tuple[list[dict], int]:
        """The cards of a search's whole list, and how many of them are its first part. A recorded list comes first,
        then what else the recording holds that fits, but nothing its order would have put earlier."""
        def rank(key):
            return self._rank(search, self._hotels[key])

        known = sorted((key for key in self._lists.get(search, ()) if key in self._hotels), key=rank)
        fits = sorted((key for key, hotel in self._hotels.items() if key not in known
                       and search.kinds <= self._kinds.get(key, set()) and hotel.guests >= LOWEST[search.guests]
                       and (not search.stars or "%d" % (self._stars(key) * 10) in search.stars)), key=rank)
        if known:
            fits = [key for key in fits if rank(key) >= rank(known[-1])]
        cards = [self._card(key, bool(search.stars)) for key in known + fits]
        return cards, min(len(known) or FIRST, FIRST, len(cards))

    def _rank(self, search, hotel):
        return SORTS[search.sort](hotel, self._stars(hotel.card["id"]))

    def _stars(self, key):
        return self._classes[key]["rating"] if key in self._classes else 0

    def _card(self, key, starred):
        card = self._hotels[key].card
        rating = self._classes.get(key) if starred else None
        return {**card, "headingSection": {**card["headingSection"], "productRating": rating}}

    def answer(self, request, recorded):
        asked = _asked(request)
        if asked is None or asked.search is None or not asked.trip.fits(self._trip):
            return None
        served = self._served.setdefault(asked.search, {})
        for start in [each for each in served if each >= asked.start]:  # a page may ask for a part again
            del served[start]
        kept = recorded(**request)
        given = kept or (self._page if request["type"] == "Document" else self._call)(asked, request, recorded)
        served[asked.start] = _shown(request, given[2])
        return None if kept else given

    def _call(self, asked, request, recorded):
        entry, answer = self._answer(asked)
        return entry["status"], [dict(header) for header in entry["headers"]], json.dumps(answer).encode()

    def _rest(self, search):
        """The cards of a search's list that come after those the run was shown."""
        served = [card for cards in self._served[search].values() for card in cards]
        ids = {card["id"] for card in served}
        last = max((self._rank(search, hotel) for hotel in map(_hotel, served) if hotel), default=-math.inf)
        return [card for card in self.listed(search)[0]
                if card["id"] not in ids and self._rank(search, self._hotels[card["id"]]) >= last]

    def _answer(self, asked):
        """The entry of the recorded answer nearest to what was asked, and its data made into the answer to that."""
        search, start = asked.search, asked.start
        near = min(self._answers[asked.operation], key=search.distance)
        entry = self._answers[asked.operation][near]
        answer = json.loads(fakes.body(self._folder, entry))
        results = _data(answer)
        cards, first = self.listed(search)
        rest = self._rest(search) if start else cards
        part = first - start if start < FIRST else asked.size  # a page asks for its whole first part without a button
        results["propertySearchListings"] = rest[:min(part, asked.size)]
        subset = {**self._more["subSets"]["nextSubSet"], "size": MORE, "startingIndex": start + asked.size}
        results["pagination"] = {
            **self._more, "subSets": {**self._more["subSets"], "nextSubSet": subset}} if rest[part:] else None
        chosen = results["criteria"]["secondary"]
        kept = [each for each in chosen["selections"] if each["id"] not in ORDER]
        chosen["selections"] = kept + [{**kept[0], "id": name, "value": value} for name, value in
                                       [("sort", search.sort), *search.filters()]]
        _count(results, self._counts.get(tuple(search.filters()), len(cards)))
        if panel := results.get("universalSortAndFilter"):
            _tick(panel, search, self._pill)
        return entry, answer

    def _page(self, asked, request, recorded):
        """The recorded page of search, or the one nearest to it with search's list, its state named as the page's
        script will ask for it at the request's address."""
        search = asked.search
        # The sort comes first: a page recorded in another may ask for the recommended list by calls nobody recorded.
        near = search if search in self._pages else min(
            (each for each, url in self._pages.items() if "regionId=" in url),
            key=lambda each: (each.sort != search.sort, search.distance(each)))
        status, headers, body = recorded(**{**request, "url": self._pages[near]})
        page = body.decode("utf-8")
        text = STATE.findall(page)[0]
        state = json.loads(json.loads(text))
        root = state["ROOT_QUERY"]
        if near != search:
            listed = next(key for key in root if key.startswith("propertySearch:") and '"searchId"' in key)
            root[listed] = _unaliased(
                _data(self._answer(asked)[1]))
            page = _undrawn(page)
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query))
        place = json.dumps({"coordinates": None, "mapBounds": None, "regionId": query.get("regionId"),
                            "regionName": query["destination"]}, separators=(",", ":"), ensure_ascii=False)
        chosen = _chosen(request["url"])
        if not any(name == "sort" for name, _ in chosen):
            chosen = [("sort", "RECOMMENDED"), *chosen]
        state = _renamed(state, place, chosen)
        page = page.replace(text, json.dumps(json.dumps(state)).replace("<", "\\u003C"))  # a "</script>" would end it
        return status, headers, page.encode("utf-8")


class Asked(typing.NamedTuple):
    """What a page or a call for results asks: search is None where the fake cannot tell what fits."""
    operation: str
    trip: Trip
    search: Search | None
    start: int
    size: int


def searched(request: dict) -> Search | None:
    """The Search a request asks results for, as a page or a call, None when it asks for none the fake can tell."""
    asked = _asked(request)
    return asked.search if asked else None


def _asked(request):
    """The Asked of a request or recorded entry, None when it is for no results."""
    if request["type"] == "Document" and request["url"].startswith(PAGE):
        asked = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query))
        stay = asked.get("startDate"), asked.get("endDate"), asked.get("rooms", "1"), (asked.get("adults"), 0)
        trip = Trip(_place(asked.get("destination", "")), asked.get("regionId"), stay)
        return Asked("SearchResultsAndFilters", trip, _search(_chosen(request["url"])), 0, SHOWN)
    if request["method"] != "POST" or not request["url"].startswith(API):
        return None
    call = json.loads(request["post"])[0]
    if call["operationName"] not in OPERATIONS:
        return None
    first, second = (call["variables"]["criteria"][name] for name in ("primary", "secondary"))
    days = ["%(year)d-%(month)02d-%(day)02d" % first["dateRange"][name] for name in ("checkInDate", "checkOutDate")]
    guests = [(str(room["adults"]), len(room["children"])) for room in first["rooms"]]
    trip = Trip(_place(first["destination"]["regionName"]), first["destination"]["regionId"],
                (*days, str(len(guests)), guests[0]))
    search = None if second["ranges"] or second["booleans"] else _search(
        [(each["id"], each["value"]) for each in second["selections"] if each["id"] != "searchId"])
    counts = {each["id"]: each["value"] for each in second["counts"]}
    return Asked(call["operationName"], trip, search, counts.get("resultsStartingIndex", 0),
                 counts.get("resultsSize", MORE))


def _chosen(url):
    """The (filter or sort, value) pairs an address asks for, as the page's script reads them: a comma parts values."""
    query = urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query)
    return [(name, value) for name, values in query if name not in WHERE for value in values.split(",")]


def _place(name):
    return tuple(part.strip().lower() for part in name.split(","))


def _search(chosen):
    """The Search of (filter or sort, value) pairs, None when one is not known."""
    chosen = set(chosen) - UNSET
    sorts = [value for name, value in chosen if name == "sort"] or ["RECOMMENDED"]
    stars = {value for name, value in chosen if name == "star"}
    rated = [value for name, value in chosen if name == "guestRating"]
    guests = [GUESTS[value] for value in rated if value in GUESTS]
    kinds = {each for each in chosen if each[0] not in ("sort", "star", "guestRating")}
    if not (stars <= STARS.keys() and bool(rated) == bool(guests) and kinds <= KINDS and len(sorts) == 1
            and sorts[0] in SORTS):
        return None
    return Search(sorts[0], frozenset(STARS[value] for value in stars), min(guests, default=""), frozenset(kinds))


def _shown(request, body):
    """The cards in the answer, its body's bytes, to a request for results."""
    if request["type"] != "Document":
        return _cards(_data(json.loads(body)))
    state = STATE.search(body.decode("utf-8"))
    return _cards(json.loads(json.loads(state[0]))) if state else []


def _hotel(card):
    """The Hotel of a card, None when it gives no total."""
    text = json.dumps(card)
    if not (total := re.search(r"\$([\d,]+) total", text)):
        return None
    guests = re.search(r"([\d.]+) out of 10\b", text)
    return Hotel(card, float(total[1].replace(",", "")), float(guests[1]) if guests else 0)


def _data(answer):
    return next(iter(answer[0]["data"].values()))


def _cards(node):
    """Every hotel's card in node, in order."""
    if isinstance(node, dict):
        if node.get("__typename") == "LodgingCard":
            return [node]
        node = list(node.values())
    return [card for each in node for card in _cards(each)] if isinstance(node, list) else []


def _undrawn(page):
    """page without the list the server drew, near's: marked as a part it failed to draw, which React then draws from
    the state. The page has it in a hidden element, S:2, whose script swaps it in for a template, B:2."""
    part = re.findall(r'<div hidden id="S:(\w+)">', page[:page.index('data-stid="property-listing-results"')])[-1]
    return page.replace('<!--$?--><template id="B:%s"></template>' % part, "<!--$!--><template></template>", 1)


def _unaliased(node):
    if isinstance(node, dict):
        return {ALIASES.get(key, key): _unaliased(value) for key, value in node.items()}
    return [_unaliased(each) for each in node] if isinstance(node, list) else node


def _renamed(node, place, chosen):
    """A page's state with its results and its search form named by that place and those (name, value) pairs."""
    if isinstance(node, list):
        return [_renamed(each, place, chosen) for each in node]
    if not isinstance(node, dict):
        return node
    named = {}
    for key, value in node.items():
        if key.startswith(("propertySearch:", "lodging(")):
            key = PLACE.sub(lambda _: place, key)
            if found := SELECTIONS.search(key):
                ids = [(each["id"], each["value"]) for each in json.loads(found[0]) if each["id"] == "searchId"]
                pairs = sorted([*chosen, *ids]) if ids else sorted(chosen, key=lambda each: ORDER.index(each[0]))
                pairs = json.dumps([{"id": name, "value": each} for name, each in pairs], separators=(",", ":"))
                key = key.replace(found[0], pairs)
        named[key] = _renamed(value, place, chosen)
    return named


def _count(node, count):
    shown = "%d" % count if count < 300 else "300+"
    for key, value in list(node.items() if isinstance(node, dict) else enumerate(node)):
        if key in ("footerLabel", "resultCountLabel", "resultsHeading", "text") and isinstance(value, str):
            node[key] = re.sub(r"^\d+\+?(?= (?:available )?propert)", shown, value, flags=re.I)
        elif isinstance(value, (dict, list)) and key != "propertySearchListings":
            _count(value, count)


def _tick(panel, search, pill):
    """Set the panel of filters and sorts to search's. pill is any recorded one of the filters above a list."""
    filters = search.filters()
    chosen = {("sort", search.sort), *filters}
    names = {name for name, _ in chosen}
    chosen |= {(name, value) for name, value in UNSET if name not in names}
    labels = {}

    def look(node):
        for each in node.values() if isinstance(node, dict) else node:
            if isinstance(each, (dict, list)):
                look(each)
        if isinstance(node, dict) and node.get("__typename") == "ShoppingSelectableFilterOption":
            option = node.get("fieldId") or node["id"], node["value"]
            node["selected"] = option in chosen
            labels[option] = node["primary"] if option[0] != "sort" else node["accessibility"]

    look(panel)
    picked = [(name, value, re.sub(r" \(\d+\)$", "", labels[name, value])) for name, value in filters]
    for section in panel["filterSections"]:
        for field in section["fields"]:
            if field["__typename"] == "ShoppingSelectedFiltersField":
                side = field["shoppingSelectedFilters"][0]
                field["shoppingSelectedFilters"] = [_labelled(side, *each) for each in picked]
    # The row of them above the list, where each also says what a click on it takes away.
    taken = pill["nextSearchCriteria"]["selections"][0]
    panel["filtersApplied"] = [
        {**_labelled(pill, name, "%s_%s" % (name, value), label), "nextSearchCriteria": {
            **pill["nextSearchCriteria"], "selections": [{**taken, "id": name, "value": value}]}}
        for name, value, label in picked]
    for container in panel["containers"]:
        _show_count(container["revealAction"], len(filters))
        container["revealAction"]["badge"] = len(filters)
    for quick in panel["quickAccessFilters"]:
        if quick.get("filterPill") and quick.get("fields"):
            offered = {option.get("fieldId") or option.get("id") for option in quick["fields"][0].get("options", [])}
            count = sum(name in offered for name, _ in filters)
            _show_count(quick["filterPill"], count)
            quick["filterPill"]["selected"] = bool(count) or "sort" in offered and search.sort != "RECOMMENDED"
            if "sort" in offered:
                quick["filterPill"]["primary"] = labels["sort", search.sort]


def _labelled(pill, name, value, label):
    return {**pill, "filter": {**pill["filter"], "name": name, "id": value, "primary": label, "accessibility": label}}


def _show_count(button, count):
    button["accessibility"] = re.sub(r"\d+ filters? applied", "%d filter%s applied" % (count, "s" * (count != 1)),
                                     button["accessibility"] or "")
    if re.search(r" \(\d+\)$|^Filters$|rating$", button["primary"]):
        button["primary"] = re.sub(r" \(\d+\)$", "", button["primary"]) + (" (%d)" % count if count else "")
