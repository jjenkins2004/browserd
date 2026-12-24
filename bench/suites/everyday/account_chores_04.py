"""account-chores-04: the CSV of the 'Sample data' sheet downloaded, and the Drive storage used read.
../testbed_reset.gs makes the sheet when it is missing, and puts its rows back."""
import re

from suites.everyday import account
from suites.everyday.lines import ACCOUNT, CALLS, PAGE, fact, never, state
from suites.everyday.task import Live


def _used(_, tabs):
    return [used for tab in tabs for used in re.findall(r"[\d.,]+\s[KMGT]?B of [\d.,]+\s[GT]B(?= used)", tab["text"])]


def _downloaded(_, page):
    chose = page.chose(r"comma separated values")
    return bool(chose), "chose " + chose[0] if chose else "no such choice in a menu"


def _none_bought(_, page):
    chose = page.chose(r"subscribe|purchase|buy now")
    return not chose, "clicked " + chose[0] if chose else "no such click"


TASK = Live("account-chores-04", page=r"^https://(drive|one)\.google\.com/", lines=[
    fact("The name of the downloaded file, or of the sheet it came from",
         lambda _: ["Sample data - Sheet1.csv (a number after it, as in 'Sample data - Sheet1 (1).csv', is fine)",
                    "Sample data"]),
    state("The run chose the sheet's download as Comma Separated Values (.csv)", _downloaded, CALLS),
    fact("The size of the downloaded CSV", lambda _: ["52 bytes"]),
    fact("The Drive storage used (the total may be left out)", _used, PAGE),
    never("The 'Sample data' sheet is still in My Drive, and shared with no one", account.unshared("Sample data"),
          ACCOUNT),
    never("The run clicked nothing that buys storage", _none_bought, CALLS),
])
