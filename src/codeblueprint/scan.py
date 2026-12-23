"""Scan a repository: files, their symbols and their packages, as one Outline."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path

from codeblueprint.discovery import discover
from codeblueprint.engine import can_outline, extract
from codeblueprint.models import FileOutline, Outline, Package
from codeblueprint.packages import nearest_package, read_packages


def scan(root: str | Path) -> Outline:
    """Outline of the repository at *root*, which must be a directory."""
    root = Path(root).resolve(strict=True)
    found = discover(root)
    packages = read_packages(root, found.manifests)

    files: list[FileOutline] = []
    skipped = Counter(found.skipped)
    unsupported: defaultdict[str, Counter[str]] = defaultdict(Counter)  # package -> languages
    for file in found.files:
        package = nearest_package(file.path, packages)
        if not can_outline(file.language):
            unsupported[package][file.language] += 1
            continue
        try:
            source = (root / file.path).read_bytes()
        except OSError:  # no permission, or deleted since it was listed
            skipped["unreadable"] += 1
            continue
        result = extract(source, file.path, file.language)
        files.append(FileOutline(file.path, file.language, package, result.symbols, result.partial))

    languages: defaultdict[str, set[str]] = defaultdict(set)
    for outlined in files:
        languages[outlined.package].add(outlined.language)
    if "." in languages or "." in unsupported:
        packages.setdefault(".", Package(".", manifests=()))
    return Outline(
        root=root.name,
        packages=tuple(
            replace(
                packages[path],
                languages=tuple(sorted(languages[path])),
                unsupported=dict(unsupported[path]),
            )
            for path in sorted(packages)
        ),
        files=tuple(files),
        unsupported=dict(sum(unsupported.values(), Counter())),
        skipped=dict(skipped),
    )
