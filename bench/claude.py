"""Claude Code as the bench calls it, for a run and for a grade."""
import json
import os
import subprocess

import paths
import procs

CLAUDE = os.environ.get("BROWSERD_BENCH_CLAUDE", "claude")  # the Claude Code to run: a pinned binary, or PATH's


def env():
    # The parent Claude Code session's own variables would tie each child to it, and a child that does not wait
    # for its MCP server (Playwright's npx start takes seconds) begins its first turn with no browser tools.
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "MCP_CONNECTION"))}
    env["MCP_CONNECTION_NONBLOCKING"] = "false"
    env["DISABLE_AUTOUPDATER"] = "1"  # one Claude Code version for a whole batch
    # The data folder lies under the home folder, so a run would load ~/.claude/CLAUDE.md and its rules as a parent
    # folder's, and a section on the memory folder Claude Code keeps for the data folder.
    env["CLAUDE_CODE_DISABLE_CLAUDE_MDS"] = "1"
    env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
    return env


def ask(prompt, model):
    out = subprocess.run(procs.command([CLAUDE, "-p", "--model", model, "--output-format", "json", "--tools", "",
                                        "--strict-mcp-config", "--mcp-config", '{"mcpServers": {}}',
                                        "--setting-sources", "project", "--no-session-persistence"]),
                         input=prompt.encode("utf-8", "replace"),  # a binary post can hold lone surrogates
                         capture_output=True, cwd=paths.DATA, env=env(), check=True)
    return json.loads(out.stdout)["result"].strip().removeprefix("```json").removeprefix("```").removesuffix("```")
