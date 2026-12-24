"""Expedia's and Agoda's hotel results for a replayed run: a fake for bench/replay.py's replaying() that answers Agoda's
search of the recorded city, dates and guests, and leaves Expedia's to expedia.py.

Agoda's page is a shell that reads its filters and its sort from its address and asks for the list by a call. So the
page recorded without any is served at the addresses a click moves it to: those with the 8+ guest rating, the available
places only, the sort by price or the site's own, or any mix of them.

No list of available places only was recorded. It is made from the recorded list with the same filters and sort, less
the places without a room, in its order. A list by price came in parts: the last is used, as only there every place is
sure to have its price. The total above it stays the recorded list's.

Left to the recording, so missed where it lacks them: a list of available places whose last part was not recorded, such
as one of five-star hotels by price, other filters and sorts, other dates and cities, a list's later pages, of which
none was recorded, and most places' own pages.
"""
import json
import urllib.parse

from suites import fakes
from suites.fakes import expedia

PAGE = "https://www.agoda.com/search?"
CALL = "https://www.agoda.com/graphql/search"
CHOICES = {("hotelReviewScore", "8"), ("showOnlyAvailable", "yes"), ("sort", "agodaRecommended"),
           ("sort", "priceLowToHigh")}
AVAILABLE_ONLY = '"showUnAvailable":false'


class Results(expedia.Results):
    def __init__(self, folder):
        super().__init__(folder)
        # The shortest address is the one without a filter or a sort.
        self._plain = min((entry["url"] for entry in fakes.entries(folder) if entry["type"] == "Document"
                           and entry["status"] == 200 and entry["url"].startswith(PAGE)), key=len)

    def answer(self, request, recorded):
        if request["type"] == "Document" and request["url"].startswith(PAGE):
            if recorded(**request) or _asked(request["url"]) - CHOICES != _asked(self._plain):
                return None
            return recorded(**{**request, "url": self._plain})
        if request["url"].startswith(CALL) and AVAILABLE_ONLY in (request["post"] or ""):
            return self._available(request, recorded)
        return super().answer(request, recorded)

    def _available(self, request, recorded):
        call = request["post"].replace(AVAILABLE_ONLY, '"showUnAvailable":true')
        whole = call.replace('"synchronous":false', '"synchronous":true')
        given = recorded(**{**request, "post": whole}) or recorded(**{**request, "post": call})
        if given is None:
            return None
        status, headers, body = given
        answer = json.loads(body)
        results = answer["data"]["citySearch"]
        if not all(place["pricing"]["isReady"] for place in results["properties"]):
            return None
        results["properties"] = [place for place in results["properties"] if place["pricing"]["isAvailable"]]
        return status, headers, json.dumps(answer).encode("utf-8")


def _asked(url):
    return set(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
