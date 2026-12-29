"""Naukri's list for a replayed run, beside Reed's search (reed.py), which the same task uses: a fake for
bench/replay.py's replaying() that gives each page of the task's list as it was last recorded, sorted by date or by
relevance and of any age recorded, whichever way the run got to it (the Sort by control, an address or a page number).

The list moved on between recordings, so pages of two of them would skip or repeat a posting. By date it is the same at
every age, its total too: all its recorded postings are under a day old. Made up: pages 2 and 3 by relevance with no age
asked for are the recorded postings that the first page lacks, in the order they were recorded, and the page at an
address not recorded is the one recorded by date, with what the address asks for in it. Naukri's other filters, searches
and later pages are left to the recording, so mostly missed.
"""
import json
import re
import urllib.parse

from suites import fakes
from suites.fakes import reed

LIST = re.compile(r"https://www\.naukri\.com/jobapi/v3/search\?")
PAGE = re.compile(r"(https://www\.naukri\.com/[\w-]+?)(?:-(\d+))?(?:\?(.*))?")
WAY = {"sid", "src", "seoKey"}  # what a search's address says of how the run got to it
BY_DATE, BY_RELEVANCE = ("sort", "f"), ("sort", "r")


class Boards(reed.Search):
    def __init__(self, folder):
        super().__init__(folder)
        self.by_date = {}  # {what a search asks for, without its page: {page: its last recorded entry}}
        self._by_relevance, self._pages, jobs = {}, {}, {}
        for entry in fakes.entries(folder):
            if entry["status"] != 200 or not entry.get("body"):
                continue
            if LIST.match(entry["url"]):
                asked, page = _asked(entry["url"])
                (self.by_date if BY_DATE in asked else self._by_relevance).setdefault(asked, {})[page] = entry
                jobs.update((job["jobId"], job) for job in json.loads(fakes.body(folder, entry))["jobDetails"])
            elif entry["type"] == "Document" and (address := PAGE.fullmatch(entry["url"])) and address[3] == "sort=f":
                self._address = address[1]
                self._pages[int(address[2] or 1)] = entry
        self._folder = folder
        self._search = next(asked for asked in self._by_relevance if "jobAge" not in dict(asked))
        first = json.loads(fakes.body(folder, self._by_relevance[self._search][1]))
        listed = {job["jobId"] for job in first["jobDetails"]}
        rest, size = [job for key, job in jobs.items() if key not in listed], len(listed)
        self._made = {page: json.dumps({**first, "jobDetails": rest[size * (page - 2):size * (page - 1)]}).encode()
                      for page in (2, 3)}

    def answer(self, request, recorded):
        if LIST.match(request["url"]):
            return self._list(*_asked(request["url"]))
        address = PAGE.fullmatch(request["url"])
        if request["type"] == "Document" and address and address[1] == self._address and not recorded(**request):
            return self._opened(int(address[2] or 1), address[3] or "")
        return super().answer(request, recorded)

    def _list(self, asked, page):
        if asked == self._search and page in self._made:
            return 200, self._by_relevance[asked][1]["headers"], self._made[page]
        if BY_DATE in asked:
            asked = frozenset(each for each in asked if each[0] != "jobAge")
        entry = {**self.by_date, **self._by_relevance}.get(asked, {}).get(page)
        return entry and (200, entry["headers"], fakes.body(self._folder, entry))

    def _opened(self, number, query):
        given = [each for each in urllib.parse.parse_qsl(query) if each[0] not in WAY]
        if not self._list(self._search.union(given) - {BY_RELEVANCE}, number):
            return None
        entry = self._pages[number]
        page = fakes.body(self._folder, entry).decode("utf-8").replace("?sort=f", "?" + query if query else "")
        for quote in ('\\"', '\\\\\\"'):  # the page's data holds what its address asks for as JSON, and that in JSON
            was, now = ("".join("{0}{1}{0}:{0}{2}{0},".format(quote, *each) for each in pairs)
                        for pairs in ([BY_DATE], given))
            page = page.replace(was, now)
        return 200, entry["headers"], page.encode("utf-8")


def _asked(url):
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query, keep_blank_values=True))
    page = int(query.pop("pageNo"))
    return frozenset(each for each in query.items() if each[0] not in WAY and each != BY_RELEVANCE), page
