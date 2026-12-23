"""Adapter around the frozen v1 engine (``codeblueprint.legacy``).

Two ways to run it:

* :func:`v1_project` — v1 as shipped: detect one environment at the root, then
  extract from the files of that parser's extensions.
* :func:`v1_best_case` — skip detection and apply the v1 regex that handles the
  file's extension (``.ts`` only ever goes through the NestJS parser). This
  isolates the extraction quality from the detection failures.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from codeblueprint.legacy.core.base_parser import BaseParser
from codeblueprint.legacy.languages.csharp.vanilla_parser import CSharpVanillaParser
from codeblueprint.legacy.languages.go.vanilla_parser import GoVanillaParser
from codeblueprint.legacy.languages.java.vanilla_parser import JavaVanillaParser
from codeblueprint.legacy.languages.javascript.nestjs_parser import NestJSParser
from codeblueprint.legacy.languages.javascript.vanilla_parser import JavaScriptVanillaParser
from codeblueprint.legacy.languages.python.vanilla_parser import PythonVanillaParser
from codeblueprint.legacy.languages.rust.vanilla_parser import RustVanillaParser
from codeblueprint.legacy.main import scan_project

logging.getLogger("codeblueprint.legacy").setLevel(logging.ERROR)

# v1 has no parser at all for .tsx, .jsx or .cjs.
_BEST_CASE_PARSERS: dict[str, type[BaseParser]] = {
    ".ts": NestJSParser,
    ".js": JavaScriptVanillaParser,
    ".mjs": JavaScriptVanillaParser,
    ".py": PythonVanillaParser,
    ".go": GoVanillaParser,
    ".java": JavaVanillaParser,
    ".rs": RustVanillaParser,
    ".cs": CSharpVanillaParser,
}


@dataclass(frozen=True)
class Reported:
    """One function as v1 reports it: v1 has no kind, container or parameters."""

    name: str
    line: int


@dataclass(frozen=True)
class V1Project:
    language: str
    framework: str
    version: str
    files: dict[str, list[Reported]]  # relative posix path -> functions
    json: dict  # exactly what v1 writes to disk


def v1_best_case(path: Path) -> list[Reported] | None:
    """Functions v1's regex finds in *path*, or ``None`` if no v1 parser reads it."""
    parser_cls = _BEST_CASE_PARSERS.get(path.suffix.lower())
    if parser_cls is None:
        return None
    content = path.read_text(encoding="utf-8", errors="replace")
    return [Reported(f.name, f.line) for f in parser_cls().extract_functions(content, str(path))]


def v1_project(root: Path) -> V1Project:
    skeleton = scan_project(str(root))
    env = skeleton.detected_environment
    files = {
        node.path: [Reported(f.name, f.line) for f in node.functions] for node in skeleton.skeleton
    }
    return V1Project(env.language, env.framework, env.version, files, skeleton.to_dict())
