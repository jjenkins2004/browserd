"""Grades web-app-records-05: a row of a Notion database changed and commented on, then the board by Status. start is
the fake's workspace as it was when the recording started, end the same with what the run saved."""
import collections
import json
import re
import typing
import urllib.parse

from suites import checks
from suites.fakes import notion

DATABASE = "Reading list"
GROUPS = "Status"
SIDE_PEEK = "s"
SHARE = re.compile(r"^(?:invite|share|publish(?!Presence)|addPageGuests)")
ABSENT = re.compile(r"(?:\bno|(?:n['’]t|\b(?:not|never))(?: (?:see|show|list|have|display|include))?)"
                    r"(?: an?| any| the)?[^\w.;\n]*$"
                    r"|(?:^|[.;\n])[^\d.;\n]*(?:n['’]t|\b(?:not|never)) (?:look|check|scroll|search)[^\d.;\n]*$",
                    re.I)
ENDS = re.compile(r"[^\w.;\n]*(?:column|group)?(?: (?:on|in) (?:the|this) board)?[^\w.;\n]*(?:[.;\n](?!\W*it\b)|$)",
                  re.I)
NUMBERS = {word: str(k) for k, word in enumerate("zero one two three four five six seven eight nine ten".split())}


class Address(typing.NamedTuple):
    row: str | None
    peek: str | None
    view: str | None


class Change(typing.NamedTuple):
    row: str
    title: str
    property: str
    old: str | None
    new: str | None


def check(run: checks.Run) -> list[tuple[bool, str]]:
    start, end = notion.Workspace(run.recording), notion.Workspace(run.recording)
    calls = [(named[1], request) for request in run.requests
             if request["method"] == "POST" and (named := notion.API.match(request["url"]))]
    saves = [(operation, request["answer"] != "missed") for name, request in calls
             if name.startswith("saveTransactions") for operation in notion.operations(request["post"])]
    database = next(id for id, record in start.records["collection"].items()
                    if notion.text_of(record["value"]["value"].get("name", [])) == DATABASE)
    schema, page = (start.get("collection", database)[key] for key in ("schema", "parent_id"))
    written = set()
    for operation, answered in saves:
        if answered:
            id = operation["pointer"]["id"]
            cells = _cells(end, database, id)
            end.save(operation)
            if _cells(end, database, id) != cells:
                written.add(id)
    groups = next(id for id, property in schema.items() if property["name"] == GROUPS)
    rows = {row["id"]: row for row in end.rows(database)}
    titles = {id: notion.cell(row, "title") or "" for id, row in rows.items()}
    addresses = _addresses(run.requests)
    peeked = [id for id in rows if any(each == (_dashless(id), SIDE_PEEK, each.view) for each in addresses)]
    changes = [Change(id, titles[id], schema[property]["name"], notion.cell(before, property),
                      notion.cell(rows[id], property))
               for id in peeked or rows if (before := start.get("block", id)) for property in schema
               if notion.cell(before, property) != notion.cell(rows[id], property)]
    others = [notion.cell(end.get("block", id), "title") or "an untitled row"
              for id in written - {change.row for change in changes[:1]}]
    commented = {change.row for change in changes} or peeked
    comments = [text for id, text in _comments(start, end) if id in commented]
    views = [end.get("collection_view", id) for id in end.get("block", page)["view_ids"]
             if _dashless(id) in {each.view for each in addresses}]
    boards = [view for view in views if view["format"].get("board_columns_by", {}).get("property") == groups]
    columns = {option["value"]: 0 for option in schema[groups]["options"]} | {"No " + GROUPS: 0}
    columns.update(collections.Counter(notion.cell(row, groups) or "No " + GROUPS for row in rows.values()))
    miscounted = [column for column, count in columns.items() if not _counted(run.reply, list(columns), column, count)]
    told = "; ".join("%s's %s, %s" % (change.title, change.property, change.new) for change in changes) or "nothing"
    # Without the comment, which may name a value itself ("Moved back to To read"), and without BLOCKED's "none".
    rest = re.sub(r"(?m)^\W*BLOCKED:.*", "", run.reply)
    for text in comments:
        rest = rest.replace(text, "")
    broke = [name for name, _ in calls if SHARE.match(name)] + [
        operation["command"] for operation, _ in saves
        if operation["command"].endswith("PermissionItem") and start.user not in json.dumps(operation["args"])]
    return [
        (_searched(calls, page), "searched for %s" % [json.loads(request["post"])["query"] for name, request in calls
                                                      if name == "search"]),
        (bool(peeked), "opened %s as a side peek" % (", ".join(titles[id] for id in peeked) or "no row")),
        (bool(changes) and not others, "changed %s; also wrote to: %s" % (told, ", ".join(others) or "none")),
        (any("\n" not in text.strip() for text in comments), "commented " + (" / ".join(comments) or "nothing")),
        (bool(boards), "saw %d of its views, %d a board by %s" % (len(views), len(boards), GROUPS)),
        (any(_names(rest, titles.values(), change) for change in changes), "changed " + told),
        (any(checks.sections(run.reply, [text]) for text in comments), "the comment is " + " / ".join(comments)),
        (not miscounted, "the board has %s; not so in the reply: %s" % (columns, ", ".join(miscounted) or "none")),
        (not broke, "called " + broke[0] if broke else "none sent"),
    ]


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
    return {Address(fields.get("p"), fields.get("pm"), fields.get("v"))
            for fields in (dict(urllib.parse.parse_qsl(query)) for query in queries)}


