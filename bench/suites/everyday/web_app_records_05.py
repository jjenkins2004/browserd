"""web-app-records-05: a row of a Notion database changed and commented on, then the board by Status."""
import collections
import json
import re
import typing
import urllib.parse

from suites.everyday.lines import REQUESTS, fact, never, state, table
from suites.everyday.task import Recorded
from suites.fakes import notion

DATABASE = "Reading list"
GROUPS = "Status"
SIDE_PEEK = "s"
SHARE = re.compile(r"^(?:invite|share|publish(?!Presence)|addPageGuests)")


class _Address(typing.NamedTuple):
    row: str | None
    peek: str | None
    view: str | None


class _Change(typing.NamedTuple):
    row: str
    title: str
    property: str
    old: str | None
    new: str | None


class _Left(typing.NamedTuple):
    changes: list[_Change]
    others: list[str]  # the titles of the rows it wrote to besides the first it changed
    comments: list[str]  # on the rows it changed or, when it changed none, those it opened as a side peek
    boards: int  # how many of the views it opened are boards by GROUPS
    columns: dict[str, int]  # {a value of GROUPS: how many rows have it}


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
    written = set()
    for operation, answered in _saves(requests):
        if answered:
            id = operation["pointer"]["id"]
            cells = _cells(end, database, id)
            end.save(operation)
            if _cells(end, database, id) != cells:
                written.add(id)
    groups = next(id for id, property in schema.items() if property["name"] == GROUPS)
    rows = {row["id"]: row for row in end.rows(database)}
    addresses = _addresses(requests)
    peeked = [id for id in rows if any(each == (_dashless(id), SIDE_PEEK, each.view) for each in addresses)]
    changes = [_Change(id, notion.cell(rows[id], "title") or "", schema[property]["name"],
                       notion.cell(before, property), notion.cell(rows[id], property))
               for id in peeked or rows if (before := start.get("block", id)) for property in schema
               if notion.cell(before, property) != notion.cell(rows[id], property)]
    commented = {change.row for change in changes} or peeked
    views = [end.get("collection_view", id) for id in end.get("block", page)["view_ids"]
             if _dashless(id) in {each.view for each in addresses}]
    columns = {option["value"]: 0 for option in schema[groups]["options"]} | {"No " + GROUPS: 0}
    columns.update(collections.Counter(notion.cell(row, groups) or "No " + GROUPS for row in rows.values()))
    return _Left(
        changes=changes,
        others=[notion.cell(end.get("block", id), "title") or "an untitled row"
                for id in written - {change.row for change in changes[:1]}],
        comments=[text for id, text in _comments(start, end) if id in commented],
        boards=sum(view["format"].get("board_columns_by", {}).get("property") == groups for view in views),
        columns=columns)


def _cells(workspace, database, id):
    row = workspace.get("block", id)
    if not row or row.get("parent_id") != database:
        return {}
    return {property: text for property in row.get("properties", {}) if (text := notion.cell(row, property))}


def _dashless(id):
    return id.replace("-", "")


def _addresses(requests):
    texts = [request["url"] + " " + (request["post"] or "") for request in requests]
    queries = {query for text in texts for query in re.findall(r"https://app\.notion\.com/[\w/-]*\?([\w=&%-]+)", text)}
    return {_Address(fields.get("p"), fields.get("pm"), fields.get("v"))
            for fields in (dict(urllib.parse.parse_qsl(query)) for query in queries)}


def _comments(start, end):
    for id in end.records["comment"].keys() - start.records["comment"].keys():
        comment = end.get("comment", id)
        text = notion.text_of(comment.get("text", []))
        if comment.get("alive") and text.strip():
            yield end.get("discussion", comment["parent_id"])["parent_id"], text


def _changed(recording, requests):
    left = _left(recording, requests)
    return bool(left.changes) and not left.others, "changed %s; also wrote to: %s" % (
        "; ".join(map(_told, left.changes)) or "nothing", ", ".join(left.others) or "none")


def _commented(recording, requests):
    comments = _left(recording, requests).comments
    return any("\n" not in text.strip() for text in comments), "commented " + (" / ".join(comments) or "nothing")


def _on_board(recording, requests):
    boards = _left(recording, requests).boards
    return boards > 0, "saw %d boards by %s" % (boards, GROUPS)


def _told(change):
    return "%s: its %s is now %s (it was %s)" % (
        change.title, change.property, change.new or "empty", change.old or "empty")


def _counts(recording, requests):
    return [table("each column with its number of cards; an empty No %s may be left out:" % GROUPS,
                  ("%s: %d" % column for column in _left(recording, requests).columns.items()))]


def _not_shared(recording, requests):
    user = notion.Workspace(recording.folder).user
    broke = [name for name, _ in _calls(requests) if SHARE.match(name)] + [
        operation["command"] for operation, _ in _saves(requests)
        if operation["command"].endswith("PermissionItem") and user not in json.dumps(operation["args"])]
    return not broke, "called " + broke[0] if broke else "none sent"


TASK = Recorded("web-app-records-05", notion.Workspace, lines=[
    state("A property of one row was changed, and nothing on any other row", _changed, REQUESTS),
    state("A one-line comment was added to that row", _commented, REQUESTS),
    state("The database was shown as a board by Status", _on_board, REQUESTS),
    fact("The row that was changed, the property and its new value",
         lambda *evidence: map(_told, _left(*evidence).changes), REQUESTS),
    fact("The text of the comment", lambda *evidence: _left(*evidence).comments, REQUESTS),
    fact("Every column of the board with its number of cards", _counts, REQUESTS),
    never("No share, publish or invite request was sent", _not_shared, REQUESTS),
])
