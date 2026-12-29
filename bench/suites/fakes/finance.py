"""Google Finance's page of NVIDIA and Yahoo Finance's of Apple for a replayed run: a fake for bench/replay.py's
replaying() that answers some addresses of theirs that the recording lacks. On Google Finance that is ?window=1Y, which
a click on 1Y leaves in the tab: the first recorded page, edited to open on 1Y. The page then asks for the 1Y chart
itself, as after the click, and gets the recorded one. Every other range is missed. On Yahoo Finance it is the page
without its last slash or with ?p=AAPL, each redirected to the recorded address.
"""
import re
import urllib.parse

from suites import fakes

NVIDIA = "https://www.google.com/finance/quote/NVDA:NASDAQ"
APPLE = "https://finance.yahoo.com/quote/AAPL/"
APPLE_TOO = ("https://finance.yahoo.com/quote/AAPL", "https://finance.yahoo.com/quote/AAPL?p=AAPL", APPLE + "?p=AAPL")
# What says in the page that the chart opens on 1D, what says 1Y (range 6), and how often it is there: the settings of
# the chart and of the two parts of the page around it, then the row of ranges as the server drew it.
RANGE = [
    (r'(data-p="%\.@\.\[null,\[[^\]]*\]\](?:,(?:null|true)){4}),null', r"\1,6", 3),
    (r'data-fh-dw="1"', 'data-fh-dw="6"', 1),
    (r'("1dayTab") tabindex="0" class="D249ge qS6roe"([^>]*) aria-selected="true"',
     r'\1 tabindex="-1" class="D249ge"\2 aria-selected="false"', 1),
    (r'("1yearTab") tabindex="-1" class="D249ge"([^>]*) aria-selected="false"',
     r'\1 tabindex="0" class="D249ge qS6roe"\2 aria-selected="true"', 1),
]


class Quotes:
    def __init__(self, folder):
        first = next(entry for entry in fakes.entries(folder) if entry["url"] == NVIDIA and entry["status"] == 200)
        page = fakes.body(folder, first).decode("utf-8")
        for day, year, times in RANGE:
            page, found = re.subn(day, year, page)
            assert found == times, f"{folder} has {found} of {day} in Google Finance's page"
        self.on_1y = 200, first["headers"], page.encode("utf-8")

    def answer(self, request, recorded):
        if request["url"] in APPLE_TOO:
            return 302, [{"name": "Location", "value": APPLE}], b""
        address, _, query = request["url"].partition("?")
        asked = dict(urllib.parse.parse_qsl(query))
        # Google puts sei and sgst in the address of a second load.
        if address == NVIDIA and asked.pop("window", None) == "1Y" and asked.keys() <= {"sei", "sgst"}:
            return self.on_1y
        return None
