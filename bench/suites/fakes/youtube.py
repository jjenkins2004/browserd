"""YouTube for a replayed run: a fake for bench/replay.py's replaying() that answers its sign-in check as Google answers
a browser signed in to nothing, and serves the recorded search filtered to Videos, sorted by Popularity, or both.

A YouTube page asks Google, in a hidden frame, whether its visitor is signed in. A recording pass made in a Chrome
signed in to Google holds a yes: a chain of redirects whose last page reloads the one around it (reload=9) into that
visitor's own list of results. A run is signed in to nothing, yet without this fake its first check gets that yes,
and it lands on that list whenever the chain ends before the page's own reload for its colour scheme. So the fake
gives the no that a signed-out pass recorded, at every check.

A recorded list of results ends in an item that loads more, which was never recorded, so the fake takes it off: the list
ends where the recording does. By address, the filter Videos and the sort by Popularity, alone or together, show the
videos of that same list, without its Shorts, playlists and shelves, sorted by their recorded views where that is asked.
youtube.com leads to www.youtube.com, as recorded for its home page. Assumed: so do its other addresses, m.youtube.com
and youtu.be. Left out, so missed: every other filter, and any filter chosen by a click, whose call was never recorded.
"""
import json
import re
import urllib.parse

from suites import fakes

CHECK = "https://accounts.google.com/ServiceLogin?service=youtube&"
SIGNED_OUT = 401
SITE = "https://www.youtube.com"
RESULTS = SITE + "/results"
DATA = "var ytInitialData = "
SELECTED = "FILTER_STATUS_SELECTED"
FILTERS = {"EgIQAQ==": {"Videos"}, "CAM=": {"Popularity"}, "CAMSAhAB": {"Videos", "Popularity"}}


class SignInCheck:
    def __init__(self, folder):
        refused = [entry for entry in fakes.entries(folder)
                   if entry["url"].startswith(CHECK) and entry["status"] == SIGNED_OUT]
        if not refused:
            raise LookupError("the recording has no sign-in check answered as signed out")
        self._refused = SIGNED_OUT, refused[0]["headers"], fakes.body(folder, refused[0])

    def answer(self, request, recorded):
        if request["method"] != "GET":
            return None
        if request["url"].startswith(CHECK):
            return self._refused
        url = urllib.parse.urlsplit(request["url"])
        if request["type"] != "Document":
            return None
        if url.hostname == "youtu.be":
            return _redirect(SITE + "/watch?v=" + url.path[1:])
        if url.hostname in ("youtube.com", "m.youtube.com"):
            return _redirect(url._replace(scheme="https", netloc="www.youtube.com").geturl())
        if url._replace(query="").geturl() == RESULTS:
            return self._results(request, recorded, url)
        return None

    def _results(self, request, recorded, url):
        asked = dict(urllib.parse.parse_qsl(url.query))
        chosen = urllib.parse.unquote(asked.get("sp", ""))
        if "reload" in asked or chosen and chosen not in FILTERS:
            return None
        unfiltered = "&".join(part for part in url.query.split("&") if not part.startswith("sp="))
        page = recorded(**{**request, "url": RESULTS + "?" + unfiltered})
        if page is None:
            return None
        status, headers, body = page
        text = body.decode("utf-8")
        start = text.index(DATA) + len(DATA)
        data, end = json.JSONDecoder().raw_decode(text, start)
        listed = data["contents"]["twoColumnSearchResultsRenderer"]["primaryContents"]["sectionListRenderer"]
        listed["contents"] = [each for each in listed["contents"] if "continuationItemRenderer" not in each]
        rest = text[end:]
        if chosen:
            _pick(data, FILTERS[chosen])
            videos = [each for section in listed["contents"] for each in section["itemSectionRenderer"]["contents"]
                      if "videoRenderer" in each]
            if "Popularity" in FILTERS[chosen]:
                videos.sort(key=_views, reverse=True)
            listed["contents"] = [{"itemSectionRenderer": {"contents": videos}}]
            # The page replaces its own address with these two, which hold the recorded one.
            sp = urllib.parse.quote(urllib.parse.quote(chosen))
            rest = re.sub(r'("url":"/results\?[^"]*)', rf"\1&sp={sp}", rest)
            rest = re.sub(r"(window\['ytUrl'\] = '[^']*)", rf"\1&sp={sp}", rest)
        edited = json.dumps(data).replace("<", "\\u003c")
        return status, headers, (text[:start] + edited + rest).encode("utf-8")


def _redirect(url):
    return 302, [{"name": "Location", "value": url}], b""


def _pick(data, chosen):
    button = data["header"]["searchHeaderRenderer"]["searchFilterButton"]["buttonRenderer"]
    panel = button["command"]["openPopupAction"]["popup"]["searchFilterOptionsDialogRenderer"]
    for group in panel["groups"]:
        filters = [each["searchFilterRenderer"] for each in group["searchFilterGroupRenderer"]["filters"]]
        if any(each["label"]["simpleText"] in chosen for each in filters):
            for each in filters:
                each.pop("status", None)
                if each["label"]["simpleText"] in chosen:
                    each["status"] = SELECTED


def _views(video):
    return int(re.sub(r"\D", "", video["videoRenderer"]["viewCountText"]["simpleText"]))
