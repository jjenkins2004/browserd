"""Which control a step's name means, found in snapshots, and what an agent reads when it means none or several."""

import collections

from . import checked, hit, view
from ..protocol import mcp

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

Fit = collections.namedtuple("Fit", "rank node popup")  # popup: the one open over the page that holds node, or None


class Look:
    def __init__(self, snapshot, name):
        self.elements = list(_elements(snapshot))
        self.fits, self.key = _fits(self.elements, name, lambda node: node.name), None
        controls = [fit for fit in self.fits if fit.node.role in view.CONTROLS]
        if not controls:
            boxes = [(node, popup) for node, popup in self.elements if node.role in hit.TEXT_BOXES]
            # Not a value that carries the words further in (2), as an editor's long value can.
            controls = [fit for fit in _fits(boxes, name, lambda node: node.attribute("value") or "") if fit.rank < 2]
            self.key = "value"
        # An open popup's before the page's, since the step before most likely opened it.
        controls = [fit for fit in controls if fit.popup] or controls
        least = min((fit.rank for fit in controls), default=2)
        self.best = [fit for fit in controls if fit.rank == least]
        # A control already there that carries the words further in (2) must not win over one still opening.
        # chrome-devtools-mcp's click and fill wait 5s for a disabled control, then fail.
        self.usable = least < 2 and not self.key and any(fit.node.attribute("disabled") is None for fit in self.best)


def named(devtools, page_id, name):
    took, changed, last, look = 0.0, 0.0, None, Look("", name)
    for took, snapshot in checked.snapshots(devtools, page_id, NAME_WAIT):
        if snapshot != last:
            changed, last, look = took, snapshot, Look(snapshot, name)
        # A page that has stopped changing is unlikely to show a better fit, or to enable the best.
        if look.usable or took - changed >= NAME_STILL:
            break
    if not look.best:
        others = "; lines that carry them but are not controls: %s" % _listed(look.fits) if look.fits else ""
        raise mcp.ToolError('no control\'s name carries the words of name "%s", after %.1fs%s. Give a uid, or '
                            "take_snapshot to see the names%s" % (name, took, others, _popups_note(look.elements)))
    # A combobox gives way to a text box inside it, as Slides' combobox "Font size" does to its textbox "Font size".
    boxes = {fit.node.uid for fit in look.best if fit.node.role in ("textbox", "searchbox")}
    best = [fit for fit in look.best if fit.node.role != "combobox"
            or not any(below.uid in boxes for below in view.walk(fit.node.children))]
    if best[1:]:
        # A tie inside a popup needs no note on it: the step already means one of its controls.
        note = "" if best[0].popup else _popups_note(look.elements)
        raise mcp.ToolError('%d controls fit name "%s" equally well: %s. Give its uid, or more of its %s\'s words%s'
                            % (len(best), name, _listed(best, look.key), look.key or "name", note))
    node = best[0].node
    found = 'name "%s" %s %s' % (name, "fits the value of" if look.key else "is", _line(node, look.key))
    if node.attribute("disabled") is not None:
        raise mcp.ToolError(found + ", which is disabled: do first what enables it")
    return found, node.uid


def _fits(elements, name, said):
    ranked = [Fit(hit.fit(said(node), name), node, popup) for node, popup in elements]
    return [fit for fit in ranked if fit.rank is not None]


def _elements(text):
    for top in view.tree(view.split(text)[1] or []):
        # Not the root's own number: an element keeps its uid only while every snapshot sees it, so the page a modal
        # dialog hid comes back under a new number, its menus with it, while the root keeps its own.
        page_seen = min((_first_seen(child) for child in top.children), default=_first_seen(top))
        yield from _with_popups([top], page_seen, None)


def _with_popups(nodes, page_seen, popup):
    for node in nodes:
        yield node, popup
        # One there since the page's first elements, like the Guardian's navigation menus or Excalidraw's color pickers,
        # is part of the page. A modal one is open however old: a native modal dialog hides the page, leaving itself
        # the oldest element under the root.
        opened = node.role in POPUPS and (_first_seen(node) > page_seen or node.attribute("modal") is not None)
        yield from _with_popups(node.children, page_seen, popup or (node if opened else None))


def _first_seen(node):
    found = view.UID_NUMBER.fullmatch(node.uid)
    # 0 for a line of a name or value holding a line break that only looks like an element's.
    return int(found.group(1)) if found else 0


def _popups_note(elements):
    notes = []
    for popup in dict.fromkeys(popup for _, popup in elements if popup):
        controls = [node for node in view.walk(popup.children) if node.role in view.CONTROLS and node.name]
        # An alert's message is its description.
        notes.append(_line(popup, "description")
                     + (", holding " + ", ".join(map(_line, controls[:POPUP_CONTROLS])) if controls else ""))
    return ". Open over the page: %s" % "; ".join(notes) if notes else ""


def _listed(fits, key=None):
    return ", ".join(_line(fit.node, key) for fit in fits[:NAMES_SHOWN])


def _line(node, key=None):
    name, value = hit.shown(node.name), hit.shown(node.attribute(key) or "" if key else "")
    return "uid=%s %s%s%s" % (node.uid, node.role, ' "%s"' % name if name else "",
                              ' %s="%s"' % (key, value) if value else "")
