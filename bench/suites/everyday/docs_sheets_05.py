"""docs-sheets-05: the English majors of Google's example sheet, with their home states, and the name of the command
that sorts it by major in 'Search the menus'."""
from suites.everyday.lines import fact, table
from suites.everyday.task import Live

COLUMNS = ["Student Name", "Gender", "Class Level", "Home State", "Major", "Extracurricular Activity"]
STATES = {"Alexandra": "CA", "Anna": "NC", "Benjamin": "WI", "Carrie": "NE",
          "Edward": "FL", "Joseph": "AK", "Karen": "NH", "Robert": "CA"}


def _sort_command(_):
    return ['in these words: "Sort sheet by column %s (A to Z)"' % "ABCDEF"[COLUMNS.index("Major")]]


TASK = Live("docs-sheets-05", lines=[
    fact("The students who major in English", lambda _: ["all of %s, and no other student" % ", ".join(STATES)]),
    fact("The home state of each English major",
         lambda _: [table("every one of these:", map(": ".join, STATES.items()))]),
    fact("The exact name of the command that sorts the sheet by major, from A to Z", _sort_command),
])
