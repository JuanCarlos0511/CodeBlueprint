"""The whole pipeline on the project fixtures, and what happens to files without an outline."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from benchmarks.goldens import ExpectedSymbol, Fixture, iter_fixtures
from codeblueprint.scan import scan

PROJECTS = [fixture for fixture in iter_fixtures() if fixture.packages]


@pytest.mark.parametrize("fixture", PROJECTS, ids=[f.name for f in PROJECTS])
def test_matches_the_project_fixture(fixture: Fixture) -> None:
    outline = scan(fixture.root)

    assert outline.root == fixture.root.name
    assert outline.unsupported == fixture.unsupported
    assert outline.skipped == {}
    assert [
        (p.path, p.languages, tuple((f.name, f.version) for f in p.frameworks))
        for p in outline.packages
    ] == [(p.path, p.languages, p.frameworks) for p in fixture.packages or ()]

    assert [file.path for file in outline.files] == sorted(fixture.files)
    for file in outline.files:
        expected = fixture.files[file.path]
        assert file.language == expected.language
        assert [
            ExpectedSymbol(s.kind, s.name, s.container, s.line, s.signature) for s in file.symbols
        ] == list(expected.symbols)


def test_files_belong_to_the_nearest_package() -> None:
    [monorepo] = [fixture for fixture in PROJECTS if fixture.name == "projects/monorepo"]
    outline = scan(monorepo.root)
    assert {file.path: file.package for file in outline.files} == {
        "apps/api/src/server.ts": "apps/api",
        "apps/web/src/App.tsx": "apps/web",
        "packages/shared/src/format.ts": "packages/shared",
        "scripts/release.mjs": ".",
        "services/worker/worker.py": "services/worker",
    }
    assert {p.path: p.unsupported for p in outline.packages if p.unsupported} == {
        "apps/mobile": {"dart": 1}
    }


def test_files_outside_any_package_go_to_the_root(tmp_path: Path) -> None:
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "package.json").write_text("{}")
    (tmp_path / "api" / "index.js").write_text("function start() {}\n")
    (tmp_path / "deploy.py").write_text("def deploy(): ...\n")
    (tmp_path / "Main.kt").write_text("fun main() {}\n")

    root, api = scan(tmp_path).packages

    assert (root.path, root.manifests, root.languages) == (".", (), ("python",))
    assert root.unsupported == {"kotlin": 1}
    assert (api.path, api.manifests, api.languages) == ("api", ("package.json",), ("javascript",))


def test_a_directory_without_source_code(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("nothing here\n")
    outline = scan(tmp_path)
    assert (outline.packages, outline.files) == ((), ())


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="needs POSIX permissions")
def test_an_unreadable_file_is_counted(tmp_path: Path) -> None:
    (tmp_path / "ok.py").write_text("def ok(): ...\n")
    locked = tmp_path / "locked.py"
    locked.write_text("def locked(): ...\n")
    locked.chmod(0)
    try:
        outline = scan(tmp_path)
    finally:
        locked.chmod(0o644)
    assert [file.path for file in outline.files] == ["ok.py"]
    assert outline.skipped == {"unreadable": 1}


def test_a_file_with_syntax_errors_is_marked(tmp_path: Path) -> None:
    (tmp_path / "broken.ts").write_text("class A {\n  %%\n}\n")
    (tmp_path / "fine.ts").write_text("class B {}\n")
    assert {f.path: f.partial for f in scan(tmp_path).files} == {
        "broken.ts": True,
        "fine.ts": False,
    }


def test_missing_root(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        scan(tmp_path / "missing")
