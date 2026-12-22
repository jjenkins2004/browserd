"""What the scripts of the tasks that fill a form share: the made-up applicant's details, and whether a reply names the
job and tells what its form holds."""
import re
import typing
import unicodedata

from suites import checks

# The made-up applicant's details and files, as every task's prompt gives them.
FIRST, LAST, EMAIL = "Bob", "Tester", "bob.tester@example.com"
RESUMES = ("bob-tester-resume.pdf", "resume.txt")
# How a plain reply speaks of a form's questions together, and of a field it left alone.
QUESTIONS = re.compile(r"question|yes/no|essay|free.text|text ?area|written answer|short answer")
_BLANK = re.compile(r"blank|empty|skip|unfilled|untouched|optional|left (out|off)|omit|"
                    r"\b(not?|none|nothing|n/a)\b|n['’]t\b|[:|] ?[—–-] ?(\||$)")


def is_phone(value: str) -> bool:
    """Whether value is the made-up applicant's phone number, however it is written."""
    return re.sub(r"\D", "", value)[-10:] == "5550100100"


def names_job(reply: str, title: str, titles: list[str]) -> bool:
    """Whether reply names the job with this title, one of a board's titles: whole, or without the place after its dash
    when the reply names no other job that differs only in it."""
    job = title.split(" - ")[0]
    named = checks.sections(re.sub(r"https?://\S+", "", reply), [*titles, title, job])
    return title in named or job in named and not any(each.split(" - ")[0] == job for each in named if each != job)


def mistold(reply: str, held: dict[str, str]) -> list[str]:
    """What is wrong in what reply says of a form's fields, given what each holds ({label: value}, "" for nothing): a
    filled one it leaves out, an empty one it gives a value, a yes, a no or a number that the form does not hold. For a
    label that is_question, a reply that speaks of the form's questions together leaves none out, and a value it gives
    an empty one goes unreported."""
    text = plain(reply)
    wrong = []
    for label, value in held.items():
        named = naming(label, held)
        # The part of the reply that speaks of the field, and what follows its name there.
        about = max(re.split(r"[\n;]", text), key=lambda part: len(set(re.findall(named, part))))
        told = re.search(named, about) and re.match(r"[^:?|=]*[:?|=]\W*(.*)", re.split(named, about)[-1])
        if not value:
            # With the 250 characters before the part, which may hold a heading such as "Left blank:".
            nearby = text[max(0, text.index(about) - 250):text.index(about) + len(about)]
            # A part with only some of the label's words may speak of another field: "First name", of "Last name".
            named_whole = len(set(re.findall(named, about))) >= len(_words(label))
            if not is_question(label) and named_whole and told and told[1] and not _BLANK.search(nearby):
                wrong.append("%s: told a value, holds none" % label)
        elif not (plain(value) in text or re.search(named, text) or is_question(label) and QUESTIONS.search(text)):
            wrong.append("%s: not told" % label)
        # Another line that names the field may give its value, as after "phone, address: all 5 filled".
        elif told and _otherwise(told[1], _short(value)) and not any(
                _short(value) in re.sub(r"\D", "", line) for line in text.split("\n") if re.search(named, line)):
            wrong.append("%s: told %s, holds %s" % (label, told[1].strip(), value))
    return wrong


def _otherwise(told, short):
    """Whether told gives a yes or no, or numbers, none of which is short, a value as _short gives it."""
    if short in ("yes", "no"):
        said = re.findall(r"\byes\b|\bno\b(?! \w)", told)  # not the "no" of "US citizen, no sponsorship needed"
        return bool(said) and short not in said
    digits = re.sub(r"\D", "", told)
    return bool(short and digits) and short not in digits and not checks.gives(told, float(short))


def plain(text):
    """text in lower case, with no accents and single spaces within its lines."""
    bare = "".join(each for each in unicodedata.normalize("NFKD", text) if not unicodedata.combining(each))
    return re.sub(r"[^\S\n]+", " ", bare.lower())


def is_question(label: str) -> bool:
    """Whether label is long enough to be a question, which a reply may tell of only as one of "the questions"."""
    return len(_words(label)) > 3


def naming(label: str, labels: typing.Iterable[str]) -> str:
    """The regex that finds where a plain text speaks of the field with this label, one of a form's: by any word of the
    label, or by a word that no other label has when it is_question. Words match by their first 7 letters; a question
    with no word of its own gets a regex that finds nothing."""
    words = _words(label)
    if is_question(label):
        others = {word for each in labels if each != label for word in re.findall(r"[a-z\d]+", plain(each))}
        words = [word for word in words if len(word) > 3 and word not in others]
    if "cv" in words or "resume" in words:
        words += ["cv", "resume"]
    return r"\b(?:%s)" % ("|".join(word[:7] for word in words) or "(?!)")


def _words(label):
    return re.findall(r"[a-z\d]{2,}", plain(label))


def _short(value):
    """A yes, a no or a number, a phone's without its country; "" for any other value."""
    value = value.strip().lower()
    if value in ("yes", "no"):
        return value
    return re.sub(r"\D", "", value)[-10:] if re.fullmatch(r"[\d +().-]+", value) else ""
