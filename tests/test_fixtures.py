"""Self-consistency checks for the golden fixtures (format: tests/fixtures/README.md).

These guard the ground truth itself: a labelling mistake here would make every
benchmark and golden test built on top of it wrong.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from benchmarks.goldens import FIXTURES_DIR, Fixture, iter_fixtures, language_of
from codeblueprint.models import KINDS, TYPE_KINDS

FIXTURES = iter_fixtures()
MANIFESTS = (
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "go.mod",
    "Cargo.toml",
    "pom.xml",
    "build.gradle",
    "pubspec.yaml",
)


def _ids(fixtures: list[Fixture]) -> list[str]:
    return [f.name for f in fixtures]


def test_expected_fixture_set() -> None:
    assert _ids(FIXTURES) == [
        "lang/csharp",
        "lang/go",
        "lang/java",
        "lang/javascript",
        "lang/python",
        "lang/rust",
        "lang/typescript",
        "projects/monorepo",
        "projects/nestjs-api",
        "projects/react-fastapi",
    ]


@pytest.mark.parametrize("fixture", FIXTURES, ids=_ids(FIXTURES))
def test_every_source_file_is_labelled(fixture: Fixture) -> None:
    on_disk = {
        p.relative_to(fixture.root).as_posix()
        for p in fixture.root.rglob("*")
        if p.is_file() and language_of(p) is not None
    }
    assert set(fixture.files) == on_disk


@pytest.mark.parametrize("fixture", FIXTURES, ids=_ids(FIXTURES))
def test_symbols_point_at_their_names(fixture: Fixture) -> None:
    for path, expected in fixture.files.items():
        assert expected.language == language_of(path), path
        lines = (fixture.root / path).read_text(encoding="utf-8").splitlines()
        seen = set()
        for sym in expected.symbols:
            where = f"{path}:{sym.line} {sym.name}"
            assert sym.kind in KINDS, where
            assert 1 <= sym.line <= len(lines), where
            assert re.search(rf"(?<![\w$]){re.escape(sym.name)}(?![\w$])", lines[sym.line - 1]), (
                f"{where}: name not found on that line"
            )
            key = (sym.container, sym.name, sym.line)
            assert key not in seen, f"{where}: duplicate"
            seen.add(key)


# Keywords a type's signature may start with (ADR-0004: the kind is normalised,
# the signature keeps the language's own word).
TYPE_KEYWORDS = r"(class|interface|type|enum|struct|trait|record)"


@pytest.mark.parametrize("fixture", FIXTURES, ids=_ids(FIXTURES))
def test_signatures_follow_the_rules(fixture: Fixture) -> None:
    for path, expected in fixture.files.items():
        for sym in expected.symbols:
            where = f"{path}:{sym.line} {sym.name}"
            sig = sym.signature
            assert sig, f"{where}: every symbol needs a signature"
            assert re.search(rf"(?<![\w$]){re.escape(sym.name)}(?![\w$])", sig), where
            code = re.sub(r"'[^']*'|\"[^\"]*\"", "''", sig)  # string literals are verbatim
            assert not re.search(r"\s{2,}|\n", code), f"{where}: whitespace not normalised"
            assert not re.search(r"[(\[] | [)\],]| \.(?!\.)|(?<!\.)\. |,[)\]]|,$|;$", code), (
                f"{where}: bracket rule"
            )
            if sym.kind in TYPE_KINDS:
                assert re.match(rf"{TYPE_KEYWORDS}\b", sig), f"{where}: type keeps its keyword"
            if sym.kind == "field":
                assert sym.container, f"{where}: a field belongs to a type"
                assert " = " not in sig, f"{where}: fields drop their initializer"
            if sym.kind == "constant":
                rest = sig.removeprefix(sym.name)
                assert re.fullmatch(r"(: .+| = .*\((\.\.\.)?\))?", rest), f"{where}: shows a value"


@pytest.mark.parametrize("fixture", FIXTURES, ids=_ids(FIXTURES))
def test_packages(fixture: Fixture) -> None:
    if fixture.name.startswith("lang/"):
        assert fixture.packages is None, "language fixtures do not model packages"
        return
    assert fixture.packages, "project fixtures must list their packages"

    by_path = {pkg.path: pkg for pkg in fixture.packages}
    for pkg in fixture.packages:
        pkg_dir = fixture.root / pkg.path
        assert any((pkg_dir / m).is_file() for m in MANIFESTS), f"{pkg.path}: no manifest"
        for name, version in pkg.frameworks:
            assert name, pkg.path
            assert version is None or re.fullmatch(r"\d+(\.\d+)*", version), (pkg.path, name)

    # Each file belongs to its nearest package; a package's languages are its files'.
    languages: dict[str, set[str]] = {path: set() for path in by_path}
    for path, expected in fixture.files.items():
        owner = _nearest_package(path, by_path)
        languages[owner].add(expected.language)
    for path, pkg in by_path.items():
        assert set(pkg.languages) == languages[path], path


def _nearest_package(file_path: str, packages: dict[str, object]) -> str:
    parents = [p.as_posix() for p in Path(file_path).parents]
    return next(p for p in parents if p in packages)


def test_fixtures_dir_is_inside_tests() -> None:
    assert FIXTURES_DIR.parent.name == "tests"
