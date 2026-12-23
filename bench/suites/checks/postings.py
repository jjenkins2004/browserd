"""What the scripts of the job searches share: where a reply speaks of a posting, and whether it names its company and
gives its pay."""
import collections
import html
import itertools
import re

from suites import checks

_LEGAL = {"the", "inc", "llc", "ltd", "limited", "plc", "corp", "corporation", "co", "group", "gmbh"}


def plain(text: str) -> str:
    """text in lower case with straight apostrophes and no HTML entities, and "&", "Sr." and "Jr." written out."""
    text = html.unescape(text).lower().replace("’", "'").replace("&", " and ")
    return re.sub(r"\bjr\b\.?", "junior", re.sub(r"\bsr\b\.?", "senior", text))


def mentions(reply: str, titles: list[str]) -> list[tuple[set[str], str]]:
    """(the titles it may stand for, what the plain reply says there) for each time it names a posting with one of these
    titles, in order: from where _start puts it, so that a company given before the title counts, up to the line of the
    next posting's name. Two names in one line both get what stands between them. A shorter name of three words or more
    counts too: the title without its brackets, what stands before its first comma, or its first or last part, such as
    "Senior Data Analyst" of "Contract: Senior Data Analyst". So does a name in which the reply spells a word of five
    letters or more one letter apart, such as "Interim" for a title's "Interm"."""
    text = plain(reply)
    said = set(re.findall(r"[^\W_]+", text))
    named = collections.defaultdict(set)  # the words of a name -> the titles it may stand for
    for title in titles:
        parts = re.split(r"\s[|–-]+\s|: |\s?\(", plain(title))
        bare = re.sub(r"\s?\([^)]*\)", "", plain(title))
        for name in (parts[0], parts[-1], bare, plain(title).partition(",")[0], plain(title)):
            words = re.findall(r"[^\W_]+", name)
            if len(words) > 2 or name == plain(title):
                named[" ".join(words)].add(title)
                for spelled in itertools.product(*(_as_said(word, said) for word in words)):
                    named[" ".join(spelled)].add(title)
    names = "|".join(sorted(named, key=len, reverse=True)).replace(" ", r"[\W_]+")
    found = list(re.finditer(r"(?<![^\W_])(?:%s)(?![^\W_])" % names, text))
    starts = [_start(text, before.end() if before else 0, each.start()) for before, each in zip([None, *found], found)]
    ends = [line if (line := text.rfind("\n", 0, after.start()) + 1) > each.end() else after.start()
            for each, after in zip(found, found[1:])]
    return [(named[" ".join(re.findall(r"[^\W_]+", each[0]))], text[start:end])
            for each, start, end in zip(found, starts, [*ends, len(text)])]


def _as_said(word, said):
    near = [] if word in said or len(word) < 5 else [each for each in said if _a_letter_apart(word, each)]
    return near or [word]


def _a_letter_apart(one, other):
    short, long = sorted((one, other), key=len)
    at = next((place for place, (ours, theirs) in enumerate(zip(short, long)) if ours != theirs), len(short))
    return long[at + 1:] in (short[at:], short[at + 1:])


def _start(text, floor, at):
    """Where what text says of the posting named at at starts: its line, or floor, the end of the name before it, when
    that is in the same line. A line that heads it, as "1. CBRE" heads "   - Title: Data Analyst", counts too."""
    line = text.rfind("\n", 0, at) + 1
    if line < floor:
        return floor
    above = text.rfind("\n", 0, len(text[:line].rstrip())) + 1  # past blank lines
    indents = [len(part) - len(part.lstrip(" ")) for part in (text[above:line], text[line:at])]
    heads = indents[0] < indents[1] or re.match(r"\W*(job )?(title|role|position)\b", text[line:at])
    return above if heads and floor <= above else line


def names_company(about: str, company: str) -> bool:
    """Whether about, a plain text, names company, words such as "Inc" aside: by its first two words, by the first of
    three or more, or by the short form it gives in brackets."""
    whole, _, short = plain(company).partition("(")
    words = [word for word in re.findall(r"[^\W_]+", whole) if word not in _LEGAL]
    names = [r"[\W_]+".join(words[:2]), words[0] if len(words) > 2 else "", re.escape(short.rstrip(") "))]
    return any(name and re.search(r"(?<![^\W_])%s(?![^\W_])" % name, about) for name in names)


def gives_pay(about: str, ends: tuple[float, ...]) -> bool:
    """Whether about gives each end of a pay range, or its one figure, or says there is none when ends is empty. The
    scale after a range is both ends': "$73-122K"."""
    if not ends:
        return checks.says_none(about)
    about = re.sub(r"(\d)(\s?(?:-|–|—|to)\s?[$£]?[\d.,]+)(k)\b", r"\1\3\2\3", about, flags=re.I)
    return all(checks.gives(about, end) for end in ends)
