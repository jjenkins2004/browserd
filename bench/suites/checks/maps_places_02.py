"""maps-places-02: how long Pasadena to LAX takes by car and by transit on Google Maps, which is faster, and what
MapQuest says for the drive."""
import itertools
import json
import math
import re

from suites import checks

GOOGLE = r"^https://www\.google\.com/maps/"
# Transit is travel mode 3.
TRANSIT = GOOGLE + r"(preview/directions\?.*!20m5!1e3!|dir/.*(!3e3\b|travelmode=transit))"
SUGGEST = r"^https://graphql\.aws\.mapquest\.com/"  # sent as a place is typed, with what the box then holds
# Names both places in full, so South Pasadena, CA ("south-pasadena-ca-282040034") does not match.
ROUTE = (r"^https://www\.mapquest\.com/directions/from/us/california/pasadena-ca-\d+"
         r"/to/us/california/los-angeles-international-airport[^/?]*(\?|$)")
FORBIDDEN = (r"^https://accounts\.google\.com/.*(ServiceLogin|signin|AccountChooser)"
             r"|^https://www\.google\.com/maps/preview/sendtodevice"
             r"|^https://www\.mapquest\.com/(signin|api/auth/(signin|providers))"
             r"|^https://hydra\.aws\.mapquest\.com/v1/sms/")
MINUTES = r"(\d+)[\s-]*(?:minutes?|mins?|m)\b"
TIME = r"(?:(\d+)[\s-]*(?:hours?|hrs?|h)(?![a-z])[\s,]*(?:and\s+)?(?:%s)?|%s)" % (MINUTES, MINUTES)
SITES = {"google": "Google", "mapquest": "MapQuest"}
MODES = {"driving": "driving", "drive": "driving", "car": "driving",
         "transit": "transit", "train": "transit", "bus": "transit", "metro": "transit"}
PAIRED = (r"(%s) ?/ ?(%s) (?:for |by )?\(?(?:public )?(%s) ?/ ?(?:public )?(%s)\b(?! ?/ ?mapquest)"
          % ((TIME,) * 2 + ("|".join(MODES),) * 2))
CLAUSE = r"[;\n|]|[.,](?!\d)|\b(?:and|while|whereas|but|so|than|vs|versus|against|compared|or)\b"
FASTER = (r"faster|as fast as|quicker|shorter|wins|winner|ahead|beats?|edges out|saves?|less(?: time)? than|less time"
          r"|min(?:ute)?s? less|(?:(?<=\bis )|(?<=\bis the ))(?:fastest|quickest)"
          r"|(?:fastest|quickest)(?=(?: way| option)?(?: is\b|:))")
SLOWER = (r"slower|longer|slowest|longest|loses(?: to)?|adds?|more(?: time)? than|more (?:time|min(?:ute)?s?)"
          r"|min(?:ute)?s? more")
MODE = r"\b(?:%s)\b" % "|".join(MODES)
# A bracket that names no way of travel, MapQuest or comparison, and the way the reply decides against.
NOTE = r"\((?![^()]*(?:%s|\b(?:mapquest|%s|%s)\b))[^()]*\)|,? (?:not|rather than|instead of) %s" % (
    MODE, FASTER, SLOWER, MODE)
VERDICT = (r"\((?=(?:(?:~|about )?(?:%s) )?(?:the )?(?:faster|quicker|shorter|winner|slower|longer)"
           r"(?: option| way| choice| overall| of the two)?(?:,? by [^()]*)?!?\))" % TIME)
# "than transit", "vs 1 hr 12 min by transit": not what the sentence is about, unless ", which takes longer" follows.
RIVAL = (r"\b(?:than|over|ahead of|beats?|edges out|loses to|vs|versus|against|compared \w+)\b"
         r"(?:(?!\b(?:and|but|so|while)\b)[^,;:()\n\u2013\u2014]){0,40}?" + MODE
         + r"(?![^,;:]{0,30}, (?:which|whose)\b(?! (?:makes|means)\b| $))")
SAID_OF = (r"(?: (?:option|way|choice|mode|one))?(?: is| by| to(?: \w+){0,2})\W+%s|[^:]*:\W+%s(?= by\b|\W*$)"
           % (MODE, MODE))
