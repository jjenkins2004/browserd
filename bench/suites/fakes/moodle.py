"""Moodle's demo school for a replayed run: a fake for bench/replay.py's replaying() that answers four things. Every
other request goes to the fake of the task's other site, openlearn.py.

- Courses 86 and 87, with the school's 404 page. Recorded lists of courses show the two, but on 2026-12-23 the live site
  had neither. The page is made up: the recorded index of courses, with the title and the message that the live site
  gave for them that day in place of its own title and list.
- The page of each section of course 59, the one open to guests that the task asks about, which the section's name on
  the course's page links to: the course's page with that section alone. No recording shows such a page, so the heading
  and title at its top stay the course's.
- A category picked in the "Course categories" list: sent on to the category's page.
- The courses of a category without subcategories, which its arrow in a list of categories asks for: those of the
  category's page, drawn as in the recorded answers for other categories.

Left to the recording, so missed where it lacks them: a search for courses, the pages of activities and those of other
courses' sections.
"""
import json
import re

from suites import fakes
from suites.fakes import openlearn

COURSES = "https://school.moodledemo.net/course/"
COURSE = COURSES + "view.php?id=59"
JUMP = COURSES + "jumpto.php"
BRANCH = COURSES + "category.ajax.php"
SECTION = re.compile(r'<a href="(%ssection\.php\?id=\d+)"' % re.escape(COURSES))
SECTION_START, SECTION_END = '<li id="section-', "\n</li>"
GONE = (COURSES + "view.php?id=86", COURSES + "view.php?id=87")
MAIN, FOOTER = '<div role="main">', '<footer id="page-footer"'
MESSAGE = """<div data-rel="fatalerror" class="box py-3 errorbox alert alert-danger">
<p class="errormessage">Can&#039;t find data record in database.</p>
<p class="errorcode"><a href="http://docs.moodle.org/503/en/error/moodle/invalidrecordunknown">More information about \
this error</a></p></div>
<div class="continuebutton"><form method="get" action="https://school.moodledemo.net/">
<button type="submit" class="btn btn-primary">Continue</button></form></div>
</div></div></div></div></div>
"""


class School:
    def __init__(self, folder):
        self.catalogue = openlearn.Catalogue(folder)
        entries = fakes.entries(folder)
        course = next(entry for entry in entries if entry["url"] == COURSE)
        self.sections = SECTION.findall(fakes.body(folder, course).decode("utf-8"))
        pages = COURSES + "view.php", COURSES + "section.php"
        self.timed = fakes.page_timer(entries, lambda url: url.startswith(pages))
        self.branch_headers = next(entry["headers"] for entry in entries if entry["url"] == BRANCH)
        index = next(entry for entry in entries if entry["url"] == COURSES + "index.php")
        head, rest = fakes.body(folder, index).decode("utf-8").split(MAIN)
        page = head.replace("Course categories |", "Error |") + MAIN + MESSAGE + rest[rest.index(FOOTER):]
        self.missing = 404, index["headers"], page.encode("utf-8")

    def answer(self, request, recorded):
        if request["method"] == "GET" and request["url"] in GONE:
            return self.missing
        if request["method"] == "GET" and request["url"] in self.sections:
            status, headers, page = recorded(**{**request, "url": COURSE})
            return self.timed(request, (status, headers, _alone(page.decode("utf-8"), request["url"]).encode("utf-8")))
        if request["post"] and request["url"] == JUMP:
            to = "https://school.moodledemo.net" + fakes.fields(request["post"])["jump"]
            return 303, [{"name": "Location", "value": to}], b""
        if request["post"] and request["url"] == BRANCH:
            return recorded(**request) or self._branch(request, recorded)
        return self.catalogue.answer(request, recorded)

    def _branch(self, request, recorded):
        category = fakes.fields(request["post"]).get("categoryid")
        found = recorded("GET", f"{COURSES}index.php?categoryid={category}", None, "Document")
        if found is None or b'class="subcategories"' in found[2]:
            return None
        boxes = found[2].decode("utf-8").split('<div class="coursebox ')[1:]
        listed = "".join(_collapsed(box.partition('<div class="content">')[0]) for box in boxes)
        return 200, self.branch_headers, json.dumps(f'<div class="courses ">{listed}</div>').encode("utf-8")


def _alone(page, url):
    before, *sections = page.split(SECTION_START)
    after = sections[-1].rpartition(SECTION_END)[2]
    section = next(section for section in sections if f'<a href="{url}"' in section)
    return before + SECTION_START + section.rpartition(SECTION_END)[0] + SECTION_END + after


def _collapsed(box):
    number = re.findall(r'data-courseid="(\d+)"', box)[0]
    summary = (f'<div class="moreinfo"><a title="Summary" href="{COURSES}info.php?id={number}">'
               '<i class="icon fa fa-info fa-fw "  title="Summary" role="img" aria-label="Summary"></i></a></div>')
    box = re.sub(r'<h3 (class="coursename">.*?)</h3>', r"<div \1</div>", box)
    return ('<div class="coursebox ' + box.replace('" data-courseid', ' collapsed" data-courseid')
            .replace('<div class="moreinfo"></div>', summary) + '<div class="content"></div></div>')
