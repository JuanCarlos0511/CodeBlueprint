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

    text = title(outline) + "\n"
    for package in outline.packages:
        if not files[package.path] and not package.unsupported:
            continue  # no source code
        text += f"\n{heading(package)}\n" + "".join(map(file_text, files[package.path]))
    return text


def file_text(file: FileOutline) -> str:
    lines = [file_heading(file), *(line for _, line in symbol_lines(file.symbols))]
    return "\n".join(lines) + "\n"


def file_heading(file: FileOutline) -> str:
    return file.path + (" (partial: syntax errors)" if file.partial else "")


def title(outline: Outline) -> str:
    parts = [outline.root, plural(len(outline.files), "file")]
    if outline.files:
        parts.append(counts(Counter(file.language for file in outline.files)))
    if outline.unsupported:
        parts.append(f"not outlined: {counts(outline.unsupported)}")
    if outline.skipped:
        parts.append(f"skipped: {counts(outline.skipped)}")
    return "# " + " · ".join(parts)


def heading(package: Package) -> str:
    frameworks = (f"{f.name} {f.version}" if f.version else f.name for f in package.frameworks)
    groups = (", ".join(package.languages), ", ".join(frameworks))
    details = " · ".join(group for group in groups if group)
    text = f"## {package.path}" + (f" ({details})" if details else "")
    if package.unsupported:
        text += f" · not outlined: {counts(package.unsupported)}"
    return text


def plural(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"


def counts(counts: Mapping[str, int]) -> str:
    """``typescript 4, python 1``: the largest first."""
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return ", ".join(f"{name} {count}" for name, count in ordered)


def symbol_lines(symbols: Sequence[Symbol]) -> list[tuple[Symbol, str]]:
    """Each symbol with its line of text, members indented under their container."""
    declared: defaultdict[str, list[int]] = defaultdict(list)  # dotted path -> its declarations
    for i, symbol in enumerate(symbols):
        if symbol.kind in TYPE_KINDS:
            declared[dotted(symbol)].append(i)
    children: defaultdict[int | None, list[int]] = defaultdict(list)
    for i, symbol in enumerate(symbols):
        children[_parent(symbol, declared.get(symbol.container or "", []), symbols)].append(i)

    lines = []
    pending = [(i, 1) for i in reversed(children[None])]  # a stack: nesting has no limit
    while pending:
        i, depth = pending.pop()
        symbol = symbols[i]
        text = f"{declaration(symbol, qualified=depth == 1)} :{line_range(symbol)}"
        lines.append((symbol, "  " * depth + text))
        pending += [(child, depth + 1) for child in reversed(children[i])]
    return lines


def _parent(symbol: Symbol, candidates: list[int], symbols: Sequence[Symbol]) -> int | None:
    """Which declaration of its container a symbol goes under: the one around it, or
    the first one when it is written elsewhere (Go methods, Rust impl blocks)."""
    for i in reversed(candidates):
        if symbols[i].line <= symbol.line and symbol.end_line <= symbols[i].end_line:
            return i
    return candidates[0] if candidates else None


def declaration(symbol: Symbol, qualified: bool) -> str:
    """The signature. *qualified*: with the name of its container, for a member that is
    not printed under it."""
    signature = symbol.signature
    if qualified and symbol.container:
        name = rf"(?<![\w$]){re.escape(symbol.name)}(?![\w$])"
        signature = re.sub(name, lambda _: dotted(symbol), signature, count=1)
    return _PREFIXES.get(symbol.kind, "") + signature


def line_range(symbol: Symbol) -> str:
    end = f"-{symbol.end_line}" if symbol.end_line > symbol.line else ""
    return f"{symbol.line}{end}"


def dotted(symbol: Symbol) -> str:
    return f"{symbol.container}.{symbol.name}" if symbol.container else symbol.name
