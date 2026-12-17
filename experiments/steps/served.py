"""Print, as JSON, the tools/list a browserd checkout serves, built the way browser.server.serve builds it, with no
browserd server, port or Chrome: python3 served.py <checkout>.

It imports the checkout's own browser package, so run it in a process of its own per checkout. The tools' runs are
left out; only what an agent sees is printed.
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))

from browser import server, tools  # noqa: E402
from browser.records.state import State  # noqa: E402

with tempfile.TemporaryDirectory() as home:
    state = State(str(Path(home) / "state.db"))
    allowed = server._allowed_tools()
    listed = (tools.tab_tools(state, None, None, tools.queue_steps(state, None, None, allowed, None))
              + [tools.queue_tool(state, None, None, allowed, None)] + tools.run_tools(state, None)
              + tools.profile_tools(state, None, None, None, None))
    # What browser/protocol/mcp.py's tools/list sends of each tool.
    print(json.dumps([{key: tool[key] for key in ("name", "description", "inputSchema")} for tool in listed], indent=1))
