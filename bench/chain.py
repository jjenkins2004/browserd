"""A batch, run.py, started as a process of its own, and started once more if it stopped."""
import shlex
import subprocess
import sys
import time

import paths

RESUME_AFTER = 120  # seconds before a stopped batch is resumed: Playwright's server can fail a few starts in a row


def log(text):
    print("%s %s" % (time.strftime("%Y-%m-%d %H:%M"), text), flush=True)


def suite(folder, given):
    out = folder / "log.txt"
    for attempt in (1, 2):
        before = out.stat().st_size if out.exists() else 0
        with out.open("a", encoding="utf-8") as handle:
            code = subprocess.run([sys.executable, str(paths.BENCH / "run.py"), str(folder)] + shlex.split(given),
                                  stdout=handle, stderr=subprocess.STDOUT).returncode
        with out.open("rb") as handle:
            handle.seek(before)
            added = handle.read().decode("utf-8", errors="replace")
        if code == 0 and "the batch stops" not in added:
            log("%s done" % folder.name)
            return True
        log("%s stopped (try %d)" % (folder.name, attempt))
        if attempt == 1:
            time.sleep(RESUME_AFTER)
            with out.open("a", encoding="utf-8") as handle:
                handle.write("--- resumed\n")
    return False
