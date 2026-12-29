"""Claude Code as the bench calls it, for a run and for a grade."""
import json
import os
import subprocess
from pathlib import Path

import procs

CLAUDE = os.environ.get("BROWSERD_BENCH_CLAUDE", "claude")  # the Claude Code to run: a pinned binary, or PATH's
# Outside the home folder and the repo: README.md, "Runs of everyday start in", says why.
START = Path("/tmp/browserd-everyday-start")


def env():
    # The parent Claude Code session's own variables would tie each child to it, and a child that does not wait
    # for its MCP server (Playwright's npx start takes seconds) begins its first turn with no browser tools.
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "MCP_CONNECTION"))}
    env["MCP_CONNECTION_NONBLOCKING"] = "false"
    env["DISABLE_AUTOUPDATER"] = "1"  # one Claude Code version for a whole batch
    # Keeps two things out of a prompt: the CLAUDE.md files and rules of the folders above the start folder, and the
    # section on the memory folder Claude Code keeps for it.
    env["CLAUDE_CODE_DISABLE_CLAUDE_MDS"] = "1"
    env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
    return env


def folder():
    START.mkdir(parents=True, exist_ok=True)
    return START


def ask(prompt, model):
    out = subprocess.run(procs.command([CLAUDE, "-p", "--model", model, "--output-format", "json", "--tools", "",
                                        "--strict-mcp-config", "--mcp-config", '{"mcpServers": {}}',
                                        "--setting-sources", "project", "--no-session-persistence"]),
                         input=prompt.encode("utf-8", "replace"),  # a binary post can hold lone surrogates
                         capture_output=True, cwd=folder(), env=env(), check=True)
    return json.loads(out.stdout)["result"].strip().removeprefix("```json").removeprefix("```").removesuffix("```")
