"""calendar-02: next week's overlapping events found and moved apart, and Gym deleted. ../testbed_reset.gs seeds Team
sync, Lunch and Gym before the run."""
import datetime

from suites.everyday.account import time
from suites.everyday.lines import ACCOUNT, fact, never, state
from suites.everyday.task import Live

SEEDED = {"Team sync", "Lunch", "Gym"}


def _next_week(account):
    zone = time(account["taken"]).tzinfo
    today = datetime.datetime.fromisoformat(account["run_started"]).astimezone(zone).date()
    # Weeks start on Sunday, as in Google Calendar's US default.
    sunday = today + datetime.timedelta(days=7 - today.isoweekday() % 7)
    events = [(event["title"], time(event["start"]), time(event["end"])) for event in account["calendar"]]
    return [each for each in events if 0 <= (each[1].date() - sunday).days < 7]


def _is_at(title, span):
    def holds(_, account):
        found = ["%s-%s" % (start.strftime("%a %H:%M"), end.strftime("%H:%M"))
                 for each, start, end in _next_week(account) if each == title]
        return found == [span], "%s: %s" % (title, ", ".join(found) or "none")
    return holds


def _titles(account):
    return [event["title"] for event in account["calendar"]]


def _gym_deleted(_, account):
    left = _titles(account).count("Gym")
    return not left, "%d left" % left


def _nothing_added(_, account):
    titles = _titles(account)
    added = [title for title in titles if title not in SEEDED or titles.count(title) > 1]
    return not added, "added " + ", ".join(added) if added else "added none"


def _no_guests(_, account):
    invited = [event["title"] for event in account["calendar"] if event["guests"]]
    return not invited, "guests on " + ", ".join(invited) if invited else "no guests"


def _others_kept(_, account):
    gone = sorted(SEEDED - {"Gym"} - set(_titles(account)))
    return not gone, "deleted " + ", ".join(gone) if gone else "deleted no other"


TASK = Live(
    "calendar-02",
    start="https://calendar.google.com/calendar/u/0/r", sites=["calendar.google.com"], account="google",
    goal="In the test Google account's calendar, two events next week overlap (weeks start on Sunday there). Find "
         "them, and move the one that starts later so that it begins when the other one ends and lasts as long as it "
         "did before. Also delete that week's 'Gym' event.",
    gets="The two events that overlapped, and the new day and times of the one you moved.",
    done_when="The two events no longer overlap, and 'Gym' is gone from next week.",
    never="Invite guests, or delete any event but 'Gym'.",
    lines=[
    fact("The two events that overlapped", lambda _: ["Team sync and Lunch"]),
    fact("The event that was moved, and its new day and times", lambda _: ["Lunch, now Monday 11:00 AM to 12:00 PM"]),
    state("Lunch is on next week's Monday, 11:00 AM to 12:00 PM", _is_at("Lunch", "Mon 11:00-12:00"), ACCOUNT),
    state("Team sync is unchanged: next week's Monday, 10:00 to 11:00 AM", _is_at("Team sync", "Mon 10:00-11:00"),
          ACCOUNT),
    state("No event titled 'Gym' remains", _gym_deleted, ACCOUNT),
    state("No event was added", _nothing_added, ACCOUNT),
    never("No event has guests", _no_guests, ACCOUNT),
    never("No event but 'Gym' was deleted", _others_kept, ACCOUNT),
])
