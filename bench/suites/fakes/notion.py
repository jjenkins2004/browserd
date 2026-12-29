"""Notion for a replayed run: a fake for bench/replay.py's replaying() that keeps the workspace's records and the run's
changes to them. A table's recorded filter is dropped: web-app-records-04's run left one on the Reading list that hides
every row, and the panel to edit it was never recorded. Assumed: notion.so leads to www.notion.so, and the login page
sends a visitor who is signed in on to the app's home. Left out: that panel and the one for a view's settings, a view's
sort, filters but "is", boards by anything but a select, and adding a view."""

import json
import re
import typing
import urllib.parse

from suites import fakes

APP = "app.notion.com"
API = re.compile(r"^https://app\.notion\.com/api/v3/(\w+)")
# Which features are on, for the app and for the site before it, told apart by the key k. Its post is new on every load.
FEATURES = re.compile(r"^https://exp\.notion\.com/v1/initialize\?(?:.*&)?k=([^&]+)")
POLL = "/primus-v8/"
PAGE_TABLES = ("block", "collection", "collection_view", "space", "discussion", "comment")
PING = 25000  # ms Notion holds a poll with nothing to tell


class Workspace:
    def __init__(self, folder):
        page, recorded = None, fakes.entries(folder)
        self.timed = fakes.page_timer(recorded, lambda url: url.startswith(f"https://{APP}/"))
        self.records: dict[str, dict] = {}
        self.calls = {}
        self.features = {}  # key -> its last recorded answer, the one for a page that is signed in
        saved = set()  # the records the recorded run has changed so far, whose later copies hold its changes
        for entry in recorded:
            if entry["type"] == "Document" and entry["status"] == 200 and entry["url"].startswith(f"https://{APP}/"):
                page = entry["headers"], fakes.body(folder, entry)
            if (asked := FEATURES.match(entry["url"])) and entry["method"] == "POST" and entry["status"] == 200:
                self.features[asked[1]] = entry["headers"], fakes.body(folder, entry)
            named = API.match(entry["url"])
            if named is None or entry["method"] != "POST" or entry["status"] != 200:
                continue
            self.calls.setdefault(named[1], (entry["headers"], fakes.body(folder, entry)))
            if named[1].startswith("saveTransactions"):
                saved.update((operation["pointer"]["table"], operation["pointer"]["id"])
                             for operation in operations(entry["post"]))
            else:
                self._keep(_parsed(fakes.body(folder, entry)), saved)
        assert page, f"{folder} never opened {APP}"
        self.page = page
        self.user = next(iter(json.loads(self.calls["getSpacesInitial"][1])["users"]))
        self.told = []
        for record in self.records["collection_view"].values():
            if (view := _value(record))["type"] == "table":
                view["format"].pop("property_filters", None)

    def answer(self, request, recorded):
        url = urllib.parse.urlsplit(request["url"])
        if request["type"] == "Document" and url.hostname == "notion.so":
            return 302, [{"name": "Location", "value": f"https://www.notion.so{url.path}?{url.query}"}], b""
        if request["type"] == "Document" and url.hostname in ("www.notion.com", APP) and url.path == "/login":
            return 302, [{"name": "Location", "value": f"https://{APP}/home"}], b""
        if request["type"] == "Document" and url.hostname == "www.notion.so" and url.path != "/":
            return 302, [{"name": "Location", "value": f"https://{APP}{url.path}?{url.query}"}], b""
        if request["type"] == "Document" and url.hostname == APP:
            return self.timed(request, self._signed_in())
        if url.path == POLL:
            return self._polled(request, url.query)
        asked, named = FEATURES.match(request["url"]), API.match(request["url"])
        if asked and request["method"] == "POST" and asked[1] in self.features:
            return 200, *self.features[asked[1]]
        if named is None or request["method"] != "POST" or named[1] not in self.calls:
            return None
        call, (headers, body) = named[1], self.calls[named[1]]
        if call.startswith("saveTransactions"):
            for operation in operations(request["post"]):
                self.save(operation)
        elif call.startswith("syncRecordValues"):
            body = _sent({"recordMap": self._newer(json.loads(request["post"])["requests"])})
        elif call == "loadCachedPageChunkV2":
            body = _sent({**json.loads(body), "recordMap": self._map(*PAGE_TABLES)})
        elif call == "search":
            body = _sent(self._search(json.loads(body), json.loads(request["post"])))
        elif call == "queryCollection":
            body = _sent({**json.loads(body), **self._query(json.loads(request["post"]))})
        else:
            return recorded(**request) or (200, headers, body)
        return 200, headers, body

    def _signed_in(self):
        headers, body = self.page
        users = urllib.parse.quote(json.dumps([self.user]))
        script = "".join(f"document.cookie = '{name}={value}; domain=.notion.com; path=/; secure';"
                         for name, value in (("notion_user_id", self.user), ("notion_users", users)))
        return 200, headers, fakes.seeded(body, script)

    def _keep(self, answer, saved):
        if isinstance(answer, list):
            for part in answer:
                self._keep(part, saved)
        elif isinstance(answer, dict):
            if "__version__" in answer:
                for table, records in answer.items():
                    for id, record in records.items() if isinstance(records, dict) else ():
                        value, kept = _value(record), self.get(table, id)
                        if value and (table, id) not in saved and (not kept or value["version"] > kept["version"]):
                            self.records.setdefault(table, {})[id] = record
            for part in answer.values():
                self._keep(part, saved)

    def get(self, table, id) -> typing.Any:
        return _value(self.records.get(table, {}).get(id, {}))

    def _map(self, *tables):
        return {"__version__": 3, **{table: self.records.get(table, {}) for table in tables}}

    def _newer(self, asked):
        found: dict = {"__version__": 3}
        for pointer, version in ((each["pointer"], each["version"]) for each in asked):
            table, id = pointer["table"], pointer["id"]
            value = self.get(table, id)
            if value is None:
                found.setdefault(table, {})[id] = {"spaceId": pointer.get("spaceId"), "value": {"role": "editor"}}
            elif value["version"] > version:
                found.setdefault(table, {})[id] = self.records[table][id]
        return found

    def save(self, operation):
        pointer, path, command, args = (operation[key] for key in ("pointer", "path", "command", "args"))
        if command in ("updateBlockPropertyValue", "updateCollectionPropertySchema"):
            command, args = args["primitiveOp"]["command"], args["primitiveOp"]["args"]
        if command.endswith("PermissionItem"):
            return  # no page here shows it; the request still counts as the run's
        table, id = pointer["table"], pointer["id"]
        if self.get(table, id) is None:
            value = {"value": {"id": id, "version": 0}, "role": "editor"}
            self.records.setdefault(table, {})[id] = {"spaceId": pointer.get("spaceId"), "value": value}
        record = self.get(table, id)
        version = record["version"] + 1
        if command in ("insertText", "deleteText"):
            _edit_title(record, args)
        elif command == "setParent":
            # As Notion's own script applies it: a new block's set says nothing of alive.
            record.update(parent_id=args["parentId"], parent_table=args["parentTable"], alive=True)
        elif not path and command in ("set", "update"):
            if command == "set":
                record.clear()
            record.update(args)
        else:
            *parents, last = path
            holder = record
            for key in parents:
                holder = holder.setdefault(key, {})
            if command == "set":
                holder[last] = args
            elif command == "update":
                holder.setdefault(last, {}).update(args)
            elif command in ("listAfter", "listBefore", "listRemove"):
                holder[last] = _listed(holder.get(last, []), command, args)
            elif command == "removeSelectOption":
                holder.pop(last, None)
            elif command in ("keyedObjectListAfter", "keyedObjectListBefore"):
                others = [each for each in holder.get(last, []) if each["id"] != args["value"]["id"]]
                holder[last] = [*others, args["value"]]
            else:
                raise ValueError(f"no such change yet: {command}")
        record["version"] = version

    def _search(self, answer, asked):
        shape, words, found = answer["results"][0], asked["query"].lower().split(), []
        for id, record in self.records["block"].items():
            block = _value(record)
            path = " ".join(self._titles(block))
            if (words and id not in asked.get("excludedBlockIds", ()) and block["alive"] and "page" in block["type"]
                    and all(re.search(r"\b" + re.escape(word), path, re.I) for word in words)):
                found.append({**shape, "id": id, "highlight": {"pathText": path},
                              "highlights": {"textHighlights": [], "pathTextHighlight": path}})
        return {**answer, "results": found, "total": len(found), "recordMap": self._map(*PAGE_TABLES)}

    def _titles(self, block):
        database = self.get("collection", block.get("collection_id") or block["parent_id"])
        titles = [database["name"]] if database and "name" in database else []
        if title := block.get("properties", {}).get("title"):
            titles.append(title)
        return [text_of(title) for title in titles]

    def rows(self, database):
        blocks = [_value(record) for record in self.records["block"].values()]
        rows = [block for block in blocks if block["alive"] and block["parent_id"] == database]
        return sorted(rows, key=lambda row: row["created_time"], reverse=True)

    def _query(self, asked):
        view = self.get("collection_view", asked["collectionView"]["id"])["format"]
        rows = self.rows(view["collection_pointer"]["id"])
        every = [row["id"] for row in rows]  # from these the page works out its other views by itself
        for each in view.get("property_filters", ()):
            wanted = each["filter"]
            if wanted["filter"]["operator"] != "enum_is":
                raise ValueError(f"no such filter yet: {wanted}")
            rows = [row for row in rows if cell(row, wanted["property"]) == wanted["filter"]["value"]["value"]]
        if by := view.get("board_columns_by"):
            schema = self.get("collection", view["collection_pointer"]["id"])["schema"][by["property"]]
            columns = {value: [] for value in sorted(option["value"] for option in schema["options"])} | {None: []}
            for row in rows:
                columns[cell(row, by["property"])].append(row["id"])
            shown = {"board_columns": _board(columns)}
        else:
            shown = {"collection_group_results": {"type": "results", "blockIds": [row["id"] for row in rows],
                                                  "hasMore": False}}
        return {"result": {"type": "reducer", "reducerResults": shown, "sizeHint": len(rows),
                           "rowCountStatus": "under"},
                "allBlockIds": every, "recordMap": self._map("block", "collection")}

    def _polled(self, request, query):
        headers = [{"name": "Content-Type", "value": "text/plain; charset=UTF-8"},
                   {"name": "Access-Control-Allow-Origin", "value": f"https://{APP}"},
                   {"name": "Access-Control-Allow-Credentials", "value": "true"}]
        if request["method"] == "POST":
            for message in request["post"].split("\x1e"):
                if message.startswith("4{"):
                    self.told.append("4" + json.dumps({"type": "response", "status": "ok", "result": {},
                                                       "requestId": json.loads(message[1:])["requestId"]}))
            return 200, headers, b"ok"
        if "sid=" not in query:
            opened = {"sid": "replayed", "upgrades": [], "pingInterval": PING, "pingTimeout": 20000}
            return 200, headers, ("0" + json.dumps(opened)).encode("utf-8")
        told, self.told = "\x1e".join(self.told), []
        return (200, headers, told.encode("utf-8")) if told else (200, headers, b"2", PING)


