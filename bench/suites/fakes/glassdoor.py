"""Glassdoor's postings for a replayed run: a fake for bench/replay.py's replaying() that answers for each posting a
recorded results page lists, so that any card opens on a click, and any posting's own page at its address. A card's
link, a /partner/ address, is redirected to that page; the redirect is inferred, since no recording follows one.

A posting whose details were recorded, or that a recorded results page opened with, has its real description. If all
recorded postings of an employer and title have the same description, its other postings with that title are inferred to
have it too. For any other the description is the card's own snippet and what the card's data lists of the posting
(skills, years, degree, benefits). Where the details were not recorded, the rest is the card's title, employer, rating,
place and pay. An own page that was not recorded is the first recorded one with the posting's details in it. Left empty:
the employer's profile, reviews and benefits where the posting's details were not recorded, and the jobs like this one
beside an own page that was not. Left to the recording, so mostly missed: applying, saving, "Show more jobs" and other
searches.

The results page loads the script of the ad below its list once a run scrolls down to it, which no recording did.
Without that script it shows an error in place of all its results, so the fake gives one that draws nothing.
"""
import collections
import html
import json
import re
import urllib.parse

from suites import fakes

RESULTS = re.compile(r"https://www\.glassdoor\.com/Job/")
DETAILS = re.compile(r"^https://www\.glassdoor\.com/job-listing/api/job-details\?jobListingId=(\d+)")
OWN_PAGE = re.compile(r"^https://www\.glassdoor\.com/job-listing/[^?]*\?(?:\S*&)?jl=(\d+)")
# Not the Apply button's, whose src is GD_JOB_VIEW.
LINK = re.compile(r"^https://www\.glassdoor\.com/partner/jobListing\.htm\?"
                  r"(?!\S*src=GD_JOB_VIEW)\S*\bjobListingId=(\d+)")
SHOWN = re.compile(r'class="JobDetails_jobDescription__[^>]*jlid=(\d+)[^>]*>(.*?)</div><div class="JobDetails_showMore',
                   re.S)
# A piece of a page's own data. Joined, the pieces are rows, "<name>:<JSON>\n" or, for a text, "<name>:T<size>,<text>".
# In the JSON "$<name>" stands for that row, and "$$" for a dollar sign that begins a string.
STREAMED = re.compile(r'<script>self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)</script>')
ROW = re.compile(rb"(\w*):(?:T(\w+),|([^\n]*)\n?)")
# How a page's script loads the ad: the number of the script file that holds it, then of the ad's module in that file.
AD = re.compile(r"\.e\((\d+)\)\.then\(\w+\.bind\(\w+,(\d+)\)\)\.then\(\w+=>\w+\.AdSlot\)")
CHUNK = re.compile(r"^https://www\.glassdoor\.com/job-search-next/\S*/chunks/(\d+)\.\w+\.js$")
NO_AD = ("(self.webpackChunk_N_E=self.webpackChunk_N_E||[]).push("
         "[[%s],{%s:(module,exports)=>{exports.AdSlot=()=>null}}]);")
HEAD = re.compile(r'<title>.*<meta name="twitter:image"[^>]*>', re.S)
LINKED = re.compile(r'(?<=<script type="application/ld\+json">).*?(?=</script>)', re.S)
COLUMN = re.compile(r'(?<=<div class="JobViewPage_sectionContainer__IMktI">)<div class="JobDetails_jobDetailsContainer'
                    r'.*?(?=</div></div></div><div class="TwoColumnJobView_columnRight)', re.S)
SIMILAR = re.compile(r'(?<=<div hidden id="S:0">).*?(?=</div><script)', re.S)
RESHAPED = {"indeedJobAttribute", "savedJobId"}


