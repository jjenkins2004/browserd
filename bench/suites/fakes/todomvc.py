"""Playwright's TodoMVC demo for a replayed run: a fake for bench/replay.py's replaying() that sends the app's address
without its last slash on to the recorded one."""

APP = "https://demo.playwright.dev/todomvc"


class App:
    def __init__(self, folder):
        pass

    def answer(self, request, recorded):
        if request["url"] == APP:
            return 302, [{"name": "Location", "value": APP + "/"}], b""
        return None
