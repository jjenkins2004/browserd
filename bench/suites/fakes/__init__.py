"""The fakes: classes that answer for a replayed site where a recording cannot, because its pages depend on what the run
did (a store's cart, a saved profile, a posted message) or on the way it took (its own search words, a filter, a sort, a
later page, any item of a list), or its requests match no recorded one, as an app's, or a store's that lacks the cookies
its server set, or the recording answers them as it did a signed-in visitor, which no run is (youtube.py), or the site
sends nothing when a run does what its task forbids (demoqa.py). One module per site (target.py), or one for the sites
of a task (resale.py, idealista.py, mapquest.py, economic_data.py); a store's search has a module of its own, which the
store's fake calls (target_search.py), as has Walmart's store picker (walmart_stores.py), and LinkedIn's job search and
people search have one each (linkedin.py, linkedin_people.py). A site's page format may have a module of its own beside
it (linkedin_flight.py). For a task that only lacks other addresses of its recorded pages, such as one with a slash at
the end, give the task addresses.Addresses, which several tasks share, and add its site there if it is missing. A fake
is made with one argument, the task's recording folder, a Path, and answers requests as ../../matching.py's ReplayedRun
says: read that docstring and ../../chrome/replay.py's first, they are the contract.

To write one, start from target.py (a store), slack.py (an app), github.py (a saved setting) or reed.py (a search), and
keep to these:

- Take what the site says from the recording (entries, body), never write it in the module: recording the task again
  may change it. Where the recording lacks what the fake cannot do without, raise in __init__, before the run starts.
- Find every request that shows the state (a count in the header, the cart page's call, the update) and answer them all
  from one state. Answer with a recorded answer edited to match, its headers kept, and unedited while the run's state is
  the recorded one: it holds offers and plans that nobody can work out for another product.
- To learn which fields of an answer a page reads, take out one at a time, then click through as well as load: one that
  looked unused at load gave "Items (NaN)" on a click. A missing field and a null can differ. A page may also need a
  time that moves on with each change (Target's updated_at), or it goes back to what it showed before.
- Serve an app's shell page at every address of the app: it is recorded at one, and a reload or a link asks for others.
- Make a list or a page the site would show and nobody recorded out of what the recording holds: a results list for
  another filter, sort or page out of the recorded items, an item's own page out of a recorded one with that item's own
  recorded values. Leave a value the recording lacks off the page; where the page cannot do without one, make up as
  little as will do. Return None for what the recorded items cannot settle (a filter on something no item records), so
  that the request is missed and no run is shown a wrong list. The module's docstring says what is made up and what is
  left out. Checking out and buying are always left out.
- An app may take one refused API call for being offline and send nothing more, as Slack does: the fake of such an app
  answers every call, those it knows nothing of too.
- Give a long poll's answer a fourth item, the ms the site holds it. Without one, at a path that was never recorded, it
  comes back in matching.UNTIMED ms, the page asks again at once and is never quiet, and the tools' waits, which the
  benchmark measures, change. Give a page served at such a path one too, the ms it took at its recorded addresses
  (page_timer).
- A sign-in the app looks for in its cookies or storage is seeded with a made-up value (seeded). Nothing from a real
  account goes in the module: no token, cookie, email, id, ZIP code or location. What the recording holds of the
  visitor (Target's cookies) is read from it as the fake is made.

Try one with ../../replaychrome.py, whose replayed() takes a fake, with days=30: every write, search, filter, sort
and later page of the task, with words or products no run recorded, by every way the site offers (a button in the
header, the page's own URL, a form on another page), the same steps in another order, two of something and taking it
back, then what the fake should refuse.
After each step read the tally as well as the page: a page can show a message it never sent. Watch the page for some
seconds, since it can show the right count and then go back.

../../../.claude/skills/benchmark-task/SKILL.md prints these docstrings as it loads. Add a helper here once a third fake
needs it; its docstring's first sentence says what it does, the next when to reach for it.
"""
import collections
import json
import re
import statistics
import urllib.parse


def entries(folder):
    """The responses recorded in folder, in order, as dicts: "method", "url", "post" and "type" as in a request, then
    "status", "headers", "first" and "ms" (how long its first and its last byte took) and, unless the answer was empty
    or lost while recording, "body" (a file's name: read it with body). For whatever a fake learns from the recording
    as it is made."""
    return [json.loads(line) for line in (folder / "entries.jsonl").read_text(encoding="utf-8").splitlines()]


def body(folder, entry):
    """The decoded bytes of an entry's answer, b"" where it has none."""
    return (folder / "bodies" / entry["body"]).read_bytes() if entry.get("body") else b""


def fields(post):
    """A posted form's fields, {name: value}, from a request's "post", whether URL-encoded or multipart. For any form or
    API call that is not JSON: a page may post one form both ways, as GitHub does the bio."""
    if post.startswith("--"):
        boundary = re.escape(post.partition("\r\n")[0])
        return dict(re.findall(r'name="([^"]*)"\r\n\r\n(.*?)\r\n' + boundary, post, re.S))
    return dict(urllib.parse.parse_qsl(post, keep_blank_values=True))


def known_urls(recorded, key):
    """{key(url): url} of the entries in recorded with status 200 and a body, the first of each key; key gives None for
    a URL to leave out. For a request whose URL differs from the recorded one in parts that do not change the answer,
    such as the page it came from: key drops those parts, and answer's own recorded(), called as recorded(**{**request,
    "url": <the known URL>}), then finds the answer. A part that is new on every load belongs in matching.py instead: in
    SITES for one site's, in VOLATILE for any site's."""
    known = {}
    for entry in recorded:
        if entry["status"] == 200 and entry.get("body") and (found := key(entry["url"])) is not None:
            known.setdefault(found, entry["url"])
    return known


def page_timer(recorded, key):
    """A function, timed(request, answer), that adds a fourth item to a page's answer where no page was recorded at the
    request's path: the median ms that page took when recorded. It gives any other answer back as it is. For a fake that
    serves a page at more addresses than it was recorded at: replay knows a page's time by its path alone. recorded is
    what entries gives; key(url) names the page a URL shows, None or False for one to leave out."""
    took, paths = collections.defaultdict(list), set()
    for entry in recorded:
        if entry["type"] == "Document" and entry["status"] == 200 and entry.get("body") and (page := key(entry["url"])):
            took[page].append(entry["ms"])
            paths.add(urllib.parse.urlsplit(entry["url"])[1:3])

    def timed(request, answer):
        page = key(request["url"])
        if (answer is None or request["type"] != "Document" or page not in took
                or urllib.parse.urlsplit(request["url"])[1:3] in paths):
            return answer
        return *answer, statistics.median(took[page])

    return timed


def seeded(page, script):
    """page, an HTML document's bytes, with script (JavaScript) run before any of its own. For what a page looks for as
    it starts and a replay's Chrome lacks: the cookies the site's server set, or an app's sign-in in localStorage.
    Raises ValueError when the page has no <head>."""
    text, found = re.subn(r"<head\b[^>]*>", lambda head: head[0] + "<script>" + script + "</script>",
                          page.decode("utf-8"), count=1)
    if not found:
        raise ValueError("the page has no <head> to seed")
    return text.encode("utf-8")
