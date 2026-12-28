"""Outline data model: the contract shared by the CLI, the JSON output and the MCP server.

Serialised forms are specified in ``docs/output-format.md``; the reasons behind
the symbol model are in ``docs/adr/0004-symbol-model.md`` and, for constants, in
``docs/adr/0009-exported-constants.md``. Every field here is part of the public JSON
(``SCHEMA_VERSION``): add fields and kinds freely, but renaming or removing one is a
breaking change.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, get_args

SCHEMA_VERSION = 1

Kind = Literal["class", "interface", "type", "enum", "function", "method", "field", "constant"]
KINDS: tuple[Kind, ...] = get_args(Kind)
TYPE_KINDS: frozenset[Kind] = frozenset({"class", "interface", "type", "enum"})
CALLABLE_KINDS: frozenset[Kind] = frozenset({"function", "method"})


@dataclass(frozen=True, slots=True)
class Symbol:
    """One declaration in a source file.

    ``kind`` is normalised across languages so it can be filtered on (a Go
    ``struct`` and a Java ``record`` are both ``class``); ``signature`` keeps
    the declaration as written, so the language-specific keyword is not lost.
    """

    kind: Kind
    name: str
    signature: str  # declaration header as written, normalised (tests/fixtures/README.md)
    container: str | None  # dotted path of enclosing types and namespaces, e.g. "Order.Item"
    file: str  # repository-relative POSIX path
    line: int  # 1-based line of the name
    end_line: int  # last line of the declaration, body included

    def to_dict(self) -> dict[str, Any]:
        """JSON form inside a file entry (the file path is not repeated)."""
        return {
            "kind": self.kind,
            "name": self.name,
            "signature": self.signature,
            "container": self.container,
            "line": self.line,
            "end_line": self.end_line,
        }


@dataclass(frozen=True, slots=True)
class Framework:
    name: str  # canonical name, e.g. "Fastify", "Next.js", "FastAPI"
    version: str | None  # as declared, without range operators ("^4.28.1" -> "4.28.1")

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "version": self.version}


@dataclass(frozen=True, slots=True)
class Package:
    """A directory with a manifest. Each file belongs to its nearest package."""

    path: str  # repository-relative directory, "." for the root
    manifests: tuple[str, ...]  # file names, sorted; empty only for a root without one
    frameworks: tuple[Framework, ...] = ()
    languages: tuple[str, ...] = ()  # languages of its outlined files, sorted
    unsupported: dict[str, int] = field(default_factory=dict)  # as in Outline, its files only

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "manifests": list(self.manifests),
            "languages": list(self.languages),
            "frameworks": [f.to_dict() for f in self.frameworks],
            "unsupported": dict(sorted(self.unsupported.items())),
        }


@dataclass(frozen=True, slots=True)
class FileOutline:
    path: str  # repository-relative POSIX path
    language: str  # language id, e.g. "typescript" (also for .tsx)
    package: str  # Package.path of its nearest package
    symbols: tuple[Symbol, ...]  # sorted by line
    # A syntax error may have hidden or misplaced symbols: read the file itself.
    partial: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "language": self.language,
            "package": self.package,
            "partial": self.partial,
            "symbols": [s.to_dict() for s in self.symbols],
        }


@dataclass(frozen=True, slots=True)
class Outline:
    """Result of scanning one repository root."""

    root: str  # name of the scanned directory
    packages: tuple[Package, ...]
    files: tuple[FileOutline, ...]  # every file in a supported language, sorted by path
    # Files that exist but get no outline, so nothing disappears silently:
    unsupported: dict[str, int] = field(default_factory=dict)  # language -> files, no query yet
    skipped: dict[str, int] = field(default_factory=dict)  # reason -> files (too_large, ...)

    def to_dict(self, generator: str) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "generator": generator,
            "root": self.root,
            "packages": [p.to_dict() for p in self.packages],
            "files": [f.to_dict() for f in self.files],
            "unsupported": dict(sorted(self.unsupported.items())),
            "skipped": dict(sorted(self.skipped.items())),
        }