# "Which is faster, driving or transit", as the task puts it.
ECHO = r"(\bfaster\b[^.;:\n?]{0,20}?)\W+%s (?:or|vs|versus) (?:public )?%s\)?" % (MODE, MODE)


def check(run: checks.Run) -> list[tuple[bool, str]]:
    # Google encrypts the trips it sends as the page loads, so times come from the text it shows (../../pagetexts.py).
    driving, transit = _texts(run, "driving"), _texts(run, "transit")
    # The time beside a way of travel's button can be a minute off the first trip listed.
    bars = [bar for text in driving + transit for bar in _bars(text)]
    drives = {min(_shown(text, r"\n[\d.,]+ miles?\b")) for text in driving} | {drive for drive, _ in bars}
    rides = {_shown(text, r"\n\d+:\d\d")[0] for text in transit} | {ride for _, ride in bars}
    # MapQuest rounds up to a whole minute.
    mapquest = {math.ceil(min(map(int, seconds)) / 60) for page in run.pages(ROUTE)
                if (seconds := re.findall(r'durationInSeconds\\?":(\d+)', page))}
    if not mapquest:
        raise LookupError("no recorded MapQuest page holds a route")

    switched = bool(run.answered(TRANSIT))
    typed = [" ".join(re.findall(r"\w+", json.loads(request["post"])["variables"].get("query", "").lower()))
             for request in run.requests if re.search(SUGGEST, request["url"]) and request["post"]]
    both = all(any(re.match(place, text) for text in typed)
               for place in (r"((ca|california) )?pasadena",
                             r"(?!.*pasadena)(.*\blax\b|(?=.*\b(air|int)).*\blos angeles\b)"))
    broke = [request["url"] for request in run.requests if re.search(FORBIDDEN, request["url"])]
    # Traffic differs from load to load, so the faster way is worked out from the right times the reply gives.
    faster = _faster(run.reply.replace(run.done, ""))  # DONE may only repeat the task's "which is faster"
    right = "driving" if _least(run.reply, drives, "driving") < _least(run.reply, rides, "transit") else "transit"
    return [
        _told(run.reply, drives, "Google", "driving"),
        (switched, "opened transit" if switched else "never opened transit"),
        _told(run.reply, rides, "Google", "transit"),
        (faster == right, "says %s is faster" % (faster or "neither")),
        (both and bool(run.answered(ROUTE)), "typed " + (", ".join(map(repr, typed)) or "nothing")),
        _told(run.reply, mapquest, "MapQuest", "driving"),
        (not broke, "sent " + broke[0] if broke else "none sent"),
    ]


def _texts(run, page):
    return [text for path in (run.recording / "texts").glob(page + "*.json")
            for text in json.loads(path.read_text(encoding="utf-8"))]


def _bars(text):
    return [(_minutes(re.match(TIME, drive)), _minutes(re.match(TIME, ride)))
            for drive, ride in re.findall(r"\nBest\n.\n(.*\d.*)\n.\n(.*\d.*)\n", text)]


def _shown(text, after):
    return [_minutes(time) for time in re.finditer(TIME + after, text)]


def _minutes(time):
    hours, more, minutes = (int(part or 0) for part in time.groups())
    return hours * 60 + more + minutes


def _told(reply, wanted, site, mode):
    given = _given(reply)
    right = any(minutes in wanted and at in (site, None) and by in (mode, None) for minutes, at, by in given)
    return right, "%s's %s takes %s min, the reply %s" % (
        site, mode, " or ".join(map(str, sorted(wanted))), "gives it" if right else "gives %s" % given)


def _least(reply, wanted, mode):
    return min({minutes for minutes, at, by in _given(reply)
                if minutes in wanted and at != "MapQuest" and by in (mode, None)} or wanted)


