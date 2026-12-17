"""A stdio MCP server that lists the tools in a JSON file and runs none of them: python3 stub.py <tools.json>.

Every call is answered as an error saying no tool runs, so an agent that calls one anyway writes out its calls instead.
"""
import json
import sys

TOOLS = json.loads(open(sys.argv[1], encoding="utf-8").read())
NOT_RUN = "Not run: this is a planning exercise, so no tool runs. Write out the calls you would make instead."

for line in sys.stdin:
    message = json.loads(line)
    if "id" not in message:
        continue  # a notification, which takes no answer
    method = message.get("method")
    if method == "initialize":
        result = {"protocolVersion": message["params"]["protocolVersion"], "capabilities": {"tools": {}},
                  "serverInfo": {"name": "browserd", "version": "stub"}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        result = {"isError": True, "content": [{"type": "text", "text": NOT_RUN}]}
    else:
        result = {}
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": result}) + "\n")
    sys.stdout.flush()
