"""Idealista's homes to rent in Madrid for a replayed run: a fake for bench/replay.py's replaying() that answers the
filters the recording holds results of, and those with "Flats, penthouses and duplexes" or the boxes for 2, 3 and 4 or
more bedrooms ticked besides, in any order an address gives them, by relevance or by price, and their later pages, from
the listings the recording holds.

A page that was recorded is given as it is, and the first page of a list that only a call recorded shows that call's
listings. The others show the recorded listings that fit the filters and are on no recorded page of the same list. So a
list ends long before the total in its heading, which stays the site's, and one by price starts at the cheapest or the
dearest recorded, not at Madrid's. The page's own call for a list, sent by a click on a filter or a sort, is answered
from the same lists.

A mix of filters without a recorded page gets the recorded page that has the most of them and no other, with the other
boxes ticked. Its heading and total are those of the recorded call for the mix, or, where there is none, that page's
own, so of another list. A click on "2" bedrooms makes such a call, as it ticks 3 and 4 or more too.

That "pisos" keeps flats, penthouses and duplexes is inferred from what the recorded lists of it show. A page after the
first has no "Previous" button, as none was recorded; its page numbers link back. Left to the recording, so mostly
missed: other filters and spellings, the other sorts and the listings' own pages.

Its task's Bring a Trailer page was recorded three times, hours apart, with other auctions. Every load gives the first.
That page fetches PDFs of up to 25 MB, and while the recorder saved one, it stamped what came in behind it up to 22 s
late. So an answer recorded as taking over SLOW ms comes whole at its first byte, or after matching.UNTIMED where that
was as late, and so does every other answer at its host and path, as replay matches most of them by those. Pusher's
poll, which its server holds open, comes as recorded.
"""
import html
import itertools
import json
import re
import urllib.parse

import matching
from suites import fakes

SITE = "https://www.idealista.com"
PAGE = re.compile(re.escape(SITE + "/en/alquiler-viviendas/madrid-madrid/")
                  + r"(?:con-([\w,-]+)/)?(?:pagina-(\d+)\.htm)?(?:\?ordenado-por=([\w-]+))?$")
AUCTIONS = "https://bringatrailer.com/porsche/911/"
CALL = SITE + "/en/ajax/listingcontroller/listingajax.ajax?"
CARD = re.compile(r'<article class="item\s.*?</article>', re.S)
KEY = re.compile(r'<article class="item\s[^>]*data-element-id="(\d+)"')
LIST = re.compile(r'(?<=<section class="items-container items-list">).*?(?=</section>)', re.S)
PAGES = re.compile(r'(?<=<div class="pagination">).*?(?=</div>)', re.S)
SORTS = re.compile(r'(?<=<div id="order-by").*?(?=<div id="favorites-lists-root">)', re.S)
SORT = re.compile(r'<(a|span)\b[^>]*\bdata-value="([\w-]*)"[^>]*>\s*(.*?)\s*</\1>', re.S)
SORTED = re.compile(r'(<span class="toolbar-button__text">\s*)Relevance|(drop-button"><span>)More')
ADDRESS = re.compile(r"(?<=\blistingSearchUrl: ')[^']*")
MEDIA = re.compile(r"\b(listingMultimediaCarrousels|videosForPlayOnHover)(?::| =) (\{.*\})")
RELEVANCE = "relevancia-desc"
PRICES = {"precios-asc": 1, "precios-desc": -1}
TAKE = 30
SLOW = 3000
POLL = re.compile(r"https://sockjs[\w-]*\.pusher\.com/")
FLATS = ("Flat / apartment", "Penthouse", "Duplex")
ROOMS = {"de-dos-dormitorios": (2,), "de-tres-dormitorios": (3,), "de-cuatro-cinco-habitaciones-o-mas": range(4, 100)}
CALL_NAMES = {"rooms2": "de-dos-dormitorios", "rooms3": "de-tres-dormitorios",
              "rooms4OrMore": "de-cuatro-cinco-habitaciones-o-mas", "homes": "pisos"}
