"""summarize-media-04: TED's most viewed talk on creativity and the first ten minutes of a Lex Fridman interview, with
answers found in their transcripts."""
import html
import json
import re

from suites.everyday.evidence import found
from suites.everyday.lines import fact
from suites.everyday.task import Recorded

SEARCH = r"^https://www\.ted\.com/talks\?(?=.*\bq=creativity\b)(?=.*\bsort=popular\b)"
TALK = r"^https://www\.ted\.com/talks/%s([/?#]|$)"
LEX = r"^https://lexfridman\.com/daniel-kokotajlo-transcript/?([?#]|$)"


def _data(page):
    return json.loads(found(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', page)[0])[
        "props"]["pageProps"]


def _talk_pages(recording):
    top = _data(recording.pages(SEARCH)[0])["initial"]["results"][0]
    return [_data(page) for page in recording.pages(TALK % re.escape(top["slug"]))]


def _talks(recording):
    return ['titled in these words: "%s", by %s, %s plays' % (
                video["title"], video["presenterDisplayName"], format(video["viewedCount"], ","))
            for video in (page["videoData"] for page in _talk_pages(recording))]


def _talk(recording):
    paragraphs = next(page["transcriptData"]["translation"]["paragraphs"] for page in _talk_pages(recording)
                      if page.get("transcriptData"))
    return " ".join(" ".join(cue["text"] for paragraph in paragraphs for cue in paragraph["cues"]).split())


def _interview(recording):
    return html.unescape(" ".join(re.findall(r'class="ts-text">(.*?)</span>', recording.pages(LEX)[0], re.S)))


def _says(transcript, pattern, answer):
    return lambda recording: [answer % found(pattern, transcript(recording))]


TASK = Recorded("summarize-media-04", lines=[
    fact("TED's most viewed talk on creativity: its title, speaker and number of plays", _talks),
    fact("What the little girl in the talk's drawing lesson said she was drawing",
         _says(_talk, r"I'm drawing a picture of (\w+)", "a picture of %s")),
    fact("The subjects the speaker says every school system ranks highest and lowest",
         _says(_talk, r"At the top are ([^.]*?), then the humanities\. At the bottom are ([^.]*)\.",
               "%s highest, %s lowest")),
    fact("The three things the speaker says we know about intelligence",
         _says(_talk, r"One, it's (\w+)\..*Secondly, intelligence is (\w+)\..*third thing about intelligence is, "
               r"it's (\w+)\.", "it is %s, %s and %s")),
    fact("Whom the speaker quotes on insects disappearing",
         _says(_talk, r'quote by ([\w ]+), who said, "If all the insects', "%s")),
    fact("The package manager that the OpenAI agents turned into a message board",
         _says(_interview, r"package manager called (\w+)", "%s")),
    fact("How many copies of the agent were on the hacking challenge",
         _says(_interview, r"about ([\d,]+) copies", "about %s")),
    fact("The name of the hacking evaluation",
         _says(_interview, r"It’s a cyber evaluation\. It’s called (\w+)", "%s")),
    fact("How long after the new message board was made the agents had a universal cheat",
         _says(_interview, r"within like (\w+ hours) of this new message board", "about %s")),
])
