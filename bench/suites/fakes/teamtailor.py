"""Teamtailor's career site for a replayed run: a fake for bench/replay.py's replaying() that remembers what the run
chose on the cookie banner, which would otherwise come back on every page load. That the server sets this cookie when it
gets the choice is inferred, since no recording shows its Set-Cookie. The page's script keeps the banner shut once the
cookie is there, but on a first choice, accept or decline, sets none itself, and live one decline lasted. The rest is
left to the recording.
"""
import json
import urllib.parse

CHOICE = "https://career.teamtailor.com/cookie-policy/accept"
KEPT = 182 * 24 * 3600  # seconds, the 182 days for which the page's script sets the same cookie


class Consent:
    def __init__(self, folder):
        pass  # the browser keeps the choice, in the cookie

    def answer(self, request, recorded):
        if (request["method"], request["url"]) != ("POST", CHOICE):
            return None
        status, headers, body = recorded(**request)
        allowed = urllib.parse.quote(json.loads(request["post"])["cookie_policy"]["categories"])
        cookie = f"_ttCookiePermissions={allowed}; Path=/; Max-Age={KEPT}; Secure; SameSite=Lax"
        return status, [*headers, {"name": "Set-Cookie", "value": cookie}], body
