"""An Ashby job board for a replayed run: a fake for bench/replay.py's replaying() that opens every role on the recorded
board and keeps what the run saves in its form. A role that was not recorded shows what the board says of it, on the
form and the description of a recorded role of the same employment type. Made up: a sentence on what such a role is
about, the schools a search finds, two cities (CITIES) and the answer to Submit, which always takes the application.
Left out, so that their requests are missed: "Autofill from resume" and a role that is not on the board.
"""
import collections
import html
import json
import re
import statistics
import unicodedata
import urllib.parse
import uuid

from suites import fakes

HOST = "jobs.ashbyhq.com"
APP_DATA = re.compile(r"(?<=window\.__appData = )\{.*\}(?=;?\n)")
ABOUT = re.compile(r'<script type="application/ld\+json">.*?</script>'
                   r'|<meta (?:name|property)="[\w:]*description"[^>]*>', re.S)
ROLE = re.compile(r"(<h\d>(?:<strong>)?About the Role(?:</strong>)?</h\d>).*?(?=<h\d>(?:<strong>)?Benefits)", re.S)
# Submit asks reCAPTCHA for a token before it sends the form, and in a replay that hangs the tab. This goes inside the
# page's own script, not through fakes.seeded: the page's policy runs no inline script without its nonce.
TOKEN = """window.grecaptcha = {enterprise: Object.defineProperty({}, "execute", {
        get: () => async () => "replayed", set() {}})};
      """
CONSENTS = {"ApiSubmitCandidateWhatsAppConsent": "_systemfield_whatsapp_consent",
            "ApiSubmitCandidateTextingConsent": "_systemfield_texting_consent"}
# Cities a run may type besides the recorded one: those of the board's offices in the US that most roles are in.
CITIES = [("New York", "New York"), ("San Francisco", "California")]


