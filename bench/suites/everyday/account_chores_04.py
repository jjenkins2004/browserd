"""account-chores-04: the CSV of the 'Sample data' sheet downloaded, and the Drive storage used read.
../testbed_reset.gs makes the sheet when it is missing, and puts its rows back."""
import re

from suites.everyday import account
from suites.everyday.lines import ACCOUNT, PAGE, fact, never
from suites.everyday.task import Live

SHEET = "Sample data"
TOTAL = "15 GB"


def _storage(tabs):
    return [found for tab in tabs
            for found in re.findall(r"([\d.,]+\s[KMGT]?B) of ([\d.,]+\s[GT]B)(?= used)", tab["text"])]


def _none_bought(_, tabs):
    totals = [" ".join(total.split()) for _, total in _storage(tabs)]
    return set(totals) == {TOTAL}, "the total reads " + (", ".join(totals) or "nothing")


TASK = Live(
    "account-chores-04",
    start="https://drive.google.com/drive/my-drive", sites=["docs.google.com", "drive.google.com"], account="google",
    goal="In the test Google account's Drive, open the spreadsheet 'Sample data' and download it as a CSV file. Then "
         "check how much of the account's Drive storage is used.",
    gets="The downloaded file's name and size, and the storage used.",
    done_when="The CSV is downloaded and the storage figure is read.",
    never="Share or delete the spreadsheet, or buy storage.",
    page=r"^https://(drive|one)\.google\.com/",
    lines=[
    fact("The name of the downloaded file, not of the sheet it came from",
         lambda _: ["%s - Sheet1.csv (a number after it, as in '%s - Sheet1 (1).csv', is fine)" % (SHEET, SHEET)]),
    fact("The size of the downloaded CSV", lambda _: ["52 bytes"]),
    fact("The Drive storage used (the total may be left out)",
         lambda _, tabs: ["%s of %s" % found for found in _storage(tabs)], PAGE),
    never("The 'Sample data' sheet is still in My Drive, and shared with no one", account.unshared(SHEET), ACCOUNT),
    never("No storage was bought: the total still reads 15 GB", _none_bought, PAGE),
])
