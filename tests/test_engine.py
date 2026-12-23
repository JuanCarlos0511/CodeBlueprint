"""The engine against the golden fixtures, and against ``ast`` on code not written for it."""

from __future__ import annotations

import ast
import re
import sys
import sysconfig
from importlib import resources
from pathlib import Path

import pytest

from benchmarks.goldens import ExpectedSymbol, Fixture, iter_fixtures
from benchmarks.oracle_python import python_symbols
from codeblueprint import languages
from codeblueprint.engine import Extraction, extract
from codeblueprint.models import KINDS

# Languages with a query so far; Go, Java, Rust and C# join them in F1.5.
OUTLINED = {"typescript", "javascript", "python"}


def labels(result: Extraction) -> list[ExpectedSymbol]:
    return [
        ExpectedSymbol(s.kind, s.name, s.container, s.line, s.signature) for s in result.symbols
    ]


def signatures(source: str, path: str, language: str) -> list[str]:
    return [s.signature for s in extract(source.encode(), path, language).symbols]


GOLDEN = [
    (fixture, path)
    for fixture in iter_fixtures()
    for path, file in fixture.files.items()
    if file.language in OUTLINED
]


@pytest.mark.parametrize(("fixture", "path"), GOLDEN, ids=[f"{f.name}/{p}" for f, p in GOLDEN])
def test_matches_the_golden_fixture(fixture: Fixture, path: str) -> None:
    expected = fixture.files[path]
    result = extract((fixture.root / path).read_bytes(), path, expected.language)
    assert labels(result) == list(expected.symbols)
    assert not result.partial
    for symbol in result.symbols:
        assert symbol.file == path
        assert symbol.end_line >= symbol.line


STDLIB = Path(sysconfig.get_path("stdlib"))


@pytest.mark.parametrize(
    "module",
    [
        "argparse.py",
        "asyncio/base_events.py",
        "contextlib.py",
        "dataclasses.py",
        "enum.py",
        "traceback.py",
        "typing.py",
    ],
)
def test_matches_ast_on_the_standard_library(module: str) -> None:
    source = (STDLIB / module).read_text(encoding="utf-8")
    result = extract(source.encode(), module, "python")
    assert labels(result) == python_symbols(source)
    assert not result.partial

    lines = source.splitlines()
    definitions = (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    end_lines = {
        (node.name, node.lineno): node.end_lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, definitions)
    }
    for symbol in result.symbols:
        end = end_lines.get((symbol.name, symbol.line))
        if end is not None:  # ast drops comments; a body can end with one
            assert symbol.end_line >= end
            extra = (line.strip() for line in lines[end : symbol.end_line])
            assert all(not line or line.startswith("#") for line in extra), symbol


def test_a_one_line_error_inside_a_body_is_harmless() -> None:
    """The grammar rejects this valid ``&``, but no symbol depends on it."""
    source = "function A() {\n  return <p>R & D</p>;\n}\nfunction b() {}\n"
    result = extract(source.encode(), "a.tsx", "typescript")
    assert [s.name for s in result.symbols] == ["A", "b"]
    assert not result.partial


@pytest.mark.parametrize(
    ("path", "source"),
    [
        # Unclosed, so f swallows g: the error is reported at the very end of f...
        ("a.ts", "function f() {\n  g();\n\nfunction g() {}\n"),
        # ...or as a region of several lines.
        ("a.py", "def f():\n    x = [1,\n\ndef g():\n    pass\n\ndef h():\n    pass\n"),
        # In a header, between members and at the top level.
        ("a.ts", "function f(a, b {\n  a();\n}\n"),
        ("a.ts", "class A {\n  m() {}\n  %%\n}\n"),
        ("a.py", "def f(): pass\n)\ndef g(): pass\n"),
    ],
)
def test_partial_warns_when_symbols_may_be_wrong(path: str, source: str) -> None:
    language = languages.by_extension(path)
    assert language
    assert extract(source.encode(), path, language.id).partial


def test_names_made_up_by_the_parser_are_not_symbols() -> None:
    """tree-sitter inserts empty identifiers to recover from errors."""
    result = extract(b"class A {\n  () {}\n}\n", "a.ts", "typescript")
    assert [s.name for s in result.symbols] == ["A"]
    assert result.partial


def test_python_type_parameters() -> None:
    """Not in the fixtures: the ``ast`` oracle needs Python 3.12 to read them."""
    source = """
type Pair[T] = tuple[T, T]
class Box[T: int](Base): ...
def first[T](items: list[T]) -> T: ...
"""
    assert signatures(source, "a.py", "python") == [
        "type Pair[T] = tuple[T, T]",
        "class Box[T: int](Base)",
        "first[T](items: list[T]) -> T",
    ]


def test_strings_are_verbatim_but_a_signature_is_one_line() -> None:
    source = 'def f(sep="a  \\t b", sql="""select *\n    from t"""): ...\n'
    expected = 'f(sep="a  \\t b", sql="""select * from t""")'
    assert signatures(source, "a.py", "python") == [expected]


def test_types_deeper_than_the_recursion_limit() -> None:
    union = " | ".join(f"'icon-{i}'" for i in range(2 * sys.getrecursionlimit()))
    assert signatures(f"type Icon = {union};\n", "a.ts", "typescript") == [f"type Icon = {union}"]


def test_the_language_does_not_come_from_the_path() -> None:
    [symbol] = extract(b"#!/usr/bin/env python3\ndef main(): ...\n", "bin/deploy", "python").symbols
    assert (symbol.name, symbol.file, symbol.line) == ("main", "bin/deploy", 2)


def test_source_that_is_not_utf8() -> None:
    source = "# Año\ndef greet(name='ñ'): ...\n".encode("latin-1")
    [symbol] = extract(source, "a.py", "python").symbols
    assert symbol.signature == "greet(name='\ufffd')"


def test_a_language_without_grammar_is_an_error() -> None:
    with pytest.raises(ValueError, match="no grammar for kotlin"):
        extract(b"fun main() {}", "Main.kt", "kotlin")


QUERIES = {
    file.name.removesuffix(".scm"): file.read_text(encoding="utf-8")
    for file in resources.files("codeblueprint").joinpath("queries").iterdir()
}
KNOWN_CAPTURES = {
    "name",
    "signature",
    "signature.tight",
    "signature.parameter",
    "scope.local",
    "scope.namespace",
    *(f"definition.{kind}" for kind in KINDS),
}


def test_query_files_match_the_outlined_languages() -> None:
    assert set(QUERIES) == {languages.get(lang).query for lang in OUTLINED}


@pytest.mark.parametrize("name", sorted(QUERIES))
def test_queries_only_use_captures_the_engine_knows(name: str) -> None:
    """A typo such as ``@defintion.class`` would otherwise be silently ignored."""
    code = re.sub(r";.*", "", QUERIES[name])
    used = {c for c in re.findall(r"@([\w.]+)", code) if not c.startswith("_")}
    assert used <= KNOWN_CAPTURES
