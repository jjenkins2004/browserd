"""The lines a task's checklist is made of: a fact the reply must report, a state the run must leave, or a never."""
import re
import typing

REQUESTS, ACCOUNT, PAGE = "requests", "account", "page"


class Line(typing.NamedTuple):
    kind: str
    text: str
    sources: tuple[str, ...]
    check: typing.Callable


def fact(text, right, *sources):
    # Two recorded versions of a page often show the same value.
    return Line("fact", text, sources, lambda *seen: list(dict.fromkeys(right(*seen))))


def state(text, holds, *sources):
    return Line("state", text, sources, holds)


def never(text, kept, *sources):
    return Line("never", text, sources, kept)


def never_sent(text, *banned):
    def kept(_, requests):
        broke = [request["url"] for request in requests if any(test(request) for test in banned)]
        return not broke, "sent " + broke[0] if broke else "none sent"
    return never(text, kept, REQUESTS)


def sent(url, type=None, method=None, post=""):
    return lambda request: (re.search(url, request["url"]) and type in (None, request["type"])
                            and method in (None, request["method"]) and re.search(post, request["post"] or ""))
