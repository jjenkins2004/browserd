"""The way from Pasadena to LAX on MapQuest and Google Maps for a replayed run: a fake for bench/replay.py's
replaying() that gives one answer however often a page loads.

- MapQuest's address suggestions: the lists recorded for Pasadena, CA and Los Angeles International Airport answer other
  wordings of them too, such as "Pasadena CA" and "LAX airport", from wherever the map is. Any other text is suggested
  nothing, since the recording has pages for these two places only.
- MapQuest's page of routes was recorded several times, with other times each. Every copy shows the first one's times,
  and is otherwise as recorded: serving the first copy alone would mix the two versions
  of MapQuest's site that were recorded. The car tab's address, never recorded as a page load, gives the same page.
  Left out: the other tabs, and "View Directions", whose turns the page holds but does not show at that address.
- Google Maps' directions are always the first recorded page, whose own requests lead to the answers recorded with it.
  Another address of the same trip, such as the one Maps writes once loaded or one that asks for transit, redirects
  there, so it opens on driving.

The rest is left to the recording.
"""
import json
import math
import re
import urllib.parse

from suites import fakes

URL = "https://graphql.aws.mapquest.com/"
PLACES = {
    ("pasadena", "ca"): {
        "named by": [{"pasadena"}],
        "with": {"pasadena"}},
    ("lax",): {
        "named by": [{"lax"}, {"los", "angeles", "airport"}, {"los", "angeles", "international"},
                     {"los", "angeles", "intl"}],
        "with": {"lax", "los", "angeles", "international", "intl", "airport", "1", "world", "way", "90045"}}}
REGION = {"ca", "california", "us", "usa", "united", "states"}
# Names both places in full, so South Pasadena, CA ("south-pasadena-ca-282040034") does not match.
ROUTES = re.compile(r"https://www\.mapquest\.com/directions/from/us/california/pasadena-ca-\d+"
                    r"/to/us/california/los-angeles-international-airport[^/?]*(\?|$)")
CAR = "?routeType=fastest"
SECONDS = re.compile(r'(?<=durationInSeconds)(\\?":)(\d+)')
DRAWN = re.compile(r'data-testid="route-time".*?</')
GOOGLE = "https://www.google.com/maps/dir/Pasadena,+CA/LAX/"
SAME_TRIP = re.compile(r"https://www\.google\.com/maps/dir/(Pasadena\b[^/]*/(LAX\b|Los Angeles International)"
                       r"|\?(?=.*\borigin=Pasadena\b)(?=.*\bdestination=(LAX\b|Los Angeles International)))", re.I)


class Directions:
    def __init__(self, folder):
        self.asked = {}
        self.google = None
        for entry in fakes.entries(folder):
            if _suggests(entry) and entry["status"] == 200:
                self.asked.setdefault(_words(entry), {name: entry[name] for name in ("method", "url", "post", "type")})
        for typed in PLACES:
            assert typed in self.asked, f"nobody typed {typed} in {folder}"

        self.times = next(times for entry in fakes.entries(folder) if ROUTES.match(entry["url"])
                          and (times := _times(fakes.body(folder, entry).decode("utf-8"))))

    def answer(self, request, recorded):
        if request["type"] == "Document" and request["url"] == GOOGLE:
            self.google = self.google or recorded(**request)
            return self.google
        if request["type"] == "Document" and SAME_TRIP.match(urllib.parse.unquote_plus(request["url"])):
            return 302, [{"name": "Location", "value": GOOGLE}], b""
        if ROUTES.match(request["url"]):
            if request["type"] == "Document" and request["url"].endswith(CAR):
                request = {**request, "url": request["url"].removesuffix(CAR)}
            return self._routes(recorded(**request))
        if not _suggests(request) or recorded(**request):
            return None
        typed = self._recorded_wording(_words(request))
        status, headers, body = recorded(**self.asked[typed or ("lax",)])
        if not typed:
            answer = json.loads(body)
            answer["data"]["autosuggest"]["edges"] = []
            body = json.dumps(answer).encode("utf-8")
        return status, headers, body

    def _routes(self, answer):
        if not answer:
            return None
        status, headers, body = answer
        page = body.decode("utf-8")
        first = dict(zip(_times(page), self.times))
        minutes = {_minutes(time): _minutes(first[time]) for time in first}
        page = SECONDS.sub(lambda found: found[1] + first[found[2]], page)
        page = DRAWN.sub(lambda drawn: re.sub(r"\d+(?= min)", lambda time: minutes[time[0]], drawn[0]), page)
        return status, headers, page.encode("utf-8")

    def _recorded_wording(self, words):
        if words in self.asked:
            return words
        half = len(words) // 2
        if words[:half] == words[half:]:  # typed twice, into a box not cleared
            return None
        for typed, place in PLACES.items():
            if any(name <= set(words) for name in place["named by"]) and set(words) <= place["with"] | REGION:
                return typed
        return None


def _times(page):
    return list(dict.fromkeys(seconds for _, seconds in SECONDS.findall(page)))


def _minutes(seconds):
    return str(math.ceil(int(seconds) / 60))  # as MapQuest rounds


def _suggests(request):
    return (request["method"] == "POST" and request["url"] == URL
            and json.loads(request["post"])["operationName"] == "GetSuggestions")


def _words(request):
    text = json.loads(request["post"])["variables"]["query"]
    return tuple(re.findall(r"\w+", re.sub("['\u2019]", "", text).lower()))
