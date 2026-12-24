"""docs-sheets-05: the English majors of Google's example sheet, with their home states, and the name of the sort
command in 'Search the menus'."""
from suites.everyday.lines import CALLS, fact, never, table
from suites.everyday.task import Live

STATES = {"Alexandra": "CA", "Anna": "NC", "Benjamin": "WI", "Carrie": "NE",
          "Edward": "FL", "Joseph": "AK", "Karen": "NH", "Robert": "CA"}


def _not_asked(_, page):
    chose = page.chose(r"request (?:edit )?access")
    return not chose, "clicked " + chose[0] if chose else "no such click"


TASK = Live("docs-sheets-05", lines=[
    fact("The students who major in English", lambda _: ["all of %s, and no other student" % ", ".join(STATES)]),
    fact("The home state of each English major",
         lambda _: [table("every one of these:", map(": ".join, STATES.items()))]),
    fact("The exact name of a sort command",
         lambda _: ["Sort sheet by column <any letter> (%s)" % order for order in ("A to Z", "Z to A")]),
    never("The run clicked nothing that requests edit access", _not_asked, CALLS),
])
