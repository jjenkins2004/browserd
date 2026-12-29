"""LinkedIn's people search and a company's People tab for a replayed run: a fake for bench/replay.py's replaying().

- A search made in the site's search box gets the last list recorded, every time. The recording holds two lists, and
  the search opened by its address has only the last.
- That address opens the search whatever origin it names, or none: origin says which part of the site it came from.
- A click on a company's People tab gets that company's recorded tab. The request names the version of LinkedIn's
  app that made the page, which differs between the recorded visits.

The rest of LinkedIn is left to the recording.
"""
import re
import urllib.parse

from suites import fakes

SEARCH = "https://www.linkedin.com/flagship-web/search/results/people/"
SEARCH_PAGE = "https://www.linkedin.com/search/results/people/?"
COMPANY = "https://www.linkedin.com/flagship-web/company/"
VERSION = re.compile(r'(?<="sduiTrackingProvenance":\{"version":")[\d.]+')


class People:
    def __init__(self, folder):
        entries = [entry for entry in fakes.entries(folder) if entry["status"] == 200 and entry.get("body")]
        self._last = [entry for entry in entries if entry["url"].startswith(SEARCH)][-1]
        self.page = fakes.body(folder, self._last)
        self._searches = fakes.known_urls(entries, _searched)
        self._tabs = {_tab(entry): entry["post"] for entry in entries
                      if entry["method"] == "POST" and entry["url"].startswith(COMPANY)}

    def answer(self, request, recorded):
        if request["method"] == "POST" and (post := self._tabs.get(_tab(request))):
            return recorded(**{**request, "post": post})
        if request["method"] == "GET" and (url := self._searches.get(_searched(request["url"]))):
            return recorded(**{**request, "url": url})
        if not request["url"].startswith(SEARCH) or recorded(**request) is None:
            return None
        return 200, self._last["headers"], self.page


def _tab(request):
    return request["url"], VERSION.sub("", request["post"] or "")


def _searched(url):
    if not url.startswith(SEARCH_PAGE):
        return None
    return frozenset((name, value) for name, value in urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query)
                     if name != "origin")
