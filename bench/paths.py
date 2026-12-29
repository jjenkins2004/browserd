"""Where the bench's code and data are: its code in this folder of the browserd repo, its data in a folder outside the
repo; README.md, "Directory Layout", says what the data folder holds."""
import json
import os
import sys
import time
from pathlib import Path

BENCH = Path(__file__).resolve().parent
ROOT = BENCH.parent  # the browserd checkout this bench is in
sys.path.append(str(ROOT))  # for the bench's and the suites' imports of `browser`
DATA = Path(os.environ.get("BROWSERD_BENCH_DATA", ROOT.parent / "browserd-bench")).expanduser().resolve()
RESULTS = DATA / "results"  # a folder for each batch run, and nothing else
INVALID = DATA / "_invalid"
MEASURE = ROOT.parent / "browserd-measure"  # the worktree measure.py serves each commit from


def new_folder(benchmark, benchmark_version, browser_version, **more):
    now = time.localtime()
    folder = RESULTS / ("%s_%s" % (time.strftime("%Y-%m-%d_%H-%M-%S", now), browser_version))
    folder.mkdir(parents=True)
    (folder / "config.json").write_text(json.dumps({
        "benchmark": benchmark, "benchmark_version": benchmark_version, "browser_version": browser_version,
        "started": time.strftime("%Y-%m-%d %H:%M:%S", now), **more}, indent=2), encoding="utf-8")
    return folder
