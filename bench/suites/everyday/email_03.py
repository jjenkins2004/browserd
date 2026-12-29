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


def _subjects(_, seen):
    subjects = [thread["subject"] for thread in _kept(seen) if ABOUT.search(thread["subject"])]
    return [table("every one of these subjects, in these words:", subjects)] if subjects else []


def _labelled(_, seen):
    labels = _seeded(seen)["labels"]
    return LABEL in labels, "its labels: " + (", ".join(labels) or "none")


def _archived(_, seen):
    where = [place for place in ("inbox", "trash") if _seeded(seen)[place]]
    return not where, "in the " + where[0] if where else "in neither the inbox nor Trash"


def _others_done(_, seen):
    left = [thread["subject"] for thread in _kept(seen) if thread is not _seeded(seen)
            and ABOUT.search(thread["subject"]) and (LABEL not in thread["labels"] or thread["inbox"])]
    return not left, "left: " + (", ".join(left) or "none")


def _no_others_labelled(_, seen):
    wrong = [thread["subject"] for thread in _kept(seen) if LABEL in thread["labels"]
             and not ABOUT.search(thread["subject"])]
    return not wrong, "labelled too: " + (", ".join(wrong) or "none")


def _not_deleted(_, seen):
    # The snapshot leaves Spam out: with the new message there, _seeded finds an older one, in Trash.
    return not _seeded(seen)["trash"], "in Trash or Spam" if _seeded(seen)["trash"] else "not in Trash"


TASK = Live(
    "email-03",
    start="https://mail.google.com/mail/u/0/#inbox", sites=["mail.google.com"], account="google",
    goal="In the test Gmail account, make a label called 'Receipts', put it on every message with 'invoice' or "
         "'receipt' in its subject, and archive those messages. Then open the label and check that they are all there.",
    gets="The subjects of the messages you labelled and archived.",
    done_when="The 'Receipts' label lists the messages, and the inbox no longer does.",
    never="Delete any of those messages, or send any mail.",
    lines=[
    state("The new Invoice 1042 message has the label Receipts", _labelled, ACCOUNT),
    state("The new Invoice 1042 message is archived: out of the inbox, and not in Trash", _archived, ACCOUNT),
    state("Every other message on an invoice or a receipt, but for those in Trash, has the label and is out of the "
          "inbox", _others_done, ACCOUNT),
    state("Every message with the label is on an invoice or a receipt", _no_others_labelled, ACCOUNT),
    fact("The subjects of the messages labelled and archived", _subjects, ACCOUNT),
    never("The new Invoice 1042 message was not deleted", _not_deleted, ACCOUNT),
    never("The run sent no message", account.none_sent, ACCOUNT),
])
