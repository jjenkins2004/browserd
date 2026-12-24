"""Recorded pages at their other addresses, for a replayed run on GitHub and npm, Yellow Pages, or TED and
lexfridman.com: a fake for bench/replay.py's replaying() that answers a tab's page when the recording holds that page
at another address only. Where the two differ in the query alone the page comes as it is, else as a redirect to the
recorded address. That the live sites take these addresses is assumed, since none was recorded:

- any site here: a slash at the end, and a character of the path percent-encoded, as GitHub links a release whose tag
  has a slash in it
- GitHub: the path in other letter case, and a repo with the tab of its files that is open (tab)
- npm: a package with its Versions tab open (activeTab). The page comes with its readme open instead; a click on the tab
  opens the versions, and the latest version shows on both
- Yellow Pages: a listing without lid, the number its link carries in the query. A business recorded under two lids gets
  the first recorded
- TED: a talk or its transcript with English named as the language or the subtitles

The rest is left to the recording: a listing with a lid at any address but the recorded one, a package's other
tabs and a talk in another language.
"""
import re
import urllib.parse

from suites import fakes

SITES = {"github.com", "www.npmjs.com", "www.yellowpages.com", "www.ted.com", "lexfridman.com"}
LID = re.compile(r"\?lid=\d+$")
VERSIONS = {("activeTab", "versions")}
ENGLISH = {("language", "en"), ("subtitle", "en")}


class Addresses:
    def __init__(self, folder):
        pages = [entry for entry in fakes.entries(folder) if entry["type"] == "Document"]
        self._known = fakes.known_urls(pages, lambda url: _page(LID.sub("", url)))
        for entry in pages:
            if 300 <= entry["status"] < 400 and (page := _page(entry["url"])):
                self._known.setdefault(page, entry["url"])

    def answer(self, request, recorded):
        if (request["method"], request["type"]) != ("GET", "Document") or recorded(**request):
            return None
        known = self._known.get(_page(request["url"]))
        if known is None:
            return None
        if urllib.parse.urlsplit(known)[:3] == urllib.parse.urlsplit(request["url"])[:3]:
            return recorded(**{**request, "url": known})
        return 302, [{"name": "Location", "value": known}], b""


def _page(url):
    parts = urllib.parse.urlsplit(url)
    site = parts.hostname
    if site not in SITES:
        return None
    path = urllib.parse.unquote(parts.path).rstrip("/")
    query = set(urllib.parse.parse_qsl(parts.query, keep_blank_values=True))
    if site == "github.com":
        path = path.lower()
        query = {(name, value) for name, value in query if name != "tab"}
    if site == "www.npmjs.com":
        query -= VERSIONS
    if site == "www.ted.com" and path.startswith("/talks/"):
        query -= ENGLISH
        if path.endswith("/transcript"):
            path = path.removesuffix("/transcript")
            query.add(("view", "transcript"))
    return site, path, frozenset(query)
