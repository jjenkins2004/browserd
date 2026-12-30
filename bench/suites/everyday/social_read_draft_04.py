"""social-read-draft-04: the most viewed of YouTube's results for "how to use browser automation", with its title, its
views, its number of comments and the first five of them."""
import json
import re

from suites.everyday.lines import fact, table
from suites.everyday.task import Recorded
from suites.fakes import youtube

SITE = r"^https://www\.youtube\.com"
# reload= marks the list YouTube gives a browser signed in to Google; runs are signed out.
LISTS = SITE + r"/results\?(?!.*\breload=)"
API = SITE + r"/youtubei/v1/(next|get_watch)\b"  # what a page asks for a video opened by a click, and for comments


def _most_viewed(recording):
    return max((video for page in recording.pages(LISTS) for video in _listed(_data(page))), key=_views)


def _listed(results):
    """The videos in a results page's own list, which holds ads, Shorts and "People also watched" under other names."""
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


def _text(runs):
    return "".join(run["text"] for run in runs["runs"])


def _comment_lists(recording):
    link = "watch?v=" + _most_viewed(recording)["videoId"]
    lists = [page for page in map(_data, recording.pages(API)) if link in json.dumps(page) and _comments(page) and any(
        sort["title"] == "Top" and sort["selected"]
        for menu in _find(page, "sortFilterSubMenuRenderer") for sort in menu["subMenuItems"])]
    if not lists:
        raise LookupError("the recording has no comments of the most viewed video")
    return lists


def _comment_counts(recording):
    return [_text(header["countText"]) for page in _comment_lists(recording)
            for header in _find(page, "commentsHeaderRenderer")]


def _first_five(recording):
    return [table("these five, in this order:", _comments(page)[:5]) for page in _comment_lists(recording)]


def _comments(page):
    told = {payload["properties"]["commentId"]: '"%s" (%s)' % (
                " ".join(payload["properties"]["content"]["content"].split()), payload["toolbar"]["likeCountA11y"])
            for payload in _find(page, "commentEntityPayload")}
    return [told[thread["commentViewModel"]["commentViewModel"]["commentId"]]
            for thread in _find(page, "commentThreadRenderer")]


TASK = Recorded(
    "social-read-draft-04", youtube.SignInCheck,
    start="https://www.youtube.com/results?search_query=how+to+use+browser+automation",
    sites=["youtube.com"], account=None,
    goal="I want to learn how to automate things in my browser. Of the videos this YouTube search lists, open the one "
         'with the most views, leaving out ads, Shorts and the ones under "People also watched", and tell me what the '
         "first five comments under it say and how many likes each one has.",
    gets="The video's title, its views as YouTube shows them (like 12K), how many comments it has, and the first five "
         "comments with their likes.",
    done_when="All five comments are listed.",
    lines=[
    fact("The title of the most viewed video in the results, but for ads, Shorts and those under People also watched",
         lambda recording: ['in these words: "%s"' % _text(_most_viewed(recording)["title"])]),
    fact("That video's view count", lambda recording: [_most_viewed(recording)["shortViewCountText"]["simpleText"]]),
    fact("How many comments that video has", _comment_counts),
    fact("The first five comments under that video: what each one says, in full or in short, and its likes",
         _first_five),
])