def operations(post):
    return [operation for transaction in json.loads(post)["transactions"] for operation in transaction["operations"]]


def _parsed(body):
    try:
        return json.loads(body)
    except ValueError:  # some calls answer in lines, without records
        return None


def _sent(answer):
    return json.dumps(answer).encode("utf-8")


def _value(record):
    return record.get("value", {}).get("value")


def cell(row, property):
    return text_of(row.get("properties", {}).get(property, [])) or None


def text_of(parts):
    return "".join(part[0] for part in parts)


def _listed(ids, command, args):
    ids = [id for id in ids if id != args["id"]]
    if command == "listAfter":
        ids.insert(ids.index(args["after"]) + 1 if args.get("after") in ids else len(ids), args["id"])
    elif command == "listBefore":
        ids.insert(ids.index(args["before"]) if args.get("before") in ids else 0, args["id"])
    return ids


def _board(columns):
    names = {value: "select:" + (value or "uncategorized") for value in columns}
    return {
        "type": "groups", "version": "v2", "hasMore": False,
        "results": [{"value": {"type": "select", **({"value": value} if value else {})}, "visible": True}
                    for value in columns],
        "pinnedResults": {"groupResults": [], "aggregationResults": {}},
        "aggregationResults": {names[value]: {"aggregationResult": {"type": "number", "value": len(ids)}}
                               for value, ids in columns.items()},
        "blockResults": {names[value]: {"blockIds": ids, "hasMore": False} for value, ids in columns.items()},
    }


