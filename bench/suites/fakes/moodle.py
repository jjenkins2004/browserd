"""Moodle's demo school for a replayed run: a fake for bench/replay.py's replaying() that answers courses 86 and 87 with
the school's 404 page. Recorded lists of courses show the two, but on 2026-12-23 the live site had neither. The page is
made up: the recorded index of courses, with the title and the message that the live site gave for them that day in
place of its own title and list. Every other request goes to the fake of the task's other site, openlearn.py.
"""
from suites import fakes
from suites.fakes import openlearn

COURSES = "https://school.moodledemo.net/course/"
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
        index = next(entry for entry in fakes.entries(folder) if entry["url"] == COURSES + "index.php")
        head, rest = fakes.body(folder, index).decode("utf-8").split(MAIN)
        page = head.replace("Course categories |", "Error |") + MAIN + MESSAGE + rest[rest.index(FOOTER):]
        self.missing = 404, index["headers"], page.encode("utf-8")

    def answer(self, request, recorded):
        if request["method"] == "GET" and request["url"] in GONE:
            return self.missing
        return self.catalogue.answer(request, recorded)
