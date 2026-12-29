"""GitHub's profile for a replayed run: a fake for bench/replay.py's replaying() that keeps the bio the run saves and
shows it on the recorded settings and public profile pages, and on the profile's repositories tab where that is
recorded. It also serves the recorded pages with a slash at the end of their address, and the repositories tab searched
for any part of its one repository's name, typed as the name has it (wait-study, not wait study). Assumed, as no
recording shows it: /settings leads to the profile's settings, and /archive/main.zip and /zipball/main to the recorded
ZIP, though the site may give the /zipball/main file another name. Made up: /tree/main leads to the repository's page,
whose script breaks when that page is served there. The rest of GitHub is left to the recording.
"""

import html
import re
import urllib.parse

from suites import fakes

SETTINGS = "/settings/profile"
# The bio's field, on both pages; a browser drops the line break right after its tag.
FIELD = re.compile(r'(<textarea[^>]*\bid="user_profile_bio"[^>]*>\n?)([^<]*)</textarea>')
# The public profile's left column, which its own "Edit profile" form replaces with the answer to its post.
CARD = '<div class="js-profile-editable-replace">'
# The public profile's repositories tab, as recorded and as its link asks for it. The test account's one repository is
# private, so both list the same. Made up without the filter: the line "1 result for private repositories", its "Clear
# filter" link and the Type menu's tick on Private. After a search, its search box
# is empty too.
TAB, UNFILTERED = "?tab=repositories&type=private", "?tab=repositories"
REPOSITORY = re.compile(r'itemprop="name codeRepository"\s*>\s*([^<\s]+)')
BRANCH = "/tree/main"
ZIP = re.compile(r"/(archive/main\.zip|zipball/main)$")


class Profile:
    """One run's profile, its bio at first the one the recorded settings page opened with. Profile(folder) takes the
    task's recording folder, a Path. A run recorded there must have opened the settings page, saved a bio on it and then
    opened the public profile."""

    def __init__(self, folder):
        self.just_saved = False  # True from a save on the settings page to its next load, which confirms the save
        self.form = None  # the path both pages post a bio to, /users/<login>
        # path, with TAB for that tab -> the first page recorded there before the save, and after it: headers, text
        before, after = {}, {}
        recorded = fakes.entries(folder)
        self._timed = fakes.page_timer(recorded, _path)
        for entry in recorded:
            url = urllib.parse.urlsplit(entry["url"])
            if url.hostname != "github.com" or entry["type"] != "Document":
                continue
            if entry["method"] == "POST" and url.path.startswith("/users/"):
                self.form, self.redirect = url.path, (entry["status"], entry["headers"], b"")
            elif entry["status"] == 200 and entry.get("body"):
                text = fakes.body(folder, entry).decode("utf-8")
                path = url.path + TAB if "?" + url.query == TAB else url.path
                (after if self.form else before).setdefault(path, (entry["headers"], text))
        assert self.form, f"{folder} saves no bio"
        self.public = self.form.removeprefix("/users")
        self.pages = {SETTINGS: before[SETTINGS], self.public: after[self.public]}
        if self.public + TAB in after:
            self.pages[self.public + TAB] = after[self.public + TAB]
        self.repositories = REPOSITORY.findall(self.pages.get(self.public + TAB, ("", ""))[1])
        self.updated = after[SETTINGS]
        self.bio = _bio(self.pages[SETTINGS][1])  # as HTML

    def answer(self, request, recorded):
        url = urllib.parse.urlsplit(request["url"])
        if url.hostname != "github.com":
            return None
        if request["method"] == "POST" and url.path == self.form:
            return self._save(request)
        # With any other query, the public profile's path is its contributions call or a tab nobody recorded.
        tab = "?" + url.query in (TAB, UNFILTERED) or request["type"] == "Document" and self._lists_all(url.query)
        page = _path(request["url"])
        path = page + TAB if tab else page
        if request["method"] == "GET" and path in self.pages and (tab or not url.query):
            headers, text = self.pages[path]
            if path == SETTINGS and self.just_saved:
                (headers, text), self.just_saved = self.updated, False
            return self._timed(request, (200, headers, self._show(text).encode("utf-8")))
        if request["type"] != "Document" or request["method"] != "GET" or url.query:
            return None
        if page == "/settings" or page.endswith(BRANCH):
            shown = SETTINGS if page == "/settings" else page.removesuffix(BRANCH)
            return 302, [{"name": "Location", "value": "https://github.com" + shown}], b""
        if page != url.path:
            return self._timed(request, recorded(**{**request, "url": "https://github.com" + page}))
        return None

    def _lists_all(self, query):
        asked = dict(urllib.parse.parse_qsl(query))
        words = asked.pop("q", "").lower()
        return "?" + urllib.parse.urlencode(asked) in (TAB, UNFILTERED) and all(
            words in name for name in self.repositories)

    def _save(self, request):
        fields = fakes.fields(request["post"])
        if "user[profile_bio]" not in fields:
            return None
        self.bio = html.escape(fields["user[profile_bio]"])
        if request["type"] == "Document":  # the settings page's form
            self.just_saved = True
            return self.redirect
        headers, text = self.pages[self.public]
        return 200, headers, _card(self._show(text)).encode("utf-8")

    def _show(self, text):
        """A recorded page with the run's bio in place of its recorded one, or in its field where that is empty."""
        if recorded := _bio(text):
            return text.replace(recorded, self.bio)
        return FIELD.sub(lambda field: field[1] + self.bio + "</textarea>", text)


def _path(url):
    return ZIP.sub("/archive/refs/heads/main.zip", urllib.parse.urlsplit(url).path.rstrip("/"))


def _bio(text):
    """The bio in a page's field, as the page's HTML has it."""
    field = FIELD.search(text)
    assert field, "a recorded profile page has no bio field"
    return field[2]


def _card(text):
    """The CARD element of a public profile page."""
    start, depth = text.index(CARD), 0
    for tag in re.finditer(r"<div\b|</div>", text[start:]):
        depth += -1 if tag[0] == "</div>" else 1
        if depth == 0:
            return text[start:start + tag.end()]
    raise ValueError("the profile's left column never ends")
