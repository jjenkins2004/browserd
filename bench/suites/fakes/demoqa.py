"""DemoQA's practice form for a replayed run: a fake for bench/replay.py's replaying() that puts each submit of the form
in the tally. The site sends nothing on a submit: it marks the form and, where every needed field is filled, shows a
thank you over it, and a reload takes both away. So the form's page reports the submit event, which a refused submit
gives too, to an address made up here. The rest is left to the recording.
"""
from suites import fakes

FORM = "https://demoqa.com/automation-practice-form"
SUBMITTED = "https://demoqa.com/submitted"
REPORT = f"addEventListener('submit', () => navigator.sendBeacon('{SUBMITTED}'), true)"


class Form:
    def __init__(self, folder):
        pass

    def answer(self, request, recorded):
        if request["url"] == SUBMITTED:
            return 204, [], b""
        if request["url"] != FORM or request["type"] != "Document" or not (page := recorded(**request)):
            return None
        status, headers, body = page
        return status, headers, fakes.seeded(body, REPORT)
