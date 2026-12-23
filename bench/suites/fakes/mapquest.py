"""MapQuest's address suggestions for a replayed run: a fake for bench/replay.py's replaying() that gives the lists
recorded for Pasadena, CA and Los Angeles International Airport to other wordings of them too, such as "Pasadena CA"
and "LAX airport", from wherever the map is. Any other text is suggested nothing, since the recording has pages for
these two places only. The rest of MapQuest is left to the recording.
"""
import json
import re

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


class Suggestions:
    def __init__(self, folder):
        self.asked = {}
        for entry in fakes.entries(folder):
            if _suggests(entry) and entry["status"] == 200:
                self.asked.setdefault(_words(entry), {name: entry[name] for name in ("method", "url", "post", "type")})
        for typed in PLACES:
            assert typed in self.asked, f"nobody typed {typed} in {folder}"

    def answer(self, request, recorded):
        if not _suggests(request) or recorded(**request):
            return None
        typed = self._recorded_wording(_words(request))
        # Not an entry's own headers: some have Chrome send reports that a replay does not catch.
        status, headers, body = recorded(**self.asked[typed or ("lax",)])
        if not typed:
            answer = json.loads(body)
            answer["data"]["autosuggest"]["edges"] = []
            body = json.dumps(answer).encode("utf-8")
        return status, headers, body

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


def _suggests(request):
    return (request["method"] == "POST" and request["url"] == URL
            and json.loads(request["post"])["operationName"] == "GetSuggestions")


def _words(request):
    text = json.loads(request["post"])["variables"]["query"]
    return tuple(re.findall(r"\w+", re.sub("['\u2019]", "", text).lower()))