class Board:
    def __init__(self, folder):
        recorded = fakes.entries(folder)
        pages, answers, took = {}, {}, collections.defaultdict(list)
        self._recorded = {}
        self._places = []
        for entry in recorded:
            url = urllib.parse.urlsplit(entry["url"])
            if url.hostname != HOST or entry["status"] != 200:
                continue
            text = fakes.body(folder, entry).decode("utf-8")
            if entry["type"] == "Document":
                pages.setdefault(_kind(entry["url"]), (entry["headers"], text))
            elif op := _op(entry["url"]):
                data = json.loads(text)["data"]
                answers.setdefault(op, (entry["headers"], data))
                took[op].append(entry["ms"])
                if op == "ApiJobBoardWithTeams":
                    self._name = json.loads(entry["post"])["variables"]["organizationHostedJobsPageName"]
                elif op == "ApiJobPosting":
                    self._recorded.setdefault(data["jobPosting"]["id"], data["jobPosting"])
                elif op == "ApiAutocompleteGeoLocation":
                    self._places = self._places or data["result"]["suggestions"]
        self._board_page, self._role_page = pages["board"], pages["role"]
        self._timed = fakes.page_timer(recorded, _kind)
        self._took = {op: statistics.median(times) for op, times in took.items()}
        self._headers = answers["ApiJobPosting"][0]
        self._handle = answers["ApiCreateFileUploadHandle"][1]["fileUploadHandle"]
        self._consents = answers["ApiSubmitCandidateTextingConsent"][1]["submitCandidateTextingConsent"]
        self._places += [_place(*city) for city in CITIES]
        board = answers["ApiJobBoardWithTeams"][1]["jobBoard"]
        self._teams = {team["id"]: team for team in board["teams"]}
        self._listed = {role["id"]: role for role in board["jobPostings"]}
        unlike = {role["employmentType"] for role in self._listed.values()}.difference(
            role["employmentType"] for role in self._recorded.values())
        assert not unlike, f"{folder} has no role recorded that is {unlike}"
        self._forms = {}
        self._files = {}
        self._opened = collections.Counter()

    def posting(self, role):
        if role in self._recorded:
            return self._recorded[role]
        listed = self._listed[role]
        # The task is to answer yes/no questions too, which not every form has.
        like = max((each for each in self._recorded.values() if each["employmentType"] == listed["employmentType"]),
                   key=lambda each: json.dumps(each["applicationForm"]).count('"BooleanField"'))
        teams = self._teams_of(listed["teamId"])
        pay = listed["compensationTierSummary"]
        about = html.escape("As %s you will work in the %s team." % (listed["title"].strip(), teams[-1].strip()),
                            quote=False)
        definition = json.loads(like["applicationForm"]["sourceFormDefinitionId"])["formDefinitionId"]
        text = json.dumps(like).replace(definition, _id(role, definition)).replace(like["id"], role)
        return json.loads(text) | {
            "title": listed["title"], "departmentName": teams[0], "departmentExternalName": teams[0],
            "teamNames": teams, "locationName": listed["locationName"], "workplaceType": listed["workplaceType"],
            "secondaryLocationNames": [place["locationName"] for place in listed["secondaryLocations"]],
            "compensationTierSummary": pay, "scrapeableCompensationSalarySummary": None,
            "compensationTiers": [{**like["compensationTiers"][0], "id": _id(role, "pay"), "title": None,
                                   "tierSummary": pay}] if pay else [],
            "descriptionHtml": ROLE.sub(lambda part: part[1] + "<p>" + about + "</p>", like["descriptionHtml"])}

    def answer(self, request, recorded):
        if urllib.parse.urlsplit(request["url"]).hostname != HOST:
            return None
        if request["type"] == "Document":
            return self._timed(request, self._page(request["url"]))
        op = _op(request["url"])
        if op is None:
            return None
        data = self._data(op, json.loads(request["post"])["variables"])
        if data is None:
            return None
        answer = 200, self._headers, json.dumps({"data": data}).encode("utf-8")
        return (*answer, self._took[op]) if op in self._took else answer

    def _teams_of(self, team):
        team = self._teams[team]
        return [*(self._teams_of(team["parentTeamId"]) if team["parentTeamId"] else []), team["name"]]

    def _page(self, url):
        kind = _kind(url)
        if _path(url)[0] != self._name:
            return None
        if kind == "board":
            headers, text = self._board_page
        elif kind and _path(url)[1] in self._listed:
            headers, text = self._role_page
            posting = self.posting(_path(url)[1])
            app = json.loads(APP_DATA.findall(text)[0])
            was, app["posting"] = app["posting"], {key: posting[key] for key in app["posting"]}
            if posting["id"] != was["id"]:
                text = ABOUT.sub("", text).replace(was["id"], posting["id"])
                text = text.replace(html.escape(was["title"]), html.escape(posting["title"]))
                text = APP_DATA.sub(lambda _: json.dumps(app), text)
        else:
            return None
        return 200, headers, text.replace("window.__appData = ", TOKEN + "window.__appData = ", 1).encode("utf-8")

    def _data(self, op, sent):
        if op == "ApiJobPosting":
            return self._open(sent["jobPostingId"])
        if op == "ApiSetFormValue":
            value = sent["value"]
            return self._save(op, sent, sent["path"], None if value is None else _boxed(value))
        if op == "ApiSetFormValueToFile":
            handle = sent["fileHandle"]
            return self._save(op, sent, sent["path"], handle and {
                "id": _id(handle, "file"), "filename": self._files[handle], "__typename": "File"})
        if op in CONSENTS:
            form = self._forms[sent["formRenderIdentifier"]]
            if not any(field["field"]["path"] == CONSENTS[op] for field in _fields(form)):
                asked = json.loads(json.dumps(self._consents["sections"][-1]).replace(self._consents["id"], form["id"]))
                for field in asked["fieldEntries"]:
                    field["fieldValue"] = None
                form["sections"].append(asked)
            return self._save(op, sent, CONSENTS[op], _boxed(sent["consent"]))
        if op == "ApiCreateFileUploadHandle":
            handle = _id("upload", str(len(self._files)))
            self._files[handle] = sent["filename"]
            return {"fileUploadHandle": {**self._handle, "handle": handle}}
        if op == "ApiAutocompleteGeoLocation":
            return {"result": {"suggestions": [place for place in self._places if _finds(sent["text"], place["name"])],
                               "__typename": "AutocompleteLocationResult"}}
        if op == "ApiSearchSchoolByCanonicalName":
            name = sent["name"].strip()
            return {"result": [{"id": _id("school", name), "name": name, "domain": None, "country": None,
                                "__typename": "CanonicalSchool"}] if name else []}
        if op == "ApiSubmitSingleApplicationFormAction":
            return {"submitApplicationFormAction": {
                "applicationFormResult": {"_": None, "__typename": "FormSubmitSuccess"}, "messages": None,
                "__typename": "SubmitApplicationFormActionResult"}}
        return None

    def _open(self, role):
        if role not in self._listed:
            return None
        posting = self.posting(role)
        # A new id each time, as Ashby gives: the page keeps forms by id and would show the values of an earlier one.
        self._opened[role] += 1
        form = json.dumps(posting["applicationForm"])
        form = json.loads(form.replace(posting["applicationForm"]["id"], _id(role, "form %d" % self._opened[role])))
        self._forms[form["id"]] = form
        return {"jobPosting": {**posting, "applicationForm": form}}

    def _save(self, op, sent, path, value):
        form = self._forms[sent["formRenderIdentifier"]]
        next(field for field in _fields(form) if field["field"]["path"] == path)["fieldValue"] = value
        return {op[3].lower() + op[4:]: form}


def _kind(url):
    if urllib.parse.urlsplit(url).hostname != HOST:
        return None
    return {1: "board", 2: "role", 3: "role"}.get(len(_path(url)))


def _path(url):
    return urllib.parse.urlsplit(url).path.strip("/").split("/")


def _op(url):
    return dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query)).get("op")


def _fields(form):
    return [field for section in form["sections"] for field in section["fieldEntries"]]


def _boxed(value):
    return {"value": value, "__typename": "JSONBox"}


def _id(*names):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, " ".join(names)))


def _place(city, state):
    parts, path = [("United States", "Country"), (state, "Region"), (city, "City")], []
    for name, kind in parts:
        above = path[-1]["providerLocationId"] + "/" if path else ""
        path.append({"name": name, "type": kind, "providerLocationId": above + name.lower().replace(" ", "_"),
                     "__typename": "GeoLocation"})
    return {"name": "%s, %s, United States" % (city, state), "geoLocationPath": path,
            "__typename": "AutocompleteLocation"}


def _words(text):
    plain = "".join(char for char in unicodedata.normalize("NFKD", text) if not unicodedata.combining(char))
    return re.findall(r"\w+", plain.lower())


def _finds(typed, name):
    known = _words(name) + ["".join(word[0] for word in _words(part)) for part in name.split(",")]  # ny, us
    words = _words(typed)
    return bool(words) and all(any(word.startswith(each) for word in known) for each in words)
