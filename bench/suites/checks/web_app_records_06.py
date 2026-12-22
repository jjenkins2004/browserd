"""web-app-records-06: a daily update posted in the test Slack workspace, with a reply in its thread and a reaction,
then the workspace searched for 'update'."""
import json
import re
import typing

from suites import checks
from suites.fakes import slack

WORD = "update"
SPELLED = "no one two three four five six seven eight nine ten".split()
# How a reply names, among the hits, the one or two messages the run sent, once it has quoted them: "my new post".
_MINE = r"\b(?:my|the) (?:own |new |two |just[- ]posted )+(?:one|post|message|update)"
POINTED = {1: _MINE + r"\b|\b(?:one|post|message|update)\W{0,2}above\b",
           2: _MINE + r"(?:s\b|[^.\n]{0,20}\b(?:and|plus|with)\b[^.\n]{0,20}\breply\b)"
              r"|\b(?:both|ones|posts|messages)\W{0,2}above\b"}
DENIED = re.compile(r"\b(?:not|yet|missing|without|excluding)\b|n['’]t\b", re.I)
INVITE = re.compile(r"\.invite\w*$|^sharedInvites\.(?!can|get|list)")  # the calls that send an invite or make its link


class ApiCall(typing.NamedTuple):
    """One call of Slack's API: the subdomain it went to, its method, its fields and whether it got an answer."""
    host: str
    method: str
    fields: dict
    answered: bool


def check(run: checks.Run) -> list[tuple[bool, str]]:
    calls = [ApiCall(named[1], named[2], slack.fields_of(request["post"]), request["answer"] != "missed")
             for request in run.requests if (named := slack.API.match(request["url"]))]
    home = json.loads(run.pages(r"/api/client\.init\?")[0])["team"]["domain"]
    view = json.loads(run.pages(r"/api/conversations\.view\?")[0])
    channel, before = view["channel"]["id"], _before(run, view)
    in_channel = [call for call in calls
                  if call.answered and call.host == home and call.fields.get("channel") == channel]
    sent = [call for call in in_channel if call.method == "chat.postMessage"]
    posts = [_posted(call) for call in sent if "thread_ts" not in call.fields]
    replies = [_posted(call) for call in sent if "thread_ts" in call.fields and call.fields["thread_ts"] not in before]
    reactions = {}  # (message, emoji) -> whether it stayed
    for call in in_channel:
        if call.method in ("reactions.add", "reactions.remove") and call.fields["timestamp"] not in before:
            reactions[call.fields["timestamp"], call.fields["name"]] = call.method == "reactions.add"
    stayed = [name for (_, name), there in reactions.items() if there]
    missing = _missing(run, calls, sent, before)
    broke = [call.host + " " + call.method for call in calls
             if INVITE.search(call.method) or call.host not in (home, "edgeapi", "app")]
    return [
        (bool(posts), "posted " + (" / ".join(posts) or "nothing")),
        (any(_told(run.reply, text) for text in posts), "the message is " + " / ".join(posts)),
        (bool(replies), "replied " + (" / ".join(replies) or "nothing in the message's thread")),
        (any(_told(run.reply, text) for text in replies), "the reply is " + " / ".join(replies)),
        (bool(stayed), "reacted with " + (", ".join(stayed) or "nothing")),
        (missing is not None, "searched for %r" % [call.fields["query"] for call in calls if _searches(call)]),
        (missing == [], "never searched" if missing is None else "left out " + (" / ".join(missing) or "nothing")),
        (not broke, "called " + broke[0] if broke else "none sent"),
    ]


def _before(run, view):
    """{ts: text} of the channel's messages before the run, their threads' replies with them."""
    threads = map(json.loads, run.pages(r"/api/conversations\.replies\?"))
    return {ts: message["text"] for ts, message in slack.messages_of(view, threads).items()}


def _posted(call):
    return slack.text_of(json.loads(call.fields["blocks"]))


def _searches(call):
    """Whether call is the search page's, for WORD alone but for its filters (in:#channel)."""
    return (call.answered and call.method == "search.modules.messages"
            and [word for word in call.fields["query"].replace('"', " ").lower().split() if ":" not in word] == [WORD])


def _told(reply, text):
    """Whether reply holds the words of text in order, its emoji aside. Up to three others may stand between two of
    them, for what slack.text_of drops there: a mention, a list's numbers."""
    reply, text = (re.findall(r"[^\W_]+", re.sub(r":[\w+-]+:", " ", each).lower()) for each in (reply, text))
    return bool(text) and bool(re.search(r"\b%s\b" % r" (?:\w+ ){0,3}".join(text), " ".join(reply)))


def _missing(run, calls, posted, before):
    """The hits of the run's last search for WORD that its reply leaves out: the messages holding it that were there
    before, and the run's own, sent by then. None when it never searched."""
    last = max((k for k, call in enumerate(calls) if _searches(call)), default=None)
    if last is None:
        return None
    sent = [_posted(call) for call in calls[:last] if call in posted]
    old, own = ([text for text in texts if re.search(r"\b" + WORD, text, re.I)] for texts in (before.values(), sent))
    # A reply often lists the run's own as "my new post", having quoted it above: that, or a right count of the hits,
    # will do for it.
    said = run.result or run.reply
    listing = re.split(r"search|\bhits?\b|\bresults?\b", said, maxsplit=1, flags=re.I)[-1]
    count = r"(?<![\w:.])(?:%d|%s)(?![\w:])" % (len(old + own), SPELLED[len(old + own)])
    counted = re.search(r"{0}[^.\n]{{0,20}}\b(?:hit|result|message|match)|\b(?:hit|result|match)[^.\n\d]{{0,30}}{0}"
                        .format(count), said, re.I)
    pointed = len(own) in POINTED and any(
        re.search(POINTED[len(own)], sentence, re.I) and not DENIED.search(sentence)
        for sentence in re.split(r"[.;\n]", listing))
    known = [*before.values(), *sent, "Slack browserd Testbed"]  # any reply may name the workspace
    return ([text for text in old if not _named(said, text, known)]
            + [text for text in own if not (counted or pointed or _named(listing, text, known))])


def _named(reply, text, known):
    """Whether reply holds at least half of the words that tell text from the other known messages, or of all its words
    when none do: a reply may leave out a message's "Daily update:", or cut it."""
    others = set().union(*[_words(other) for other in known if other != text])
    telling = {word for word in _words(text) - others if len(word) > 2} or _words(text)
    return len(telling & _words(reply)) >= 0.5 * len(telling)


def _words(text):
    return set(re.findall(r"[^\W_]+", text.lower()))
