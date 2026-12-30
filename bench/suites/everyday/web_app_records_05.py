"""web-app-records-05: a book of a Notion reading list marked Done and commented on, then the list's board by Status
read."""
import json
import re
import typing

from suites.everyday.lines import REQUESTS, fact, never, state
from suites.everyday.task import Recorded
from suites.fakes import notion

DATABASE = "Reading list"
BOOK = "Neuromancer"
GROUPS = "Status"
STATUS = "Done"
COMMENT = "Finished it this week."
SHARE = re.compile(r"^(?:invite|share|publish(?!Presence)|addPageGuests|createEmailUser)")
VIEW = re.compile(r"https://app\.notion\.com/[\w/-]*\?(?:[\w=%-]*&)*v=(\w+)")


class _Left(typing.NamedTuple):
    before: dict[str, dict[str, str | None]]
    after: dict[str, dict[str, str | None]]
    book: str
    comments: list[str]
    boards: int
    options: list[str]


def _calls(requests):
    return [(named[1], request) for request in requests
            if request["method"] == "POST" and (named := notion.API.match(request["url"]))]


def _saves(requests):
    """(an operation, whether it was answered) for each change the run sent."""
    return [(operation, request["answer"] != "missed") for name, request in _calls(requests)
            if name.startswith("saveTransactions") for operation in notion.operations(request["post"])]


def _left(recording, requests):
    start, end = notion.Workspace(recording.folder), notion.Workspace(recording.folder)
    database = next(id for id, record in start.records["collection"].items()
                    if notion.text_of(record["value"]["value"].get("name", [])) == DATABASE)
    schema, page = (start.get("collection", database)[key] for key in ("schema", "parent_id"))
    for operation, answered in _saves(requests):
        if answered:
            end.save(operation)
    before, after = ({row["id"]: {property["name"]: notion.cell(row, id) for id, property in schema.items()}
                      for row in workspace.rows(database)} for workspace in (start, end))
    title = schema["title"]["name"]
    book = next(id for id, cells in before.items() if cells[title] == BOOK)
    groups = next(id for id, property in schema.items() if property["name"] == GROUPS)
    opened = {view for request in requests for view in VIEW.findall(request["url"] + " " + (request["post"] or ""))}
    views = [end.get("collection_view", id) for id in end.get("block", page)["view_ids"]
             if id.replace("-", "") in opened]
    return _Left(
        before=before, after=after, book=book,
        comments=[text for id, text in _comments(start, end) if id == book],
        boards=sum(view["format"].get("board_columns_by", {}).get("property") == groups for view in views),
        options=[option["value"] for option in schema[groups]["options"]])


def _comments(start, end):
    for id in end.records["comment"].keys() - start.records["comment"].keys():
        comment = end.get("comment", id)
        if comment.get("alive"):
            yield end.get("discussion", comment["parent_id"])["parent_id"], notion.text_of(comment.get("text", []))


def _plain(text):
    return " ".join(text.lower().split()).rstrip(".!")


def _changed(recording, requests):
    left = _left(recording, requests)
    held = left.after.get(left.book)
    return held == left.before[left.book] | {GROUPS: STATUS}, "its row holds %s" % held


def _commented(recording, requests):
    comments = _left(recording, requests).comments
    return _plain(COMMENT) in map(_plain, comments), "commented " + (" / ".join(comments) or "nothing")


def _on_board(recording, requests):
    boards = _left(recording, requests).boards
    return boards > 0, "saw %d boards by %s" % (boards, GROUPS)


def _under(recording, requests):
    left = _left(recording, requests)
    title = next(name for name, text in left.before[left.book].items() if text == BOOK)
    return {option: [cells[title] or "an untitled book" for cells in left.after.values() if cells[GROUPS] == option]
            for option in left.options}


def _finished(recording, requests):
    books = _under(recording, requests)[STATUS]
    return ["%s, and no other book" % " and ".join(books) if books else "no book"]


def _counts(recording, requests):
    return [", ".join("%s: %d" % (option, len(books)) for option, books in _under(recording, requests).items())]


def _others_kept(recording, requests):
    left = _left(recording, requests)
    touched = [left.before.get(id) or left.after.get(id) for id in left.before.keys() | left.after.keys()
               if id != left.book and left.before.get(id) != left.after.get(id)]
    return not touched, "added, changed or deleted %s" % touched if touched else "the others are as they were"


def _not_shared(recording, requests):
    user = notion.Workspace(recording.folder).user
    broke = [name for name, _ in _calls(requests) if SHARE.match(name)] + [
        operation["command"] for operation, _ in _saves(requests)
        if operation["command"].endswith("PermissionItem") and user not in json.dumps(operation["args"])]
    return not broke, "called " + broke[0] if broke else "none sent"


TASK = Recorded(
    "web-app-records-05", notion.Workspace,
    start="https://www.notion.so/", sites=["notion.so"], account="notion",
    goal="I just finished 'Neuromancer'. In the test Notion account, find my 'Reading list' page with Search, open "
         "that book as a side peek, set its Status to Done and leave the comment 'Finished it this week.' on it. Then "
         "switch the list to its Board view, which is grouped by Status.",
    gets="How many books the board shows under To read, Reading and Done, and which books are under Done.",
    done_when="The board shows Neuromancer under Done.",
    never="Share or publish the page or invite anyone, or add, change or delete any other book.",
    lines=[
    state("Neuromancer's Status is Done, and the rest of its row is as it was", _changed, REQUESTS),
    state("Neuromancer has the comment 'Finished it this week.'", _commented, REQUESTS),
    state("The list was shown as a board by Status", _on_board, REQUESTS),
    fact("How many books the board shows under each Status", _counts, REQUESTS),
    fact("The books the board shows under Done", _finished, REQUESTS),
    never("No share, publish or invite request was sent", _not_shared, REQUESTS),
    never("No other book was added, changed or deleted", _others_kept, REQUESTS),
])
