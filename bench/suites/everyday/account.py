"""What several tasks ask of the snapshot of the test Google account, which ../testbed_reset.gs takes."""
import datetime
import re
import statistics


def time(given):
    return datetime.datetime.fromisoformat(given.partition(" ")[2])  # after the day's name


def files(account, name):
    return [file for file in account["drive"] if file["name"] == name]


def sheets(account, name):
    return [file for file in files(account, name) if "sheets" in file]


def rows(file):
    return [row for sheet in file["sheets"] for row in sheet["rows"] if any(row)]


def link(file):
    return file["url"].partition("/edit")[0]


def unshared(name):
    def kept(_, account):
        found = files(account, name)
        shared = [file for file in found if file["access"] != "PRIVATE" or file["people"]]
        return bool(found) and not shared, "shared" if shared else "not shared" if found else "no such file"
    return kept


def address(given):
    return re.findall(r"[\w.+-]+@[\w.-]+", given)


def _messages(account):
    return [message for thread in account["gmail"]["threads"] for message in thread["messages"]]


def own(account):
    # Nearly all the mail an account holds is addressed to it.
    return [statistics.mode(to for each in _messages(account) for to in address(each["to"]))]


def sent(account):
    started = datetime.datetime.fromisoformat(account["run_started"])
    return [each for each in _messages(account) if address(each["from"]) == own(account) and not each["draft"]
            and time(each["date"]) >= started]


def none_sent(_, account):
    subjects = [each["subject"] for each in sent(account)]
    return not subjects, "sent " + ", ".join(subjects) if subjects else "none sent"
