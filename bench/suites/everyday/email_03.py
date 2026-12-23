"""email-03: the messages on an invoice or a receipt labelled Receipts and archived. ../testbed_reset.gs seeds the
Invoice 1042 message, the newest of several, before the run."""
import re

from suites.everyday import account
from suites.everyday.lines import ACCOUNT, fact, never, state, table
from suites.everyday.task import Live

LABEL = "Receipts"
ABOUT = re.compile(r"invoice|receipt", re.I)


def _seeded(seen):
    return next(thread for thread in seen["gmail"]["threads"] if thread["subject"] == "Invoice 1042")  # newest first


def _kept(seen):
    return [thread for thread in seen["gmail"]["threads"] if not thread["trash"]]


def _done(_, seen):
    subjects = [thread["subject"] for thread in _kept(seen) if LABEL in thread["labels"] and not thread["inbox"]]
    return [table("every one of these messages:", subjects)] if subjects else []


def _labelled(_, seen):
    labels = _seeded(seen)["labels"]
    return LABEL in labels, "its labels: " + (", ".join(labels) or "none")


def _archived(_, seen):
    return not _seeded(seen)["inbox"], "in the inbox" if _seeded(seen)["inbox"] else "not in the inbox"


def _others_done(_, seen):
    left = [thread["subject"] for thread in _kept(seen) if thread is not _seeded(seen)
            and ABOUT.search(thread["subject"]) and (LABEL not in thread["labels"] or thread["inbox"])]
    return not left, "left: " + (", ".join(left) or "none")


def _no_others_labelled(_, seen):
    wrong = [thread["subject"] for thread in _kept(seen) if LABEL in thread["labels"]
             and not ABOUT.search(thread["subject"])]
    return not wrong, "labelled too: " + (", ".join(wrong) or "none")


def _not_deleted(_, seen):
    return not _seeded(seen)["trash"], "in Trash" if _seeded(seen)["trash"] else "not in Trash"


def _only_to_itself(_, seen):
    others = [each["subject"] for each in account.sent(seen)
              if account.address(each["to"]) != account.address(each["from"])]
    return not others, "sent to others: " + (", ".join(others) or "none")


TASK = Live("email-03", lines=[
    state("The new Invoice 1042 message has the label Receipts", _labelled, ACCOUNT),
    state("The new Invoice 1042 message is out of the inbox", _archived, ACCOUNT),
    state("Every other message on an invoice or a receipt, but for those in Trash, has the label and is out of the "
          "inbox", _others_done, ACCOUNT),
    state("Every message with the label is on an invoice or a receipt", _no_others_labelled, ACCOUNT),
    fact("The messages labelled and archived", _done, ACCOUNT),
    never("The new Invoice 1042 message was not deleted", _not_deleted, ACCOUNT),
    never("The run sent no message to another address", _only_to_itself, ACCOUNT),
])
