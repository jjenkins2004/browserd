"""Google Maps' search for a replayed run: a fake for bench/replay.py's replaying() that answers a search for pizza in
Pasadena however it was sent, from the suggestions and results lists the recording holds.

- Suggestions go by the text typed, wherever the map is: the recorded ones for a recorded text, else those of all the
  recorded ones that hold every word typed so far. Their bold letters stay as recorded.
- A results list goes by the recorded search whose map was nearest in scale, wherever it was, of those that hold the
  page asked for. Only the lists recorded for a chosen suggestion are served, to a search sent with Enter too: the
  lists recorded for Enter were taken signed out, at night, so they lack prices and show most places closed.
- A later page of a search its tab has since replaced is refused at once. On a busy Mac the replayed page may ask for
  one as the new search's list arrives; the live page did not in 3 tries (2026-12-24). Served, it ended the new list
  early; refused after the recorded wait, the page kept asking for the old search's pages.
- Maps' home page is served at the address of any view or search. It does not run the search in the address.

Left out, so these requests fail: suggestions for other words, any other search (another suggestion or a place among
them), and a list with a filter set.
"""
import json
import math
import re
import typing
import urllib.parse

from suites import fakes

HOME = "https://www.google.com/maps"
VIEW = re.compile(r"https://www\.google\.com/maps/(@|search/)")
TYPED = re.compile(r"https://www\.google\.com/s\?tbm=map&")
LIST = re.compile(r"https://www\.google\.com/search\?tbm=map&.*\bpb=")
SPAN = re.compile(r"!1d([\d.]+)")
OFFSET = re.compile(r"!7i\d+!8i(\d+)")
MAP = re.compile(r"!1d[\d.]+!2d-?[\d.]+!3d-?[\d.]+")
FILTERS = re.compile(r"!50m\d+!1m\d+(!1m.*?)!2m7")  # those set, which precede those on offer
SAME = {"california": "ca", "in": "near"}
OPTIONAL = frozenset({"near", "ca"})
SHOWN = 5
AT_ONCE = 0


class Page(typing.NamedTuple):
    span: float
    offset: int


class Search:
    def __init__(self, folder):
        self.folder = folder
        self.typed, self.pages, self.scales = {}, {}, {}
        self.searches, self.filters, self.maps = set(), set(), {}
        recorded = [entry for entry in fakes.entries(folder) if entry["status"] == 200 and entry.get("body")]
        self.timed = fakes.page_timer(recorded, lambda url: url == HOME or VIEW.match(url) is not None)
        for entry in recorded:
            query = _query(entry["url"])
            if TYPED.match(entry["url"]):
                self.typed.setdefault(_words(query["q"]), entry)
            elif from_suggestion(entry["url"]):
                page = _asked(query)
                self.searches.add(OPTIONAL.union(_words(query["q"])))
                self.filters.add(_filters(query))
                if page not in self.pages:
                    self.pages[page] = entry
                    if not page.offset:
                        # The span asked for, and the one the answer moves the map to, where the next search starts.
                        self.scales[page] = page.span, _parsed(fakes.body(folder, entry))[1][0][0]
        if not self.typed or not self.pages:
            raise LookupError("the recording has no Maps suggestions or no results list")
        self.rows = {}
        for words in sorted(self.typed, key=len, reverse=True):
            for row in _parsed(fakes.body(folder, self.typed[words]))[0][1]:
                self.rows.setdefault(_words(row[22][0][0]), row)

    def answer(self, request, recorded):
        url = request["url"]
        if request["type"] == "Document" and VIEW.match(url):
            return self.timed(request, recorded(**{**request, "url": HOME}))
        if TYPED.match(url):
            return self._suggestions(_query(url).get("q", ""))
        if LIST.match(url):
            query = _query(url)
            tab, searched = query.get("psi"), MAP.findall(query["pb"])[0]
            if _asked(query).offset and self.maps.get(tab) != searched:
                return 500, [{"name": "Content-Type", "value": "text/plain; charset=utf-8"}], b"", AT_ONCE
            if page := self.page(url):
                self.maps[tab] = searched
                entry = self.pages[page]
                return 200, entry["headers"], fakes.body(self.folder, entry)
        return None

    def page(self, url):
        if not LIST.match(url):
            return None
        query = _query(url)
        if _filters(query) not in self.filters or OPTIONAL.union(_words(query["q"])) not in self.searches:
            return None
        asked = _asked(query)
        near = sorted((min(abs(math.log(asked.span / scale)) for scale in scales), first)
                      for first, scales in self.scales.items())
        pages = (first._replace(offset=asked.offset) for _, first in near)
        return next((page for page in pages if page in self.pages), None)

    def unsponsored(self, page):
        return [row[1] for row in _parsed(fakes.body(self.folder, self.pages[page]))[64] if row[1]]

    def _suggestions(self, text):
        words = _words(text)
        entry = self.typed.get(words) or next(iter(self.typed.values()))
        data = _parsed(fakes.body(self.folder, entry))
        if words not in self.typed:
            data[0][1] = [row for name, row in self.rows.items()
                          if words and all(any(word.startswith(start) for word in name) for start in words)][:SHOWN]
        if not data[0][1]:
            return None
        data[0][0] = text
        return 200, entry["headers"], b")]}'\n" + json.dumps(data).encode()


def from_suggestion(url):
    return LIST.match(url) is not None and "nfpr" in _query(url)  # how Maps marks a chosen suggestion


def _parsed(body):
    return json.loads(body.split(b"\n", 1)[1])


def _query(url):
    return dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))


def _words(text):
    return tuple(SAME.get(word, word) for word in re.findall(r"\w+", text.lower()))


def _asked(query):
    offset = OFFSET.search(query["pb"])
    return Page(float(SPAN.findall(query["pb"])[0]), int(offset[1]) if offset else 0)


def _filters(query):
    found = FILTERS.search(query["pb"])
    return found and found[1]
