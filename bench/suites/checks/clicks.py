"""What a run clicked, on whichever browser server, for the choices that no request of a site shows, such as those of a
cookie banner."""
import re

from suites import checks
from suites.checks import forms


def named(run: checks.Run, name: str) -> list[str]:
    """What the run clicked whose name starts with the regex name, case aside: the names of the elements, then the parts
    of its scripts that look for such a name and click. A click at a point of a screenshot names nothing: it is left
    out."""
    names, clicked, scripts = {}, [each.name for each in forms.Pages(run).clicked], []
    # Playwright's reply to a click gives the script it ran, which names the element. "Don't allow", however a script
    # writes it, is no "allow", nor is a name that a script goes on from to click a refusal.
    script = re.compile(r"\b(?:don\W.{0,9}?|not )\b%s"
                        r"|((?:\b|\\b)%s(?:(?!\b(?:dismiss|reject|decline|don\b)).)*\.click\()" % (name, name), re.I)
    for call in run.calls:
        if "click" in "%s %s" % (call.tool, call.input.get("action")):
            clicked += [names.get(str(value), "") for value in call.input.values()]
        # An element's line in a reply of chrome-devtools-mcp, and in one of Claude in Chrome.
        names.update(re.findall(r'uid=(\S+) \S+ "([^"\n]*)"', call.reply))
        names.update((ref, label) for label, ref in re.findall(r'"([^"\n]*)"[^"\n]*\[(ref_\d+)\]', call.reply))
        scripts += filter(None, script.findall("%s\n%s" % (call.input, call.reply)))
    return [each for each in clicked if re.match(name, each, re.I)] + scripts
