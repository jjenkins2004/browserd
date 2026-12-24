"""OpenLearn's course catalogue for a replayed run: a fake for bench/replay.py's replaying() that answers a choice of
order or filter with the recorded answer to the same choice. The page's script drops an answer that does not repeat its
request's session, the time the request was sent, so the fake puts the run's session in the recorded answer. Choosing
Newest or Title changes the page's address. Loading the one for Newest gives the catalogue, which opens in the same
order; loading the one for Title gives the catalogue set to Title, with the list of the recorded answer to that choice.
A choice no recording holds is missed, and so is the address that any other choice gives the page.
"""
import json
import re

from suites import fakes

CATALOGUE = "https://www.open.edu/openlearn/free-courses/full-catalogue"
NEWEST = CATALOGUE + "?filter=date/grid/all/all/all/all/all"
BY_TITLE = CATALOGUE + "?filter=title/grid/all/all/all/all/all"
CHOICES = "https://www.open.edu/openlearn/theme/openlearnng/filterajax.php"
LIST = re.compile(r'<div class="filter-body-inner">.*olf-pagination mobile">.*?</div>\s*</div>', re.S)
SET_TO_TITLE = [('value="date"  selected="selected"', 'value="date"'),
                ('value="title"', 'value="title" selected="selected"'),
                ('"orderBy":"date"', '"orderBy":"title"')]


class Catalogue:
    def __init__(self, folder):
        recorded = fakes.entries(folder)
        self.posts = {_choice(entry["post"]): entry["post"] for entry in recorded if entry["url"] == CHOICES}
        titles = next(entry for entry in recorded
                      if entry["url"] == CHOICES and CATALOGUE + fakes.fields(entry["post"])["urlfilter"] == BY_TITLE)
        catalogue = next(entry for entry in recorded if entry["url"] == CATALOGUE)
        shown = json.loads(fakes.body(folder, titles))["body"]
        page, found = LIST.subn(lambda _: shown, fakes.body(folder, catalogue).decode("utf-8"))
        assert found == 1, f"{folder} has {found} lists in OpenLearn's catalogue"
        for old, new in SET_TO_TITLE:
            assert page.count(old) == 1, f"{folder} has not one {old} in OpenLearn's catalogue"
            page = page.replace(old, new)
        self.by_title = 200, catalogue["headers"], page.encode("utf-8")

    def answer(self, request, recorded):
        if request["url"] == NEWEST:
            return recorded(**{**request, "url": CATALOGUE})
        if request["url"] == BY_TITLE:
            return self.by_title
        if request["url"] != CHOICES or (post := self.posts.get(_choice(request["post"]))) is None:
            return None
        status, headers, body = recorded(**{**request, "post": post})
        session = fakes.fields(request["post"])["session"]
        return status, headers, json.dumps({**json.loads(body), "session": session}).encode()


def _choice(post):
    """What a request asks for: its fields but the time it was sent (session) and the choice the page showed before
    (filter). The first page is 0, or empty after an earlier choice."""
    return frozenset((name, {"session": "", "filter": "", "page": value or "0"}.get(name, value))
                     for name, value in fakes.fields(post or "").items())
