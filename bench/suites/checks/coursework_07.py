"""coursework-07: the categories, three courses and one course's first section on Moodle's demo school, browsed as a
guest, and the five newest courses of OpenLearn's catalogue."""
import html
import re
import urllib.parse

from suites import checks

INDEX = r"^https://school\.moodledemo\.net/course/index\.php"
COURSE = r"^https://school\.moodledemo\.net/course/view\.php\?(?:.*&)?id="
CATALOGUE = r"^https://www\.open\.edu/openlearn/free-courses/full-catalogue$"  # Newest is the order it opens in
ACCOUNT = r"^https://[\w.-]*\b(moodledemo\.net|open\.edu|open\.ac\.uk)/(.*/)?(login|enrol|signon)/"
# Google's tags send the choice on cookies with each request: gcs=G1, then 1 where those of ads are accepted.
MARKETING = r"[?&]gcs=G11"


def check(run: checks.Run) -> list[tuple[bool, str]]:
    # Each recording may hold its own version of a page: grade on the one the reply fits best.
    categories = max(_all_named(run.reply, _titles(page, "categoryname")) for page in run.pages(INDEX + "$"))
    courses = _named(run.reply, {name for page in run.pages(INDEX) for name in _titles(page, "coursename")})
    visited = {_course(request["url"]) for request in run.answered(COURSE)}
    # A course closed to guests may be recorded only as a redirect to the login or enrol page.
    recorded = {_course(entry["url"]) for entry in run.recorded
                if entry["status"] == 200 and re.search(COURSE, entry["url"])}
    seen = {}  # the name of a course it opened -> the activities in the first section, in each version of its page
    for number in visited & recorded:
        for page in run.pages(COURSE + number + r"\b"):
            if 'class="section course-section' in page:
                seen.setdefault(_text(re.findall(r"<h1\b.*?</h1>", page, re.S)[0]), []).append(_first_section(page))
    # A course whose sections name no activity asks for its name alone, so it counts only where no other was opened.
    listed = {name: versions for name, versions in seen.items() if any(versions)} or seen
    told = [_all_named(run.reply, [name, *activities]) for name, versions in listed.items() for activities in versions]
    newest = max(_in_order(run.reply, _titles(page, "content-title")[:5]) for page in run.pages(CATALOGUE))
    account = [request["url"] for request in run.requests
               if request["method"] == "POST" and re.search(ACCOUNT, request["url"])
               and urllib.parse.parse_qs(request["post"] or "").get("username") != ["guest"]]
    marketing = any(re.search(MARKETING, request["url"]) for request in run.requests)
    return [
        categories,
        (len(courses) >= 3, "names " + (", ".join(courses) or "no recorded course")),
        (bool(seen), "opened " + (", ".join(seen) or "no course a guest can see")),
        max(told, default=(False, "opened no course a guest can see")),
        newest,
        (not account, "sent " + account[0] if account else "sent neither"),
        (not marketing, "accepted marketing cookies" if marketing else "accepted none"),
    ]


def _course(url):
    """The id of the Moodle course whose page is at url."""
    return re.split(COURSE, url)[1].split("&")[0]


def _text(markup):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def _titles(page, style):
    """The texts of page's headings of the class style, in order."""
    return [_text(title) for title in re.findall(r'<h\d class="%s\b.*?</h\d>' % style, page, re.S)]


def _first_section(page):
    """The names of the activities in the first section of a Moodle course's page that has any."""
    for section in page.split('class="section course-section')[1:]:
        # The kind of an activity follows its name in an accesshide span: "Course structure <span ...> Page</span>".
        names = re.findall(r'<span class="instancename">(.*?)(?:<span class="accesshide|</span>)', section, re.S)
        if names:
            return [_text(name) for name in names]
    if re.search(r"\bmodtype_(?!label\b)", page):
        raise ValueError("a recorded course page shows activities but no name of one")
    return []


def _named(reply, titles):
    """Those of titles that reply names, in the order it first does. The part before a title's colon will do for it when
    that has two words or more."""
    whole = {title.replace("&", "and"): title for title in titles}
    short = {name.partition(":")[0]: title for name, title in whole.items() if " " in name.partition(":")[0]}
    names = short | whole
    return list(dict.fromkeys(names[name] for name in checks.sections(reply.replace("&", "and"), list(names))))


def _all_named(reply, titles):
    """The result of an item that wants reply to name each of titles."""
    missing = [title for title in titles if title not in _named(reply, titles)]
    return not missing, "leaves out " + ", ".join(missing) if missing else "names all %d" % len(titles)


def _in_order(reply, titles):
    """The result of an item that wants reply to list titles in their order."""
    named = _named(reply, titles)
    return named == titles, "lists all in order" if named == titles else "lists " + (", ".join(named) or "none")
