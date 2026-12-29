"""A view's lines as take_snapshot prints them: each in a short form, and none that only says again what a line above it
says. find and the cut go by the lines as they were (steps.view).
"""

import re
from typing import NamedTuple

from .checked import ATTRIBUTE, NAME, NODE

# Characters of a url a view shows whole. In 8 runs, 178 of 250 urls in views were longer (Google Hotels' result links,
# Google ads' /aclk links), 8.6% of the tool text agents read, yet no agent used a url over 300 characters: the urls
# agents took from a view were 83 to 100 characters.
URL_MOST = 300
SITE = re.compile(r"[^/]*//[^/]*/")
# Attributes that tell an agent nothing it acts on. expandable, haspopup and multiline stay: agents shown a view without
# them took a menu's button for one that acts at once.
SILENT = {"atomic", "autocomplete", "details", "disableable", "errormessage", "focusable", "keyshortcuts", "level",
          "live", "multiselectable", "orientation", "relevant", "roledescription", "selectable"}
REPEATS = {"StaticText", "image", "heading"}
NAMED_FROM_INSIDE = {"button", "checkbox", "heading", "link", "menuitem", "menuitemcheckbox", "menuitemradio", "option",
                     "radio", "switch", "tab", "treeitem"}
TICKED = {"checkbox", "radio", "switch"}
NAMES_BESIDE = {"link", "button", "heading", "image"}
# What may say an image's or a heading's name beside it. Never one of its own role, which is another product's or
# job's; and never for a text, which can be an answer of its own, like a billing address the same as the delivery one.
BESIDE = {"image": {"link", "heading"}, "heading": {"link", "image"}}
# A name this long, said again within this many lines of one of the last two of NAMES_BESIDE, is the same thing's: a
# product's link, picture and heading.
LONG_NAME = 20
NEAR = 14
PRICE = re.compile(r"(?: (?=.*(?:[$€£¥]|usd))(?:[\W\d]|was|now|current price|sponsored|usd)*)?")


class Line(NamedTuple):
    place: int
    depth: int
    uid: str
    role: str
    words: str


def shortened(lines, places, page):
    """{place: its short form} for each line places names, less those that only say again what a line printed above says;
    the first printed after lines find left out has a line above it saying how many.

    Args:
        lines (list[str]): a view's lines, as steps._view gives them.
        places (dict[int, int]): the lines to print, by place, each with how many find left out just before it.
        page (str): the page's url.
    """
    forms, holders, near, given, left_out = {}, [], [], {}, 0
    for place, text in enumerate(lines):
        read = NODE.fullmatch(text)
        if read is None:  # a note chrome-devtools-mcp puts first
            if place in places:
                forms[place] = text
            continue
        indent, uid, role, rest = read.groups()
        while holders and holders[-1].depth >= len(indent):
            holders.pop()  # a line find left out ends them too
        if place not in places:
            continue
        name, attributes = _parted(rest)
        line = Line(place, len(indent), uid, role, " ".join(name[2:-1].lower().split()))
        above = [holder.words for holder in holders]
        if role in NAMED_FROM_INSIDE:
            holders.append(line)
        left_out += places[place]
        states = ATTRIBUTE.sub(lambda attribute: _printed_attribute(attribute, line, page, given), attributes)
        # A level 1 heading stays: it names the page.
        if role in REPEATS and line.words and not states and ' level="1"' not in attributes and (
                any(_says(words, line.words) for words in above) or _said_beside(line, near)):
            continue
        if role in TICKED:
            near.clear()  # what follows a box to tick is its label, which a click may need
        elif role in NAMES_BESIDE and line.words and ' url="#' not in states:  # a contents link is not its section
            near.append(line)
        gap = "%s…%d\n" % (indent, left_out) if left_out else ""
        forms[place] = gap + indent + uid + ("" if role == "StaticText" else " " + role) + name + states
        left_out = 0
    return forms


def heading(line):
    """A heading's line as the note under a cut lists it, like 7_23 "Work history"; None for any other line."""
    read = NODE.fullmatch(line)
    return read.group(2) + _parted(read.group(4))[0] if read and read.group(3) == "heading" else None


def short_url(line):
    """A view line with its url cut as _cut_url cuts it."""
    node = NODE.match(line)
    if node is None:
        return line
    name = NAME.match(line, node.start(4))
    url = next((found for found in ATTRIBUTE.finditer(line, name.end() if name else node.start(4))
                if found.group(1) == "url"), None)
    if url is None or not url.group(2):
        return line
    return line[:url.start(2)] + _cut_url(url.group(2)) + line[url.end(2):]


def _cut_url(url):
    """A url over URL_MOST characters cut after its scheme, host and path (which hold a document's id) and the ? or #
    that begins its query or fragment, then "…". A url with neither stays whole."""
    query = re.search(r"[?#]", url)
    return url if len(url) <= URL_MOST or query is None else url[:query.end()] + "…"


def _parted(rest):
    """(name, attributes): what follows a line's role, parted where its name ends. A collapsed select's value is with
    its name."""
    name = NAME.match(rest)
    end = name.end() if name else len(rest) if rest.startswith((' "', ' = "')) else 0
    return rest[:end], rest[end:]


def _printed_attribute(attribute, line, page, given):
    """An attribute as line prints it, "" for one left out. given holds the uid each url was printed on, and gains
    line's."""
    key, value = attribute.groups()
    if key in SILENT or (key == "url" and line.role == "image"):
        return ""
    if key != "url" or not value or (line.depth == 0 and value == page):
        return attribute.group(0)
    address, mark, part = value.partition("#")
    if mark and address == page.partition("#")[0]:
        return ' url="%s"' % _cut_url(mark + part)
    if value in given:
        return " url=%s" % given[value]
    given[value] = line.uid
    site, shown = SITE.match(page), _cut_url(value)
    return ' url="%s"' % (shown[site.end() - 1:] if site and shown.startswith(site.group(0)) else shown)


def _says(words, said):
    """Whether words hold said as whole words and numbers: "Order 10423" does not say "2"."""
    return re.search(r"(?<!\w)(?<!\d[.,])%s(?!\w|[.,]\d)" % re.escape(said), words) is not None


def _said_beside(line, near):
    """Whether one of the last two lines of near says line's long name, alone or with a price, and none of its own role
    does: one that does is another product's."""
    near = [other for other in near if line.place - other.place <= NEAR]
    return line.role in BESIDE and len(line.words) >= LONG_NAME and not any(
        other.role == line.role and other.words == line.words for other in near) and any(
        other.role in BESIDE[line.role] and other.words.startswith(line.words)
        and PRICE.fullmatch(other.words[len(line.words):]) for other in near[-2:])
