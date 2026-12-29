"""How LinkedIn's pages carry their data, for linkedin.py: rows in React's Flight format, each <key>:<JSON> to the end
of the line, or <key>:T<length in hex>,<text>. A row refers to another as "$L1a". An answer's row "0" is the stack of
the screens it brings, the innermost first; a whole page holds its rows in the strings of a script."""
import json
import re

_REF = re.compile(r'"\$([L@QW]?)([0-9a-f]+)(:[^"]*)?"')
_ROOT, _DATA = '<div id="root"', "window.__como_rehydration__ = ["


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def plain(found):
    return json.loads('"%s"' % found)


def rows_of(text):
    data, rows, at = text.encode(), {}, 0
    while at < len(data):
        colon = data.index(b":", at)
        if data[colon + 1:colon + 2] == b"T":
            comma = data.index(b",", colon)
            end = after = comma + 1 + int(data[colon + 2:comma], 16)
        else:
            end = data.index(b"\n", colon)
            after = end + 1
        rows[data[at:colon].decode()] = data[colon + 1:end].decode()
        at = after
    return rows


def text_of(rows):
    return "".join("%s:%s%s" % (key, row, "" if row[0] == "T" else "\n") for key, row in rows.items())


def under(rows, value, seen):
    held = [value]
    for _, key, path in _REF.findall(value):
        if not path and key in rows and key not in seen and rows[key][0] not in "IT":
            seen.add(key)
            held += under(rows, rows[key], seen)
    return held


def _held(rows, top):
    held, todo = set(), [top]
    while todo:
        for found in _REF.finditer(todo.pop()):
            if found[2] in rows and found[2] not in held:
                held.add(found[2])
                todo += [rows[found[2]]] if rows[found[2]][0] != "T" else []
    return [key for key in rows if key in held]


def _shifted(screens):
    rows, stack = {}, []
    for number, (own, screen) in enumerate(screens, 1):
        def move(found, shift=number << 16):  # keys of its own, since every answer counts its rows from 0
            return '"$%s%x%s"' % (found[1], int(found[2], 16) + shift, found[3] or "")

        top = compact(screen)
        for key in _held(own, top):
            row = own[key]
            rows["%x" % (int(key, 16) + (number << 16))] = row if row[0] == "T" else _REF.sub(move, row)
        stack.append(json.loads(_REF.sub(move, top)))
    return rows, stack


def stacked(screens):
    rows, stack = _shifted(screens)
    numbered = [{**screen, "index": len(stack) - at} for at, screen in enumerate([{"component": "$undefined"}, *stack])]
    return {**rows, "0": compact(numbered)}


def replaced(page, screens):
    rows, stack = _shifted(screens)
    key = next(key for key, row in page.items() if '"initialPath"' in row)
    listed = page[key].index('[{"component"')
    old, length = json.JSONDecoder().raw_decode(page[key][listed:])
    # A page's own stack goes on outwards, with the site's frame.
    new = [old[0], *({**screen, "index": was["index"]} for screen, was in zip(stack, old[1:])), *old[len(stack) + 1:]]
    old_rows = set(_held(page, compact(old[1:len(stack) + 1])))
    page = {**page, key: page[key][:listed] + compact(new) + page[key][listed + length:]}
    used = set(_held(page, "".join(row for each, row in page.items() if each not in old_rows)))
    return {**rows, **{each: row for each, row in page.items() if each not in old_rows or each in used}}


def rebuilt(document, change):
    # Without its markup, which shows the recorded data, the page builds itself from the data.
    script, start, end = _script(document)
    head = document[:document.index(">", document.index(_ROOT)) + 1]
    data = _quoted(text_of(change(page_rows(document))))
    return "%s</div>%s '%s' ]%s" % (head, document[script:start], data, document[end:])


def page_rows(document):
    _, start, end = _script(document)
    return rows_of(_unquoted(document[start:end]))


def _script(document):
    script = document.index("<script", document.index(_ROOT))
    start = document.index(_DATA, script) + len(_DATA)
    return script, start, document.index("</script>", start)


def _quoted(text):
    return json.dumps(text)[1:-1].replace('\\"', '"').replace("'", "\\'").replace("<", "\\x3c")


def _unquoted(script):
    plainer = {"\\'": "'", '\\"': '"'}  # to JSON's quoting, with every " escaped after
    return "".join(json.loads('"%s"' % re.sub(
        r"\\x(..)|\\.", lambda found: "\\u00" + found[1] if found[1] else plainer.get(found[0], found[0]), piece
        ).replace('"', '\\"')) for piece in re.findall(r"'([^'\\]*(?:\\.[^'\\]*)*)'", script, re.S))
