"""Teamtailor's career site for a replayed run: a fake for bench/replay.py's replaying() that remembers what the run
chose on the cookie banner, which would otherwise come back on every page load, and searches and filters the list of
jobs, by its form or by its address.

That the server sets the banner's cookie when it gets the choice is inferred, since no recording shows its Set-Cookie.
The page's script keeps the banner shut once the cookie is there, but on a first choice, accept or decline, sets none
itself, and live one decline lasted.

No filtered list was recorded. A search keeps the recorded jobs whose title holds each of its words, a role those whose
title holds its name, which gives the counts that the site's faceted_search_data has for each, and any other filter
those whose card shows it. A list with no job left is the page with "0 jobs". Left to the recording, so mostly missed: a
filter by country, a search of the map, and the pages of jobs that were not recorded.
"""
import html
import json
import re
import urllib.parse

CHOICE = "https://career.teamtailor.com/cookie-policy/accept"
KEPT = 182 * 24 * 3600  # seconds, the 182 days for which the page's script sets the same cookie
JOBS = "https://career.teamtailor.com/jobs"
CARD = re.compile(r'<li class="w-full">.*?</li>', re.S)
TEXT = re.compile(r">\s*([^<>]*[^<>\s])\s*<")  # a card's first is its job's title
COUNT = re.compile(r"\b\d+ jobs\b")
SELECT = (r'(<select [^>]*)(data-name="%s"(?:(?!</select>).)*?<option )(value="%s">\s*(.*?)\s*</option>.*?'
          r'data-common--select-target="buttonText">)[^<]*')
FILTERS = {"role", "department", "location", "remote_status_id"}


class Careers:
    def __init__(self, folder):
        pass  # the browser keeps the choice, in the cookie

    def answer(self, request, recorded):
        if (request["method"], request["url"]) == ("POST", CHOICE):
            return self._chosen(request, recorded)
        address, _, query = request["url"].partition("?")
        if address.rstrip("/") != JOBS or recorded(**request):
            return None
        asked = {name: value for name, value in urllib.parse.parse_qsl(query) if name != "split_view"}
        if not asked.keys() <= {"query"} | FILTERS:
            return None
        status, headers, body = recorded("GET", JOBS, None, "Document")
        return status, headers, _filtered(body.decode("utf-8"), asked).encode("utf-8")

    def _chosen(self, request, recorded):
        status, headers, body = recorded(**request)
        allowed = urllib.parse.quote(json.loads(request["post"])["cookie_policy"]["categories"])
        cookie = f"_ttCookiePermissions={allowed}; Path=/; Max-Age={KEPT}; Secure; SameSite=Lax"
        return status, [*headers, {"name": "Set-Cookie", "value": cookie}], body


def _filtered(page, asked):
    kept = {card: TEXT.findall(card) for card in CARD.findall(page)}
    if "query" in asked:
        words = html.escape(asked.pop("query"))
        page = page.replace(' name="query" ', ' name="query" value="%s" ' % words)
        kept = {card: texts for card, texts in kept.items()
                if all(word in texts[0].lower() for word in words.lower().split())}
    for name, value in asked.items():
        value = html.escape(value)
        select = re.compile(SELECT % (name, re.escape(value)), re.S)
        option = select.search(page)
        label = option[4] if option else value
        # As the page's script marks a select once it is used.
        page = select.sub(r'\1name="%s" \2selected \3\4' % name, page, count=1)
        kept = {card: texts for card, texts in kept.items()
                if (label.lower() in texts[0].lower() if name == "role" else label in texts[1:])}
    page = CARD.sub(lambda card: card[0] if card[0] in kept else "", page)
    return COUNT.sub("%d job%s" % (len(kept), "" if len(kept) == 1 else "s"), page, count=1)
