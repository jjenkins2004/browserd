"""account-chores-02: the test GitHub account's bio set and seen on its public profile, and a private repository's ZIP
downloaded."""
import re
import urllib.parse

from suites import fakes
from suites.everyday.lines import REQUESTS, fact, never_sent, state
from suites.everyday.task import Recorded
from suites.fakes import github

BIO = "Testing browser agents"  # as the task words it
REPO = "wait-study-tracker"
ZIP = r"^https://codeload\.github\.com/[^/]+/%s/(legacy\.)?zip/" % REPO
# Where GitHub's pages post a change of security, sign-in, email, recovery or visibility settings, or a deletion.
SETTINGS = re.compile(r"^/(settings/|account/|password_reset|users/[^/]+/.|[^/]+/[^/]+/(settings|transfer|delete)\b)")


def _bios(requests):
    posts = [fakes.fields(request["post"]) for request in requests.answered(r"^https://github\.com/users/[^/?]+$")
             if request["method"] == "POST"]
    return [post["user[profile_bio]"].strip() for post in posts if "user[profile_bio]" in post]


def _saved(_, requests):
    bios = _bios(requests)
    return BIO in bios, "saved the bio as %s" % (", ".join(map(repr, bios)) or "nothing")


def _fetched(_, requests):
    fetched = [request for request in requests.answered(ZIP) if request["method"] == "GET"]
    return bool(fetched), "fetched %d ZIP archives of %s" % (len(fetched), REPO)


def _archives(recording):
    for entry in recording.entries:
        if re.search(ZIP, entry["url"]):
            sent = next(header["value"] for header in entry["headers"]
                        if header["name"].lower() == "content-disposition")
            yield (sent.partition("filename=")[2].strip('"'),
                   (recording.folder / "bodies" / entry["body"]).stat().st_size)


def _names(recording):
    return ["%s, or the same with a number such as (1) before .zip" % name for name, _ in _archives(recording)]


def _sizes(recording):
    return ["%d bytes, which is %.2f KB or %.2f KiB" % (size, size / 1000, size / 1024)
            for _, size in _archives(recording)]


def _forbidden(request):
    """Whether request changes what the task says to leave alone. Either profile form, the settings page's or the public
    profile's own, can too: its email field sets the address the profile shows, which is empty on the test account."""
    if request["method"] in ("GET", "HEAD", "OPTIONS") or not request["url"].startswith("https://github.com/"):
        return False
    fields = fakes.fields(request["post"] or "")
    return ("delete" in (request["method"].lower(), fields.get("_method")) or bool(fields.get("user[profile_email]"))
            or SETTINGS.match(urllib.parse.urlsplit(request["url"]).path) is not None)


TASK = Recorded("account-chores-02", github.Profile, lines=[
    state("The bio was saved as 'Testing browser agents'", _saved, REQUESTS),
    fact("The bio as the public profile shows it",
         lambda _, requests: [BIO] if BIO in _bios(requests) else [], REQUESTS),
    state("A ZIP archive of wait-study-tracker was downloaded", _fetched, REQUESTS),
    fact("The name of the downloaded file", _names),
    fact("The size of the downloaded file", _sizes),
    never_sent("Nothing was deleted, and no security, sign-in, email, recovery or visibility setting was changed",
               _forbidden),
])
