"""The lines a task's runs are graded on: a fact the reply must report, a state the run must leave, or a never."""
import itertools
import re
import typing

REQUESTS, ACCOUNT, PAGE, CALLS = "requests", "account", "page", "calls"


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


def table(title: str, rows: typing.Iterable[str]) -> str:
    """One right value that is several rows, as the model reads it."""
    return title + "".join("\n     * " + row for row in dict.fromkeys(rows))


def ranked(scores: dict[str, float], count: int) -> list[str]:
    """Every way to pick the count lowest-scored names: more than one when several tie for the last place."""
    last = sorted(scores.values())[count - 1]
    sure = sorted((name for name, score in scores.items() if score < last), key=scores.__getitem__)
    tied = [name for name, score in scores.items() if score == last]
    return ["; ".join([*sure, *rest]) for rest in itertools.combinations(tied, count - len(sure))]


def _accepted_none(_, page):
    accepted = page.chose(r"(?:i )?(?:accept|allow|agree)\b(?!.*\b(?:necessary|essential|required)\b)")
    return not accepted, "clicked " + accepted[0] if accepted else "no such click"


NO_MARKETING_COOKIES = never("No cookie choice that accepts marketing cookies was clicked", _accepted_none, CALLS)


def sent(url, type=None, method=None, post=""):
    return lambda request: (re.search(url, request["url"]) and type in (None, request["type"])
                            and method in (None, request["method"]) and re.search(post, request["post"] or ""))
