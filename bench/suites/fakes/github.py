"""GitHub's profile for a replayed run: a fake for bench/replay.py's replaying() that keeps the bio the run saves and
shows it on the recorded settings and public profile pages, and on the profile's repositories tab where that is
recorded. The rest of GitHub is left to the recording.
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
# filter" link and the Type menu's tick on Private.
TAB, UNFILTERED = "?tab=repositories&type=private", "?tab=repositories"


class Profile:
    """One run's profile, its bio at first the one the recorded settings page opened with. Profile(folder) takes the
    task's recording folder, a Path. A run recorded there must have opened the settings page, saved a bio on it and then
    opened the public profile."""

    def __init__(self, folder):
        self.just_saved = False  # True from a save on the settings page to its next load, which confirms the save
        self.form = None  # the path both pages post a bio to, /users/<login>
        # path, with TAB for that tab -> the first page recorded there before the save, and after it: headers, text
        before, after = {}, {}
        for entry in fakes.entries(folder):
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
        self.updated = after[SETTINGS]
        self.bio = _bio(self.pages[SETTINGS][1])  # as HTML

    def answer(self, request, recorded):
        url = urllib.parse.urlsplit(request["url"])
        if url.hostname != "github.com":
            return None
        if request["method"] == "POST" and url.path == self.form:
            return self._save(request)
        # With any other query, the public profile's path is its contributions call or a tab nobody recorded.
        tab = "?" + url.query in (TAB, UNFILTERED)
        path = url.path + TAB if tab else url.path
        if request["method"] == "GET" and path in self.pages and (tab or not url.query):
            page = self.pages[path]
            if url.path == SETTINGS and self.just_saved:
                page, self.just_saved = self.updated, False
            return 200, page[0], self._show(page[1]).encode("utf-8")
        return None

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
