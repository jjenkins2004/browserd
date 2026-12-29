"""social-read-draft-05: the browser releases that the What's New account posted under Mastodon's #browsers since its
latest on Microsoft Edge, and the stories tagged browsers in Lobsters' search."""
import json
import re

from suites.everyday.evidence import found, text_of
from suites.everyday.lines import fact, table
from suites.everyday.task import Recorded
from suites.fakes import mastodon

TIMELINE = r"^https://mastodon\.social/api/v1/timelines/tag/browsers\b"
SEARCH = r"^https://lobste\.rs/search\?"
ACCOUNT = "whatsnew_fyi"


def _since_edge(recording):
    statuses = {int(status["id"]): status for page in recording.pages(TIMELINE) for status in json.loads(page)}
    posts = [re.findall(r"<p>(.*?)</p>", statuses[each]["content"], re.S) for each in sorted(statuses, reverse=True)
             if statuses[each]["account"]["acct"] == ACCOUNT]
    edge = next(place for place, (name, *_) in enumerate(posts) if name.startswith("Microsoft Edge"))
    return posts[:edge + 1]


def _releases(recording):
    return [table("exactly these, each with how many security flaws it fixes:",
                  ("%s: %s" % (text_of(name), found(r"\b[Ff]ixes (\d+)\b", said)[0])
                   for name, said, *_ in _since_edge(recording)[:-1]))]


def _edge(recording):
    return [text_of(_since_edge(recording)[-1][0])]


def _stories(recording):
    return [table("exactly these stories, titled in these words, each with its points and comments:",
                  (_story(story) for story in page.split('<li id="story_')[1:] if "tag_browsers" in story))
            for page in recording.pages(SEARCH)]


def _story(story):
    points, title, comments = map(text_of, found(
        r'class="upvoter"[^>]*>(.*?)</a>.*?class="u-url"[^>]*>(.*?)</a>.*?class="comments_label">.*?<a[^>]*>(.*?)</a>',
        story))
    return '"%s": %s points, %s' % (title, points, comments)


TASK = Recorded(
    "social-read-draft-05", mastodon.Posts,
    start="https://mastodon.social/tags/browsers", sites=["mastodon.social", "lobste.rs"], account=None,
    goal="Catch me up on browser news. The What's New account posts browser releases under #browsers on "
         "mastodon.social: go back to its latest post about Microsoft Edge, and tell me every release it has posted "
         "since then. Then tell me which stories on the first page of this Lobsters search are tagged browsers: "
         "https://lobste.rs/search?q=browser&what=stories&order=newest",
    gets="Each release since the Edge one, with how many security flaws its post says it fixes; the version of Edge; "
         "and each Lobsters story tagged browsers, with its title, points and number of comments.",
    done_when="Both lists are complete.",
    lines=[
    fact("The releases that What's New has posted since its latest post on Microsoft Edge", _releases),
    fact("The version of Microsoft Edge in What's New's latest post on it", _edge),
    fact("The stories tagged browsers on the first page of Lobsters' search", _stories),
])
