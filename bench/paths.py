"""Where the bench's code and data are: its code in this folder of the browserd repo, its data in a folder outside the
repo; README.md, "Directory Layout", says what the data folder holds."""
import os
import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parent
ROOT = BENCH.parent  # the browserd checkout this bench is in
sys.path.append(str(ROOT))  # for the bench's and the suites' imports of `browser`
DATA = Path(os.environ.get("BROWSERD_BENCH_DATA", ROOT.parent / "browserd-bench")).expanduser().resolve()
RESULTS = DATA / "results"  # a folder for each batch run, and nothing else
INVALID = DATA / "_invalid"
MEASURE = ROOT.parent / "browserd-measure"  # the worktree measure.py serves each commit from
# Outside the people's homes: agents may read there, and Claude Code finds no instruction files above it.
SCRATCH = Path(Path.home().anchor, "tmp")
START = SCRATCH / "everyday-start"  # where a claude -p that is no run starts
UPLOADS = SCRATCH / "everyday-files"  # the files a run's task uploads, as its prompt names them
# <Chrome's name>/: where its run's agent starts, what its pages download and what its tool writes
FILES = SCRATCH / "everyday-chromes"
