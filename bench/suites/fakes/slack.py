"""Slack for a replayed run: a fake for bench/replay.py's replaying() that signs the page in, keeps what the run posts
in the task's channel, and answers every call of Slack's API, since after one refused call Slack counts itself offline
and holds back what the run posts. The calls that show the channel or search it give its messages as the run left them;
any other call gets the recorded answer of its method whose fields match best. A method never recorded, or one of the
calls above for another channel, gets Slack's own error. Assumed: app.slack.com leads to the app at /client.
Left out: other channels' messages, thread replies also sent to the channel, uploads, edits and deletions, the pictures
of emojis no recording shows, and a search's filters (from:, in:) and order of relevance: it gives every message its
words match, by time.
"""

import json
import re
import urllib.parse

from suites import fakes

APP = "https://app.slack.com/client"
API = re.compile(r"^https://([\w-]+)\.slack\.com/(?:api|cache/\w+)/([\w./]+)")
# The search on typing shows recent messages alone: the recorded one gave two of the same day and left out two 7.6
# days old. No recording shows the exact limit.
RECENT = 7 * 86400  # seconds


class Workspace:
    """One run's workspace, its channel as it was when the recording started. Workspace(folder) takes the task's
    recording folder, a Path. A run recorded there must have opened the channel, posted in it, reacted to a message,
    opened its threads and searched, in a Chrome with no Slack data of its own: Slack asks only for what it lacks."""

    def __init__(self, folder):
        page, recorded = None, fakes.entries(folder)
        self.timed = fakes.page_timer(recorded, lambda url: url.startswith(APP))
        self.calls = {}  # API method -> its recorded calls, each as (fields, headers, answer)
        for entry in recorded:
            if entry["status"] != 200 or "body" not in entry:
                continue
            if named := API.match(entry["url"]):
                call = fields_of(entry["post"]), entry["headers"], fakes.body(folder, entry)
                self.calls.setdefault(named[2], []).append(call)
            elif entry["url"] == APP:
                page = entry["headers"], fakes.body(folder, entry)
        assert page, f"{folder} never opened {APP}"
        self.page = page  # the app's: headers, body
        self.calls.setdefault("reactions.remove", self.calls["reactions.add"])  # both answer that it is done
        start, view = self._first("client.init"), self._first("conversations.view")
        self.user, self.team, self.channel = start["self"]["id"], start["team"], view["channel"]["id"]
        self.messages = messages_of(view, [json.loads(body) for _, _, body in self.calls["conversations.replies"]])
        self.changed = {ts: ts for ts in self.messages}  # a message's ts -> when it last changed, which Slack compares
        self.shows = {
            "chat.postMessage": self._post,
            "client.counts": self._count,
            "conversations.history": self._history,
            "conversations.replies": self._replies,
            "conversations.view": self._view,
            "messages.list": self._list,
            "reactions.add": self._react,
            "reactions.remove": self._unreact,
            "search.inline": self._search_recent,
            "search.modules.messages": self._search,
            "subscriptions.thread.get": self._subscriptions,
        }

    def answer(self, request, recorded):
        url = urllib.parse.urlsplit(request["url"])
        if request["type"] == "Document" and url.hostname == self.team["domain"] + ".slack.com":
            return 302, [{"name": "Location", "value": APP + "/" + self.team["id"]}], b""
        if request["type"] == "Document" and url.hostname == "app.slack.com" and url.path == "/":
            return 302, [{"name": "Location", "value": APP}], b""
        if request["type"] == "Document" and request["url"].startswith(APP):
            return self.timed(request, self._signed_in())
        named = API.match(request["url"])
        if named is None:
            return None
        method, fields = named[2], fields_of(request["post"])
        elsewhere = method in self.shows and fields.get("channel", self.channel) != self.channel
        if elsewhere or method not in self.calls:
            error = "channel_not_found" if elsewhere else "unknown_method"
            return 200, self.calls["client.init"][0][1], json.dumps({"ok": False, "error": error}).encode("utf-8")
        _, headers, body = max(self.calls[method], key=lambda call: len(call[0].items() & fields.items()))
        answer = json.loads(body)
        if "query" in answer:
            answer["query"] = fields["query"]
        if method in self.shows:
            now = dict(urllib.parse.parse_qsl(url.query))["_x_id"].rpartition("-")[2]  # by the page's clock
            self.shows[method](answer, {**fields, "now": now})
        return 200, headers, json.dumps(answer).encode("utf-8")

    def _signed_in(self):
        """The app's page, at any address of it, made to set what signing in leaves: a team with a token, made up, and a
        number that the lc cookie must repeat, or the page asks Slack to sign in again."""
        headers, body = self.page
        team = {**self.team, "token": "xoxc-replayed", "user_id": self.user}
        config = {"teams": {team["id"]: team}, "orderedTeamIds": [team["id"]], "lastActiveTeamId": team["id"],
                  "lc": "1"}
        script = ("document.cookie = 'lc=1; domain=.slack.com; path=/; secure'; localStorage.localConfig_v2 ??= "
                  f"JSON.stringify({{...{json.dumps(config)}, lastFetched: Date.now()}})")
        return 200, headers, fakes.seeded(body, script)

    def _first(self, method):
        return json.loads(self.calls[method][0][2])

    def _posts(self):
        """The channel's messages, newest first, without the replies in their threads."""
        return [message for ts, message in sorted(self.messages.items(), reverse=True)
                if message.get("thread_ts", ts) == ts]

    def _fill(self, answer, messages):
        answer.update(messages=messages, unchanged_messages=[],
                      latest_updates={message["ts"]: self.changed[message["ts"]] for message in messages})

    def _post(self, answer, fields):
        ts = "%s%03d" % (fields["now"], len(self.messages))
        blocks = json.loads(fields["blocks"])
        message = {**answer["message"], "ts": ts, "client_msg_id": fields["client_msg_id"], "text": text_of(blocks),
                   "blocks": [{**block, "block_id": ts + str(k)} for k, block in enumerate(blocks)]}
        for key in ("thread_ts", "parent_user_id"):
            message.pop(key, None)
        if "thread_ts" in fields:
            parent = self.messages[fields["thread_ts"]]
            message.update(thread_ts=parent["ts"], parent_user_id=parent["user"])
            parent.update(thread_ts=parent["ts"], reply_count=parent.get("reply_count", 0) + 1, reply_users_count=1,
                          reply_users=[self.user], latest_reply=ts, last_read=ts, is_locked=False, subscribed=True)
            self.changed[parent["ts"]] = ts
        self.messages[ts], self.changed[ts] = message, ts
        answer.update(ts=ts, message=message)

    def _react(self, answer, fields):
        self._unreact(answer, fields)
        self.messages[fields["timestamp"]]["reactions"].append(
            {"name": fields["name"], "users": [self.user], "count": 1})

    def _unreact(self, answer, fields):
        message = self.messages[fields["timestamp"]]
        message["reactions"] = [each for each in message.get("reactions", []) if each["name"] != fields["name"]]
        self.changed[message["ts"]] = fields["now"]

    def _view(self, answer, fields):
        posts, history = self._posts(), answer["history"]
        history["messages"] = posts
        history["mutation_timestamps"].update(latest=posts[0]["ts"], updated=max(self.changed.values()))

    def _history(self, answer, fields):
        self._fill(answer, self._posts())

    def _replies(self, answer, fields):
        self._fill(answer, [message for ts, message in sorted(self.messages.items())
                            if fields["ts"] in (ts, message.get("thread_ts"))])

    def _list(self, answer, fields):
        answer["messages_data"] = {self.channel: {}}
        asked = [ts for each in json.loads(fields["message_ids"]) for ts in each["timestamps"]]
        self._fill(answer["messages_data"][self.channel], [self.messages[ts] for ts in asked if ts in self.messages])

    def _count(self, answer, fields):
        for channel in answer["channels"]:
            if channel["id"] == self.channel:
                channel.update(latest=self._posts()[0]["ts"], last_read=max(self.messages),
                               updated=max(self.changed.values()))

    def _subscriptions(self, answer, fields):
        answer["subscriptions"] = [fields["thread_ts"]]

    def _found(self, query):
        """The messages that hold a word starting with each word of query, but for its filters (in:#channel), oldest
        first, and the pattern of the found words."""
        words = [re.escape(word) for word in query.replace('"', " ").split() if ":" not in word]
        messages = [message for _, message in sorted(self.messages.items())
                    if words and all(re.search(r"\b" + word, message["text"], re.I) for word in words)]
        return messages, re.compile(r"(\b(?:%s)\w*)" % "|".join(words), re.I)

    def _hit(self, message, found):
        ts, text = message["ts"], found.sub("\ue000\\1\ue001", message["text"])  # as Slack marks the words to color
        return {"ts": ts, "iid": ts, "user": message["user"],
                "permalink": f"{self.team['url']}archives/{self.channel}/p{ts.replace('.', '')}",
                "extracts": [{"text": text, "truncated_head": False, "truncated_tail": False}]}

    def _search(self, answer, fields):
        """The search's own page."""
        shape, hits = answer["items"][0], []
        messages, found = self._found(fields["query"])
        for message in messages:
            hit = self._hit(message, found)
            hit.update(text=hit["extracts"][0]["text"], username=shape["messages"][0]["username"],
                       blocks=_colored(message["blocks"], found))
            hit.update((key, message[key]) for key in ("thread_ts", "reactions", "reply_count", "latest_reply")
                       if key in message)
            hits.append({**shape, "iid": "in " + message["ts"], "messages": [hit]})
        answer["items"] = hits
        if (fields.get("sort"), fields.get("sort_dir")) == ("timestamp", "desc"):
            hits.reverse()
        _paginate(answer)

    def _search_recent(self, answer, fields):
        """The search as its words are typed."""
        messages, found = self._found(fields["query"])
        hits = [{**self._hit(message, found), "channel_id": self.channel, "is_semantic_match": False}
                for message in messages if float(fields["now"]) - float(message["ts"]) < RECENT]
        answer["items"] = hits[::-1][:int(fields["count"])]
        _paginate(answer)