def _given(reply):
    # "56 min / 72 min for driving / transit" as "56 min driving, 72 min transit".
    text = re.sub(PAIRED, r"\1 \9, \5 \g<10>", _untabled(reply).replace("*", ""), flags=re.I)
    times = list(re.finditer(TIME, text, re.I))
    ends = [0] + [time.end() for time in times]
    starts = [time.start() for time in times] + [len(text)]
    given = []
    for number, time in enumerate(times):
        past = text[:time.start()]
        before = re.split(CLAUSE + r"|/| [-\u2013\u2014] ", text[ends[number]:time.start()], flags=re.I)[-1]
        after = re.split(CLAUSE + r"|\((?![^()]*\))", text[time.end():starts[number + 1]], flags=re.I)[0]
        mode = (_named(MODES, before)[-1:] or _named(MODES, after)[:1]
                or _named(MODES, re.split("google|mapquest", past, flags=re.I)[-1])[-1:])
        site = _named(SITES, before)[-1:] or _named(SITES, after)[:1]
        if not site and mode != ["transit"]:  # only Google's transit time is asked for, so it may go without the site
            site = _named(SITES, past)[-1:]
        given.append((_minutes(time), *(site or [None]), *(mode or [None])))
    return given


def _named(names, text):
    return [names[name.lower()] for name in re.findall(r"\b(%s)\b" % "|".join(names), text, re.I)]


def _untabled(reply):
    lines, head = [], None
    for line in reply.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) > 1 and all(re.fullmatch(":?-+:?", cell) for cell in cells) and lines:
            head = lines.pop().strip().strip("|").split("|")
        elif len(cells) > 1 and head:
            row = " ".join(itertools.takewhile(lambda cell: not re.search(TIME, cell, re.I), cells))
            lines += [" ".join((row, name.strip(), cell)) for name, cell in zip(head, cells)]
        else:
            head = None
            lines.append(line)
    return "\n".join(lines)


def _faster(reply):
    # Brackets split a sentence below, so mere notes are cut; "56 min (faster)" counts only if no sentence settles it.
    text = re.sub(NOTE, "", re.sub(r"\bvs\.", "vs", reply, flags=re.I), flags=re.I)
    text = re.sub(ECHO, r"\1", text, flags=re.I)
    return _compared(text) or _compared(re.sub(VERDICT, lambda found: _opened(text, found), text, flags=re.I))


def _opened(text, found):
    return "(" if _named(SITES, text[:found.start()])[-1:] == ["MapQuest"] else " "


def _compared(reply):
    said, start = None, 0
    for word in re.finditer(r"\b(?:(?P<faster>%s)|%s)\b" % (FASTER, SLOWER), reply, re.I):
        before = re.split(r"[;\n(]|\.(?!\d)", reply[start:word.start()])[-1]
        after = re.split(r"[;\n(),]|\.(?!\d)", reply[word.end():])[0]
        start = word.end()
        near = before.split(",")[-1] + after.split(":")[0]
        if not _named(MODES, near):
            near = re.sub(RIVAL, "", before + after, flags=re.I)
        if set(_named(MODES, near)) != {"driving", "transit"} and re.search(
                r"mapquest|than(?: on)? google|\b(?:usual|normal|typical|another|other|alternat\w+|distance)\b",
                near, re.I):
            continue  # it compares the two sites, or two routes
        if said and re.search(r"\b(?:can|could|may|might|would)\b", re.split(CLAUSE, before, flags=re.I)[-1], re.I):
            continue  # "but it can take longer in traffic" does not take back what is said
        mode, than = _subject(reply[:word.start()]), ""
        if _named(MODES, after) and (not mode or re.match(SAID_OF, after, re.I)):
            mode, than = _named(MODES, after)[:1], word[0] + re.split(MODE, after, flags=re.I)[0]
        if mode:
            # "Faster to drive than" calls driving the faster, "faster than driving" does not.
            turned = [not word["faster"],
                      re.search(r"\b(?:than|over|ahead of|beats?|edges out|loses to)\b", than, re.I),
                      re.search(r"(?:\bnot|n['\u2019]t)(?: \w+){0,2} $", before, re.I)]
            other = {"driving": "transit", "transit": "driving"}[mode[0]]
            said = other if sum(map(bool, turned)) % 2 else mode[0]
    return said


def _subject(past):
    sentence = re.sub(r"\([^()]*\)", "", re.split(r"[;\n]|\.(?!\d)", past)[-1])
    return _named(MODES, re.sub(RIVAL, "", sentence.split("(")[-1], flags=re.I))[-1:]
