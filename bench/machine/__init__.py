"""What the benchmark asks of the operating system, behind one set of names, which each system's file here gives in
full."""
import sys

if sys.platform == "darwin":
    from .macos import *  # noqa: F401,F403
elif sys.platform == "win32":
    from .windows import *  # noqa: F401,F403
else:
    raise ImportError("the benchmark runs on macOS and Windows, not on %s" % sys.platform)