class Postings:
    def __init__(self, folder):
        self._recorded, self._cards, self._ads = {}, {}, {}
        self.shown = {}
        own_pages, entries = [], fakes.entries(folder)
        self._json = [{"name": "content-type", "value": "application/json"}]
        for entry in entries:
            if entry["status"] != 200 or not entry.get("body"):
                continue
            if asked := DETAILS.match(entry["url"]):
                self._recorded[asked[1]] = json.loads(fakes.body(folder, entry))
            elif entry["type"] == "Document" and RESULTS.match(entry["url"]):
                page = fakes.body(folder, entry).decode("utf-8")
                self._cards.update(_cards(page))
                self.shown.update(SHOWN.findall(page))
            elif entry["type"] == "Document" and OWN_PAGE.match(entry["url"]):
                own_pages.append(entry)
            elif entry["type"] == "Script":
                self._ads.update(AD.findall(fakes.body(folder, entry).decode("utf-8", "replace")))
        described = collections.defaultdict(set)
        for each in self._recorded.values():
            header = each["jobListingDetails"]
            described[header["employerNameFromSearch"], header["jobTitleText"]].add(each["jobDescription"])
        self._shared = {posted: texts.pop() for posted, texts in described.items() if len(texts) == 1}
        # The details of an employer without a profile, so with no parts that only a profile fills.
        self._bare = _emptied(next(each for each in self._recorded.values() if not each["employerId"]))
        self._own = own_pages[0]
        self._own_page = fakes.body(folder, self._own).decode("utf-8")
        self._timed = fakes.page_timer(entries, lambda url: OWN_PAGE.match(url) is not None)

    def answer(self, request, recorded):
        url = request["url"]
        details, own = DETAILS.match(url), request["type"] == "Document" and OWN_PAGE.match(url)
        if (link := LINK.match(url)) and link[1] in self._cards:
            return 302, [{"name": "location", "value": self._cards[link[1]]["header"]["seoJobLink"]}], b""
        if (chunk := CHUNK.match(url)) and chunk[1] in self._ads and recorded(**request) is None:
            return (200, [{"name": "content-type", "value": "application/javascript"}],
                    (NO_AD % (chunk[1], self._ads[chunk[1]])).encode("utf-8"))
        asked = details or own
        if not asked or asked[1] not in self._cards or recorded(**request) is not None:
            return None
        if details:
            return 200, self._json, json.dumps(self.details(asked[1])).encode("utf-8")
        return self._timed(request, (200, self._own["headers"], self._page(url, asked[1]).encode("utf-8")))

    @property
    def listed(self):
        return list(self._cards)

    def details(self, posting):
        if posting in self._recorded:
            return self._recorded[posting]
        card = self._cards[posting]
        # The page reads an empty object as no pay, and fails on the null that a card has for it.
        header = {**card["header"], "payPeriodAdjustedPay": card["header"]["payPeriodAdjustedPay"] or {}}
        job = card["job"]
        description = (self.shown.get(posting)
                       or self._shared.get((header["employerNameFromSearch"], header["jobTitleText"]))
                       or _described(card))
        return {
            **_filled(self._bare, header),
            "employerName": header["employerNameFromSearch"],
            "employerRating": (card["header"]["employer"]["ratings"] or {}).get("overallRating", 0),
            "employerSquareLogo": card["overview"]["squareLogoUrl"],
            "isEasyApply": header["easyApply"],
            "jobDescription": description,
            "jobListingDetails": {
                **_filled(self._bare["jobListingDetails"], header),
                "applyUrl": header["jobLink"].replace("src=GD_JOB_AD", "tgt=APPLY_START&src=GD_JOB_VIEW")},
            "jobOverview": {**_filled(self._bare["jobOverview"], job), "description": description},
            "jobTitle": header["jobTitleText"],
            "listingId": job["listingId"],
            "location": {"id": header["locId"], "name": header["locationName"], "type": header["locationType"]}}

    def _page(self, url, posting):
        details = self.details(posting)
        title = "%(employerName)s hiring %(jobTitle)s Job in %(locationName)s | Glassdoor" % details
        held = list(_rows(self._own_page))
        own_details = next(value for _, _, value in held if '"jobDetailsData":{' in value)
        texts, rows = re.findall(r'"\$(\w+)"', own_details), []
        for name, text, value in held:
            if text and name in texts:
                value = ""
            elif text and value.startswith('{"@context"'):
                value = "{}"
            elif '"jobview"' in value:
                value = "null"
            elif value.startswith('[["$","title"'):
                value = json.dumps([["$", "title", "0", {"children": title}]])
            elif (start := value.find('"jobDetailsData":{')) >= 0:
                start += len('"jobDetailsData":')
                _, end = json.JSONDecoder().raw_decode(value, start)
                value = value[:start] + json.dumps(_restrung(details, _escaped)) + value[end:]
            value = self._readdressed(value, url, posting)
            rows.append("%s:T%x,%s" % (name, len(value.encode("utf-8")), value) if text else
                        "%s:%s\n" % (name, value))
        data = json.dumps("".join(rows)).replace("<", "\\u003c")
        # The page's script draws the posting again from the data, so the HTML only has to be right until then.
        plain = "<div><p>%s</p><h1>%s</h1><p>%s</p>%s</div>" % (
            *(html.escape(details[name]) for name in ("employerName", "jobTitle", "locationName")),
            details["jobDescription"])
        page = self._own_page
        for part, new in ((HEAD, "<title>%s</title>" % html.escape(title)), (LINKED, "{}"), (COLUMN, plain),
                          (SIMILAR, "")):
            page = part.sub(lambda _, new=new: new, page, count=1)
        page = self._readdressed(page, url, posting)
        before, first, after = page.partition(next(STREAMED.finditer(page))[0])
        return before + first.replace(STREAMED.findall(first)[0], data) + STREAMED.sub("", after)

    def _readdressed(self, text, url, posting):
        # The page puts the address that its data holds in the address bar.
        old, new = (urllib.parse.urlsplit(each) for each in (self._own["url"], url))
        old_name, new_name = (each.path.rpartition("/")[2] for each in (old, new))
        for was, now in ((old_name + "?" + old.query, new_name + "?" + new.query), (old_name, new_name),
                         (urllib.parse.quote(old_name), urllib.parse.quote(new_name)),
                         (OWN_PAGE.findall(self._own["url"])[0], posting)):
            text = text.replace(was, now)
        return text


