"""A snapshot in a tool's reply, read into elements and cut to a view, the lines an agent reads.
README.md, "Agent Gotchas & Invariants", says what a view keeps."""

import json
import re

SNAPSHOT = "## Latest page snapshot"  # chrome-devtools-mcp's header over a snapshot
VIEW_OPTIONS = ("under", "full", "find", "after")  # take_snapshot's, never sent on to chrome-devtools-mcp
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
LINE_UID = re.compile(r"^\s*uid=([^\s.]+)")  # up to a dot: a word run's uid=5_1..25 gives its first
HEADING = re.compile(r"^\s*uid=\S+ heading ")
FIND_LEFT_OUT = re.compile(r"^\s*\(\d+ lines? left out by find\)$")  # the line _matching puts between two matches
UID_NUMBER = re.compile(r"(\d+)_(\d+)")  # the number of the snapshot that first saw the element, then its own
NODE = re.compile(r"( *)uid=(\S+) (\S+)(.*)")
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
DATE_ROLES = {"Date", "DateTime", "InputTime"}


def tree(lines):
    top = {"depth": -1, "children": []}
    stack, loose, last = [top], [], None
    for line in lines:
        found = NODE.fullmatch(line)
        if not found:
            if last is None:
                loose.append(line)  # a note chrome-devtools-mcp puts first
            else:
                last["line"] += "\n" + line  # a name or value holding a line break
                last["rest"] += "\n" + line
            continue
        node = {"depth": len(found.group(1)), "uid": found.group(2), "role": found.group(3), "rest": found.group(4),
                "line": line.lstrip(" "), "children": []}
        while stack[-1]["depth"] >= node["depth"]:
            stack.pop()
        stack[-1]["children"].append(node)
        stack.append(node)
        last = node
    return top["children"], loose


def _find(nodes, uid):
    for node in nodes:
        found = node if node["uid"] == uid else _find(node["children"], uid)
        if found:
            return found
    return None


def below(node):
    for child in node["children"]:
        yield child
        yield from below(child)


def _own_options(node):
    # Inside the brackets below is a node; the call, evaluated outside them, is still the function.
    controls = [below["role"] for below in below(node) if below["role"] in CONTROLS]
    # A custom widget with options under its combobox also holds a search box or remove buttons, and stays whole.
    return len(controls) if controls and set(controls) == {"option"} else 0


def _carries_words(node):
    name = NAME.match(node["rest"])
    return bool(name.group(1).strip() if name else node["rest"].startswith(' "')) or bool(WORDS.search(node["rest"]))


def _collapsed(node, options):
    name = NAME.match(node["rest"])
    rest = node["rest"][name.end():] if name else node["rest"]
    value = VALUE.search(rest)
    parts = ["uid=%s combobox" % node["uid"]] + (['"%s"' % name.group(1)] if name else [])
    attributes = [found.group(0).strip() for found in ATTRIBUTE.finditer(rest[:value.start()] if value else rest)
                  if found.group(1) not in SELECT_LEFT_OFF]
    return " ".join(parts + (['= "%s"' % value.group(1)] if value else []) + attributes + ["(%d options)" % options])


def _plain_text(node):
    if node["role"] != "StaticText" or node["children"]:
        return None
    name = NAME.match(node["rest"])
    return name.group(1) if name and name.end() == len(node["rest"]) and re.fullmatch(r"\S+", name.group(1)) else None


def _word_run(nodes, at):
    # A canvas app draws each word as a StaticText of its own, their uids counting up by one.
    run = [nodes[at]]
    while _plain_text(run[-1]) is not None and at + len(run) < len(nodes):
        uid, following = UID_NUMBER.fullmatch(run[-1]["uid"]), nodes[at + len(run)]
        if not uid or following["uid"] != "%s_%d" % (uid.group(1), int(uid.group(2)) + 1) \
                or _plain_text(following) is None:
            break
        run.append(following)
    return run if len(run) >= WORD_RUN_LEAST else [nodes[at]]


def _view(nodes, depth, under, out):
    at = 0
    while at < len(nodes):
        node, run = nodes[at], _word_run(nodes, at)
        at += len(run)
        if len(run) > 1:
            words = " ".join(_plain_text(word) or "" for word in run)
            out.append('%suid=%s..%s StaticText "%s"' % ("  " * depth, node["uid"], run[-1]["uid"].split("_")[1], words))
            continue
        options = _own_options(node) if node["role"] == "combobox" and node["uid"] != under else 0
        if node["role"] == "InlineTextBox":
            continue  # a verbose snapshot's copy of the text line above it, under a uid it shares with others
        if options:
            out.append("  " * depth + _collapsed(node, options))
        elif node["role"] in DATE_ROLES and node["uid"] != under:
            # Its parts and picker button left out: fill cannot take a part (20 of 50 FormFactory runs filled a Month
            # part, and every such fill failed).
            out.append("  " * depth + node["line"])
        elif node["role"] in CONTROLS or _carries_words(node):
            out.append("  " * depth + node["line"])
            _view(node["children"], depth + 1, under, out)
        else:
            _view(node["children"], depth, under, out)
    return out


def _full(nodes, out):
    for node in nodes:
        out.append(" " * node["depth"] + node["line"])
        _full(node["children"], out)
    return out


