"""The Python fixtures must agree with the ``ast`` oracle (plan, benchmark B1)."""

from __future__ import annotations

import textwrap

import pytest

from benchmarks.goldens import ExpectedSymbol, iter_fixtures
from benchmarks.oracle_python import python_symbols

PYTHON_FILES = [
    (fixture, path)
    for fixture in iter_fixtures()
    for path, expected in fixture.files.items()
    if expected.language == "python"
]


@pytest.mark.parametrize(
    ("fixture", "path"), PYTHON_FILES, ids=[f"{f.name}/{p}" for f, p in PYTHON_FILES]
)
def test_python_fixture_matches_ast_oracle(fixture, path) -> None:
    source = (fixture.root / path).read_text(encoding="utf-8")
    assert list(fixture.files[path].symbols) == python_symbols(source)


def test_skips_local_functions_and_keeps_conditional_definitions() -> None:
    source = textwrap.dedent(
        """
        def outer():
            def inner():
                pass

        try:
            def fast(): ...
        except ImportError:
            def fast(): ...
        """
    )
    assert [(s.name, s.line) for s in python_symbols(source)] == [
        ("outer", 2),
        ("fast", 7),
        ("fast", 9),
    ]


def test_nested_classes_get_dotted_containers() -> None:
    source = "class A:\n    class B:\n        def m(self): ...\n"
    assert python_symbols(source) == [
        ExpectedSymbol("class", "A", None, 1),
        ExpectedSymbol("class", "B", "A", 2),
        ExpectedSymbol("method", "m", "A.B", 3, "m(self)"),
    ]


def test_signature_normalisation() -> None:
    source = textwrap.dedent(
        """
        async def f(
            a: int,  # a comment
            b: dict[str, int] = {"x": 1},
        ) -> list[  int ]:
            pass
        """
    )
    [sym] = python_symbols(source)
    assert sym.signature == 'f(a: int, b: dict[str, int] = {"x": 1}) -> list[int]'
