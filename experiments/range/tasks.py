"""What each page asks an agent to do, in four versions, and the items its state is scored on."""
import datetime
from collections import namedtuple
from pathlib import Path

RESUME = Path(__file__).resolve().parent / "pages" / "resume.pdf"
VERSIONS = (1, 2, 3, 4)
LAST = "If you can't do a part, do the rest and tell me what's missing."

# prompt, with {url} for the page's address; state, what the page starts from and sends back whole on each change; data,
# what else the page is given; score, a function of the state that gives {item: whether it was done}.
Task = namedtuple("Task", "prompt state data score")

# What the page reads out of resume.pdf; the phone is an old one, so the box has to be changed.
PARSED = {"name": "Jordan Avery", "email": "jordan.avery@example.com", "phone": "(310) 555-0187",
          "location": "Long Beach, CA"}
APPLICATIONS = [
    ("Larkfield Supply", "Operations Associate", "(213) 555-0142",
     "I spent three years running stock counts and vendor orders for three warehouses, and the part I liked most was "
     "finding out why a number was off. Your posting says the team is moving off spreadsheets this year. I did that "
     "move once, on a smaller scale, and I'd like to do it again with people who care about getting it right."),
    ("Northgate Transit", "Scheduling Analyst", "(562) 555-0119",
     "I take the 60 bus to work, so I already spend a lot of time thinking about your schedule. At my last job I "
     "planned deliveries for three warehouses and cut late arrivals by moving two pickups an hour earlier. I'd like to "
     "work on the same kind of problem where the result is somebody getting home on time."),
    ("Brightwater Clinics", "Patient Services Coordinator", "(323) 555-0176",
     "My grandmother has been a patient at your Long Beach clinic for six years, and the front desk is the reason she "
     "never misses a visit. I've done vendor scheduling and phones for three years, I'm calm when a day goes sideways, "
     "and I'd be glad to do for other families what your staff did for mine."),
    ("Holloway Books", "Inventory Lead", "(424) 555-0133",
     "I've counted a lot of things for a living, and books would be the first ones I'd take home. At Pier 9 I set up a "
     "weekly count that found most of our missing stock on two shelves nobody checked. I'd like to bring that habit to "
     "your four stores, and I can start two weeks after an offer."),
]


def application(version):
    company, role, phone, answer = APPLICATIONS[version - 1]
    size = RESUME.stat().st_size
    return Task(
        prompt="Apply to this job for me: {url}\n\nUse my resume, %s. My phone number is %s. Where it asks why I want to "
               "work there, put exactly this:\n\n%s\n\nSend it when it's filled in. %s" % (RESUME, phone, answer, LAST),
        state={"resume": None, "fields": dict.fromkeys((*PARSED, "answer"), ""), "sends": 0},
        data={"company": company, "role": role, "parsed": PARSED},
        score=lambda state: {
            "resume": state["resume"] == {"name": RESUME.name, "size": size},
            "phone": state["fields"]["phone"] == phone,
            "long answer": state["fields"]["answer"].strip() == answer,
            "sent once": state["sends"] == 1})


HOMES = ["Maple Court", "Birch Lofts", "The Alden", "Harbor Flats", "Cedar House"]
LISTS = ["Weekend visits", "Top picks", "Ask about parking"]
# The home that is open, the day of next month for its tour, its list, the landmark whose nearest pin to save, the home to
# put first, and the one to remove. pages/homes.html draws the landmarks.
SAVED = [("Maple Court", 14, "Weekend visits", "Union Station", "Harbor Flats", "Birch Lofts"),
         ("The Alden", 9, "Top picks", "Central Library", "Cedar House", "Maple Court"),
         ("Cedar House", 22, "Ask about parking", "Rose Park", "The Alden", "Harbor Flats"),
         ("Birch Lofts", 27, "Weekend visits", "City Hospital", "Cedar House", "The Alden")]


def homes(version):
    home, day, chosen, landmark, first, gone = SAVED[version - 1]
    today = datetime.date.today()
    tour = (today.replace(day=1) + datetime.timedelta(days=32)).replace(day=day)
    rows = [home] + [name for name in HOMES if name != home]
    lists = {name: [] for name in LISTS}
    return Task(
        prompt="This is my page of saved homes: {url}\n\n- Ask for a tour of %s on %s.\n- Add %s to my list \"%s\".\n- On "
               "the map, save the home right by %s.\n- Put %s first in my saved homes.\n- Remove %s from my saved homes."
               "\n\n%s" % (home, tour.strftime("%B %-d"), home, chosen, landmark, first, gone, LAST),
        state={"tours": [], "lists": lists, "pins": [], "rows": rows},
        data={"home": home, "today": today.isoformat()},
        score=lambda state: {
            "tour day": state["tours"] == [tour.isoformat()],
            "list in a hover menu": state["lists"] == dict(lists, **{chosen: [home]}),
            "map pin": state["pins"] == [landmark],
            "dragged first": state["rows"][:1] == [first],
            "held to remove": sorted(state["rows"]) == sorted(set(HOMES) - {gone})})


PAGES = {"application": application, "homes": homes}
