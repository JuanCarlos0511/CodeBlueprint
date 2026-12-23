"""Ground-truth symbols for TypeScript and JavaScript, from the TypeScript compiler.

``typescript/oracle.js`` applies the rules of ``tests/fixtures/README.md`` to the
compiler's own syntax tree. It needs Node.js and, once::

    npm ci --prefix benchmarks/typescript
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path

from benchmarks.goldens import ExpectedSymbol

_PROJECT = Path(__file__).resolve().parent / "typescript"


def available() -> bool:
    return shutil.which("node") is not None and (_PROJECT / "node_modules/typescript").is_dir()


def typescript_symbols(files: Sequence[Path]) -> list[list[ExpectedSymbol] | None]:
    """The symbols of each file, or ``None`` where the compiler finds a syntax error."""
    result = subprocess.run(
        ["node", str(_PROJECT / "oracle.js")],
        input="\n".join(str(file.resolve()) for file in files),
        capture_output=True,
        check=True,
        text=True,
        encoding="utf-8",
    )
    answers = [json.loads(line) for line in result.stdout.splitlines()]
    return [None if a is None else [ExpectedSymbol(**symbol) for symbol in a] for a in answers]
