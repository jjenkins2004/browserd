"""Claude Code for test_whole.py, as the benchmark calls it: its version, the first request of a run, an answer to a
prompt, and a run, whose agent opens its task's page in the run's Chrome, reads the number on it and reports it."""
import argparse
import contextlib
import functools
import json
import os
import re
import sys
import time
import urllib.request

import paths
from chrome import pages
from chrome.devtools import Connection

# Where the test left a file named quit, one agent quits its Chrome once another run has its result: this is its pid.
QUITTER = paths.DATA / "quitter"
VERSION = "9.9.9"


def say(type, **event):
    print(json.dumps({"type": type, **event}), flush=True)


# Of each fact, it finds the first right value.
def told(prompt):
    if "## The facts" not in prompt:
        return "ok"  # the check before a batch
    reply, _, facts = prompt.partition("## The facts")
    return json.dumps([{"fact": int(number), "value": int(right in reply), "quotes": [right] * (right in reply)}
                       for number, right in re.findall(r"^(\d+)\. .*\n +\(1\) (.*)", facts, re.M)])


def looked_up(prompt, port):
    found = re.search("^Start at: (.+)$", prompt, re.M)
    assert found
    with Connection(port) as chrome:
        tab = chrome.call("Target.createTarget", url=found[1])["targetId"]
        session = chrome.call("Target.attachToTarget", targetId=tab, flatten=True)["sessionId"]
        number = pages.until(functools.partial(pages.evaluate, chrome, session),
                             "document.querySelector('output')?.value", 10)
        with contextlib.suppress(FileNotFoundError):
            QUITTER.with_name("quit").rename(QUITTER)  # one agent alone can
            QUITTER.write_text(str(os.getpid()), encoding="utf-8")
            while not any(paths.RESULTS.glob("*/*.jsonl")):
                time.sleep(0.05)
            chrome.post("Browser.close")
            time.sleep(60)  # until it is killed
    return number


def run(prompt, port):
    say("system", subtype="init", claude_code_version=VERSION,
        mcp_servers=[{"name": "pretended", "status": "connected"}])
    usage = {"input_tokens": 10, "cache_creation_input_tokens": 100, "cache_read_input_tokens": 1000,
             "output_tokens": 20, "cache_creation": {"ephemeral_5m_input_tokens": 0, "ephemeral_1h_input_tokens": 100}}
    say("assistant", message={"id": "1", "usage": usage, "content": [{"type": "tool_use", "id": "a", "name": "look"}]})
    number = looked_up(prompt, port)
    say("user", message={"content": [{"type": "tool_result", "tool_use_id": "a", "content": number}]})
    say("result", subtype="success", is_error=False, result="RESULT: %s in stock\nDONE: yes\nBLOCKED: none" % number,
        num_turns=2, duration_ms=1000, total_cost_usd=0.01, usage=usage)


def main():
    if sys.argv[1:] == ["--version"]:
        print(VERSION + " (Claude Code)")
        return
    parser = argparse.ArgumentParser()
    for option in "--output-format", "--append-system-prompt", "--mcp-config":
        parser.add_argument(option)
    args, prompt = parser.parse_known_args()[0], sys.stdin.read()
    if os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") == "none":  # claude.check_prompt's look, on a server of its own
        asked = json.dumps({"system": args.append_system_prompt, "messages": [{"role": "user", "content": prompt}]})
        urllib.request.urlopen(os.environ["ANTHROPIC_BASE_URL"] + "/v1/messages", asked.encode())
    elif args.output_format == "json":
        print(json.dumps({"result": told(prompt)}))
    else:
        run(prompt, int(json.loads(args.mcp_config)["mcpServers"]["pretended"]["args"][0]))


if __name__ == "__main__":
    main()
