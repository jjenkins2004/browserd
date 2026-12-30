"""Where browserd's code is, and where it keeps its records: the folder BROWSERD_HOME names, else .run in a git
checkout, else, for an installed copy, the user's own folder (system.DATA)."""

import contextlib
import os

from .. import system

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # browser/config/paths.py


def _run():
    home = os.environ.get("BROWSERD_HOME")
    if home:
        return os.path.abspath(os.path.expanduser(home))
    if os.path.exists(os.path.join(ROOT, ".git")):  # a folder in a clone, a file in a worktree
        return os.path.join(ROOT, ".run")
    # Not beside the code: a new version replaces that folder, and Homebrew's is not the user's to write in.
    return system.DATA


RUN = _run()
LOGS = os.path.join(RUN, "logs")


def version():
    with contextlib.suppress(OSError), open(os.path.join(ROOT, "VERSION")) as handle:
        return handle.read().strip() or "unknown"
    return "unknown"
