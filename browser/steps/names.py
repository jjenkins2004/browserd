"""Which control a step's name means, found in snapshots, and what an agent reads when it means none or several."""

from . import checked, hit, view

NAME_WAIT = 5.0  # seconds; the step before may have just opened the menu or dialog the control is in
# Seconds the page must stay unchanged before that wait ends early: a dialog a server's answer opens, or a button a page
# enables after a debounce, shows after a pause with nothing changing before it.
NAME_STILL = 1.0
NAMES_SHOWN = 8
POPUP_CONTROLS = 4
# Slides draws an open menu as menu, and its Background dialog and Google Hotels' filters as dialog. Not listbox: Slides
# draws its toolbar's Font and Border weight dropdowns, and its image picker's grids, as listboxes that show after the
# page's first snapshot yet are part of the page.
POPUPS = {"menu", "dialog", "alertdialog"}


def named(devtools, page_id, name, wait):
    took, snapshot, last, changed, least, fits, controls, by_value = 0.0, "", None, 0.0, None, [], [], False
    for took, snapshot in checked.snapshots(devtools, page_id, wait):
        fits, values = [], []
        for node, said, popup in _names(snapshot):
            rank = hit.fit(said, name)
            if rank is not None:
                fits.append((rank, node, said, popup))
            value = _attribute(node, "value") if node["role"] in hit.TEXT_BOXES else None
            rank = hit.fit(value, name) if value else None
            # Not a value that carries the words further in (2), as an editor's long value can.
            if rank is not None and rank < 2:
                values.append((rank, node, said, popup))
        controls = [(rank, node, said, popup) for rank, node, said, popup in fits if node["role"] in view.CONTROLS]
        by_value = not controls
        controls = controls or values
        # An open popup's before the page's, since the step before most likely opened it.
        controls = [(rank, node, said, popup) for rank, node, said, popup in controls if popup] or controls
        least = min((rank for rank, _, _, _ in controls), default=None)
        # chrome-devtools-mcp's click and fill wait 5s for a disabled control, then fail.
        usable = any(rank == least and not by_value and _attribute(node, "disabled") is None
                     for rank, node, _, _ in controls)
        if snapshot != last:
            last, changed = snapshot, took
        # A control already there that carries the words further in (2) must not win over one still opening; but a page
        # that has stopped changing is unlikely to show a better fit, or to enable the best.
        if (usable and least is not None and least < 2) or took - changed >= NAME_STILL:
            break
    if not controls:
        others = "; lines that carry them but are not controls: %s" % ", ".join(
            _named_line(node, said) for _, node, said, _ in fits[:NAMES_SHOWN]) if fits else ""
        return ('no control\'s name carries the words of name "%s", after %.1fs%s. Give a uid, or take_snapshot to see '
                "the names" % (name, took, others)) + _popups_note(snapshot), None
    key = "value" if by_value else None
    best = [(node, said) for rank, node, said, _ in controls if rank == least]
    # A combobox gives way to a text box inside it, as Slides' combobox "Font size" does to its textbox "Font size".
    boxes = {node["uid"] for node, _ in best if node["role"] in ("textbox", "searchbox")}
    best = [(node, said) for node, said in best
            if not (node["role"] == "combobox" and any(below["uid"] in boxes for below in view.below(node)))]
    if best[1:]:
        # A tie inside a popup needs no note on it: the step already means one of its controls.
        note = "" if any(popup for _, _, _, popup in controls) else _popups_note(snapshot)
        return ('%d controls fit name "%s" equally well: %s. Give its uid, or more of its %s\'s words'
                % (len(best), name, ", ".join(_named_line(node, said, key) for node, said in best[:NAMES_SHOWN]),
                   "value" if by_value else "name")) + note, None
    node, said = best[0]
    found = 'name "%s" %s %s' % (name, "fits the value of" if by_value else "is", _named_line(node, said, key))
    if _attribute(node, "disabled") is not None:
        return found + ", which is disabled: do first what enables it", None
    return found, node["uid"]


def _popups_note(snapshot):
    held = {}
    for node, said, popup in _names(snapshot):
        if popup is not None:
            controls = held.setdefault(popup["uid"], (popup, []))[1]
            if node["role"] in view.CONTROLS and said:
                controls.append(_named_line(node, said))
    if not held:
        return ""
    # An alert's message is its description.
    return ". Open over the page: %s" % "; ".join(
        _named_line(popup, _name(popup), "description") + (", holding " + ", ".join(controls[:POPUP_CONTROLS])
                                                          if controls else "")
        for popup, controls in held.values())


def _names(text):
    lines = text.split("\n")
    span = view.snapshot_span(lines)
    if span is None:
        return
    start, end = span
    for top in view.tree(lines[start:end])[0]:
        # Not the root's own number: an element keeps its uid only while every snapshot sees it, so the page a modal
        # dialog hid comes back under a new number, its menus with it, while the root keeps its own.
        page_seen = min((_first_seen(child) for child in top["children"]), default=_first_seen(top))
        yield from _named_nodes([top], page_seen, None)


def _named_nodes(nodes, page_seen, popup):
    for node in nodes:
        yield node, _name(node), popup
        # One there since the page's first elements, like the Guardian's navigation menus or Excalidraw's color pickers,
        # is part of the page. A modal one is open however old: a native modal dialog hides the page, leaving itself
        # the oldest element under the root.
        opened = node["role"] in POPUPS and (_first_seen(node) > page_seen or _attribute(node, "modal") is not None)
        yield from _named_nodes(node["children"], page_seen, popup or (node if opened else None))


def _name(node):
    name = view.NAME.match(node["rest"])
    return name.group(1) if name and name.group(1).strip() else ""


def _attribute(node, key):
    name = view.NAME.match(node["rest"])
    rest = node["rest"][name.end():] if name else node["rest"]
    # "" for one with no value, like disabled; None when the line lacks it.
    return next((found.group(2) or "" for found in view.ATTRIBUTE.finditer(rest) if found.group(1) == key), None)


def _first_seen(node):
    found = view.UID_NUMBER.fullmatch(node["uid"])
    # 0 for a line of a name or value holding a line break that only looks like an element's.
    return int(found.group(1)) if found else 0


def _named_line(node, said, key=None):
    parts = ["uid=%s %s" % (node["uid"], node["role"])] + (['"%s"' % _shown(said)] if said else [])
    value = _attribute(node, key) if key else None
    if value:
        parts.append('%s="%s"' % (key, _shown(value)))
    return " ".join(parts)


def _shown(text):
    return text if len(text) <= hit.SHOWN else text[:hit.SHOWN - 1].rstrip() + "…"
