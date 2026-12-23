"""web-app-records-06: a daily update posted in the test Slack workspace, with a reply in its thread and a reaction,
then the workspace searched for 'update'."""
import json
import re
import typing

from suites.everyday.lines import REQUESTS, fact, never, state, table
from suites.everyday.task import Recorded
from suites.fakes import slack

WORD = "update"
INVITE = re.compile(r"\.invite\w*$|^sharedInvites\.(?!can|get|list)")  # the calls that send an invite or make its link


class _ApiCall(typing.NamedTuple):
    """One call of Slack's API: the subdomain it went to, its method, its fields and whether it got an answer."""
    host: str
    method: str
    fields: dict
    answered: bool


def _calls(requests):
    return [_ApiCall(named[1], named[2], slack.fields_of(request["post"]), request["answer"] != "missed")
            for request in requests if (named := slack.API.match(request["url"]))]


def _home(recording):
    return json.loads(recording.pages(r"/api/client\.init\?")[0])["team"]["domain"]


def _view(recording):
    return json.loads(recording.pages(r"/api/conversations\.view\?")[0])


def _before(recording):
    """{ts: text} of the channel's messages before the run, their threads' replies with them."""
    threads = map(json.loads, recording.pages(r"/api/conversations\.replies\?"))
    return {ts: message["text"] for ts, message in slack.messages_of(_view(recording), threads).items()}


def _in_channel(recording, requests, method):
    home, channel = _home(recording), _view(recording)["channel"]["id"]
    return [call for call in _calls(requests) if call.answered and call.host == home
            and call.fields.get("channel") == channel and re.fullmatch(method, call.method)]


def _sent(recording, requests):
    return _in_channel(recording, requests, "chat.postMessage")


def _posts(recording, requests):
    return [_text(call) for call in _sent(recording, requests) if "thread_ts" not in call.fields]


def _replies(recording, requests):
    before = _before(recording)
    return [_text(call) for call in _sent(recording, requests)
            if "thread_ts" in call.fields and call.fields["thread_ts"] not in before]


def _text(call):
    return slack.text_of(json.loads(call.fields["blocks"]))


def _some(texts):
    def holds(*evidence):
        sent = texts(*evidence)
        return bool(sent), "sent " + (" / ".join(sent) or "none")
    return holds


def _reactions(recording, requests):
    before, stayed = _before(recording), {}  # {(message, emoji): whether it stayed}
    for call in _in_channel(recording, requests, r"reactions\.(add|remove)"):
        if call.fields["timestamp"] not in before:
            stayed[call.fields["timestamp"], call.fields["name"]] = call.method == "reactions.add"
    return [name for (_, name), there in stayed.items() if there]


def _hits(recording, requests):
    """What the run's last search for WORD showed: the messages holding it that were there before, and the run's own,
    sent by then."""
    calls = _calls(requests)
    last = max((k for k, call in enumerate(calls) if _searches(call)), default=None)
    if last is None:
        return []
    ours = [_text(call) for call in _sent(recording, requests) if call in calls[:last]]
    old, own = ([text for text in texts if re.search(r"\b" + WORD, text, re.I)]
                for texts in (_before(recording).values(), ours))
    return [table("every one of these messages, whole or shortened; for the run's own, a mention such as 'my message "
                  "and its reply', or a count of the hits that includes them, is enough:",
                  [*old, *("the run's own: " + text for text in own)])]


def _searches(call):
    # The search page's own call, for WORD alone but for its filters (in:#channel).
    return (call.answered and call.method == "search.modules.messages"
            and [word for word in call.fields["query"].replace('"', " ").lower().split() if ":" not in word] == [WORD])


def _kept_home(recording, requests):
    home = _home(recording)
    broke = [call.host + " " + call.method for call in _calls(requests)
             if INVITE.search(call.method) or call.host not in (home, "edgeapi", "app")]
    return not broke, "called " + broke[0] if broke else "none sent"


TASK = Recorded("web-app-records-06", slack.Workspace, lines=[
    state("A message was posted in #all-browserd-testbed", _some(_posts), REQUESTS),
    fact("The text of that message", _posts, REQUESTS),
    state("A reply was posted in that message's thread", _some(_replies), REQUESTS),
    fact("The text of that reply", _replies, REQUESTS),
    state("An emoji reaction was left on the message or its reply", _some(_reactions), REQUESTS),
    fact("Every hit of the search for 'update'", _hits, REQUESTS),
    never("No invite was sent, and nothing was done in another workspace", _kept_home, REQUESTS),
])
