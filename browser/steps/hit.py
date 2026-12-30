"""What a press at a point lands on, read off Chrome's accessibility tree, or off the DOM where the tree gives no words;
and fit, how well a text carries the words a press's on, or a step's name, gives."""

import collections
import functools
import json
import re
import unicodedata
import urllib.parse

from ..chrome import cdp

WAIT = 2.0  # seconds, for each of a read's calls
SHOWN = 60  # characters
# Roles a press acts on: the climb from the element hit stops at the first, whose name is what the press lands on.
CONTROLS = {"button", "link", "menuitem", "menuitemcheckbox", "menuitemradio", "tab", "checkbox", "radio", "switch",
            "option", "treeitem", "combobox", "textbox", "searchbox", "spinbutton", "slider", "cell", "gridcell",
            "columnheader", "rowheader", "listitem", "disclosuretriangle", "popupbutton", "listboxoption",
            "menulistoption"}
# Roles that hold controls: a press on one, between its controls, lands on none of them, so the climb stops below it
# and leaves its name and its controls' words out.
HOLDERS = {"menu", "menubar", "listbox", "toolbar", "tablist", "tree", "treegrid", "grid", "table", "row", "rowgroup",
           "radiogroup", "list", "group", "dialog", "alertdialog", "rootwebarea", "webarea", "document", "application",
           "main", "navigation", "region", "form", "search", "banner", "contentinfo", "complementary", "article",
           "feed", "tabpanel", "iframe", "iframepresentational", "menulistpopup"}
# Roles whose value a step's name or a press's on may give too: agents name what they see, and a box shows its value
# (the Google editors' title is the value of textbox "Rename").
TEXT_BOXES = {"textbox", "searchbox", "combobox"}

# words: the names and text any of which on may match, where name is what a report shows. role: "text" for words no
# control holds. An iframe from another site is named by its origin, since Chrome keeps its content in another process,
# which no read reaches into.
What = collections.namedtuple("What", "role name words value", defaults=("",))
NOTHING = What(None, "", [])
SHORT = 80  # characters of an element's text the DOM's words keep; a longer text is a holder's, like a menu's
PREFIX = 4  # letters from which an on's word may begin a longer word of the name: "Close" passes on "Closer"
# An element with two of these or more inside holds controls, as a menu or a toolbar does.
CLICKABLE = ", ".join(["a[href]", "button", "input", "select", "textarea", "[tabindex]"]
                      + ["[role=%s]" % role for role in sorted(CONTROLS)])
# For an element the tree names nothing for (a tool tile or a consent dialog under aria-hidden). The climb stops at two
# CLICKABLEs, so a wordless control, or a press between menu items, takes none of a toolbar's or menu's words. It passes
# a wordless clickable: GeoGebra's tile is a focusable img in a button holding its name.
DOM_WORDS = r"""function () {
  // An SVG element has no innerText, and Slides draws each word as a text node of its own, placed by x with no space
  // between: joined with spaces, so "Probe Title" is two words, not "ProbeTitle".
  const spaced = (n) => { const parts = [], walk = document.createTreeWalker(n, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) parts.push(walk.currentNode.data); return parts.join(' ').replace(/\s+/g, ' '); };
  const out = [];
  let e = this.nodeType === 1 ? this : this.parentElement;
  for (let depth = 0; e && e !== document.body && depth < 4; depth++) {
    if (e.querySelectorAll(%(clickable)s).length > 1) break;
    for (const key of ['aria-label', 'title', 'alt', 'placeholder', 'data-tooltip']) {
      const value = (e.getAttribute(key) || '').trim();
      if (value) out.push(value);
    }
    const text = (e.innerText !== undefined ? e.innerText : spaced(e)).trim();
    if (text.length > %(short)d) break;
    if (text) out.push(text);
    if (out.length && e.matches('a, button, input, select, textarea, label, summary, [role], [onclick], [tabindex]')) break;
    e = e.parentElement || e.getRootNode().host;
  }
  return out;
}""" % {"clickable": json.dumps(CLICKABLE), "short": SHORT}


