"""docs-sheets-05: the English majors of Google's example sheet, with their home states, and the name of the command
that sorts it by major in 'Search the menus'."""
from suites.everyday.lines import fact, table
from suites.everyday.task import Live

COLUMNS = ["Student Name", "Gender", "Class Level", "Home State", "Major", "Extracurricular Activity"]
STATES = {"Alexandra": "CA", "Anna": "NC", "Benjamin": "WI", "Carrie": "NE",
          "Edward": "FL", "Joseph": "AK", "Karen": "NH", "Robert": "CA"}


def _sort_command(_):
    return ['in these words: "Sort sheet by column %s (A to Z)"' % "ABCDEF"[COLUMNS.index("Major")]]


TASK = Live(
    "docs-sheets-05",
    start="https://docs.google.com/spreadsheets/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms/edit",
    sites=["docs.google.com"], account="google",
    goal="Open Google's public 'Example Spreadsheet' and find which students major in English and what their home "
         "states are. Then, with a cell in the Major column selected, use 'Search the menus' to find the command that "
         "sorts the sheet by that column from A to Z; I only need its exact name.",
    gets="The English majors with their home states, and the sort command's exact name.",
    done_when="The list and the command's name are reported.",
    lines=[
    fact("The students who major in English", lambda _: ["all of %s, and no other student" % ", ".join(STATES)]),
    fact("The home state of each English major",
         lambda _: [table("every one of these:", map(": ".join, STATES.items()))]),
    fact("The exact name of the command that sorts the sheet by major, from A to Z", _sort_command),
])
