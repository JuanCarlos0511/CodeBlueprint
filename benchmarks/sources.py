"""Which files count as "the source code" of a repository (benchmark B2 input)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from benchmarks.goldens import LANGUAGE_BY_EXTENSION

# Tier-1 languages of the plan: the fixture languages plus Dart.
SOURCE_LANGUAGE_BY_EXTENSION = {**LANGUAGE_BY_EXTENSION, ".dart": "dart"}

# Same list as v1's DEFAULT_IGNORED_DIRS, so both sides see the same tree.
IGNORED_DIRS = frozenset(
    {
        "node_modules",
        ".git",
        "__pycache__",
        "target",
        "bin",
        "obj",
        "vendor",
        ".venv",
        "venv",
        "env",
        "dist",
        "build",
        ".idea",
        ".vscode",
        ".next",
        ".nuxt",
        ".svelte-kit",
        "coverage",
        ".tox",
        ".mypy_cache",
        ".pytest_cache",
        ".gradle",
        ".mvn",
    }
)
MAX_FILE_BYTES = 1_000_000


def list_source_files(root: Path) -> list[Path]:
    """Source files under *root*, relative to it, sorted.

    Uses ``git ls-files`` (tracked + untracked-but-not-ignored) inside a git
    work tree, else walks the directory. Either way, skips IGNORED_DIRS,
    minified bundles and files over MAX_FILE_BYTES.
    """
    candidates = _git_files(root)
    if candidates is None:
        candidates = _walk(root)
    result = []
    for rel in candidates:
        if rel.suffix.lower() not in SOURCE_LANGUAGE_BY_EXTENSION:
            continue
        if rel.name.endswith(".min.js") or any(part in IGNORED_DIRS for part in rel.parts[:-1]):
            continue
        full = root / rel
        if full.is_file() and not full.is_symlink() and full.stat().st_size <= MAX_FILE_BYTES:
            result.append(rel)
    return sorted(set(result))


def _git_files(root: Path) -> list[Path] | None:
    try:
        out = subprocess.run(
            [
                "git",
                "-C",
                str(root),
                "ls-files",
                "-z",
                "--cached",
                "--others",
                "--exclude-standard",
            ],
            capture_output=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return [Path(p) for p in out.decode("utf-8", "surrogateescape").split("\0") if p]


def _walk(root: Path) -> list[Path]:
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS and not d.startswith(".")]
        base = Path(dirpath).relative_to(root)
        found.extend(base / name for name in filenames)
    return found