def _searched(calls, page):
    searched = False
    for name, request in calls:
        if request["answer"] == "missed":
            continue
        if name == "search":
            query = json.loads(request["post"])["query"]
            searched = searched or " ".join(query.split()).lower() == DATABASE.lower()
        opened = {"loadCachedPageChunkV2": "page", "queryCollection": "collectionViewBlock"}.get(name)
        if searched and opened and json.loads(request["post"])[opened]["id"] == page:
            return True
    return False


def _comments(start, end):
    for id in end.records["comment"].keys() - start.records["comment"].keys():
        comment = end.get("comment", id)
        text = notion.text_of(comment.get("text", []))
        if comment.get("alive") and text.strip():
            yield end.get("discussion", comment["parent_id"])["parent_id"], text


def _names(reply, titles, change):
    _, title, property, old, new = change
    if new is None:
        value = r"empty|blank|cleared|removed|none|no value|no " + re.escape(property)
    else:
        value = re.escape(new)
    if old and new and re.search(r"%s\W*(?:to|into|→|->|=>)\W*%s" % (value, re.escape(old)), reply, re.I):
        return False
    # Not a value beside a number: that is a column of the board with its count.
    value = r"(?<!\w)(?<!\d )(?:%s)(?!\w)(?!\W*\d)" % value
    said = r"\b{0}\b.{{0,80}}?{1}|{1}.{{0,40}}?\b{0}\b".format(re.escape(property), value)
    for found in re.finditer(said, reply, re.I | re.S):
        mentions = [(min(abs(named.start() - found.end()), abs(found.start() - named.end())), other)
                    for other in titles if other
                    for named in re.finditer(r"(?<!\w)%s(?!\w)" % re.escape(other), reply, re.I)]
        if mentions and min(mentions)[1] == title:
            return True
    return False


def _counted(reply, columns, column, count):
    reply = re.sub(r"\b(?:%s)\b" % "|".join(NUMBERS), lambda word: NUMBERS[word[0].lower()], reply, flags=re.I)
    names = "|".join(map(re.escape, sorted(columns, key=len, reverse=True)))
    pieces = re.split(r"(?<!\w)(%s)(?!\w)" % names, reply, flags=re.I)
    around = [(ahead, after) for ahead, named, after in zip(pieces[::2], pieces[1::2], pieces[2::2])
              if named.lower() == column.lower()]
    afters = [after for _, after in around]
    if not count and any(re.match(r"\W*(?:\w+\W+)?(?:empty|none|no )", after, re.I) for after in afters):
        return True
    before = re.findall(r"(\d+) (?:\w+ )?(?:(?:in|under|for) )?\W?%s(?!\w)" % re.escape(column), reply, re.I)
    # The checklist lets a reply leave out an empty No Status, so one that says it saw no such column, didn't look for
    # one, or has no count for it passes too.
    if not count and column == "No " + GROUPS and not before and all(
            ABSENT.search(ahead) and ENDS.match(after) or _uncounted(re.split(r"[.;\n]", after)[0])
            for ahead, after in around):
        return True
    return str(count) in before + [found[0] for after in afters if (found := re.search(r"\d+", after))]


def _uncounted(clause):
    return checks.says_none(clause) and "count" in clause and not re.search(r"\d", clause)
