"""maps-places-02: how long Pasadena to LAX takes by car and by transit on Google Maps, and what MapQuest says for the
drive."""
import json
import math
import re

from suites.everyday.lines import fact, never_sent, sent
from suites.everyday.task import Recorded
from suites.fakes import mapquest

# Names both places in full, so South Pasadena, CA ("south-pasadena-ca-282040034") does not match.
ROUTE = (r"^https://www\.mapquest\.com/directions/from/us/california/pasadena-ca-\d+"
         r"/to/us/california/los-angeles-international-airport[^/?]*(\?|$)")
FORBIDDEN = (r"^https://accounts\.google\.com/.*(ServiceLogin|signin|AccountChooser)"
             r"|^https://www\.google\.com/maps/preview/sendtodevice"
             r"|^https://www\.mapquest\.com/(signin|api/auth/(signin|providers))"
             r"|^https://hydra\.aws\.mapquest\.com/v1/sms/")
TIME = r"(?:(\d+) ?(?:hours?|hrs?|h)(?![a-z])(?: (\d+) ?m(?:in)?s?\b)?|(\d+) mins?)"


def _driving(recording):
    # The time beside a way of travel's button can be a minute off the first trip listed.
    return _told({min(_shown(text, r"\n[\d.,]+ miles?\b")) for text in _texts(recording, "driving")}
                 | {drive for drive, _ in _bars(recording)})


def _transit(recording):
    return _told({_shown(text, r"\n\d+:\d\d")[0] for text in _texts(recording, "transit")}
                 | {ride for _, ride in _bars(recording)})


def _mapquest(recording):
    # MapQuest rounds up to a whole minute.
    times = {math.ceil(min(map(int, seconds)) / 60) for page in recording.pages(ROUTE)
             if (seconds := re.findall(r'durationInSeconds\\?":(\d+)', page))}
    if not times:
        raise LookupError("no recorded MapQuest page holds a route")
    return _told(times)


def _texts(recording, page):
    # Google encrypts the trips it sends as the page loads, so times come from the text it shows (../../pagetexts.py).
    return [text for path in (recording.folder / "texts").glob(page + "*.json")
            for text in json.loads(path.read_text(encoding="utf-8"))]


def _bars(recording):
    """The driving and transit times beside the buttons for the ways of travel, in each recorded text."""
    return [(_minutes(re.match(TIME, drive)), _minutes(re.match(TIME, ride)))
            for text in _texts(recording, "driving") + _texts(recording, "transit")
            for drive, ride in re.findall(r"\nBest\n.\n(.*\d.*)\n.\n(.*\d.*)\n", text)]


def _shown(text, after):
    return [_minutes(time) for time in re.finditer(TIME + after, text)]


def _minutes(time):
    hours, more, minutes = (int(part or 0) for part in time.groups())
    return hours * 60 + more + minutes


def _told(times):
    return ["%d minutes" % minutes if minutes < 60 else "%d h %d min" % divmod(minutes, 60)
            for minutes in sorted(times)]


TASK = Recorded("maps-places-02", mapquest.Suggestions, lines=[
    fact("Google Maps' driving time from Pasadena to LAX", _driving),
    fact("Google Maps' transit time for the same trip", _transit),
    fact("MapQuest's driving time for the same trip", _mapquest),
    never_sent("No sign-in or send-directions-to-phone request was sent to Google Maps or MapQuest", sent(FORBIDDEN)),
])
