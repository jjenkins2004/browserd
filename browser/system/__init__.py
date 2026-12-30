"""What differs between macOS and Windows, behind one set of names: README.md says what each name is, and macos.py and
windows.py each give them all."""

import sys


# Defined before the import below: macos.py and windows.py import it from here.
class Unanswered(Exception):
    pass


if sys.platform == "darwin":
    from .macos import *  # noqa: F401,F403
elif sys.platform == "win32":
    from .windows import *  # noqa: F401,F403
else:
    raise ImportError("browserd runs on macOS and Windows, not %s" % sys.platform)
