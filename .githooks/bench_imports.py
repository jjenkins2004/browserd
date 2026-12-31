"""Refuses a commit after which one more file of bench/ imports browserd (browser/), itself or through another module of
the repo. Only bench/harness/ may. A moved file counts as one more."""
import ast
import functools
import subprocess
import sys
from pathlib import PurePosixPath

BENCH, HARNESS, BROWSERD = "bench/", "bench/harness/", "browser/"


def git(*argv, said=b""):
    return subprocess.run(["git", *argv], input=said, stdout=subprocess.PIPE, check=True).stdout


def read(revision, files):
    told = git("cat-file", "--batch", said="".join("%s:%s\n" % (revision, file) for file in files).encode())
    texts, at = {}, 0
    for file in files:
        start = told.index(b"\n", at) + 1  # git answers with a line ending in the size, the text, then a line break
        at = start + int(told[at:start].split()[-1]) + 1
        texts[file] = told[start:at - 1]
    return texts


def named(file, node):
    folder = PurePosixPath(file).parent
    places = [PurePosixPath(), PurePosixPath("bench"), PurePosixPath("bench/tools"), folder]
    if isinstance(node, ast.Import):
        names = [alias.name for alias in node.names]
    elif isinstance(node, ast.ImportFrom):
        if node.level:
            places = [(folder, *folder.parents)[node.level - 1]]
        names = [".".join(filter(None, (node.module, alias.name))) for alias in node.names]
    elif (isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", None)) in
          ("import_module", "__import__") and node.args and isinstance(node.args[0], ast.Constant)):
        names = [str(node.args[0].value)]
    else:
        return
    for name in names:
        parts = name.split(".")
        for place in places:
            for end in range(1, len(parts) + 1):  # a.b.c runs a and a.b too
                yield place.joinpath(*parts[:end])


@functools.cache
def imports(file, text):
    paths = {path for node in ast.walk(ast.parse(text, file)) for path in named(file, node)}
    return {name for path in paths for name in (str(path) + ".py", str(path / "__init__.py"))}


def importers(revision):  # "" for what is staged
    listed = git("ls-tree", "-r", "-z", "--name-only", revision) if revision else git("ls-files", "-z")
    files = {name for name in listed.decode().split("\0") if name.endswith(".py")}
    texts = read(revision, sorted(files))

    def chain(file, seen):
        seen.add(file)
        for name in sorted(imports(file, texts[file]) & files - seen, reverse=True):
            if name.startswith(BROWSERD):
                return [file, name]
            if not name.startswith(BENCH) and (rest := chain(name, seen)):  # a file of bench/ answers for itself
                return [file, *rest]

    chains = {file: chain(file, set()) for file in files if file.startswith(BENCH) and not file.startswith(HARNESS)}
    return {file: found for file, found in chains.items() if found}


def main():
    # Both sides of a merge that git leaves to be committed by hand.
    merging = subprocess.run(["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"], stdout=subprocess.PIPE).stdout
    before = {file for parent in ("HEAD", *merging.decode().split()) for file in importers(parent)}
    if new := {file: chain for file, chain in importers("").items() if file not in before}:
        print("Commit refused: in bench/, only %s may import browserd. In the last commit these did not:" % HARNESS,
              *("  " + " -> ".join(chain) for _, chain in sorted(new.items())), sep="\n", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
