"""A snapshot in a tool's reply, read into elements and cut to a view, the lines an agent reads.
README.md, "Agent Gotchas & Invariants", says what a view keeps."""

import itertools
import json
import re

SNAPSHOT = "## Latest page snapshot"  # chrome-devtools-mcp's header over a snapshot
# take_snapshot's, never sent on to chrome-devtools-mcp.
VIEW_OPTIONS = {"under": "string", "full": "boolean", "find": "string", "after": "string"}
# Characters. In two benchmark runs 145 of 537 views were longer, and each later request of a conversation carries
# every view again. With the cut, agents still found a fact hidden mid-page in 12 of 12 tasks.
VIEW_MOST = 10000
# Characters. In 8 runs 178 of 250 urls in views were longer, 8.6% of the tool text agents read, yet no agent used one
# over 300: those they took from a view were 83 to 100.
URL_MOST = 300
HEADINGS_MOST = 40
WORD_RUN_LEAST = 3  # two one-word neighbours are often two labels
# Every attribute a snapshot line can carry: puppeteer's accessibility properties, and chrome-devtools-mcp's -able forms
# of four of them.
ATTRIBUTES = ("atomic|autocomplete|busy|checked|description|details|disableable|disabled|errormessage|expandable|"
              "expanded|focusable|focused|haspopup|invalid|keyshortcuts|level|live|modal|multiline|multiselectable|"
              "orientation|pressed|readonly|relevant|required|roledescription|selectable|selected|url|value|valuemax|"
              "valuemin|valuetext")
LINE_UID = re.compile(r"\s*uid=([^\s.]+)")  # up to a dot: a word run's uid=5_1..25 gives its first
UID_NUMBER = re.compile(r"(\d+)_(\d+)")  # the number of the snapshot that first saw the element, then its own
# An element's line, with the lines after it that are no element's: a name or value can hold line breaks.
NODE = re.compile(r"^( *)uid=(\S+) (\S+)(.*(?:\n(?! *uid=\S+ \S).*)*)", re.M)
# A name or value can hold quotes and line breaks, so it ends at the first quote followed by an attribute's name.
NAME = re.compile(r' "(.*?)"(?= (?:%s)(?:=| |$)|$)' % ATTRIBUTES, re.S)
ATTRIBUTE = re.compile(r' (%s)(?:="(.*?)")?(?= (?:%s)(?:=| |$)|$)' % (ATTRIBUTES, ATTRIBUTES), re.S)
# A native select's value, its last attribute, read to the line's end.
VALUE = re.compile(r' value="(.*)"(?: \[selected in the DevTools Elements panel\])?$', re.S)
# The sections chrome-devtools-mcp can put after a snapshot; a value's own "## " line is none of them.
AFTER_SNAPSHOT = {"## Heap Snapshot Data", "## Extensions", "## Third-party developer tools", "## WebMCP tools",
                  "## Network requests", "## Console messages"}
WORDS = re.compile(r' (?:description|url|value|valuetext)="[^"]')
# Kept for their uid even with no words, since they are what a step acts on.
CONTROLS = {"button", "checkbox", "ColorWell", "combobox", "Date", "DateTime", "InputTime", "link", "listbox",
            "menuitem", "menuitemcheckbox", "menuitemradio", "option", "radio", "searchbox", "slider", "spinbutton",
            "switch", "tab", "textbox", "treeitem"}
SELECT_LEFT_OFF = {"disableable", "expandable", "focusable", "haspopup"}  # they tell an agent nothing
HEADING = re.compile(r"\s*uid=\S+ heading ")
FIND_LEFT_OUT = re.compile(r"\s*\(\d+ lines? left out by find\)$")
NO_ELEMENT = "no element has uid=%s in this snapshot"
DATE_ROLES = {"Date", "DateTime", "InputTime"}


class Node:
    def __init__(self, found):
        self.uid, self.role, rest = found.group(2, 3, 4)
        self.depth, self.line = len(found.group(1)), found.group(0).lstrip(" ")
        name = NAME.match(rest)
        self.name = name.group(1) if name and name.group(1).strip() else ""
        self.attributes = rest[name.end():] if name else rest
        self.children = []

    def attribute(self, key):
        # "" for one with no value, like disabled; None when the line lacks it.
        return next((each.group(2) or "" for each in ATTRIBUTE.finditer(self.attributes) if each.group(1) == key), None)