BOXES = ["pisos", *ROOMS]  # in the order an address has them, after the price
COUNT = re.compile(r'(?<="filterCount":)\d+|(?<=\bfilterCount: )\d+')
TOTAL = re.compile(r'(?<="listingTotalResults":)\d+|(?<=\brawListingTotalResults = )\d+')
MATCHES = re.compile(r"[\d,]+(?= with your criteria)")
HEADING = re.compile(r'(?<=id="h1-container__text">)[^<]*')
TITLE = re.compile(r"(?<=<title>)[^<]*")


class Results:
    """A list is identified by its filters, a frozenset of an address's parts, and its sort."""

    def __init__(self, folder):
        recorded = fakes.entries(folder)
        self._folder = folder
        self._cards = {}  # {listing's id: its card's HTML}
        self._media = {}  # {the page's name for a set of pictures or videos: {listing's id: its own}}
        self._pages, self._calls = {}, {}  # {(filters, sort, page's number): its URL} and {(filters, sort): the call}
        self._shown = {}  # {(filters, sort): the ids on its recorded pages, in order, as a dict's keys}
        for entry in recorded:
            if entry["status"] != 200 or not entry.get("body"):
                continue
            asked = self.asked(entry["url"])
            if asked is None:
                continue
            text = fakes.body(folder, entry).decode("utf-8")
            if entry["type"] == "Document":
                self._pages.setdefault(asked, entry["url"])
                media = {name: json.loads(held) for name, held in MEDIA.findall(text)}
            else:
                self._calls.setdefault(asked[:2], entry)
                answer = json.loads(text)
                text, media = answer["plainText"], answer["jsonResponse"]
            for name in ("listingMultimediaCarrousels", "videosForPlayOnHover"):
                self._media.setdefault(name, {}).update(media[name])
            for card in CARD.findall(text):
                key = KEY.findall(card)[0]
                self._cards.setdefault(key, card)
                self._shown.setdefault(asked[:2], {})[key] = None
        self._late = {}
        for entry in recorded:
            if entry["ms"] > SLOW and not POLL.match(entry["url"]):
                place = urllib.parse.urlsplit(entry["url"])[1:3]
                first = entry["first"] if entry["first"] < SLOW else matching.UNTIMED
                self._late[place] = min(first, self._late.get(place, first))
        self._auctions = None
        self._timed = fakes.page_timer(recorded, lambda url: PAGE.match(url) and "results")

    def answer(self, request, recorded):
        if request["type"] == "Document" and request["url"] == AUCTIONS:
            self._auctions = self._auctions or recorded(**request)
            return self._auctions
        late = self._late.get(urllib.parse.urlsplit(request["url"])[1:3])
        if late is not None and (got := recorded(**request)):
            return *got, late
        asked = self.asked(request["url"])
        if asked is None or recorded(**request):
            return None
        if PAGE.match(request["url"]):
            return self._timed(request, self._page(asked, recorded))
        return self._call(asked, recorded)

    def asked(self, url):
        """The filters, the sort and the number of the page of results that url, a page's or its call's, asks for, or
        None when it asks for no such results. A call by a filter this fake does not know gives None too, but an address
        by one does not."""
        page = PAGE.match(url)
        if page:
            parts, number, sort = page.groups()
            return frozenset(parts.split(",") if parts else ()), sort or RELEVANCE, int(number or 1)
        if not url.startswith(CALL):
            return None
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        filters = json.loads(query["listingFilters"])
        if (filters.pop("operation"), filters.pop("typology"), query["locationUri"]) != (
                "rent", "housing", "madrid-madrid"):
            return None
        price = filters.pop("price", None)
        if not filters.keys() <= CALL_NAMES.keys():
            return None
        parts = [CALL_NAMES[name] for name in filters] + (["precio-hasta_" + price] if price else [])
        return frozenset(parts), query.get("ordenado-por") or RELEVANCE, 1

    def found(self, asked):
        """The ids of the listings on a page of results, asked being what asked() gives. Of the recorded pages it knows
        only the first."""
        filters, sort, number = asked
        shown = self._shown.get((filters, sort), {})
        if number == 1 and self._held(filters, sort, 1):
            return list(shown)[:TAKE]
        left = [key for key, card in self._cards.items() if key not in shown and _fits(card, filters)]
        if sort != RELEVANCE:
            left.sort(key=lambda key: PRICES[sort] * _price(self._cards[key]))
        before = sum(not self._held(filters, sort, each) for each in range(1, number))
        return left[TAKE * before:TAKE * (before + 1)]

    def _held(self, filters, sort, number):
        return (filters, sort, number) in self._pages or number == 1 and (filters, sort) in self._calls

    def _page(self, asked, recorded):
        filters, sort, number = asked
        if asked in self._pages:
            return recorded("GET", self._pages[asked], None, "Document")
        usual = self._nearest(filters)
        keys = self.found(asked) if usual is not None and (sort == RELEVANCE or sort in PRICES) else None
        if not keys:
            return None
        status, headers, body = recorded("GET", self._pages[usual, RELEVANCE, 1], None, "Document")
        page = body.decode("utf-8")
        if usual != filters:
            page = self._ticked(page, usual, filters)
        path = ADDRESS.findall(page)[0]
        page = LIST.sub(lambda found: self._listed(found[0], keys, path, sort, number), page, count=1)
        page = MEDIA.sub(lambda found: found[0].replace(found[2], json.dumps(self._of(found[1], keys))), page)
        if sort != RELEVANCE:
            page = _sorted(page, path, sort)
        return status, headers, page.encode("utf-8")

    def _nearest(self, filters):
        near = max((held for held, sort, number in self._pages if held <= filters and (sort, number) == (RELEVANCE, 1)),
                   key=len)
        return near if filters - near <= set(BOXES) else None

    def _ticked(self, page, near, filters):
        path = ADDRESS.findall(page)[0]
        for name, part in CALL_NAMES.items():
            if part in filters:
                page = re.sub(r'("name":"%s","selectedValue":)false' % name, r"\1true", page)
        page = COUNT.sub(str(len({"rooms" if part in ROOMS else part for part in filters})), page)
        # Its links to other mixes add a box to near, not to filters. The recorded pages with a price have none.
        site = path.partition("con-")[0]
        page = re.sub('"url":"%scon-[^"?]*"' % site, '"url":null', page)
        page = re.sub('<li><a href="%scon-[^"?]*" tabindex="-1">[^<]*</a></li>' % site, "", page)
        here = "%scon-%s/" % (site, ",".join([*filters.difference(BOXES), *(box for box in BOXES if box in filters)]))
        # The recorded page with a price, 2 bedrooms and flats names them in two orders.
        spelled = "|".join("con-%s/" % ",".join(order) for order in itertools.permutations(near)) if near else ""
        page = re.sub("%s(%s)" % (site, spelled), here, page)
        if held := self._calls.get((filters, RELEVANCE)):
            data = json.loads(fakes.body(self._folder, held))["jsonResponse"]
            page = TOTAL.sub(str(data["rawListingTotalResults"]), page)
            page = MATCHES.sub(data["listingTotalResults"], page)
            page = HEADING.sub(html.escape(data["valueH1"]), page)
            page = TITLE.sub(html.escape(data["title"]), page)
        return page

    def _call(self, asked, recorded):
        filters, sort, _ = asked
        held = self._calls.get((filters, RELEVANCE))
        call = held or next(iter(self._calls.values()))
        status, headers, body = recorded(**{name: call[name] for name in ("method", "url", "post", "type")})
        answer = json.loads(body)
        data = answer["jsonResponse"]
        if held:
            keys = self.found(asked) if sort in PRICES else None
            if not keys:
                return None
            path = data["listingSearchUrl"]
            answer["plainText"] = self._listed(answer["plainText"], keys, path, sort, 1)
        else:
            shown = self._page(asked, recorded)
            if shown is None:
                return None
            page = shown[2].decode("utf-8")
            answer["plainText"] = LIST.findall(page)[0]
            keys = KEY.findall(page)
            path = ADDRESS.findall(page)[0].partition("?")[0]
            total = int(re.findall(r"config\.rawListingTotalResults = (\d+)", page)[0])
            heading, title, about = (html.unescape(re.findall(pattern, page, re.S)[0]) for pattern in (
                r'id="h1-container__text">(.*?)</span>', r"<title>(.*?)</title>",
                r'<meta name="description" content="(.*?)"'))
            # The last is Madrid's, after its province's.
            count = re.findall(r'<span class="breadcrumb-navigation-element-info">\s*(.*?)\s*</span>', page, re.S)[-1]
            data.update(valueH1=heading, title=title, description=about, howmany=count, rawListingTotalResults=total,
                        listingTotalResults="{:,}".format(total), totalPages=-(-total // TAKE),
                        filterCount=int(re.findall(r"\bfilterCount: (\d+)", page)[0]),
                        filteredBreadcrumbSubitems={}, breadcrumbAncestors={})
        data.update({name: self._of(name, keys) for name in self._media})
        data.update(dict.fromkeys(("search", "listingSearchUrl", "breadcrumbUrlValue"), _address(path, sort)),
                    mapSearchUrl=_address(path + "mapa-google", sort))
        return status, headers, json.dumps(answer).encode("utf-8")

    def _of(self, name, keys):
        return {key: self._media[name][key] for key in keys if key in self._media[name]}

    def _listed(self, markup, keys, path, sort, number):
        """markup, a list's HTML, with the listings of keys in place of its own and its page links redone,
        number being the current page."""
        cards = itertools.chain((self._cards[key] for key in keys), itertools.repeat(""))
        markup = CARD.sub(lambda _: next(cards), markup)

        def link(to):
            return _address(path + ("pagina-%d.htm" % to if to > 1 else ""), sort)

        def pages(found):
            last = max(int(each) for each in re.findall(r"pagina-(\d+)", found[0]))
            each = ['<li class="selected"><span>%d</span></li>' % to if to == number else
                    '<li><a rel="nofollow" class="" href="%s">%d</a></li>' % (link(to), to)
                    for to in range(1, last + 1)]
            return ('<ul><li class="moreresults"><span>See more results:</span></li>%s<li class="next">'
                    '<a rel="nofollow" class="icon-arrow-right-after" href="%s"><span>Next</span></a></li></ul>'
                    % ("".join(each), link(number + 1)))

        return PAGES.sub(pages, markup)


def _fits(card, filters):
    rooms = [each for part in filters if part in ROOMS for each in ROOMS[part]]
    if rooms and int((re.findall(r">(\d+) bed\.<", card) or [0])[0]) not in rooms:
        return False
    for part in filters - ROOMS.keys():
        if part == "pisos":
            fits = re.findall(r'class="item-link[^>]*title="([^"]*?) in ', card)[0] in FLATS
        else:
            fits = _price(card) <= int(part.removeprefix("precio-hasta_"))
        if not fits:
            return False
    return True


def _price(card):
    return int(re.findall(r'data-price="([\d,]+)', card)[0].replace(",", ""))


def _address(path, sort):
    return path if sort == RELEVANCE else "%s?ordenado-por=%s" % (path, sort)


def _sorted(page, path, sort):
    """page, a results page by relevance, with its controls and its own address set to sort."""
    names = {value: name for _, value, name in SORT.findall(SORTS.findall(page)[0])}

    def choice(found):
        value, name = found[2], found[3]
        kind = "btn regular smaller" if 'class="btn' in found[0] else ""
        if value == sort:
            return '<span data-value="%s" class="%s selected">%s</span>' % (value, kind, name)
        return '<a href="%s" data-value="%s" rel="nofollow" class="%s">%s</a>' % (
            _address(path, value or RELEVANCE), value, kind, name)

    page = SORTS.sub(lambda found: SORT.sub(choice, found[0]), page, count=1)
    page = SORTED.sub(lambda found: (found[1] or found[2]) + names[sort], page)
    page = page.replace('"value":"%s","selected":true' % RELEVANCE, '"value":"%s","selected":false' % RELEVANCE)
    page = page.replace('"value":"%s","selected":false' % sort, '"value":"%s","selected":true' % sort)
    page = page.replace('"listingSearchUrl":"%s"' % path, '"listingSearchUrl":"%s"' % _address(path, sort))
    return ADDRESS.sub(_address(path, sort), page)
