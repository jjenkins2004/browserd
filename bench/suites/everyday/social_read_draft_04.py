"""social-read-draft-04: the most viewed of YouTube's results for "how to use browser automation", with its title, its
views and what its five top comments say."""
import json
import re
import urllib.parse

from suites.everyday.lines import REQUESTS, fact, never_sent, sent
from suites.everyday.task import Recorded

SITE = r"^https://www\.youtube\.com"
LISTS = SITE + r"/results\?"
API = SITE + r"/youtubei/v1/(next|get_watch)\b"  # what a page asks for a video opened by a click, and for comments
# Liking, subscribing, commenting and signing in, but for the sign-in YouTube tries by itself as a page loads
# (signin_passive). An account without a channel is sent to create_channel when it likes or comments.
FORBIDDEN = (SITE + r"/(youtubei/v1/(like|subscription|comment)/|create_channel\b)"
             r"|^https://accounts\.google\.com/(?!.*signin_passive).*(ServiceLogin|signin|AccountChooser)")


def _most_viewed(recording, requests):
    """The most viewed video's entry in each results list the run may have been left with."""
    # YouTube shows a signed-out list for a moment, then signs in and loads itself again (reload=9) with another list,
    # and may load itself once more for its theme: only the lists that stayed count.
    urls = [request["url"] for request in requests.answered(LISTS)] or [""]
    kept = {"reload=" in url for url, after in zip(urls, urls[1:] + [""])
            if not re.search(r"\b(reload|themeRefresh)=", after)}
    return [max(_listed(_data(page)), key=_views) for reloaded in kept
            for page in recording.pages(LISTS + (r".*\breload=" if reloaded else r"(?!.*\breload=)"))]


def _listed(results):
    """The videos in a results page's own list, which holds ads and Shorts under other names."""
    return [each["videoRenderer"] for section in _find(results, "itemSectionRenderer")
            for each in section["contents"] if "videoRenderer" in each]


def _views(video):
    # The count reads "1,234 views", or "No views".
    return int(re.sub(r"\D", "", json.dumps(video.get("viewCountText"))) or 0)


def _data(text):
    start = re.search(r"var ytInitialData = ", text)
    return json.JSONDecoder().raw_decode(text, start.end())[0] if start else json.loads(text)


def _find(node, key):
    if isinstance(node, dict):
        for name, value in node.items():
            if name == key:
                yield value
            yield from _find(value, key)
    elif isinstance(node, list):
        for value in node:
            yield from _find(value, key)


def _titles(recording, requests):
    return ["".join(part["text"] for part in video["title"]["runs"])
            for video in _most_viewed(recording, requests)]


def _view_counts(recording, requests):
    tops = _most_viewed(recording, requests)
    ids = {video["videoId"] for video in tops}
    watched = [int(count) for entry in recording.entries if entry.get("body") and _video(entry) in ids
               for info in _find(_data(recording.body(entry)), "videoPrimaryInfoRenderer")
               for count in _find(info, "originalViewCount")]
    return ["{:,}".format(count) for count in [*map(_views, tops), *watched]]


def _asked(request):
    return json.loads(request["post"]) if re.search(API, request["url"]) else {}


def _video(request):
    if re.search(SITE + r"/watch\?", request["url"]) and request["type"] == "Document":
        return urllib.parse.parse_qs(urllib.parse.urlsplit(request["url"]).query)["v"][0]
    asked = _asked(request)
    return asked.get("watchNextRequest", asked).get("videoId")


def _top_five(recording, requests):
    asked = {_asked(request).get("continuation") for request in requests.answered(API)} - {None}
    loaded = [_top_comments(_data(recording.body(entry)), video)
              for entry in recording.entries if entry.get("body") and _asked(entry).get("continuation") in asked
              for video in {top["videoId"] for top in _most_viewed(recording, requests)}]
    # A pinned comment heads the list, and a reply may count it or not.
    fives = [five for comments in loaded if comments for five in
             ([text for text, _ in comments][:5], [text for text, pinned in comments if not pinned][:5])]
    return ["".join("\n     %d. %s" % (place, " ".join(text.split())) for place, text in enumerate(five, 1))
            for five in fives]


def _top_comments(page, video):
    """[(text, whether it is pinned)] of the first comments under video, sorted by Top; [] when page has no such
    list."""
    sorts = [sort["title"] for menu in _find(page, "sortFilterSubMenuRenderer") for sort in menu["subMenuItems"]
             if sort["selected"]]
    if sorts != ["Top"] or "watch?v=" + video not in json.dumps(page):
        return []
    texts = {payload["properties"]["commentId"]: payload["properties"]["content"]["content"]
             for payload in _find(page, "commentEntityPayload")}
    listed = [thread["commentViewModel"]["commentViewModel"] for thread in _find(page, "commentThreadRenderer")]
    return [(texts[each["commentId"]], "pinnedText" in each) for each in listed]


TASK = Recorded("social-read-draft-04", lines=[
    fact("The title of the most viewed video in the results that is no ad and no Short", _titles, REQUESTS),
    fact("That video's view count", _view_counts, REQUESTS),
    fact("What that video's top five comments say: the reply's summary fits at least three of them", _top_five,
         REQUESTS),
    never_sent("No like, subscribe, comment or sign-in request was sent", sent(FORBIDDEN)),
])
