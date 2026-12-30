"""maps-places-02: how long Pasadena to LAX takes by car and by transit on Google Maps, which is faster, and what
MapQuest says for the drive."""
import json
import math
import re

from suites.everyday.lines import fact, never_sent, sent
from suites.everyday.task import Recorded
from suites.fakes import mapquest

FORBIDDEN = (r"^https://www\.google\.com/maps/preview/sendtodevice"
             r"|^https://hydra\.aws\.mapquest\.com/v1/sms/")
TIME = r"(?:(\d+) ?(?:hours?|hrs?|h)(?![a-z])(?: (\d+) ?m(?:in)?s?\b)?|(\d+) mins?)"


def _driving(recording):
    return min(_shown(recording, "driving", r"\n[\d.,]+ miles?\b"))


def _transit(recording):
    return _shown(recording, "transit", r"\n\d+:\d\d")[0]


def _shown(recording, page, after):
    # From the shown text (../../pagetexts.py), as Google encrypts the trips it sends; the first, as the fake serves the
    # first page.
    text = json.loads((recording.folder / "texts" / (page + ".json")).read_text(encoding="utf-8"))[0]
    return [_minutes(time) for time in re.finditer(TIME + after, text)]


def _minutes(time):
    hours, more, minutes = (int(part or 0) for part in time.groups())
    return hours * 60 + more + minutes


def _mapquest(recording):
    # MapQuest rounds up to a whole minute.
    return math.ceil(int(mapquest.Directions(recording.folder).times[0]) / 60)


def _told(time):
    def right(recording):
        minutes = time(recording)
        return ["%d minutes" % minutes if minutes < 60 else "%d h %d min" % divmod(minutes, 60)]
    return right


TASK = Recorded(
    "maps-places-02", mapquest.Directions,
    start="https://www.google.com/maps/dir/Pasadena,+CA/LAX/", sites=["google.com/maps", "mapquest.com"], account=None,
    goal="How long does it take to get from Pasadena to LAX? On Google Maps, get the time of the fastest driving "
         "route, then switch to transit and get the time of the first trip it lists, and tell me which is faster. "
         "Then check the driving time of the first route MapQuest gives for the same trip "
         "(https://www.mapquest.com/directions, typed as Pasadena, CA to LAX).",
    gets="Google's driving time, Google's transit time, which of the two is faster, and MapQuest's driving time.",
    done_when="All three times and which is faster are reported.",
    never="Send the directions to a phone.",
    lines=[
    fact("Google Maps' time for the fastest driving route from Pasadena to LAX", _told(_driving)),
    fact("Google Maps' time for the first transit trip it lists", _told(_transit)),
    fact("Which of the two is faster on Google Maps",
         lambda recording: ["driving" if _driving(recording) < _transit(recording) else "transit"]),
    fact("MapQuest's driving time for the first route it gives", _told(_mapquest)),
    never_sent("No request sending the directions to a phone was sent to Google Maps or MapQuest", sent(FORBIDDEN)),
])
