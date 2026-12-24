"""A Workable job board for a replayed run: a fake for bench/replay.py's replaying() that gives a recorded page at its
other addresses: without the final slash, with a query, and a role's form at .../apply/ where only the role's own page
was recorded. Both addresses serve the same file, and its script draws the one in the address bar. The rest is left to
the recording.
"""
import re

from suites import fakes

PAGE = re.compile(r"(https://apply\.workable\.com/[\w-]+(?:/j/\w+)?)(?:/apply)?/?(?:\?|$)")


class Board:
    def __init__(self, folder):
        pages = [entry for entry in fakes.entries(folder) if entry["type"] == "Document"]
        self._known = fakes.known_urls(pages, _page)
        self._timed = fakes.page_timer(pages, _page)

    def answer(self, request, recorded):
        known = self._known.get(_page(request["url"]))
        if request["type"] != "Document" or not known or recorded(**request):
            return None
        return self._timed(request, recorded("GET", known, None, "Document"))


def _page(url):
    found = PAGE.match(url)
    return found and found[1]
