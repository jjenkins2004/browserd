"""OpenLearn's course catalogue for a replayed run: a fake for bench/replay.py's replaying() that answers a choice of
order or filter with the recorded answer to the same choice. The page's script drops an answer that does not repeat its
request's session, the time the request was sent, so the fake puts the run's session in the recorded answer. Choosing
Newest changes the page's address; loading that one gives the catalogue, which opens in the same order. A choice no
recording holds is missed, and so is the address that any other choice gives the page.
"""
import json

from suites import fakes

CATALOGUE = "https://www.open.edu/openlearn/free-courses/full-catalogue"
NEWEST = CATALOGUE + "?filter=date/grid/all/all/all/all/all"
CHOICES = "https://www.open.edu/openlearn/theme/openlearnng/filterajax.php"


class Catalogue:
    def __init__(self, folder):
        self.posts = {_choice(entry["post"]): entry["post"] for entry in fakes.entries(folder)
                      if entry["url"] == CHOICES}

    def answer(self, request, recorded):
        if request["url"] == NEWEST:
            return recorded(**{**request, "url": CATALOGUE})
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
