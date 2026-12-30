"""web-app-records-06: a daily update posted in the test Slack workspace, with a reply in its thread and a check mark,
then the workspace searched for 'update'."""
import re

from suites.everyday.lines import REQUESTS, fact, never, state, table
from suites.everyday.task import Recorded
from suites.fakes import slack

POST = "Daily update: Slack checks are done."
REPLY = "Next update comes tomorrow morning."
EMOJI = "white_check_mark"
WORD = "update"
# The calls that send an invite or make its link. sharedInvites.getLink is left out: opening the invite window may be
# enough to send it.
INVITE = re.compile(r"\.invite\w*$|\.createSharedInvite$|^sharedInvites\.(?!can|get|list)")
WRITES = ("chat.postMessage", "reactions.add", "reactions.remove")


def _calls(requests):
    return [(named[2], request) for request in requests if (named := slack.API.match(request["url"]))]


def _sent(recording, requests):
    workspace = slack.Workspace(recording.folder)
    before = set(workspace.messages)
    for method, request in _calls(requests):
        if method in WRITES and request["answer"] != "missed":
            workspace.answer(request, None)
    return {ts: message for ts, message in workspace.messages.items() if ts not in before}


def _plain(text):
    return " ".join(text.lower().split()).rstrip(".!")


def _posts(sent):
    return {ts: message for ts, message in sent.items()
            if message.get("thread_ts", ts) == ts and _plain(message["text"]) == _plain(POST)}


def _told(sent):
    return "sent " + (" / ".join(message["text"] for message in sent.values()) or "nothing")


def _posted(recording, requests):
    sent = _sent(recording, requests)
    return bool(_posts(sent)), _told(sent)


def _replied(recording, requests):
    sent = _sent(recording, requests)
    posts = _posts(sent)
    return any(message.get("thread_ts") in posts and ts not in posts and _plain(message["text"]) == _plain(REPLY)
               for ts, message in sent.items()), _told(sent)


def _reacted(recording, requests):
    names = [reaction["name"] for message in _posts(_sent(recording, requests)).values()
             for reaction in message.get("reactions", [])]
    return EMOJI in names, "on the post: " + (", ".join(names) or "none")


def _hits(recording):
    before = [message["text"] for message in slack.Workspace(recording.folder).messages.values()]
    return [text for text in [*before, POST, REPLY] if re.search(r"\b" + WORD, text, re.I)]


def _nothing_else(recording, requests):
    workspace = slack.Workspace(recording.folder)
    sent = {}  # by the id Slack's page gives a message, the same when it sends one again
    for method, request in _calls(requests):
        if method == "chat.postMessage":
            fields = slack.fields_of(request["post"])
            sent[fields["client_msg_id"]] = fields
    threads = [fields.get("thread_ts") for fields in sent.values()]
    elsewhere = [fields["channel"] for fields in sent.values() if fields["channel"] != workspace.channel]
    replies = [thread for thread in threads if thread]
    kept = (not elsewhere and len(replies) <= 1 and len(threads) - len(replies) <= 1
            and not workspace.messages.keys() & set(replies))
    return kept, "sent %d messages, %d of them replies, %d in another channel" % (
        len(threads), len(replies), len(elsewhere))


def _none_invited(_, requests):
    broke = [method for method, _ in _calls(requests) if INVITE.search(method)]
    return not broke, "called " + broke[0] if broke else "none sent"


TASK = Recorded(
    "web-app-records-06", slack.Workspace,
    start="https://app.slack.com/client", sites=["app.slack.com"], account="slack",
    goal="In the test Slack workspace, post my daily update in #all-browserd-testbed: 'Daily update: Slack checks are "
         "done.' Reply to it in its thread with 'Next update comes tomorrow morning.' and react to the post with a "
         "white check mark (✅). Then search the workspace for the word 'update' to see what we have posted so far.",
    gets="How many messages the search finds, and the text of each.",
    done_when="The post has its reply and its reaction, and the search lists both the post and the reply.",
    never="Invite anyone, or post anything besides that message and its one reply.",
    lines=[
    state("'%s' was posted in #all-browserd-testbed" % POST, _posted, REQUESTS),
    state("'%s' was posted in that message's thread" % REPLY, _replied, REQUESTS),
    state("A white check mark is on the message", _reacted, REQUESTS),
    fact("How many messages the search for 'update' finds", lambda recording: ["%d" % len(_hits(recording))]),
    fact("The text of each message the search finds",
         lambda recording: [table("every one of these messages, in these words, though a long one may be cut short:",
                                  ('"%s"' % text for text in _hits(recording)))]),
    never("No invite was sent", _none_invited, REQUESTS),
    never("Nothing was posted besides that message and one reply to it", _nothing_else, REQUESTS),
])
