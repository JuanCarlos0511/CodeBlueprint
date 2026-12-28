"""Serialised forms of an Outline: text for language models, JSON for programs.

Both are specified in ``docs/output-format.md``.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence

from codeblueprint import __version__
from codeblueprint.models import TYPE_KINDS, FileOutline, Kind, Outline, Package, Symbol

# Signatures without a keyword of their own that would be ambiguous alone in a line.
_PREFIXES: dict[Kind, str] = {"function": "fn ", "constant": "const "}


def to_json(outline: Outline) -> str:
    data = outline.to_dict(generator=f"codeblueprint {__version__}")
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def to_text(outline: Outline) -> str:
    files: defaultdict[str, list[FileOutline]] = defaultdict(list)
    for file in outline.files:
        files[file.package].append(file)

    lines = [_title(outline)]
    for package in outline.packages:
        if not files[package.path] and not package.unsupported:
            continue  # no source code
        lines += ["", _heading(package)]
        for file in files[package.path]:
            lines.append(file.path + (" (partial: syntax errors)" if file.partial else ""))
            lines += _symbol_lines(file.symbols)
    return "\n".join(lines) + "\n"


def _title(outline: Outline) -> str:
    count = len(outline.files)
    parts = [outline.root, f"{count} file{'' if count == 1 else 's'}"]
    if outline.files:
        parts.append(_counts(Counter(file.language for file in outline.files)))
    if outline.unsupported:
        parts.append(f"not outlined: {_counts(outline.unsupported)}")
    if outline.skipped:
        parts.append(f"skipped: {_counts(outline.skipped)}")
    return "# " + " · ".join(parts)


def _heading(package: Package) -> str:
    frameworks = (f"{f.name} {f.version}" if f.version else f.name for f in package.frameworks)
    groups = (", ".join(package.languages), ", ".join(frameworks))
    details = " · ".join(group for group in groups if group)
    heading = f"## {package.path}" + (f" ({details})" if details else "")
    if package.unsupported:
        heading += f" · not outlined: {_counts(package.unsupported)}"
    return heading


def _counts(counts: Mapping[str, int]) -> str:
    """``typescript 4, python 1``: the largest first."""
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return ", ".join(f"{name} {count}" for name, count in ordered)


def _symbol_lines(symbols: Sequence[Symbol]) -> list[str]:
    """One line per symbol, members indented under their container."""
    declared: defaultdict[str, list[int]] = defaultdict(list)  # dotted path -> its declarations
    for i, symbol in enumerate(symbols):
        if symbol.kind in TYPE_KINDS:
            declared[_dotted(symbol)].append(i)
    children: defaultdict[int | None, list[int]] = defaultdict(list)
    for i, symbol in enumerate(symbols):
        children[_parent(symbol, declared.get(symbol.container or "", []), symbols)].append(i)

    lines = []
    pending = [(i, 1) for i in reversed(children[None])]  # a stack: nesting has no limit
    while pending:
        i, depth = pending.pop()
        lines.append("  " * depth + _symbol_line(symbols[i], qualified=depth == 1))
        pending += [(child, depth + 1) for child in reversed(children[i])]
    return lines


def _parent(symbol: Symbol, candidates: list[int], symbols: Sequence[Symbol]) -> int | None:
    """Which declaration of its container a symbol goes under: the one around it, or
    the first one when it is written elsewhere (Go methods, Rust impl blocks)."""
    for i in reversed(candidates):
        if symbols[i].line <= symbol.line and symbol.end_line <= symbols[i].end_line:
            return i
    return candidates[0] if candidates else None


def _symbol_line(symbol: Symbol, qualified: bool) -> str:
    """*qualified*: at the top level, where a member needs the name of its container."""
    signature = symbol.signature
    if qualified and symbol.container:
        name = rf"(?<![\w$]){re.escape(symbol.name)}(?![\w$])"
        signature = re.sub(name, lambda _: _dotted(symbol), signature, count=1)
    end = f"-{symbol.end_line}" if symbol.end_line > symbol.line else ""
    return f"{_PREFIXES.get(symbol.kind, '')}{signature} :{symbol.line}{end}"


def _dotted(symbol: Symbol) -> str:
    return f"{symbol.container}.{symbol.name}" if symbol.container else symbol.name
