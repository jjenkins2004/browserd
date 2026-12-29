"""Mastodon's lists of posts under #browsers for a replayed run: a fake for bench/replay.py's replaying() that answers
an account's page of its posts under the hashtag (/@name/tagged/browsers), the hashtag's own page however its name is
capitalized, and the end of its list, from the hashtag's recorded timeline.

The timeline holds every public post under the hashtag back to where the recording ends. So for each account that
posted there, the fake serves the app's page (recorded at the hashtag's address), the account as its newest post there
carries it, and its posts under the hashtag, newest first. Past the last recorded page of the hashtag's own list it
gives what the other recorded passes hold of older posts, then an end. A list comes in pages of 20, or of the limit a
call asks for, up to the site's 40.

An account's profile (/@name) leads to its page of posts under the hashtag, as the recording lacks its other posts,
which the site would show there too. Only the address says that they are left out.

The account the task reads tags each recorded post with its product and #browsers, so the fake also serves that
account's posts under a product's hashtag (/@name/tagged/MicrosoftEdge). Assumed: it has none there without #browsers.
Other accounts' posts under those hashtags are unknown, so the product hashtags' own pages are missed.

The lists end where the recording does, though the site's go on. Made up: no post is pinned and the account features
no hashtag, as no recording tells either, and the page asks for both. Left to the recording, so missed: an account's
header picture, and the calls for all its posts or for only those with media.
"""
import json
import re
import urllib.parse

from suites import fakes

SITE = "https://mastodon.social"
API = SITE + "/api/v1/"
HASHTAG = "browsers"
PRODUCTS = "whatsnew_fyi"
TIMELINE = re.compile(re.escape(API) + "timelines/tag/" + HASHTAG, re.I)
NAMED = re.compile("(%s/tags/|%stags/)%s" % (re.escape(SITE), re.escape(API), HASHTAG), re.I)
PAGE = re.compile(re.escape(SITE) + r"/@([^/]+)/tagged/(\w+)")
PROFILE = re.compile(re.escape(SITE) + r"/@([^/]+)/?")
ACCOUNT = re.compile(re.escape(API) + r"accounts/(\d+)/(statuses|featured_tags)")
LOOKUP = API + "accounts/lookup"
PAGE_SIZE, LARGEST_PAGE = 20, 40
PAGING = {"max_id", "since_id"}
LIMIT = re.compile(r"[1-9]\d*")
# The parameters of each list that the recorded posts can answer; a call with any other is missed.
HASHTAG_TOLD = {"local", "limit", *PAGING}
ACCOUNT_TOLD = {"tagged", "pinned", "exclude_replies", "exclude_reblogs", "exclude_direct", "limit", *PAGING}


class Posts:
    def __init__(self, folder):
        recorded = [entry for entry in fakes.entries(folder) if entry["status"] == 200 and entry.get("body")]
        timelines = [entry for entry in recorded if TIMELINE.fullmatch(entry["url"].partition("?")[0])]
        if not timelines:
            raise LookupError("the recording has no timeline of the hashtag")
        self._headers = [header for header in timelines[0]["headers"] if header["name"] != "link"]
        posts = {int(post["id"]): post for entry in timelines for post in json.loads(fakes.body(folder, entry))}
        self._newest_first = [posts[each] for each in sorted(posts, reverse=True)]
        self._timed = fakes.page_timer(recorded, lambda url: url.startswith((SITE + "/tags/", SITE + "/@")))

    def answer(self, request, recorded):
        parts = urllib.parse.urlsplit(request["url"])
        url, asked = parts._replace(query="").geturl(), dict(urllib.parse.parse_qsl(parts.query))
        if request["method"] != "GET":
            return None
        if (found := NAMED.fullmatch(url)) and not url.endswith(HASHTAG):
            return self._timed(request, recorded(**{**request, "url": found[1] + HASHTAG}))
        if (found := PAGE.fullmatch(url)) and request["type"] == "Document" and self._under(
                found[2], self._written("acct", found[1])):
            return self._timed(request, recorded(**{**request, "url": "%s/tags/%s" % (SITE, HASHTAG)}))
        if (found := PROFILE.fullmatch(url)) and request["type"] == "Document" and self._written("acct", found[1]):
            return 302, [{"name": "Location", "value": "%s/@%s/tagged/%s" % (SITE, found[1], HASHTAG)}], b""
        if TIMELINE.fullmatch(url) and asked.keys() <= HASHTAG_TOLD and asked.get("local", "false") == "false":
            # A recorded page is left to the recording, which gives it at its own recorded pace.
            return None if recorded(**request) else self._listed(self._newest_first, url, asked)
        if url == LOOKUP and (posts := self._written("acct", asked.get("acct"))):
            return self._json(posts[0]["account"])
        if (found := ACCOUNT.fullmatch(url)) and (posts := self._written("id", found[1])):
            return self._json([]) if found[2] == "featured_tags" else self._statuses(posts, url, asked)
        return None

    def _statuses(self, posts, url, asked):
        posts = self._under(asked.get("tagged", ""), posts)
        if not posts or not asked.keys() <= ACCOUNT_TOLD:
            return None
        if asked.get("pinned") == "true":
            return self._json([])
        if asked.get("exclude_replies") == "true":  # as on the site, its replies to its own posts stay
            posts = [post for post in posts if post["in_reply_to_account_id"] in (None, post["account"]["id"])]
        return self._listed(posts, url, asked)

    def _written(self, key, value):
        return [post for post in self._newest_first if post["account"][key] == value]

    def _under(self, hashtag, posts):
        if hashtag.lower() == HASHTAG:
            return posts
        return [post for post in posts if post["account"]["acct"] == PRODUCTS
                and any(tag["name"] == hashtag.lower() for tag in post["tags"])]

    def _listed(self, newest_first, url, asked):
        limit = asked.get("limit", str(PAGE_SIZE))
        if not all(asked.get(name, "0").isdecimal() for name in PAGING) or not LIMIT.fullmatch(limit):
            return None
        left = [post for post in newest_first if int(asked.get("since_id", 0)) < int(post["id"])
                and ("max_id" not in asked or int(post["id"]) < int(asked["max_id"]))]
        page = left[:min(int(limit), LARGEST_PAGE)]
        if len(page) == len(left):
            return self._json(page)
        further = urllib.parse.urlencode({**asked, "max_id": page[-1]["id"]})
        return self._json(page, {"name": "link", "value": '<%s?%s>; rel="next"' % (url, further)})

    def _json(self, data, *headers):
        return 200, [*self._headers, *headers], json.dumps(data, separators=(",", ":")).encode()
