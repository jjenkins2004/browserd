"""LinkedIn's people search for a replayed run: a fake for bench/replay.py's replaying() that answers a search made in
the site's search box with the last list recorded, every time. The recording holds two lists, of different days, and the
search opened by its address has only the last. The rest of LinkedIn is left to the recording.
"""
from suites import fakes

SEARCH = "https://www.linkedin.com/flagship-web/search/results/people/"


class People:
    def __init__(self, folder):
        self._last = [entry for entry in fakes.entries(folder)
                      if entry["url"].startswith(SEARCH) and entry["status"] == 200 and entry.get("body")][-1]
        self.page = fakes.body(folder, self._last)

    def answer(self, request, recorded):
        if not request["url"].startswith(SEARCH) or recorded(**request) is None:
            return None
        return 200, self._last["headers"], self.page