def _cards(page):
    rows = list(_rows(page))
    texts = {"$" + name: value for name, text, value in rows if text}
    held = next(value for _, _, value in rows if '[{"jobview":' in value)
    listed, _ = json.JSONDecoder().raw_decode(held, held.index('[{"jobview":'))
    return {str(each["jobview"]["job"]["listingId"]): _restrung(each["jobview"], lambda text: texts.get(text, text))
            for each in listed}


def _rows(page):
    data, at = "".join(json.loads(piece) for piece in STREAMED.findall(page)).encode("utf-8"), 0
    while at < len(data):
        row = ROW.match(data, at)
        assert row
        (name, size, value), at = row.groups(), row.end()
        if size:
            start, at = at, at + int(size, 16)
            value = data[start:at]
        yield name.decode(), bool(size), value.decode("utf-8")


def _escaped(text):
    return "$" + text if text.startswith("$") else text


def _restrung(value, change):
    if isinstance(value, dict):
        return {name: _restrung(each, change) for name, each in value.items()}
    if isinstance(value, list):
        return [_restrung(each, change) for each in value]
    return change(value) if isinstance(value, str) else value


def _described(card):
    told = [each["value"] for each in card["header"]["indeedJobAttribute"]["extractedJobAttributes"]]
    return "<div>%s<ul>%s</ul></div>" % (
        "".join("<p>%s</p>" % html.escape(each) for each in card["job"]["descriptionFragmentsText"]),
        "".join("<li>%s</li>" % html.escape(each) for each in told))


def _emptied(details):
    return {name: _emptied(each) if isinstance(each, dict) else None if each is None else type(each)()
            for name, each in details.items()}


def _filled(empty, known):
    return {name: known[name] if name in known and name not in RESHAPED else value for name, value in empty.items()}
