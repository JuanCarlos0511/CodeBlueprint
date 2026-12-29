"""The MCP tools as ordinary functions: a repository in, text out.

The contract is ``docs/mcp-tools.md`` and its reasons are in ADR-0010. An outline is
given in parts: first an index with the cost of each part, then the parts themselves.

A *target* names a part: a folder, a file, or ``folder/*`` for the files directly inside
a folder. It is only compared with the paths of the scanned files and never opened, so
nothing outside the root can be reached.
"""

from __future__ import annotations

import os
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from codeblueprint.models import FileOutline, Kind, Outline, Package, Symbol
from codeblueprint.render import (
    counts,
    declaration,
    dotted,
    file_heading,
    file_text,
    heading,
    line_range,
    plural,
    symbol_lines,
    title,
)
from codeblueprint.scan import scan

MAX_TOKENS = 4000  # of an answer, and of each part in the index


class ToolError(Exception):
    """A request that cannot be answered. The message tells the model what to do next."""


def estimate_tokens(text: str) -> int:
    """No tokenizer: each model has its own. This one usually overestimates (ADR-0010)."""
    return -(-len(text.encode()) // 3)


def get_overview(root: str | Path) -> str:
    repository = _Repository(scan(root))
    everything = _Part(".", tuple(repository.files))
    return _index(repository, everything, title(repository.outline), MAX_TOKENS)


def get_outline(root: str | Path, target: str, max_tokens: int = MAX_TOKENS) -> str:
    repository = _Repository(scan(root))
    part = _find_part(repository, _relative(target, Path(root)))
    if part is None:
        raise ToolError(
            f'No outlined files at "{_printable(target)}". It may not exist, be ignored by git, '
            "or be in a language without an outline. Call get_overview to see the valid targets."
        )
    text = repository.text(part)
    size = estimate_tokens(text)
    if size <= max_tokens:
        return text
    if part.is_file:
        return _first_symbols(repository, part, max_tokens)
    header = f"{repository.title(part)} · too large (~{size} tokens): ask for a part"
    return _index(repository, part, header, max_tokens, split=True)


def find_symbol(root: str | Path, query: str, kind: Kind | None = None, limit: int = 20) -> str:
    if not any(char.isalnum() for char in query):
        raise ToolError("The query is empty. Pass a name or part of a name.")
    outline = _printable_paths(scan(root))
    found = []
    for file in outline.files:
        for symbol in file.symbols:
            if kind is None or symbol.kind == kind:
                rank = _rank(symbol, query)
                if rank is not None:
                    found.append((rank, file.path, symbol.line, symbol))
    found.sort(key=lambda match: match[:3])

    verb = "matches" if len(found) == 1 else "match"
    header = f'# {plural(len(found), "symbol")} {verb} "{_printable(" ".join(query.split()))}"'
    # Also when something is found: the best match may be in one of these files.
    missing = f" · not searched: {counts(outline.unsupported)}" if outline.unsupported else ""
    lines = [
        f"{path}:{line_range(symbol)} {declaration(symbol, qualified=True)}\n"
        for _, path, _, symbol in found[:limit]
    ]
    # At least one, even if its signature alone is over the limit.
    shown = max(
        _fitting(lines, MAX_TOKENS - estimate_tokens(header + missing) - 10), min(1, len(lines))
    )
    if shown < len(found):
        header += f", showing {shown}"
    return header + missing + "\n" + "".join(lines[:shown])


def _rank(symbol: Symbol, query: str) -> int | None:
    """How well a symbol matches, 0 is the best, or None."""
    name, container = _normalized(symbol.name), _normalized(symbol.container or "")
    words = [_normalized(word) for word in query.split()]
    for word in words:
        in_container, _, in_name = word.rpartition(".")
        if in_container not in container or in_name not in name:
            return None
    whole = "".join(words)
    if f".{dotted(symbol)}".endswith(f".{query.strip()}"):
        return 0
    if f".{container}.{name}".endswith(f".{whole}"):
        return 1
    return 2 if name.startswith(whole.rpartition(".")[2]) else 3


def _normalized(name: str) -> str:
    return name.replace("_", "").lower()


@dataclass(frozen=True, slots=True)
class _Part:
    target: str
    files: tuple[str, ...]  # sorted paths
    is_file: bool = False

    @property
    def folder(self) -> str:
        return self.target.removesuffix("/*")

    def children(self) -> list[_Part]:
        """The parts it splits into: subfolders and loose files, or each of its files when
        there are no subfolders."""
        if self.is_file:
            return []
        prefix = "" if self.folder == "." else f"{self.folder}/"
        folders: defaultdict[str, list[str]] = defaultdict(list)
        loose = []
        for path in self.files:
            name, slash, _ = path.removeprefix(prefix).partition("/")
            if slash:
                folders[prefix + name].append(path)
            else:
                loose.append(path)
        if not folders:
            return [_Part(path, (path,), is_file=True) for path in loose]
        parts = [_Part(path, tuple(files)) for path, files in folders.items()]
        if loose:
            parts.append(_Part(f"{self.folder}/*", tuple(loose)))
        return sorted(parts, key=lambda part: part.target)


class _Repository:
    """A scan, with what is needed to write and measure any of its parts."""

    def __init__(self, outline: Outline) -> None:
        self.outline = _printable_paths(outline)
        self.files: dict[str, FileOutline] = {file.path: file for file in self.outline.files}
        self._texts = {path: file_text(file) for path, file in self.files.items()}

    def packages(self, part: _Part) -> list[tuple[Package, tuple[str, ...]]]:
        """The packages of a part with their files in it, also the ones inside its folder
        that only have files without an outline."""
        files: defaultdict[str, list[str]] = defaultdict(list)
        for path in part.files:
            files[self.files[path].package].append(path)
        whole = not part.is_file and not part.target.endswith("/*")
        return [
            (package, tuple(files[package.path]))
            for package in self.outline.packages
            if package.path in files
            or (whole and package.unsupported and _inside(package.path, part.target))
        ]

    def title(self, part: _Part) -> str:
        if part.target == ".":
            return title(self.outline)
        # What was left out is only known for the whole repository and for each package.
        files = tuple(self.files[path] for path in part.files)
        return title(Outline(f"{self.outline.root}/{part.target}", (), files))

    def text(self, part: _Part) -> str:
        """The outline of a part, in the format of ``to_text``."""
        sections = [
            f"\n{heading(package)}\n" + "".join(self._texts[path] for path in files)
            for package, files in self.packages(part)
        ]
        return self.title(part) + "\n" + "".join(sections)


def _index(
    repository: _Repository, whole: _Part, header: str, max_tokens: int, split: bool = False
) -> str:
    """One line per part of *whole*. *split*: it is known to be too large for one part."""
    sizes: dict[str, int] = {}  # by target

    def size(part: _Part) -> int:
        if part.target not in sizes:
            sizes[part.target] = estimate_tokens(repository.text(part))
        return sizes[part.target]

    def line(part: _Part) -> str:
        return f"{part.target} · {plural(len(part.files), 'file')} · ~{size(part)} tokens\n"

    def cost(parts: Iterable[_Part]) -> int:
        return sum(estimate_tokens(line(part)) for part in parts)

    sections: list[tuple[str, list[_Part]]] = []
    for package, files in repository.packages(whole):
        inside = _inside(package.path, whole.folder)
        start = _Part(package.path, files) if inside else replace(whole, files=files)
        parts = _split_by_package(repository, start) if files else []
        if split and [part.target for part in parts] == [whole.target]:
            parts = start.children()
        sections.append((f"\n{heading(package)}\n", parts))

    # The largest folders first, while the index fits.
    total = estimate_tokens(header + "\n") + sum(
        estimate_tokens(text) + cost(parts) for text, parts in sections
    )
    pending = [(part, parts) for _, parts in sections for part in parts]
    while pending:
        part, parts = pending.pop(max(range(len(pending)), key=lambda i: size(pending[i][0])))
        if size(part) <= max_tokens:
            break
        children = part.children()
        if not children or children[0].is_file:
            continue  # one line is enough: asking for it gives the list of files
        growth = cost(children) - cost([part])
        if total + growth > max_tokens:
            continue
        total += growth
        at = parts.index(part)
        parts[at : at + 1] = children
        pending += [(child, parts) for child in children]

    lines = []
    for text, parts in sections:
        # A heading goes with its first part, so it is never left alone.
        lines += [text + line(parts[0]), *map(line, parts[1:])] if parts else [text]
    every = [part for _, parts in sections for part in parts]
    noun, advice = "part", "Call get_outline with a folder to see its index."
    if every and all(part.is_file for part in every):
        noun, advice = "file", "Use find_symbol to search them by name."
    return _cut(
        header + "\n",
        lines,
        max_tokens,
        lambda left: f"... {plural(left, f'more {noun}')}. {advice}",
    )


def _split_by_package(repository: _Repository, part: _Part) -> list[_Part]:
    """A folder with files of another package is always split, so no part mixes packages."""
    packages = {file.package for file in repository.files.values()}
    own = repository.files[part.files[0]].package
    pending, done = [part], []
    while pending:
        current = pending.pop()
        mixed = any(path != own and _inside(path, current.target) for path in packages)
        if mixed and not current.is_file and not current.target.endswith("/*"):
            children = current.children()
            if children[0].is_file:  # only loose files are its own
                done.append(_Part(f"{current.folder}/*", current.files))
            else:
                pending += children
        else:
            done.append(current)
    return sorted(done, key=lambda part: part.target)


def _first_symbols(repository: _Repository, part: _Part, max_tokens: int) -> str:
    file = repository.files[part.target]
    [(package, _)] = repository.packages(part)
    header = f"{repository.title(part)}\n\n{heading(package)}\n{file_heading(file)}\n"
    symbols = symbol_lines(file.symbols)

    def ending(left: int) -> str:
        line = min(symbol.line for symbol, _ in symbols[-left:])
        return f"... {plural(left, 'more symbol')} from line {line}. Read the file from there."

    return _cut(header, [text + "\n" for _, text in symbols], max_tokens, ending)


def _cut(header: str, lines: Sequence[str], max_tokens: int, ending: Callable[[int], str]) -> str:
    """As many lines as fit and, if some are missing, an ending that says how many."""
    room = max_tokens - estimate_tokens(header)
    shown = _fitting(lines, room)
    if shown == len(lines):
        return header + "".join(lines)
    shown = _fitting(lines, room - estimate_tokens(ending(len(lines))) - 5)
    return header + "".join(lines[:shown]) + ending(len(lines) - shown) + "\n"


def _fitting(lines: Sequence[str], max_tokens: int) -> int:
    """How many of the first lines fit."""
    for i, line in enumerate(lines):
        max_tokens -= estimate_tokens(line)
        if max_tokens < 0:
            return i
    return len(lines)


def _find_part(repository: _Repository, target: str) -> _Part | None:
    if target in repository.files:
        return _Part(target, (target,), is_file=True)
    loose = target.endswith("/*")
    folder = target.removesuffix("/*")
    files = tuple(
        path
        for path in repository.files
        if _inside(path, folder)
        and not (loose and "/" in (path if folder == "." else path[len(folder) + 1 :]))
    )
    return _Part(target, files) if files else None


def _relative(target: str, root: Path) -> str:
    """*target* as the index writes it. Only text: the file system is not consulted, except
    to know the full path of the root."""
    if os.sep == "\\":
        target = target.replace("\\", "/")
    for base in (root.absolute().as_posix(), root.resolve().as_posix()):
        if target == base or target.startswith(base.rstrip("/") + "/"):
            target = target[len(base) :].lstrip("/")
            break
    while target.startswith("./") and target != "./*":
        target = target[2:]
    target = target.rstrip("/") if target != "/" else target
    return {"": ".", "*": "./*"}.get(target, target)


def _inside(path: str, folder: str) -> bool:
    return folder == "." or path == folder or path.startswith(f"{folder}/")


def _printable(text: str) -> str:
    """File names that are not valid text are escaped, as ``scan`` does when it writes."""
    return text.encode("utf-8", "backslashreplace").decode()


def _printable_paths(outline: Outline) -> Outline:
    return replace(
        outline,
        root=_printable(outline.root),
        packages=tuple(replace(p, path=_printable(p.path)) for p in outline.packages),
        files=tuple(
            replace(f, path=_printable(f.path), package=_printable(f.package))
            for f in outline.files
        ),
    )
