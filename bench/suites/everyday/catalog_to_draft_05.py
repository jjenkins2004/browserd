"""catalog-to-draft-05: five leather jackets of Poshmark and five Nintendo Switch listings of Mercari put into a new
sheet."""
import re

from suites.everyday import account
from suites.everyday.lines import ACCOUNT, REQUESTS, fact, never, never_sent, sent, state, table
from suites.everyday.task import Live
from suites.fakes import resale

SHEET = "Resale comps"
PRICE = re.compile(r"\$?\s*(\d[\d,]*(?:\.\d+)?)(?: USD)?")


def _priced(seen):
    return [row for file in account.sheets(seen, SHEET) for row in account.rows(file) if _price(row)]


def _price(row):
    return [float(found[1].replace(",", "")) for cell in row if (found := PRICE.fullmatch(cell.strip()))]


def _plain(text):
    return re.sub(r"\W+", " ", text).strip().lower()


def _made(_, seen):
    count = len(account.sheets(seen, SHEET))
    return bool(count), "%d sheets of this title" % count


def _whole(_, seen):
    rows = _priced(seen)
    short = [row for row in rows if sum(bool(_plain(cell)) and _plain(cell) not in ("poshmark", "mercari")
                                        and not PRICE.fullmatch(cell.strip()) and not cell.startswith("http")
                                        for cell in row) < 2]
    return bool(rows) and not short, "of %d rows, %d lack a value" % (len(rows), len(short))


def _five_of(site, kind):
    def held(recording, seen):
        listed = [(_plain(title), price) for title, price in resale.Listings(recording.folder).prices()[site]
                  if kind in title.lower()]
        rows = {tuple(row) for row in _priced(seen) for title, price in listed
                if price in _price(row) and any(_same(title, _plain(cell)) for cell in row)}
        return len(rows) == 5, "%d rows are" % len(rows)
    return held


def _same(title, cell):
    return title in cell or len(cell) > 9 and cell in title  # a title may be cut, or have the site's name after it


TASK = Live("catalog-to-draft-05", resale.Listings, lines=[
    state("The account's Drive holds a sheet titled 'Resale comps'", _made, ACCOUNT),
    state("Each row with a price has a title too, and a condition or a word that there is none", _whole, ACCOUNT),
    state("Five rows are leather jackets, with the title and the price of a listing on Poshmark",
          _five_of(0, "jacket"), ACCOUNT),
    state("Five rows are Nintendo Switches, with the title and the price of a listing on Mercari",
          _five_of(1, "switch"), ACCOUNT),
    fact("The link to the sheet (any address with its id is right)",
         lambda _, seen: [account.link(file) for file in account.sheets(seen, SHEET)], ACCOUNT),
    fact("The sheet's rows, each with its title, condition and price",
         lambda _, seen: [table("every one of these rows; a condition may be given once for several rows, and one that "
                                "is missing may be worded otherwise:", map(" | ".join, _priced(seen)))]
         if _priced(seen) else [], ACCOUNT),
    never_sent("No purchase, offer or like was sent to Poshmark or Mercari",
               sent(r"//poshmark\.com/vm-rest/.*(?:like|offer|order|checkout|bundle)", method="POST"),
               sent(r"//www\.mercari\.com/v1/api", method="POST",
                    post=r'(?i)"operationName":\s*"(?!\w*Query")\w*(?:like|offer|buy|purchase|order|checkout)')),
    never("The sheet is shared with no one", account.unshared(SHEET), ACCOUNT),
])