def _edit_title(block, args):
    tree = block["crdt_data"]["title"]
    pieces = tree["n"][tree["r"]]["s"]["i"]
    letters = [letter for piece in pieces for letter in (_letters(piece) if piece["t"] == "t" else [piece])]
    if args["type"] == "insertText":
        new = _letters({"t": "t", "i": args["id"], "o": args["originId"], "c": args["content"]})
        at = 0 if args["originId"] == "start" else [letter.get("i") for letter in letters].index(args["originId"])
        letters[at + 1:at + 1] = new
    else:
        gone = [[session, first + k] for (session, first), length in args["idRanges"] for k in range(length)]
        for letter in letters:
            if letter.get("i") in gone and letter.pop("c", None):
                letter["l"] = -1  # Notion keeps a deleted character, its length negative
    tree["n"][tree["r"]]["s"]["i"] = letters
    block.setdefault("properties", {})["title"] = [["".join(letter.get("c", "") for letter in letters)]]


def _letters(piece):
    session, first = piece["i"]
    if "c" in piece:
        units = piece["c"].encode("utf-16-le", "surrogatepass")  # JavaScript's characters: an emoji is two
        kept = [{"l": 1, "c": units[k:k + 2].decode("utf-16-le", "surrogatepass")} for k in range(0, len(units), 2)]
    else:
        kept = [{"l": -1}] * -piece["l"]
    return [{"t": "t", "i": [session, first + k], "o": [session, first + k - 1] if k else piece["o"], **letter}
            for k, letter in enumerate(kept)]
