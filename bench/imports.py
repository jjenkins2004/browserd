"""What the commit hooks run: refuses a commit after which a file of bench/, as staged, breaks README.md's layers."""
import ast
import itertools
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
BELOW = {"machine": set(), "paths": {"machine"}, "chrome": {"machine", "paths"},
         "harness": {"chrome", "machine", "paths"}}
SYSTEM = {"sys.platform", "os.name", "platform"}

ABOVE = ("A layer may import only what is below it. Let the one above hand it in, as an argument or a function, or "
         "move it down:")
ASKS = ("Only machine/ may ask which system it is on. Give what you need to know a name there, the same in each "
        "system's file, and use that:")
OUTSIDE = ("Nothing in bench/ may import browserd, which it measures, or the repo's tests or experiments, and only "
           "bench/tests/ may import the bench's own tests. Write what you need in bench/, or run the other as a "
           "program of its own, as harness/browserd.py does browserd. A file of bench/ goes by its name there, `run` "
           "and not `bench.run`:")


def used(file, text):
    for node in ast.walk(ast.parse(text, "bench/%s" % file)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom):
            folder = file.parts[:-node.level] if node.level else ()
            for alias in node.names:
                yield node.lineno, ".".join([*folder, *filter(None, [node.module]), alias.name])
        elif isinstance(node, ast.Attribute) and ast.unparse(node) in SYSTEM:
            yield node.lineno, ast.unparse(node)
        elif isinstance(node, ast.Call) and ast.unparse(node.func).endswith(("import_module", "__import__")):
            for part in ast.walk(node):  # the name's beginning is enough, where the rest is put together
                if isinstance(part, ast.Constant) and isinstance(part.value, str):
                    yield node.lineno, part.value


# texts is {a file's path in bench/: its text}; others, the names of the repo's other modules, its tests included.
def wrong(texts, others):
    ours = {file.parts[0].removesuffix(".py") for file in texts}
    for file, text in texts.items():
        layer = file.parts[0].removesuffix(".py")
        allowed = BELOW.get(layer, ours - {"tests"}) | {layer}
        for line, name in used(file, text):
            top = name.split(".")[0]
            if layer != "machine" and {top, name} & SYSTEM:
                yield ASKS, str(file), line, name
            elif top in (ours | others) - allowed:
                yield OUTSIDE if top in others else ABOVE, str(file), line, name


def staged():
    listed = subprocess.run(["git", "ls-files", "-z", "*.py"], cwd=ROOT, stdout=subprocess.PIPE, check=True).stdout
    files = [name for name in listed.decode().split("\0") if name]
    ours = [name for name in files if name.startswith("bench/")]
    with tempfile.TemporaryDirectory() as copy:
        subprocess.run(["git", "checkout-index", "-z", "--stdin", "--prefix=%s/" % copy], cwd=ROOT,
                       input="\0".join(ours).encode(), check=True)
        texts = {PurePosixPath(name).relative_to("bench"): Path(copy, name).read_text(encoding="utf-8")
                 for name in ours}
    return texts, {name.split("/")[0].removesuffix(".py") for name in files}


if __name__ == "__main__":
    if found := sorted(set(wrong(*staged()))):
        print("Commit refused: what is staged breaks the layers of bench/ (bench/README.md, \"The layers\").",
              file=sys.stderr)
        for rule, lines in itertools.groupby(found, lambda line: line[0]):
            print("", rule, *("  bench/%s:%d: %s" % line[1:] for line in lines), sep="\n", file=sys.stderr)
        print("\nOnly what is staged counts: `git add` the change, then `git commit` again.", file=sys.stderr)
        raise SystemExit(1)
