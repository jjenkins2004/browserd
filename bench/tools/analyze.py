#!/usr/bin/env python3
"""Tool-use breakdown of results folders: per folder, the tools called, errors, result sizes, and steps per queue or
tab_open call.

    python bench/tools/analyze.py <folder> [more folders...]
"""
import collections
import io
import statistics
import sys
import typing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # bench/, for paths and transcripts
import paths  # noqa: E402
import transcripts  # noqa: E402


def runs(folder):
    for path in sorted((paths.RESULTS / folder).glob("*.jsonl")):
        calls, results = {}, []
        api_ms = total_ms = None
        for e in transcripts.events(path.read_text(encoding="utf-8", errors="replace")):
            content = (e.get("message") or {}).get("content")
            if isinstance(content, list):
                for b in content:
                    if b.get("type") == "tool_use":
                        calls[b["id"]] = b
                    elif b.get("type") == "tool_result":
                        c = b.get("content")
                        text = c if isinstance(c, str) else "".join(
                            x.get("text", "") for x in (c or []) if isinstance(x, dict))
                        images = 0 if isinstance(c, str) else sum(
                            1 for x in (c or []) if isinstance(x, dict) and x.get("type") == "image")
                        results.append((b.get("tool_use_id"), transcripts.failed(b), text, images))
            if e.get("type") == "result":
                api_ms, total_ms = e.get("duration_api_ms"), e.get("duration_ms")
        yield folder, path.stem, calls, results, api_ms, total_ms


def main():
    # -v prints failed tool results, which may quote a page in any language, and Windows' piped stdout uses the
    # ANSI code page.
    typing.cast(io.TextIOWrapper, sys.stdout).reconfigure(encoding="utf-8", errors="replace")
    folders = [name for name in sys.argv[1:] if name != "-v"]
    per = collections.defaultdict(lambda: {"tools": collections.Counter(), "errors": collections.Counter(),
                                           "chars": [], "steps": [], "step_tools": collections.Counter(),
                                           "err_text": [], "api": [], "rest": [], "images": 0})
    for folder, name, calls, results, api_ms, total_ms in (one for folder in folders for one in runs(folder)):
        a = per[folder]
        chars = 0
        for tid, err, text, images in results:
            call = calls.get(tid, {})
            tool = call.get("name", "?").split("__")[-1]
            chars += len(text)
            a["images"] += images
            if err:
                a["errors"][tool] += 1
                a["err_text"].append((name, tool, text[:160].replace("\n", " | ")))
        for call in calls.values():
            tool = call["name"].split("__")[-1]
            a["tools"][tool] += 1
            steps = call["input"].get("steps") or []
            if tool == "queue" or (tool == "tab_open" and steps):  # tab_open runs steps on the new tab too
                a["steps"].append(len(steps))
                for s in steps:
                    if isinstance(s, dict):
                        a["step_tools"][s.get("tool")] += 1
        a["chars"].append(chars)
        if api_ms is not None:
            a["api"].append(api_ms / 1000)
            a["rest"].append((total_ms - api_ms) / 1000)
    for folder, a in per.items():
        print("== %s: %d runs, median result chars %.0f, median api %.0fs, median non-api %.0fs, images %d" % (
            folder, len(a["chars"]), statistics.median(a["chars"]), statistics.median(a["api"] or [0]),
            statistics.median(a["rest"] or [0]), a["images"]))
        print("   tools:", dict(a["tools"].most_common()))
        print("   errors:", dict(a["errors"].most_common()))
        if a["steps"]:
            print("   steps per queue or tab_open with steps: median %.0f, mean %.1f, max %d; step tools %s" % (
                statistics.median(a["steps"]), statistics.mean(a["steps"]), max(a["steps"]),
                dict(a["step_tools"].most_common())))
        if "-v" in sys.argv:
            for row in a["err_text"]:
                print("   ERR", *row)


if __name__ == "__main__":
    main()
