"""Naukri's list by date for a replayed run, beside Reed's search (reed.py), which the same task uses: a fake for
bench/replay.py's replaying() that gives each page of the task's list sorted by date as it was last recorded, whichever
way the run got to it (the Sort by control, an address or a page number). The list moved on between recordings, so pages
of two of them would skip or repeat a posting. Naukri's other sorts and filters are left to the recording.
"""
import re
import urllib.parse

from suites import fakes
from suites.fakes import reed

LIST = re.compile(r"https://www\.naukri\.com/jobapi/v3/search\?")
WAY = {"sid", "src", "seoKey"}  # what a search's address says of how the run got to it


class Boards(reed.Search):
    def __init__(self, folder):
        super().__init__(folder)
        self.by_date = {}  # {what a search asks for, without its page: {page: its last recorded entry}}
        for entry in fakes.entries(folder):
            if LIST.match(entry["url"]) and entry["status"] == 200 and entry.get("body"):
                asked, page = _asked(entry["url"])
                if ("sort", "f") in asked:
                    self.by_date.setdefault(asked, {})[page] = entry
        self._folder = folder

    def answer(self, request, recorded):
        if not LIST.match(request["url"]):
            return super().answer(request, recorded)
        asked, page = _asked(request["url"])
        entry = self.by_date.get(asked, {}).get(page)
        return entry and (200, entry["headers"], fakes.body(self._folder, entry))


def _asked(url):
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query, keep_blank_values=True))
    page = int(query.pop("pageNo"))
    return frozenset((name, value) for name, value in query.items() if name not in WAY), page