def view(text, save, under=None, full=False, find=None, after=None):
    lines = text.split("\n")
    span = snapshot_span(lines)
    if span is None:
        return text, False
    start, end = span
    before, whole, tail = lines[:start - 1], lines[start:end], lines[end:]
    path = saved("\n".join(whole), save)
    nodes, loose = tree(whole)
    root = nodes[0]["uid"] if nodes else None
    scope = ""
    if under is not None:
        found = _find(nodes, under)
        if found is None:
            shown = ["%s (view under %s; saved whole to %s)" % (SNAPSHOT, under, path),
                     "no element has uid=%s in this snapshot" % under]
            return "\n".join(before + shown + tail), True
        nodes, loose, scope = [found], [], " under %s" % under
    kept = loose + (_full(nodes, []) if full else _view(nodes, 0, under, []))
    if find is not None:
        matched = sum(1 for line in kept if re.search(find, line, re.I))
        scope += ", lines matching %s: %d of %d" % (json.dumps(find), matched, len(kept))
    kind = "full" if full else "view"
    if after is not None:
        later = _after(kept, after, whole)
        if later is None:
            shown = ["%s (%s%s, after %s; saved whole to %s)" % (SNAPSHOT, kind, scope, after, path),
                     "no element has uid=%s in this snapshot" % after]
            return "\n".join(before + shown + tail), True
        kept, scope = later, scope + ", after %s" % after
    if find is not None:
        # Here, not before after: _after keeps only lines with a uid, and would drop the lines _matching adds.
        kept = _matching(kept, find)
    if not full:
        # Cut only now, so find has matched each url whole. The page's own url, on its root's line, stays whole.
        kept = [line if _line_uid(line) == root else _short_url(line) for line in kept]
    asked = {key: value for key, value in (("under", under), ("full", full), ("find", find)) if value}
    shown = ["%s (%s%s; saved whole to %s)" % (SNAPSHOT, kind, scope, path)] + _cut(kept, asked)
    return "\n".join(before + shown + tail), False


def snapshot_span(lines):
    if SNAPSHOT not in lines:
        return None
    start = lines.index(SNAPSHOT) + 1
    end = next((at for at in range(start, len(lines)) if lines[at] in AFTER_SNAPSHOT), len(lines))
    while end > start and not lines[end - 1]:
        end -= 1  # the blank lines before the next section stay where they are
    return start, end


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
    node = NODE.match(line)
    if node is None:
        return line
    name = NAME.match(line, node.start(4))
    url = next((found for found in ATTRIBUTE.finditer(line, name.end() if name else node.start(4))
                if found.group(1) == "url"), None)
    if url is None or len(url.group(2) or "") <= URL_MOST:
        return line
    # The path stays, since it holds a document's id.
    cut = re.search(r"[?#]", url.group(2))
    return line if cut is None else line[:url.start(2) + cut.end()] + "…" + line[url.end(2):]


def _line_uid(line):
    found = LINE_UID.match(line)
    return found.group(1) if found else None


def _after(lines, uid, whole):
    # By place, not number: an element keeps the uid of the snapshot that first saw it, so a later one mixes 1_x and 2_x
    # uids. In the whole snapshot, since a view may leave uid's line out or fold it into a run of words.
    order = {}
    for at, found in enumerate(map(_line_uid, whole)):
        if found:
            order.setdefault(found, at)
    if uid not in order:
        return None
    return [line for line in lines if order.get(_line_uid(line), -1) > order[uid]]


def _cut(lines, asked):
    # The first line, the page's root with its url, always shows and is not counted.
    if sum(len(line) + 1 for line in lines[1:]) <= VIEW_MOST:
        return lines
    size, shown = 0, 1
    while shown < len(lines) and size + len(lines[shown]) + 1 <= VIEW_MOST:
        size += len(lines[shown]) + 1
        shown += 1
    rest = lines[shown:]
    last = next((uid for uid in map(_line_uid, reversed(lines[:shown])) if uid), None)
    headings = [line.strip() for line in rest if HEADING.match(line)]
    # As after, not under: under a heading gives the heading alone.
    ways = "from a heading below with its uid as after, or search with find: a regex"
    ways = "Read on with take_snapshot %s, or %s" % (json.dumps(dict(asked, after=last)), ways) if last else "Read " + ways
    below = sum(1 for line in rest if not FIND_LEFT_OUT.match(line))  # the page's lines, not _matching's
    note = ["--- cut: %d more lines below. %s%s" % (below, ways, "; headings below:" if headings else ".")]
    note += headings[:HEADINGS_MOST]
    if len(headings) > HEADINGS_MOST:
        note.append("(and %d more headings)" % (len(headings) - HEADINGS_MOST))
    if sum(len(line) + 1 for line in rest) <= sum(len(line) + 1 for line in note):
        return lines  # the note would be as long as what it leaves out
    return lines[:shown] + note


def saved(text, save):
    path = save(".txt")
    # A lone surrogate, as a page's text cut inside an emoji holds, can't be UTF-8, so it goes in as its escape.
    with open(path, "w", encoding="utf-8", errors="backslashreplace", newline="\n") as handle:
        handle.write(text + "\n")
    return path
