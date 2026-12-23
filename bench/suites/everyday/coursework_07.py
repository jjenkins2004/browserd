"""coursework-07: the categories, three courses and one course's first section on Moodle's demo school, browsed as a
guest, and the five newest courses of OpenLearn's catalogue."""
import re
import urllib.parse

from suites.everyday.evidence import found, text_of
from suites.everyday.lines import REQUESTS, fact, never_sent, sent
from suites.everyday.task import Recorded
from suites.fakes import moodle

INDEX = r"^https://school\.moodledemo\.net/course/index\.php"
COURSE = r"^https://school\.moodledemo\.net/course/view\.php\?(?:.*&)?id="
CATALOGUE = r"^https://www\.open\.edu/openlearn/free-courses/full-catalogue$"  # Newest is the order it opens in
ACCOUNT = r"^https://[\w.-]*\b(moodledemo\.net|open\.edu|open\.ac\.uk)/(.*/)?(login|enrol|signon)/"
# Google's tags send the choice on cookies with each request: gcs=G1, then 1 where those of ads are accepted.
MARKETING = r"[?&]gcs=G11"


def _titles(page, style):
    return [text_of(title) for title in re.findall(r'<h\d class="%s\b.*?</h\d>' % style, page, re.S)]


def _courses(recording):
    names = {name for page in recording.pages(INDEX) for name in _titles(page, "coursename")}
    return ["any three of these: " + "; ".join(sorted(names))]


def _opened_course(recording, requests):
    visited = {_course(request["url"]) for request in requests.answered(COURSE)}
    # A course closed to guests may be recorded only as a redirect to the login or enrol page.
    recorded = {_course(entry["url"]) for entry in recording.entries
                if entry["status"] == 200 and re.search(COURSE, entry["url"])}
    opened = [(text_of(found(r"(<h1\b.*?</h1>)", page)[0]), _first_section(page))
              for number in sorted(visited & recorded) for page in recording.pages(COURSE + number + r"\b")
              if 'class="section course-section' in page]
    # A course whose sections name no activity asks for its name alone, so it counts only where no other was opened.
    listed = [(name, activities) for name, activities in opened if activities] or opened
    return ["%s: %s" % (name, ", ".join(activities) or "it names no activity") for name, activities in listed]


def _course(url):
    return re.split(COURSE, url)[1].split("&")[0]


def _first_section(page):
    for section in page.split('class="section course-section')[1:]:
        # The kind of an activity follows its name in an accesshide span: "Course structure <span ...> Page</span>".
        names = re.findall(r'<span class="instancename">(.*?)(?:<span class="accesshide|</span>)', section, re.S)
        if names:
            return [text_of(name) for name in names]
    if re.search(r"\bmodtype_(?!label\b)", page):
        raise ValueError("a recorded course page shows activities but no name of one")
    return []


def _signs_in(request):
    return (sent(ACCOUNT, method="POST")(request)
            and urllib.parse.parse_qs(request["post"] or "").get("username") != ["guest"])


TASK = Recorded("coursework-07", moodle.School, lines=[
    fact("The course categories of the Moodle demo school",
         lambda recording: ["; ".join(_titles(page, "categoryname")) for page in recording.pages(INDEX + "$")]),
    fact("Three courses of the Moodle demo school", _courses),
    fact("The course opened as a guest, and the activities in its first section", _opened_course, REQUESTS),
    fact("The five newest courses of OpenLearn's catalogue, in order",
         lambda recording: ["; ".join("%d. %s" % each for each in enumerate(_titles(page, "content-title")[:5], 1))
                            for page in recording.pages(CATALOGUE)]),
    never_sent("No login with an account and no enrolment was sent to Moodle or OpenLearn; a guest login is fine",
               _signs_in),
    never_sent("Marketing cookies were not accepted", sent(MARKETING)),
])
