"""Print a run's plans, each session's last answer, with any call it tried though none runs:
python3 show.py <label> [scenario ...].
"""
import json
import sys

from run import DATA

folder = DATA / sys.argv[1]
for path in sorted(folder.glob("*.jsonl")):
    if len(sys.argv) > 2 and path.stem.rsplit("-r", 1)[0] not in sys.argv[2:]:
        continue
    tried, answer = [], "(no answer)"
    for line in path.open():
        message = json.loads(line)
        if message.get("type") == "assistant":
            tried += [block["name"] for block in message["message"]["content"] if block["type"] == "tool_use"]
        elif message.get("type") == "result":
            answer = message.get("result", "(no answer)")
    print("=" * 20, path.stem, "(tried to call: %s)" % ", ".join(tried) if tried else "")
    print(answer)