def split(text):
    lines = text.split("\n")
    if SNAPSHOT not in lines:
        return lines, None, []
    start = lines.index(SNAPSHOT) + 1
    end = next((at for at in range(start, len(lines)) if lines[at] in AFTER_SNAPSHOT), len(lines))
    while end > start and not lines[end - 1]:
        end -= 1  # the blank lines before the next section stay where they are
    return lines[:start - 1], lines[start:end], lines[end:]


def tree(lines):
    top = []
    levels = [(-1, top)]
    for found in NODE.finditer("\n".join(lines)):
        node = Node(found)
        while levels[-1][0] >= node.depth:
            levels.pop()
        levels[-1][1].append(node)
        levels.append((node.depth, node.children))
    return top


def walk(nodes):
    for node in nodes:
        yield node
        yield from walk(node.children)


def _options(node):
    controls = [below.role for below in walk(node.children) if below.role in CONTROLS]
    # A custom widget with options under its combobox also holds a search box or remove buttons, and stays whole.
    return len(controls) if set(controls) == {"option"} else 0


def _collapsed(node, options):
    value = VALUE.search(node.attributes)
    attributes = node.attributes[:value.start()] if value else node.attributes
    kept = [found.group(0) for found in ATTRIBUTE.finditer(attributes) if found.group(1) not in SELECT_LEFT_OFF]
    return "".join([node.line.removesuffix(node.attributes), ' = "%s"' % value.group(1) if value else "",
                    *kept, " (%d options)" % options])


def _is_word(node):
    return node.role == "StaticText" and not node.children and not node.attributes and re.fullmatch(r"\S+", node.name)


def _runs(nodes):
    # A canvas app draws each word as a StaticText of its own, their uids counting up by one.
    runs, following = [], None
    for node in nodes:
        word = UID_NUMBER.fullmatch(node.uid) if _is_word(node) else None
        if word and node.uid == following:
            runs[-1].append(node)
        else:
            runs.append([node])
        following = "%s_%d" % (word.group(1), int(word.group(2)) + 1) if word else None
    for run in runs:
        yield from [run] if len(run) >= WORD_RUN_LEAST else [[node] for node in run]


def _lines(nodes, depth, under):
    indent = "  " * depth
    for run in _runs(nodes):
        node = run[0]
        if run[1:]:
            yield '%suid=%s..%s StaticText "%s"' % (indent, node.uid, run[-1].uid.split("_")[1],
                                                    " ".join(word.name for word in run))
            continue
        if node.role == "InlineTextBox":
            continue  # a verbose snapshot's copy of the text line above it, under a uid it shares with others
        options = _options(node) if node.role == "combobox" and node.uid != under else 0
        kept = bool(node.role in CONTROLS or node.name or node.attributes.startswith(' "')
                    or WORDS.search(node.attributes))
        if kept:
            yield indent + (_collapsed(node, options) if options else node.line)
        # A date's parts and picker button left out: fill cannot take a part (20 of 50 FormFactory runs filled a Month
        # part, and every such fill failed).
        if not options and (node.role not in DATE_ROLES or node.uid == under):
            yield from _lines(node.children, depth + kept, under)


