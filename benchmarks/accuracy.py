"""Benchmark B1 for the engine: compare it, symbol by symbol, with independent parsers.

    uv run python -m benchmarks.accuracy            # public repositories (repos.json)
    uv run python -m benchmarks.accuracy PATH ...   # any other project

The referees are ``ast`` for Python and the TypeScript compiler for TypeScript and
JavaScript. A symbol is identical when its kind, name, container, line and
signature match. Nothing is written: the table and the differences are printed.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Iterator
from dataclasses import astuple
from pathlib import Path

from benchmarks import oracle_typescript
from benchmarks.goldens import ExpectedSymbol
from benchmarks.oracle_python import python_symbols
from benchmarks.run_baseline import HERE, ensure_repo
from codeblueprint.discovery import SourceFile, discover
from codeblueprint.engine import extract

MAX_DIFFERENCES = 10  # printed per project


def referee(root: Path) -> Iterator[tuple[SourceFile, list[ExpectedSymbol] | None]]:
    """Every file a referee can read, with its symbols (None: the referee rejects it)."""
    files = discover(root).files
    for file in files:
        if file.language == "python":
            try:
                yield file, python_symbols((root / file.path).read_text(encoding="utf-8"))
            except (SyntaxError, ValueError):
                yield file, None
    scripts = [file for file in files if file.language in {"typescript", "javascript"}]
    answers = oracle_typescript.typescript_symbols([root / file.path for file in scripts])
    yield from zip(scripts, answers, strict=True)


def compare(root: Path) -> tuple[Counter[str], list[str]]:
    totals: Counter[str] = Counter()
    differences = []
    for file, expected in referee(root):
        if expected is None:
            totals["rejected"] += 1
            continue
        result = extract((root / file.path).read_bytes(), file.path, file.language)
        ours = Counter((s.kind, s.name, s.container, s.line, s.signature) for s in result.symbols)
        theirs = Counter(astuple(symbol) for symbol in expected)
        totals["files"] += 1
        totals["partial"] += result.partial
        totals["symbols"] += theirs.total()
        totals["identical"] += (ours & theirs).total()
        totals["extra"] += (ours - theirs).total()
        for label, odd in (("missing", theirs - ours), ("extra", ours - theirs)):
            for kind, name, _, line, signature in odd:
                differences.append(f"{label:7} {file.path}:{line} {kind} {name}: {signature}")
    return totals, differences


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare the engine with independent parsers.")
    parser.add_argument("paths", nargs="*", type=Path, metavar="PATH")
    args = parser.parse_args(argv)
    if not oracle_typescript.available():
        parser.error("Node.js or its packages are missing: npm ci --prefix benchmarks/typescript")

    projects = {path.resolve().name: path for path in args.paths}
    if not projects:
        specs = json.loads((HERE / "repos.json").read_text(encoding="utf-8"))["repos"]
        projects = {spec["name"]: ensure_repo(spec, HERE / ".cache" / "repos") for spec in specs}

    columns = ("files", "symbols", "identical", "extra", "partial", "rejected")
    print(f"{'project':36}" + "".join(f"{column:>11}" for column in columns))
    for name, root in projects.items():
        totals, differences = compare(root)
        if totals["files"]:
            print(f"{name:36}" + "".join(f"{totals[column]:>11,}" for column in columns))
            print("".join(f"    {line}\n" for line in differences[:MAX_DIFFERENCES]), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
