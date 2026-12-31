"""The test Google account, through the web app of testbed_reset.gs, which a tab of Testbed's Chrome, on port, opens:
reset before a run, so each run of a task starts from the same state (reset_google); read after one (snapshot_google);
and before a batch, looked at (check_google): is it signed in, and is the web app this repo's."""
import contextlib
import hashlib
import json
import pathlib
import re

import paths
from chrome import browsers, pages

CHROME = browsers.Chrome(browsers.TESTBED, 9346, paths.FILES / browsers.TESTBED)
# The file holding the URL of testbed_reset.gs's web app: the test account's own, so it lives in the data folder.
GOOGLE_RESET = paths.DATA / "testbed-google-reset.txt"
GOOGLE_ACCOUNT = paths.DATA / "testbed-google-account.txt"
GOOGLE_SIGN_IN = "accounts.google.com"
DRIVE = "drive.google.com"
SCRIPT = pathlib.Path(__file__).with_name("testbed_reset.gs")
USED_UP = "Service invoked too many times"
# The test account's tile on Google's list of accounts to sign in with, which may list other accounts too.
TILE = "[...document.querySelectorAll('[data-identifier], [data-email]')].find(" \
       "tile => (tile.dataset.identifier || tile.dataset.email).toLowerCase() === %s)"


class GoogleError(RuntimeError):
    pass


class SignedOut(GoogleError):
    pass


def _google(port, query):
    """What testbed_reset.gs's web app replies to query, after its "ok "."""
    with pages.page(port, GOOGLE_RESET.read_text(encoding="utf-8").strip() + query) as evaluate:
        # The web app's reply is the page's whole text; a long one's first part shows before the rest has loaded.
        try:
            text = pages.until(evaluate, "document.readyState === 'complete' && (location.host === '%s' ? location.host"
                                         " : /^(ok|error) /.test(document.body?.textContent)"
                                         " && document.body.textContent)" % GOOGLE_SIGN_IN, 120)
        except RuntimeError as exc:
            # Never the web app's address, which holds its id: some of Chrome's error pages print it whole.
            shown = pages.until(evaluate, "(location.host || 'no page yet') + ': ' + document.body?.innerText"
                                          r".replace(/\S*\/macros\/\S*/g, '(its address)')"
                                          r".replace(/\S+@\S+/g, '(an address)').slice(0, 200)", 5)
            raise GoogleError("the Google web app gave no answer in 120s; its tab shows %s" % shown) from exc
    if text == GOOGLE_SIGN_IN:
        raise SignedOut("the test Google account is signed out")
    if USED_UP in text:
        raise GoogleError("Google's daily limit for the script that resets the test account is used up: %s"
                          % text[:300])
    if not text.startswith("ok "):
        raise GoogleError("the Google web app failed on %s: %s" % (query, text[:300]))
    return text[len("ok "):]


def _tile():
    if not GOOGLE_ACCOUNT.exists():
        raise GoogleError("%s is missing: it holds the test Google account's address, alone on one line, by which the "
                          "account is signed in again" % GOOGLE_ACCOUNT)
    return TILE % json.dumps(GOOGLE_ACCOUNT.read_text(encoding="utf-8").strip().lower())


def _sign_in(port):
    tile = _tile()
    arrived = "document.readyState === 'complete' && location.host === '%s'" % DRIVE
    with pages.page(port, "https://%s/drive/my-drive" % DRIVE) as evaluate:
        with contextlib.suppress(RuntimeError):
            pages.until(evaluate, "%s || document.readyState === 'complete' && !!%s" % (arrived, tile), 60)
            for _ in range(2):  # a click that came before the page's script was ready does nothing
                with contextlib.suppress(RuntimeError):
                    evaluate("%s?.click()" % tile)
                    pages.until(evaluate, arrived, 30)
                    return
        shown = pages.until(
            evaluate, "location.host + ', ' + (document.querySelector('h1')?.innerText || document.title)", 5)
        raise SignedOut("the test Google account is signed out, and a click on its tile did not sign it in: its page "
                        "shows %s. Open its Chrome with\n  %s\nsign in to the test account there, and quit it"
                        % (re.sub(r"\S+@\S+", "(an address)", shown)[:200],
                           browsers.by_hand(browsers.TESTBED, "https://%s/drive/my-drive" % DRIVE)))


def _signed_in(port, query):
    try:
        return _google(port, query)
    except SignedOut:
        _sign_in(port)
        return _google(port, query)


def script():
    text = SCRIPT.read_text(encoding="utf-8")
    version = hashlib.sha256(text.encode()).hexdigest()[:8]
    return text.replace("const VERSION = '';", "const VERSION = '%s';" % version), version


def check_google(port):
    _tile()
    live = json.loads(_signed_in(port, "?snapshot=check")).get("version")
    text, version = script()
    if live == version:
        return
    copy = paths.DATA / SCRIPT.name
    copy.write_text(text, encoding="utf-8")
    raise GoogleError("""the script deployed in the test Google account is not this repo's (its version is %s, not %s).
Deploy the repo's:
  1. Open its Chrome: %s
  2. Open the project "browserd bench reset", put all of %s
     in place of all of Code.gs, and save it.
  3. Deploy > Manage deployments > Edit (the pencil) > Version: New version > Deploy, which keeps the web app's
     address (New deployment would make another). If Google asks to authorize it, allow it.
  4. Quit that Chrome.""" % (live or "missing", version,
                             browsers.by_hand(browsers.TESTBED, "https://script.google.com/home"), copy))


def reset_google(port, task_id):
    _signed_in(port, "?task=" + task_id)


def snapshot_google(port, task_id):
    # Never signed in again here: the run may have met the sign-out too.
    return json.loads(_google(port, "?snapshot=" + task_id))