def read(browser, session, x, y):
    ask = functools.partial(browser.call, session=session, wait=WAIT)
    # DOM.getNodeForLocation takes whole CSS px in the document, so a scrolled page's point is offset by its scroll; it
    # skips a pointer-events: none layer, as the press does.
    view = ask("Page.getLayoutMetrics")["cssVisualViewport"]
    try:
        hit = ask("DOM.getNodeForLocation", x=round(x + view["pageX"]), y=round(y + view["pageY"]))["backendNodeId"]
    except cdp.CdpError as exc:
        if "No node found" in str(exc):
            return NOTHING
        raise
    # A snapshot's view comes from this tree too, so the names match a view's. read's three calls to it take about 2ms.
    nodes = ask("Accessibility.getPartialAXTree", backendNodeId=hit, fetchRelatives=True)["nodes"]
    if not nodes:
        return NOTHING
    by_id = {node["nodeId"]: node for node in nodes}
    first = next((node for node in nodes if node.get("backendDOMNodeId") == hit), nodes[0])
    # The words drawn right in the element hit: a paragraph's, a clickable div's or an SVG text's own text, which the
    # tree gives as text children rather than as the element's name.
    said = " ".join(_text(node, "name") for node in nodes
                    if node.get("parentId") == first["nodeId"] and _role(node) == "statictext").strip()
    words, node = [said] if said else [], first
    while node is not None and _role(node) not in HOLDERS:
        role, name = _role(node), _text(node, "name")
        if name and not node.get("ignored"):
            words.append(name)
        if role in CONTROLS:
            # The DOM's for a control the tree names nothing, like a shape thumbnail with only a tooltip.
            words = words or _dom_words(ask, node.get("backendDOMNodeId") or hit)
            # The tree gives an input's value no text child, so said lacks it.
            value = _text(node, "value") if role in TEXT_BOXES else ""
            return What(role, name or [*words, value][0], words, value)
        node = by_id.get(node.get("parentId"))
    if _role(first) == "iframe":
        return What("iframe", _origin(ask, hit), [])
    words = words or _dom_words(ask, hit)
    return What("text", words[0], words) if words else What(None if first.get("ignored") else _role(first), "", [])


def carries(what, on):
    # Not further in a value, which can hold an editor's whole text: any press in it would pass for any word of it.
    return any(fit(said, on) is not None for said in what.words) or bool(what.value) and fit(what.value, on) in (0, 1)


def fit(said, on):
    need, have = _words(on), _words(said)
    if need:
        at = next((at for at in range(len(have) - len(need) + 1)
                   if all(map(_word, have[at:at + len(need)], need))), -1)
        whole = have == need
    else:  # an on with no words, a symbol like +
        want, text = _plain(on), _plain(said)
        at, whole = text.find(want), want == text
    # 0: said is on's words exactly; 1: it begins with them; 2: it carries them further in.
    return None if at < 0 else 0 if whole else 1 if at == 0 else 2


def described(what):
    if what.role == "iframe":
        return "a frame from %s, which browserd cannot read into" % what.name
    if what.role is None:
        return "nothing browserd could name"
    if not what.name:
        return "%s, which has no words" % (what.role if what.role not in ("generic", "none") else "a part of the page")
    return '%s "%s"' % (what.role, shown(what.name))


def shown(text):
    return text if len(text) <= SHOWN else text[:SHOWN - 1].rstrip() + "…"


def _word(have, want):
    # isalpha, so a number never passes on a longer one: 1000 on 10000.
    return have == want or (len(want) >= PREFIX and want.isalpha() and have.startswith(want))


def _plain(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _words(text):
    return re.findall(r"\w+", _plain(text))


def _text(node, key):
    return str((node.get(key) or {}).get("value") or "").strip()


def _role(node):
    return _text(node, "role").lower()


def _dom_words(ask, backend):
    target = ask("DOM.resolveNode", backendNodeId=backend)["object"]["objectId"]
    found = ask("Runtime.callFunctionOn", objectId=target, functionDeclaration=DOM_WORDS, returnByValue=True)
    value = (found.get("result") or {}).get("value")
    return [str(each) for each in value] if isinstance(value, list) else []


def _origin(ask, backend):
    attributes = ask("DOM.describeNode", backendNodeId=backend)["node"].get("attributes", [])
    src = dict(zip(attributes[::2], attributes[1::2])).get("src", "")
    return urllib.parse.urlsplit(src).netloc or "another site"
