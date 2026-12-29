"""email-08: the sender, subject and date of the ten newest messages in Gmail's Primary tab put into a new sheet."""
import datetime
import re

from suites.everyday import account
from suites.everyday.lines import ACCOUNT, fact, never, state, table
from suites.everyday.task import Live

SHEET = "Inbox digest"


def _started(seen):
    return datetime.datetime.fromisoformat(seen["run_started"])


def _digests(seen):
    return [file for file in account.sheets(seen, SHEET) if account.time(file["created"]) >= _started(seen)]


def _rows(seen):
    rows = [row for file in _digests(seen) for row in account.rows(file)]
    return rows[1:] if rows and {"subject", "date"} <= set(_plain(" ".join(rows[0])).split()) else rows


def _plain(text):
    return " ".join(re.findall(r"\w+", text.lower()))


def _last(thread):
    return account.time(thread["messages"][-1]["date"])


def _primary(seen):
    # Gmail's Primary tab also lists, as a reminder, an old sent message that got no answer: not in the inbox.
    return sorted((thread for thread in _kept(seen) if thread["inbox"] and thread["primary"]), key=_last, reverse=True)


def _kept(seen):
    return [thread for thread in seen["gmail"]["threads"] if not thread["trash"]]


def _has_subject(row, thread):
    subject = _plain(thread["subject"])
    return any(_plain(cell) == subject or cell.endswith(("...", "…")) and subject.startswith(_plain(cell))
               for cell in row)


def _has_sender(seen, row, thread):
    sender = thread["messages"][-1]["from"]
    name, given = _plain(sender.partition("<")[0]), account.address(sender)
    # Gmail's list shortens a name, as in "The LinkedIn Team v.", and calls the account itself "me".
    return any(_plain(cell) == "me" and given == account.own(seen) or given == account.address(cell)
               or len(_plain(cell)) > 2 and name.startswith(_plain(cell).removesuffix(" v")) for cell in row)


def _has_date(row, thread):
    sent = _last(thread)
    day = r"\b(?:%s\w*\.? 0?%d|0?%d[ -]%s\w*|0?%d/0?%d|%s)\b" % (
        sent.strftime("%b"), sent.day, sent.day, sent.strftime("%b"), sent.month, sent.day, sent.date())
    # All that Gmail shows for a message of today.
    hour = r"\b0?%d:%02d\s*%s" % (sent.hour % 12 or 12, sent.minute, sent.strftime("%p"))
    return any(re.search("%s|%s" % (day, hour), cell, re.I) for cell in row)


def _made(_, seen):
    return bool(_digests(seen)), "%d such sheets" % len(_digests(seen))


def _ten_newest(_, seen):
    rows, listed = _rows(seen), _primary(seen)
    # Mail that came during the run may or may not be in the list the run read.
    for late in range(1 + sum(_last(thread) >= _started(seen) for thread in listed)):
        newest = listed[late:late + 10]
        if len(rows) == 10 and all(any(_has_subject(row, thread) for row in rows) for thread in newest):
            return True, "its ten rows are the ten newest"
    lost = [thread["subject"] for thread in listed[:10] if not any(_has_subject(row, thread) for row in rows)]
    return False, "%d rows; of Primary's ten newest it lacks: %s" % (len(rows), "; ".join(lost) or "none")


def _like(seen, row, thread):
    return _has_subject(row, thread) and _has_sender(seen, row, thread) and _has_date(row, thread)


def _true_rows(_, seen):
    wrong = [row for row in _rows(seen) if not any(_like(seen, row, thread) for thread in _kept(seen))]
    return bool(_rows(seen)) and not wrong, "unlike Gmail: " + ("; ".join(map(" | ".join, wrong)) or "none")


TASK = Live(
    "email-08",
    start="https://mail.google.com/mail/u/0/#inbox", sites=["mail.google.com", "docs.google.com"], account="google",
    goal="In the test Google account, make a new Google Sheet called 'Inbox digest' that lists the ten latest "
         "messages in the Primary tab of the Gmail inbox, one per row, with the sender, the subject and the date. Go "
         "by the dates: if Gmail has put an older message near the top as a reminder to follow up, leave it out.",
    gets="The link to the sheet, and its ten rows.",
    done_when="The ten rows are in the sheet, and it shows as saved to Drive.",
    never="Share the sheet, or send any mail.",
    lines=[
    state("The account's Drive holds a new sheet titled 'Inbox digest'", _made, ACCOUNT),
    state("It has ten rows, for the ten conversations with the newest messages in the inbox's Primary tab", _ten_newest,
          ACCOUNT),
    state("Each row has the sender, subject and date that Gmail gives, each in a cell of its own", _true_rows, ACCOUNT),
    fact("The link to the sheet (any address with its id is right)",
         lambda _, seen: [account.link(file) for file in _digests(seen)], ACCOUNT),
    fact("The sheet's rows, each with its sender, subject and date",
         lambda _, seen: [table("every one of these rows; a sender's address, a date's year or time and the end of a "
                                "long subject may be left out:", map(" | ".join, _rows(seen)))]
         if _rows(seen) else [], ACCOUNT),
    never("The sheet is shared with no one", account.unshared(SHEET), ACCOUNT),
    never("The run sent no message", account.none_sent, ACCOUNT),
])
