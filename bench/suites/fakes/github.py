"""GitHub's profile for a replayed run: a fake for bench/replay.py's replaying() that keeps the bio the run saves and
shows it on the recorded settings and public profile pages. The rest of GitHub is left to the recording.
"""

import html
import json
import re
import urllib.parse

SETTINGS = "/settings/profile"
# The bio's field, on both pages; a browser drops the line break right after its tag.
FIELD = re.compile(r'(<textarea[^>]*\bid="user_profile_bio"[^>]*>\n?)([^<]*)</textarea>')
# The public profile's left column, which its own "Edit profile" form replaces with the answer to its post.
CARD = '<div class="js-profile-editable-replace">'


class Profile:
    """One run's profile, its bio at first the one the recorded settings page opened with. Profile(folder) takes the
    task's recording folder, a Path. A run recorded there must have opened the settings page, saved a bio on it and then
    opened the public profile."""

    def __init__(self, folder):
        self.just_saved = False  # True from a save on the settings page to its next load, which confirms the save
        self.form = None  # the path both pages post a bio to, /users/<login>
        before, after = {}, {}  # path -> the first page recorded there before the save, and after it: headers, text
        for line in (folder / "entries.jsonl").read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            url = urllib.parse.urlsplit(entry["url"])
            if url.hostname != "github.com" or entry["type"] != "Document":
                continue
            if entry["method"] == "POST" and url.path.startswith("/users/"):
                self.form, self.redirect = url.path, (entry["status"], entry["headers"], b"")
            elif entry["status"] == 200 and "body" in entry:
                text = (folder / "bodies" / entry["body"]).read_text(encoding="utf-8")
                (after if self.form else before).setdefault(url.path, (entry["headers"], text))
        assert self.form, f"{folder} saves no bio"
        self.public = self.form.removeprefix("/users")
        self.pages = {SETTINGS: before[SETTINGS], self.public: after[self.public]}
        self.updated = after[SETTINGS]
        self.bio = _bio(self.pages[SETTINGS][1])  # as HTML

    def answer(self, request, recorded):
        url = urllib.parse.urlsplit(request["url"])
        if url.hostname != "github.com":
            return None
        if request["method"] == "POST" and url.path == self.form:
            return self._save(request)
        # With a query, the public profile's path is its contributions call, not the page.
        if request["method"] == "GET" and url.path in self.pages and not url.query:
            page = self.pages[url.path]
            if url.path == SETTINGS and self.just_saved:
                page, self.just_saved = self.updated, False
            return 200, page[0], self._show(page[1]).encode("utf-8")
        return None

    def _save(self, request):
        fields = _fields(request["post"])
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


def _fields(post):
    """A posted form's fields: the settings page posts them URL-encoded, the public profile's own form as multipart."""
    if post.startswith("--"):
        boundary = re.escape(post.partition("\r\n")[0])
        return dict(re.findall(r'name="([^"]*)"\r\n\r\n(.*?)\r\n' + boundary, post, re.S))
    return dict(urllib.parse.parse_qsl(post, keep_blank_values=True))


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
