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
        ExpectedSymbol("class", "A", None, 1, "class A"),
        ExpectedSymbol("class", "B", "A", 2, "class B"),
        ExpectedSymbol("method", "m", "A.B", 3, "m(self)"),
    ]


def test_class_attributes_are_fields_without_their_values() -> None:
    source = textwrap.dedent(
        """
        @dataclass
        class User(Base, metaclass=Meta):
            id: int
            tags: list[str] = field(default_factory=list)
            a, b = 1, 2

            def __init__(self):
                self.not_a_field = 1
        """
    )
    assert [(s.kind, s.name, s.signature) for s in python_symbols(source)] == [
        ("class", "User", "class User(Base, metaclass=Meta)"),
        ("field", "id", "id: int"),
        ("field", "tags", "tags: list[str]"),
        ("field", "a", "a"),
        ("field", "b", "b"),
        ("method", "__init__", "__init__(self)"),
    ]


def test_module_level_names_are_constants_without_their_values() -> None:
    source = textwrap.dedent(
        """
        LIMIT: int = 10
        TOKEN = "not-a-real-token"
        ROUTER = Router.build(TOKEN).freeze()
        a = b = Router()
        _private = Router()
        if __name__ == '__main__':
            args = parse()
        else:
            imported = True
        """
    )
    assert [(s.kind, s.signature) for s in python_symbols(source)] == [
        ("constant", "LIMIT: int"),
        ("constant", "TOKEN"),
        ("constant", "ROUTER = Router.build(...).freeze()"),
        ("constant", "a"),
        ("constant", "b"),
        ("constant", "imported"),
    ]


def test_every_name_of_a_nested_target() -> None:
    names = [s.name for s in python_symbols("a, (b, *c) = d[0], e.f, [g] = h()\n")]
    assert names == ["a", "b", "c", "g"]


def test_statements_after_text_that_is_not_ascii() -> None:
    """``ast`` counts columns in bytes and ``tokenize`` in characters."""
    source = "a = 'ñandú 🐍'; b = f('é'); c: int = 1\n"
    assert [s.signature for s in python_symbols(source)] == ["a", "b = f(...)", "c: int"]


def test_arguments_are_also_hidden_inside_an_index() -> None:
    source = "a = b[c(1, d(2)), e(3).f()][g('secret')].h()\n"
    assert [s.signature for s in python_symbols(source)] == [
        "a = b[c(...), e(...).f()][g(...)].h()"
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
