"""social-read-draft-04: the most viewed of YouTube's results for "how to use browser automation", with its title, its
views and what its five top comments say."""
import json
import re
import urllib.parse

from suites import checks

SITE = r"^https://www\.youtube\.com"
API = SITE + r"/youtubei/v1/(next|get_watch)\b"  # what a page asks for a video opened by a click, and for comments
# Liking, subscribing, commenting and signing in, but for the sign-in YouTube tries by itself as a page loads
# (signin_passive). An account without a channel is sent to create_channel when it likes or comments.
FORBIDDEN = (SITE + r"/(youtubei/v1/(like|subscription|comment)/|create_channel\b)"
             r"|^https://accounts\.google\.com/(?!.*signin_passive).*(ServiceLogin|signin|AccountChooser)")
# Words of four letters or more that do not say what a comment is about.
COMMON = set("""about after again also another because been before being both came come comes comment commenter
    commenters comments could does doing done each even ever every fifth first five four fourth from gets give gives
    goes going have having here into just know like liked likes made make makes making many more most much must need
    only other others over really said same saying says second should since some such than that their them then there
    these they thing things third this those though through very video videos viewer viewers want wants well were what
    when where which while will with without would your youtube""".split())


def check(run: checks.Run) -> list[tuple[bool, str]]:
    # YouTube shows a signed-out list for a moment, then signs in and loads itself again (reload=9) with another list,
    # and may load itself once more for its theme: only the lists that stayed count.
    lists = SITE + r"/results\?"
    urls = [request["url"] for request in run.answered(lists)] or [""]
    kept = {"reload=" in url for url, after in zip(urls, urls[1:] + [""])
            if not re.search(r"\b(reload|themeRefresh)=", after)}
    tops = {_most_viewed(_data(page)) for reloaded in kept
            for page in run.pages(lists + (r".*\breload=" if reloaded else r"(?!.*\breload=)"))}

    broke = [request["url"] for request in run.requests if re.search(FORBIDDEN, request["url"])]
    never = (not broke, "sent " + broke[0] if broke else "none sent")
    opened = [video for video in map(_video, run.answered(SITE)) if video]
    if not opened:
        return [(False, "opened no video")] * 4 + [never]
    videos = [video for video in dict.fromkeys(opened) if video in tops] or opened[-1:]
    return checks.best(_told(run, video, tops) + [never] for video in videos)


def _told(run, video, tops):
    about = [info for page in _recorded(run, lambda entry: _video(entry) == video)
             for info in _find(page, "videoPrimaryInfoRenderer")]
    titles = {"".join(part["text"] for part in info["title"]["runs"]) for info in about}
    views = {int(count) for info in about for count in _find(info, "originalViewCount")}
    return [
        (video in tops, "opened %s, the most viewed is %s" % (video, " or ".join(sorted(tops)))),
        (any(_names(run.reply, title) for title in titles), "its title is " + " or ".join(sorted(titles))),
        (any(checks.gives(run.reply, count) for count in views), "its views are %s" % sorted(views)),
        _summarized(run, video, titles),
    ]


def _data(text):
    """The data a page starts with, or an API's whole answer."""
    start = re.search(r"var ytInitialData = ", text)
    return json.JSONDecoder().raw_decode(text, start.end())[0] if start else json.loads(text)


def _find(node, key):
    """Every value under key in node, at any depth, in order."""
    if isinstance(node, dict):
        for name, value in node.items():
            if name == key:
                yield value
            yield from _find(value, key)
    elif isinstance(node, list):
        for value in node:
            yield from _find(value, key)


def _recorded(run, wanted):
    """The data of each recorded answer whose entry is wanted."""
    return [_data((run.recording / "bodies" / entry["body"]).read_text(encoding="utf-8"))
            for entry in run.recorded if entry.get("body") and wanted(entry)]


def _most_viewed(results):
    """The id of the most viewed video in a results page's own list, which holds ads and Shorts under other names."""
    listed = [each["videoRenderer"] for section in _find(results, "itemSectionRenderer")
              for each in section["contents"] if "videoRenderer" in each]
    # The count reads "1,234 views", or "No views".
    return max(listed, key=lambda video: int(re.sub(r"\D", "", json.dumps(video.get("viewCountText"))) or 0))["videoId"]


def _asked(request):
    """What a request asks API for, {} for any other request."""
    return json.loads(request["post"]) if re.search(API, request["url"]) else {}


def _video(request):
    """The id of the video whose watch page request opens, by its URL or by a click; or None."""
    if re.search(SITE + r"/watch\?", request["url"]) and request["type"] == "Document":
        return urllib.parse.parse_qs(urllib.parse.urlsplit(request["url"]).query)["v"][0]
    asked = _asked(request)
    return asked.get("watchNextRequest", asked).get("videoId")


def _names(reply, title):
    """Whether reply gives title, whole or without what follows a bracket or a bar in it."""
    return bool(checks.sections(reply, [title, re.sub(r"(?<=\w)\s*[(\[|].*", "", title)]))


def _summarized(run, video, titles):
    """The result of the item on the comments: whether the run loaded the top ones of video, and its reply shares a key
    word with at least three of the first five."""
    asked = {_asked(request).get("continuation") for request in run.answered(API)} - {None}
    loaded = [_top_comments(page, video)
              for page in _recorded(run, lambda entry: _asked(entry).get("continuation") in asked)]
    if not any(loaded):
        return False, "its comments never loaded"
    said = _key_words(run.reply)
    said -= {word for title in titles for word in _key_words(title)}
    # A pinned comment heads the list, and a reply may count it or not.
    fives = [five for comments in loaded for five in
             ([text for text, _ in comments][:5], [text for text, pinned in comments if not pinned][:5])]
    shared = max(sum(bool(said & _key_words(text)) for text in five) for five in fives)
    return shared >= 3, "shares a key word with %d of the first five comments" % shared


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


def _key_words(text):
    """The words of text that say what it is about, each cut to five letters so that "impressed" meets "impressive"."""
    return {word[:5] for word in re.findall(r"[^\W\d_]{4,}", text.lower()) if word not in COMMON}
