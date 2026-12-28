"""The TypeScript and JavaScript fixtures must agree with the TypeScript compiler."""

from __future__ import annotations

from pathlib import Path

import pytest

from benchmarks.goldens import iter_fixtures
from benchmarks.oracle_typescript import available, typescript_symbols

FILES = [
    (fixture, path)
    for fixture in iter_fixtures()
    for path, expected in fixture.files.items()
    if expected.language in {"typescript", "javascript"}
]


pytestmark = pytest.mark.skipif(
    not available(), reason="needs npm ci --prefix benchmarks/typescript"
)


def test_fixtures_match_the_typescript_compiler() -> None:
    answers = typescript_symbols([fixture.root / path for fixture, path in FILES])
    for (fixture, path), symbols in zip(FILES, answers, strict=True):
        assert symbols == list(fixture.files[path].symbols), f"{fixture.name}/{path}"


def test_arguments_are_also_hidden_inside_an_index(tmp_path: Path) -> None:
    file = tmp_path / "a.ts"
    file.write_text("export const a = b[c(1, d(2), 3)][new E('secret').f()][g()].h();\n")
    [[symbol]] = typescript_symbols([file])
    assert symbol.signature == "a = b[c(...)][new E(...).f()][g()].h()"
