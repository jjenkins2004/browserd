"""coursework-07: the categories of Moodle's demo school, the courses in Our Community, the activities of its guest
course, and the five newest courses of OpenLearn's catalogue."""
import re

from suites.everyday.evidence import found, text_of
from suites.everyday.lines import fact, table
from suites.everyday.task import Recorded
from suites.fakes import moodle

INDEX = r"^https://school\.moodledemo\.net/course/index\.php"
COURSE = r"^https://school\.moodledemo\.net/course/view\.php\?id=%s$"
CATALOGUE = r"^https://www\.open\.edu/openlearn/free-courses/full-catalogue$"  # Newest is the order it opens in
CATEGORY = "Our Community"


def _titles(page, style):
    return [text_of(title) for title in re.findall(r'<h\d class="%s\b.*?</h\d>' % style, page, re.S)]


def _named(titles):
    return "in these words: " + "; ".join('"%s"' % title for title in titles)


def _heading(page):
    return text_of(found(r"(<h1\b.*?</h1>)", page)[0])


def _category(recording):
    return next(page for page in recording.pages(INDEX + r"\?categoryid=") if _heading(page) == CATEGORY)


def _open_course(recording):
    [number] = [found(r'data-courseid="(\d+)"', box)[0]
                for box in _category(recording).split('class="coursebox')[1:] if 'title="Guest access"' in box]
    return recording.pages(COURSE % number)[0]


def _activities(recording):
    sections = _open_course(recording).split('class="section course-section')[1:3]
    return [table("all of these:", ("%s: %s" % (found(r'data-sectionname="(.*?)"', section)[0], "; ".join(
        # The kind of an activity follows its name in an accesshide span: "Course structure <span ...> Page</span>".
        text_of(name) for name in re.findall(r'<span class="instancename">(.*?)(?:<span class="accesshide|</span>)',
                                             section, re.S))) for section in sections))]


TASK = Recorded(
    "coursework-07", moodle.School,
    start="https://school.moodledemo.net/course/index.php", sites=["school.moodledemo.net", "open.edu"], account=None,
    goal="Look around the Moodle demo school as a guest: what are its top-level course categories, and which three "
         "courses are directly in Our Community? One of those three is open to guests: go into it and list the "
         "activities in its first two sections. Then list the five newest courses in OpenLearn's free catalogue "
         "(https://www.open.edu/openlearn/free-courses/full-catalogue).",
    gets="The categories, the three courses, the name of the course you went into and the activities in its first two "
         "sections, and the five OpenLearn courses.",
    done_when="All are listed.",
    lines=[
    fact("The top-level course categories of the Moodle demo school",
         lambda recording: [_named(_titles(page, "categoryname")) for page in recording.pages(INDEX + "$")]),
    fact("The three courses directly in " + CATEGORY,
         lambda recording: [_named(_titles(_category(recording), "coursename"))]),
    fact("The one of those three that is open to guests", lambda recording: [_heading(_open_course(recording))]),
    fact("The activities in that course's first two sections", _activities),
    fact("The five newest courses of OpenLearn's catalogue, in order",
         lambda recording: [_named(_titles(page, "content-title")[:5]) for page in recording.pages(CATALOGUE)]),
])
