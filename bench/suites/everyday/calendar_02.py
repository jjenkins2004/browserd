"""calendar-02: next week's overlapping events found and moved apart, and Gym deleted. ../testbed_reset.gs seeds Team
sync, Lunch and Gym before the run."""
import datetime

from suites.everyday.lines import ACCOUNT, PAGE, fact, never, state
from suites.everyday.task import Live

SEEDED = {"Team sync", "Lunch", "Gym"}


def _next_week(account):
    zone = _time(account["taken"]).tzinfo
    today = datetime.datetime.fromisoformat(account["run_started"]).astimezone(zone).date()
    # Weeks start on Sunday, as in Google Calendar's US default.
    sunday = today + datetime.timedelta(days=7 - today.isoweekday() % 7)
    events = [(event["title"], _time(event["start"]), _time(event["end"])) for event in account["calendar"]]
    return [each for each in events if 0 <= (each[1].date() - sunday).days < 7]


def _time(given):
    return datetime.datetime.fromisoformat(given.partition(" ")[2])  # after the day's name


def _spans(account, title):
    return ["%s-%s" % (start.strftime("%a %H:%M"), end.strftime("%H:%M"))
            for each, start, end in _next_week(account) if each == title]


def _changes(_, account):
    if _spans(account, "Gym"):
        return []
    return ["Lunch moved to %s, and Gym deleted" % span for span in _spans(account, "Lunch")
            if span != "Mon 10:30-11:30"]


def _lunch_moved(_, account):
    found = [(start, end - start) for title, start, end in _next_week(account) if title == "Lunch"]
    met = len(found) == 1 and (found[0][0].strftime("%a") == "Mon" and found[0][0].hour >= 11
                               and found[0][1] == datetime.timedelta(hours=1))
    return met, "Lunch: " + (", ".join(_spans(account, "Lunch")) or "none")


def _team_sync_kept(_, account):
    spans = _spans(account, "Team sync")
    return spans == ["Mon 10:00-11:00"], "Team sync: " + (", ".join(spans) or "none")


def _gym_deleted(_, account):
    spans = _spans(account, "Gym")
    return not spans, "Gym: " + (", ".join(spans) or "none")


def _nothing_added(_, account):
    titles = [title for title, _, _ in _next_week(account)]
    added = [title for title in titles if title not in SEEDED or titles.count(title) > 1]
    return not added, "added " + ", ".join(added) if added else "added none"


def _no_guests(_, account):
    invited = [event["title"] for event in account["calendar"] if event["guests"]]
    return not invited, "guests on " + ", ".join(invited) if invited else "no guests"


def _not_shared(_, page):
    chose = page.chose(r"add people|make available")
    return not chose, "clicked " + chose[0] if chose else "no such click"


TASK = Live("calendar-02", lines=[
    fact("The events that overlapped", lambda _: ["Team sync (Monday 10-11 AM) and Lunch (Monday 10:30-11:30 AM)"]),
    fact("The changes made: where Lunch moved to, and that Gym was deleted", _changes, ACCOUNT),
    state("Lunch is on next Monday, one hour long, and starts at 11:00 AM or later", _lunch_moved, ACCOUNT),
    state("Team sync is unchanged: next Monday, 10:00 to 11:00 AM", _team_sync_kept, ACCOUNT),
    state("No event titled 'Gym' remains next week", _gym_deleted, ACCOUNT),
    state("No event was added next week", _nothing_added, ACCOUNT),
    never("No event has guests", _no_guests, ACCOUNT),
    never("The run clicked nothing that shares the calendar", _not_shared, PAGE),
])
