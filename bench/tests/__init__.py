"""The benchmark's tests. The data folder is a temporary one for all of them, so that none ever sees the owner's."""
import atexit
import os
import tempfile

_data = tempfile.TemporaryDirectory()
atexit.register(_data.cleanup)
os.environ["BROWSERD_BENCH_DATA"] = _data.name