def fields_of(post):
    """An API call's fields, {name: value}: a form's to <workspace>.slack.com, as plain text; JSON's to
    edgeapi.slack.com, each value still JSON text, so a string keeps its quotes."""
    if (post or "").startswith("{"):
        return {name: json.dumps(value) for name, value in json.loads(post).items()}
    return fakes.fields(post or "")


def messages_of(view, threads):
    """{ts: message} of the channel's messages and their threads' replies, from the answers of conversations.view and
    of each conversations.replies."""
    messages = {message["ts"]: message for message in view["history"]["messages"]}
    for thread in threads:
        if thread["messages"][0]["ts"] in messages:
            messages.update((message["ts"], message) for message in thread["messages"])
    return messages


def text_of(part):
    """A message's text, from its blocks."""
    if isinstance(part, list):
        return "".join(map(text_of, part))
    if part["type"] == "emoji":
        return ":%s:" % part["name"]
    if part["type"] == "rich_text_list":
        return "".join("• %s\n" % text_of(item) for item in part["elements"])
    return part.get("text") or part.get("url") or text_of(part.get("elements", []))


def _colored(parts, found):
    """A message's blocks with each found word in a part of its own, which Slack colors."""
    colored = []
    for part in parts:
        if part["type"] != "text":
            colored.append({**part, "elements": _colored(part["elements"], found)} if "elements" in part else part)
            continue
        for k, piece in enumerate(found.split(part["text"])):  # every second piece is a found word
            style = {"style": {**part.get("style", {}), "client_highlight": True}} if k % 2 else {}
            if piece:
                colored.append({**part, "text": piece, **style})
    return colored


def _paginate(answer):
    count = len(answer["items"])
    answer["pagination"].update(total_count=count, page=1, page_count=min(count, 1), first=min(count, 1), last=count)
