"""Colors for browserd's command: written only to a terminal, never with NO_COLOR set or TERM=dumb. Piped output stays
plain, since the installers read it."""

import os
import sys

from .. import system

_CODES = {"bold": "1", "dim": "2", "red": "31", "green": "32", "yellow": "33", "cyan": "36"}


def _on(stream):
    return (stream.isatty() and not os.environ.get("NO_COLOR") and os.environ.get("TERM") != "dumb"
            and system.ansi(stream))


OUT = _on(sys.stdout)
ERR = _on(sys.stderr)


def paint(text, *styles, err=False):
    if not styles or not (ERR if err else OUT):
        return text
    return "\033[%sm%s\033[0m" % (";".join(_CODES[style] for style in styles), text)