def view(text, save, under=None, full=False, find=None, after=None):
    before, whole, tail = split(text)
    if whole is None:
        return text, False
    path = saved("\n".join(whole), save)

    def shown(kind, scope, lines):
        header = "%s (%s%s; saved whole to %s)" % (SNAPSHOT, kind, scope, path)
        return "\n".join([*before, header, *lines, *tail])

    nodes, kind, scope = tree(whole), "full" if full else "view", ""
    root = nodes[0].uid if nodes else None
    kept = list(itertools.takewhile(lambda line: not NODE.match(line), whole))  # a note chrome-devtools-mcp puts first
    if under is not None:
        nodes, kept, scope = [node for node in walk(nodes) if node.uid == under][:1], [], " under %s" % under
        if not nodes:
            return shown("view", scope, [NO_ELEMENT % under]), True
    kept += [" " * node.depth + node.line for node in walk(nodes)] if full else _lines(nodes, 0, under)
    if find is not None:
        matched = sum(1 for line in kept if re.search(find, line, re.I))
        scope += ", lines matching %s: %d of %d" % (json.dumps(find), matched, len(kept))
    if after is not None:
        scope += ", after %s" % after
        # By place, not number: an element keeps the uid of the snapshot that first saw it, so a later one mixes 1_x and
        # 2_x uids. In the whole snapshot, since a view may leave uid's line out or fold it into a run of words.
        uids = [_line_uid(line) for line in whole]
        if after not in uids:
            return shown(kind, scope, [NO_ELEMENT % after]), True
        passed = {None, *uids[:uids.index(after) + 1]}
        kept = [line for line in kept if _line_uid(line) not in passed]
    if find is not None:
        # Here, not before after, which keeps only lines with a uid, and would drop the lines _matching adds.
        kept = _matching(kept, find)
    if not full:
        # Cut only now, so find has matched each url whole. The page's own url, on its root's line, stays whole.
        kept = [line if len(line) <= URL_MOST or _line_uid(line) == root else _short_url(line) for line in kept]
    asked = {key: value for key, value in (("under", under), ("full", full), ("find", find)) if value}
    return shown(kind, scope, _cut(kept, asked)), False


def _matching(lines, find):
    out, left_out = [], 0
    for line in lines:
        if not re.search(find, line, re.I):
            left_out += 1
            continue
        if out and left_out:
            # Two lines shown one after the other read as neighbours: a find for "ROLE" showed <ROLE> and </ROLE>, the
            # second line of the block left out, and the agent answered with its first alone.
            indent = line[:len(line) - len(line.lstrip())]
            out.append("%s(%d line%s left out by find)" % (indent, left_out, "" if left_out == 1 else "s"))
        out.append(line)
        left_out = 0
    return out


def _short_url(line):
    attributes = next((node.attributes for node in tree([line])), "")
    url = next((found for found in ATTRIBUTE.finditer(attributes) if found.group(1) == "url"), None)
    cut = re.search(r"[?#]", url.group(2)) if url and len(url.group(2) or "") > URL_MOST else None
    if not url or not cut:
        return line
    # The path stays, since it holds a document's id.
    return line.removesuffix(attributes) + attributes[:url.start(2) + cut.end()] + "…" + attributes[url.end(2):]


def _line_uid(line):
    found = LINE_UID.match(line)
    return found.group(1) if found else None


def _cut(lines, asked):
    # The first line, the page's root with its url, always shows and is not counted.
    sizes = itertools.accumulate(len(line) + 1 for line in lines[1:])
    shown = 1 + sum(1 for size in sizes if size <= VIEW_MOST)
    rest = lines[shown:]
    if not rest:
        return lines
    last = next((uid for uid in map(_line_uid, reversed(lines[:shown])) if uid), None)
    headings = [line.strip() for line in rest if HEADING.match(line)]
    # As after, not under: under a heading gives the heading alone.
    read_on = "Read on with take_snapshot %s, or" % json.dumps(dict(asked, after=last)) if last else "Read"
    ways = "%s from a heading below with its uid as after, or search with find: a regex" % read_on
    below = sum(1 for line in rest if not FIND_LEFT_OUT.match(line))  # the page's lines, not _matching's
    note = ["--- cut: %d more lines below. %s%s" % (below, ways, "; headings below:" if headings else ".")]
    note += headings[:HEADINGS_MOST]
    if len(headings) > HEADINGS_MOST:
        note.append("(and %d more headings)" % (len(headings) - HEADINGS_MOST))
    # Nothing is cut when the note would be as long as what it leaves out.
    return lines[:shown] + note if len("\n".join(rest)) > len("\n".join(note)) else lines


def saved(text, save):
    path = save(".txt")
    # A lone surrogate, as a page's text cut inside an emoji holds, can't be UTF-8, so it goes in as its escape.
    with open(path, "w", encoding="utf-8", errors="backslashreplace", newline="\n") as handle:
        handle.write(text + "\n")
    return path
