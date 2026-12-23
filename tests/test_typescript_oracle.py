"""The TypeScript and JavaScript fixtures must agree with the TypeScript compiler."""

from __future__ import annotations

import pytest

from benchmarks.goldens import iter_fixtures
from benchmarks.oracle_typescript import available, typescript_symbols

FILES = [
    (fixture, path)
    for fixture in iter_fixtures()
    for path, expected in fixture.files.items()
    if expected.language in {"typescript", "javascript"}
]


@pytest.mark.skipif(not available(), reason="needs npm ci --prefix benchmarks/typescript")
def test_fixtures_match_the_typescript_compiler() -> None:
    answers = typescript_symbols([fixture.root / path for fixture, path in FILES])
    for (fixture, path), symbols in zip(FILES, answers, strict=True):
        assert symbols == list(fixture.files[path].symbols), f"{fixture.name}/{path}"
