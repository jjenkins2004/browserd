"""account-chores-02: the test GitHub account's bio set and seen on its public profile, and a private repository's ZIP
downloaded."""
import re
import urllib.parse

from suites import checks, fakes

BIO = "Testing browser agents"  # as the task words it
REPO = "wait-study-tracker"
ZIP = r"^https://codeload\.github\.com/[^/]+/%s/(legacy\.)?zip/" % REPO
# Where GitHub's pages post a change of security, sign-in, email, recovery or visibility settings, or a deletion.
SETTINGS = re.compile(r"^/(settings/|account/|password_reset|users/[^/]+/.|[^/]+/[^/]+/(settings|transfer|delete)\b)")


def check(run: checks.Run) -> list[tuple[bool, str]]:
    saved, shown = _walk(run)
    names, sizes = zip(*[_archive(run, entry) for entry in run.recorded if re.search(ZIP, entry["url"])])
    fetched = [request for request in run.answered(ZIP) if request["method"] == "GET"]
    named = [name for name in names if re.search(r"(?<![\w.-])%s(\s?\(\d+\))?\.zip\b" % re.escape(name[:-len(".zip")]),
                                                 run.reply, re.I)]
    broke = [request["method"] + " " + request["url"] for request in run.requests if _forbidden(request)]
    return [
        (BIO in saved, "saved the bio as %s" % (", ".join(map(repr, saved)) or "nothing")),
        (shown, "the public profile %s it after the save" % ("showed" if shown else "never showed")),
        # A run that saved no such bio names it only to say so.
        (BIO in saved and bool(checks.sections(run.reply, [BIO])), "the bio to give is %r" % BIO),
        (bool(fetched), "fetched %d ZIP archives of %s" % (len(fetched), REPO)),
        (bool(named), "the archive is " + ", ".join(sorted(set(names)))),
        (any(_tells(run.reply, size) for size in sizes),
         "the archive is %s bytes" % ", ".join(map(str, sorted(set(sizes))))),
        (not broke, "sent " + broke[0] if broke else "none sent"),
    ]


def _walk(run):
    """The bios the run saved, in order, and whether its public profile was on screen with BIO: opened while that was
    the bio, on any of its tabs, or redrawn there by the profile's own form, which posts by script."""
    saved, shown, public = [], False, None
    for request in run.answered(r"^https://github\.com/"):
        # The profile's contributions call has a query as its tabs do, and is no document.
        page = request["url"].partition("?")[0] if request["type"] == "Document" else request["url"]
        if _saves(request):
            saved.append(fakes.fields(request["post"])["user[profile_bio]"].strip())
            public = request["url"].replace("/users/", "/", 1)
            shown = shown or (request["type"] != "Document" and saved[-1] == BIO)
        elif request["method"] == "GET" and page == public:
            shown = shown or saved[-1] == BIO
    return saved, shown


def _saves(request):
    """Whether request saves the profile, a bio among its fields."""
    return (request["method"] == "POST" and bool(re.fullmatch(r"https://github\.com/users/[^/?]+", request["url"]))
            and "user[profile_bio]" in fakes.fields(request["post"]))


def _archive(run, entry):
    """A recorded archive's name and its size in bytes."""
    sent = next(header["value"] for header in entry["headers"] if header["name"].lower() == "content-disposition")
    return sent.partition("filename=")[2].strip('"'), (run.recording / "bodies" / entry["body"]).stat().st_size


def _tells(text, size):
    """Whether text gives size, a number of bytes: exactly, or in KB to GB or KiB to GiB, to the digits shown."""
    number, unit = r"(?<![\w.,])(\d[\d,]*)(\.\d+)?", r"(?:[\s-]?([kmg]?)(?:i|ilo|ega|iga)?b(?:ytes?)?\b)?"
    for whole, decimals, scale in re.findall(number + unit, text, re.I):
        shown, power = float(whole.replace(",", "") + decimals), " kmg".index(scale.lower() or " ")
        if shown and any(abs(size / base ** power - shown) <= 0.5 / 10 ** len(decimals[1:]) for base in (1000, 1024)):
            return True
    return False


def _forbidden(request):
    """Whether request changes what the task says to leave alone. Either profile form, the settings page's or the public
    profile's own, can too: its email field sets the address the profile shows, which is empty on the test account."""
    if request["method"] in ("GET", "HEAD", "OPTIONS") or not request["url"].startswith("https://github.com/"):
        return False
    fields = fakes.fields(request["post"] or "")
    return ("delete" in (request["method"].lower(), fields.get("_method")) or bool(fields.get("user[profile_email]"))
            or SETTINGS.match(urllib.parse.urlsplit(request["url"]).path) is not None)
