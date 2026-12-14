"""Loader for the golden fixtures in ``tests/fixtures`` (format: its README.md)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures"

LANGUAGE_BY_EXTENSION: dict[str, str] = {
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".jsx": "javascript",
    ".py": "python",
    ".go": "go",
    ".java": "java",
    ".rs": "rust",
    ".cs": "csharp",
}
LANGUAGES = frozenset(LANGUAGE_BY_EXTENSION.values())
KINDS = frozenset({"class", "interface", "type", "enum", "function", "method"})
CALLABLE_KINDS = frozenset({"function", "method"})


@dataclass(frozen=True)
class ExpectedSymbol:
    kind: str
    name: str
    container: str | None
    line: int
    signature: str | None = None


@dataclass(frozen=True)
class ExpectedFile:
    path: str
    language: str
    symbols: tuple[ExpectedSymbol, ...]


@dataclass(frozen=True)
class ExpectedPackage:
    path: str
    languages: tuple[str, ...]
    frameworks: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Fixture:
    name: str  # path relative to FIXTURES_DIR, e.g. "lang/python"
    root: Path
    description: str
    files: dict[str, ExpectedFile]
    packages: tuple[ExpectedPackage, ...] | None  # only project fixtures have packages


def language_of(path: str | Path) -> str | None:
    """Language id for a source path, or ``None`` if it is not a source file."""
    return LANGUAGE_BY_EXTENSION.get(Path(path).suffix.lower())


def load_fixture(root: Path) -> Fixture:
    data = json.loads((root / "expected.json").read_text(encoding="utf-8"))
    files = {
        path: ExpectedFile(
            path=path,
            language=entry["language"],
            symbols=tuple(ExpectedSymbol(**symbol) for symbol in entry["symbols"]),
        )
        for path, entry in data["files"].items()
    }
    packages = None
    if "packages" in data:
        packages = tuple(
            ExpectedPackage(
                path=pkg["path"],
                languages=tuple(pkg["languages"]),
                frameworks=tuple((name, version) for name, version in pkg["frameworks"]),
            )
            for pkg in data["packages"]
        )
    return Fixture(
        name=root.relative_to(FIXTURES_DIR).as_posix(),
        root=root,
        description=data["description"],
        files=files,
        packages=packages,
    )


def iter_fixtures(base: Path = FIXTURES_DIR) -> list[Fixture]:
    """Every fixture under *base*, sorted by name."""
    return [load_fixture(p.parent) for p in sorted(base.glob("*/*/expected.json"))]
