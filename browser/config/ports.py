"""The two ports browserd serves on, the MCP server's and the dashboard's: 9230 and 9231, unless browserd setup saved
others in the records folder's ports.json, which each server and command reads as it starts."""

import contextlib
import json
import os

from . import paths

HOST = "127.0.0.1"
DEFAULTS = 9230, 9231
LEAST, MOST = 1024, 65535  # below 1024 a port needs administrator rights on a Mac
FILE = os.path.join(paths.RUN, "ports.json")


def load():
    with contextlib.suppress(OSError, ValueError, KeyError, TypeError), open(FILE) as handle:
        saved = json.load(handle)
        mcp, page = saved["mcp"], saved["page"]
        if mcp != page and not problem(mcp) and not problem(page):
            return mcp, page
    return DEFAULTS


def problem(port):
    fine = isinstance(port, int) and LEAST <= port <= MOST
    return None if fine else "a port is a whole number from %d to %d" % (LEAST, MOST)


def save(mcp, page):
    os.makedirs(paths.RUN, exist_ok=True)
    with open(FILE, "w") as handle:
        handle.write(json.dumps({"mcp": mcp, "page": page}) + "\n")


MCP, PAGE = load()
