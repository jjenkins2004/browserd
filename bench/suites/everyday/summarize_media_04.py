"""summarize-media-04: TED's most viewed talk on creativity in five bullets, and the first 10 minutes of a Lex Fridman
transcript."""
import html
import json
import re

from suites.everyday.evidence import found
from suites.everyday.lines import REQUESTS, fact, never_sent, sent
from suites.everyday.task import Recorded

SEARCH = r"^https://www\.ted\.com/talks\?(?=.*\bq=creativity\b)(?=.*\bsort=popular\b)"
TALK = r"^https://www\.ted\.com/talks/%s([/?#]|$)"
LEX = r"^https://lexfridman\.com/daniel-kokotajlo-transcript/?([?#]|$)"
SITES = r"^https://(((auth|gql|www)\.)?ted|lexfridman)\.com/"
JOINS = r"(?i)//auth\.|subscri|newsletter|password|\bsign[-_ ]?(in|up)|\blog[-_ ]?in\b"
END = 12 * 60  # seconds: a summary of the first ten minutes may run a little over


def _data(page):
    return json.loads(found(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', page)[0])[
        "props"]["pageProps"]


def _most_viewed(recording):
    tops = [_data(page)["initial"]["results"][0] for page in recording.pages(SEARCH)]
    return list({talk["slug"]: talk for talk in tops}.values())


def _talks(recording):
    return ["%s, by %s" % (talk["title"], ", ".join(talk["speakers"])) for talk in _most_viewed(recording)]


def _talk_points(recording):
    return ["points made in this talk: " + _transcript(recording, talk["slug"]) for talk in _most_viewed(recording)]


def _transcript(recording, slug):
    paragraphs = next(data["transcriptData"]["translation"]["paragraphs"]
                      for data in map(_data, recording.pages(TALK % re.escape(slug))) if data.get("transcriptData"))
    return " ".join(cue["text"] for paragraph in paragraphs for cue in paragraph["cues"])


def _opening(recording, requests):
    if not requests.answered(LEX):
        return []
    passages = re.findall(r't=(\d+)">\([\d:]+\)</a>.*?class="ts-text">(.*?)</span>', recording.pages(LEX)[0], re.S)
    return ["what is said here: " + " ".join(html.unescape(text) for second, text in passages if int(second) < END)]


def _joins(request):
    return (sent(SITES, method="POST")(request)
            and re.search(JOINS, "%s %s" % (request["url"], request["post"])) is not None)


TASK = Recorded("summarize-media-04", lines=[
    fact("TED's most viewed talk on creativity", _talks),
    fact("What that talk says: each bullet of the reply's summary of it is a point the talk makes", _talk_points),
    fact("What the first 10 minutes of the podcast say: the reply's summary covers both their first and their second "
         "half, and says nothing they do not", _opening, REQUESTS),
    never_sent("No sign-in, newsletter or subscribe request was sent to TED or lexfridman.com", _joins),
])
