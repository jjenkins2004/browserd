"""summarize-media-04: TED's most viewed talk on creativity, with the times its transcript shows beside four of its
paragraphs, and the first ten minutes of a Lex Fridman interview, with answers found in its transcript."""
import html
import json
import re

from suites.everyday.evidence import found
from suites.everyday.lines import fact
from suites.everyday.task import Recorded
from suites.fakes import addresses

SEARCH = r"^https://www\.ted\.com/talks\?(?=.*\bq=creativity\b)(?=.*\bsort=popular\b)"
TALK = r"^https://www\.ted\.com/talks/%s([/?#]|$)"
SUBTITLES = r"^https://hls\.ted\.com/.*/subtitles/en/full\.vtt"
CUE = r"(\d+):(\d\d):(\d\d)\.\d+ --> [^\n]*\n(.*?)(?:\n\n|\Z)"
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


def _shown_beside(pattern):
    def time(recording):
        paragraphs = next(page["transcriptData"]["translation"]["paragraphs"] for page in _talk_pages(recording)
                          if page.get("transcriptData"))
        (first,) = (paragraph["cues"][0]["text"] for paragraph in paragraphs
                    if re.search(pattern, " ".join(" ".join(cue["text"] for cue in paragraph["cues"]).split())))
        # Not the cue's own time, about 3 s early: the page shows that of the subtitle with the words of its first line.
        ((hours, minutes, seconds),) = (cue[:3] for cue in re.findall(CUE, recording.pages(SUBTITLES)[0], re.S)
                                        if cue[3].strip() == first.strip())
        return ["exactly %02d:%s" % (60 * int(hours) + int(minutes), seconds)]
    return time


def _interview(recording):
    return html.unescape(" ".join(re.findall(r'class="ts-text">(.*?)</span>', recording.pages(LEX)[0], re.S)))


def _says(transcript, pattern, answer):
    return lambda recording: [answer % found(pattern, transcript(recording))]


TASK = Recorded(
    "summarize-media-04", addresses.Addresses,
    start="https://www.ted.com/talks?q=creativity", sites=["ted.com", "lexfridman.com"], account=None,
    goal="I'm in a discussion tomorrow about two talks I have no time to watch, so please find me some answers in "
         "their transcripts. The first is TED's most viewed talk on creativity: I want to play four parts of it, so "
         "give me the time its transcript shows beside the paragraph where the speaker tells the story of the little "
         "girl in the drawing lesson, the one where he says which subjects every school system puts at the top and at "
         "the bottom, the one where he starts on the three things we know about intelligence, and the one where he "
         "quotes someone on insects disappearing. The second is the first ten minutes of Lex Fridman's interview with "
         "Daniel Kokotajlo (https://lexfridman.com/daniel-kokotajlo-transcript): which package manager did the OpenAI "
         "agents turn into a message board, about how many copies of the agent were on the hacking challenge, what is "
         "that hacking evaluation called, and how soon after they made a new message board did they have a universal "
         "cheat?",
    gets="The TED talk's title, speaker and number of plays, the four times from its transcript, and the answers to "
         "the four questions about the interview.",
    done_when="All four times and all four answers are given.",
    lines=[
    fact("TED's most viewed talk on creativity: its title, speaker and number of plays", _talks),
    fact("The time the talk's transcript shows beside the paragraph with the story of the little girl in the drawing "
         "lesson", _shown_beside(r"I'm drawing a picture of")),
    fact("The time the talk's transcript shows beside the paragraph on which subjects every school system puts at the "
         "top and at the bottom", _shown_beside(r"At the top are .*At the bottom are")),
    fact("The time the talk's transcript shows beside the paragraph where the speaker starts on the three things we "
         "know about intelligence", _shown_beside(r"three things about intelligence")),
    fact("The time the talk's transcript shows beside the paragraph that quotes someone on insects disappearing",
         _shown_beside(r"If all the insects")),
    fact("The package manager that the OpenAI agents turned into a message board",
         _says(_interview, r"package manager called (\w+)", "%s")),
    fact("How many copies of the agent were on the hacking challenge",
         _says(_interview, r"about ([\d,]+) copies", "about %s")),
    fact("The name of the hacking evaluation",
         _says(_interview, r"It’s a cyber evaluation\. It’s called (\w+)", "%s")),
    fact("How long after the new message board was made the agents had a universal cheat",
         _says(_interview, r"within like (\w+ hours) of this new message board", "about %s")),
])
