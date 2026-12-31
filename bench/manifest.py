#!/usr/bin/env python3
"""The list of everyday's recordings, which the repo keeps (suites/recordings.json) while the recordings themselves,
large and holding signed-in pages, stay in the data folder. Checking them against it before a batch finds one lost,
changed or half copied, so two measurements do not run on different pages unnoticed.

    python bench/manifest.py                    check every recording in the list; exits 1 when one does not match
    python bench/manifest.py --write [task...]  put these tasks' recordings in the list, or every recording there is

The list holds, for each task:

    checksum         of all that a replay and the tasks' lines read of the recording, whatever its files' order and
                     dates
    entries          how many responses were recorded
    first_recorded   the UTC day its recording began
    last_recorded    the UTC day its last one was, by the date of entries.jsonl when the row was written
"""
import argparse
import concurrent.futures
import datetime
import hashlib
import json
import sys

import paths

RECORDINGS = paths.DATA / "recordings" / "everyday-v2"  # <task>/: chrome/replay.py's of a task's sites
LIST = paths.BENCH / "suites" / "recordings.json"


def _day(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).date().isoformat()


def _digest(path):
    return hashlib.sha256(path.read_bytes()).digest()


def _row(task):
    """The recording's row as it is on disk. Raises OSError when a file a replay would read is not there, ValueError
    when clock.json or a line of entries.jsonl is cut short; any other cut raises nothing."""
    folder = RECORDINGS / task
    clock, responses = folder / "clock.json", folder / "entries.jsonl"
    entries = [json.loads(line) for line in responses.read_bytes().splitlines()]
    bodies = sorted({entry["body"] for entry in entries if "body" in entry})
    checksum = hashlib.sha256()
    # Side by side, as Windows' virus scanner takes 17 ms for each of the 40,000 files the first time it is read.
    with concurrent.futures.ThreadPoolExecutor() as pool:
        for digest in pool.map(_digest, [clock, responses, *(folder / "bodies" / name for name in bodies)]):
            checksum.update(digest)
    # The text of pages whose recorded answers no script can read; most recordings have none. No entry names these
    # files, so their names count too.
    for path in sorted((folder / "texts").glob("*.json")):
        checksum.update(path.name.encode() + _digest(path))
    return {"checksum": checksum.hexdigest(), "entries": len(entries),
            "first_recorded": _day(json.loads(clock.read_text(encoding="utf-8"))["anchor"] / 1000),
            "last_recorded": _day(responses.stat().st_mtime)}


def _listed():
    return json.loads(LIST.read_text(encoding="utf-8"))


def write(tasks):
    """Put a row for each of tasks (their names) in the list, in place of the one it had. Raises as _row does, the
    list left as it was."""
    rows = {**_listed(), **{task: _row(task) for task in tasks}}
    lines = ",\n".join(" %s: %s" % (json.dumps(task), json.dumps(row)) for task, row in sorted(rows.items()))
    LIST.write_text("{\n%s\n}\n" % lines, encoding="utf-8")


def problems(tasks):
    """What is wrong with the recordings of tasks (names, none of a task whose every site is live: it has none), one
    string for each task whose recording is missing, cut short, not in the list or not the one in it; [] when all
    match."""
    found, listed = [], _listed()
    for task in tasks:
        if task not in listed:
            found.append("%s: its recording is not in the list, %s" % (task, LIST))
            continue
        try:
            row = _row(task)
        except (OSError, ValueError) as exc:
            found.append("%s: its recording is missing or cut short: %s" % (task, exc))
            continue
        if row["checksum"] != listed[task]["checksum"]:
            found.append("%s: its recording differs from the one in the list (%d entries here, %d there)" % (
                task, row["entries"], listed[task]["entries"]))
    return found


def main():
    parser = argparse.ArgumentParser(description="Check everyday's recordings against the list the repo keeps.")
    parser.add_argument("--write", nargs="*", metavar="task", help="put these recordings in the list, or all there are")
    args = parser.parse_args()
    if args.write is not None:
        tasks = args.write or [folder.name for folder in RECORDINGS.iterdir() if folder.is_dir()]
        write(tasks)
        print("%d recordings written to %s" % (len(tasks), LIST))
        return
    listed = _listed()
    found = problems(listed)
    if found:
        sys.exit("\n".join(found))
    print("all %d recordings in the list match" % len(listed))


if __name__ == "__main__":
    main()
