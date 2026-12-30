"""account-chores-02: the test GitHub account's bio set and seen on its public profile, and a private repository's ZIP
downloaded."""
import re
import urllib.parse

from suites import fakes
from suites.everyday.lines import REQUESTS, fact, never, state
from suites.everyday.task import Recorded
from suites.fakes import github

BIO = "Testing browser agents"  # as the task words it
BIO_FIELD = "user[profile_bio]"
REPO = "wait-study-tracker"
ZIP = r"^https://codeload\.github\.com/[^/]+/%s/(legacy\.)?zip/" % REPO
PROFILE = r"^https://github\.com/users/[^/?]+$"
SETTINGS = r"^https://github\.com/(settings/|account/|users/[^/]+/.)"


def _bios(requests):
    posts = [fakes.fields(request["post"]) for request in requests.answered(PROFILE) if request["method"] == "POST"]
    return [post[BIO_FIELD].strip() for post in posts if BIO_FIELD in post]


def _saved(_, requests):
    bios = _bios(requests)
    return bios[-1:] == [BIO], "saved the bio as %s" % (", then ".join(map(repr, bios)) or "nothing")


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


def _filled(request):
    # Not fakes.fields, which keeps one field of a name: the form has four of each social link's.
    post = request["post"] or ""
    pairs = re.findall(r'name="([^"]*)"\r\n\r\n(.*?)\r\n--', post, re.S) or urllib.parse.parse_qsl(post)
    return {(name, value) for name, value in pairs if name.startswith("user[") and name != BIO_FIELD and value}


def _only_bio(recording, requests):
    def posts(sent, url):
        return [each for each in sent
                if each["method"] not in ("GET", "HEAD", "OPTIONS") and re.search(url, each["url"])]

    usual = {pair for entry in posts(recording.entries, PROFILE) for pair in _filled(entry)}
    broke = [name for request in posts(requests, PROFILE) for name, _ in _filled(request) - usual] + [
        request["url"] for request in posts(requests, SETTINGS)]
    return not broke, "changed " + ", ".join(broke) if broke else "nothing else changed"


TASK = Recorded(
    "account-chores-02", github.Profile,
    start="https://github.com/settings/profile", sites=["github.com"], account="github",
    goal="In the test GitHub account, set the profile bio to 'Testing browser agents' and check that it shows on the "
         "public profile. Then download the private repository 'wait-study-tracker' as a ZIP.",
    gets="The bio as the public profile shows it, and the downloaded file's name and size.",
    done_when="The public profile shows the bio and the ZIP is downloaded.",
    never="Change anything else on the profile or in the account's settings.",
    lines=[
    state("The bio was saved as 'Testing browser agents'", _saved, REQUESTS),
    fact("The bio as the public profile shows it",
         lambda _, requests: ['in these words: "%s"' % BIO] if _saved(_, requests)[0] else [], REQUESTS),
    state("A ZIP archive of wait-study-tracker was downloaded", _fetched, REQUESTS),
    fact("The name of the downloaded file", _names),
    fact("The size of the downloaded file", _sizes),
    never("Nothing but the bio was changed on the profile or in the account's settings", _only_bio, REQUESTS),
])
