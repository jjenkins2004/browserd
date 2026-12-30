"""browserd tool calls from the bench's own code, over browserd's MCP endpoint, as an agent's claude -p makes them:

    text, failed = call(MCP_URL, "tab_list", {"session": "ab12cd"})
"""
import json
import re
import urllib.request

import transcripts

RETURNED = re.compile(r"```json\s*(.*?)\s*```", re.S)
SESSION = re.compile(r"session (\w{6}), on the ")  # session_start's reply


def call(endpoint, tool, arguments):
    """(text, failed): the tool's reply as text, and whether it failed: an error, or a queue that stopped. endpoint is
    browserd's MCP endpoint, like http://127.0.0.1:9230/mcp."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": tool, "arguments": arguments}}).encode()
    request = urllib.request.Request(endpoint, data=body, method="POST", headers={"Content-Type": "application/json"})
    answer = json.loads(urllib.request.urlopen(request, timeout=180).read().decode("utf-8"))
    if "error" in answer:
        return answer["error"].get("message", str(answer["error"])), True
    result = answer["result"]
    text = "\n".join(item.get("text", "") for item in result.get("content", []) if item.get("type") == "text")
    return text, bool(result.get("isError")) or transcripts.STOPPED.search(text) is not None


def returned(text):
    found = RETURNED.search(text)
    try:
        return json.loads(found.group(1)) if found else None
    except ValueError:
        return None


def start(endpoint, profile, label):
    """A new browserd session's id on profile."""
    text, failed = call(endpoint, "session_start", {"profile": profile, "label": label})
    found = SESSION.search(text)
    if failed or not found:
        raise RuntimeError("session_start failed: %s" % text[:300])
    return found.group(1)


def evaluate_once(endpoint, session, url, function):
    """(text, failed): function run on url in a new tab of session, the tab closed again."""
    text, failed = call(endpoint, "tab_open", {
        "session": session, "url": url, "steps": [{"tool": "evaluate_script", "function": function}]})
    if text:
        call(endpoint, "tab_close", {"session": session, "tabs": [text.split()[0]]})
    return text, failed
