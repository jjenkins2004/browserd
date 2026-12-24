"""YouTube's sign-in check for a replayed run: a fake for bench/replay.py's replaying() that answers it as Google
answers a browser signed in to nothing.

A YouTube page asks Google, in a hidden frame, whether its visitor is signed in. A recording pass made in a Chrome
signed in to Google holds a yes: a chain of redirects whose last page reloads the one around it (reload=9) into that
visitor's own list of results. A run is signed in to nothing, yet without this fake its first check gets that yes,
and it lands on that list whenever the chain ends before the page's own reload for its colour scheme. So the fake
gives the no that a signed-out pass recorded, at every check.
"""
from suites import fakes

CHECK = "https://accounts.google.com/ServiceLogin?service=youtube&"
SIGNED_OUT = 401


class SignInCheck:
    def __init__(self, folder):
        refused = [entry for entry in fakes.entries(folder)
                   if entry["url"].startswith(CHECK) and entry["status"] == SIGNED_OUT]
        if not refused:
            raise LookupError("the recording has no sign-in check answered as signed out")
        self._refused = SIGNED_OUT, refused[0]["headers"], fakes.body(folder, refused[0])

    def answer(self, request, recorded):
        if request["method"] != "GET" or not request["url"].startswith(CHECK):
            return None
        return self._refused
