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


@pytest.mark.parametrize(
    "source",
    [
        "export const a = 1;",
        "export var a = 1;",
        "export declare const a: A;",
        "export declare var a: A;",
        "export { a as b }; var a = 1;",
        "declare const a: A; export { a };",
        "const a = 1; export default a;",
        "const a = 1; export = a;",
        "const a = 1; module.exports = a;",
        "const a = 1; module.exports = { a };",
        "const a = 1; module.exports = { b: a };",
        "const a = 1; module.exports.b = a;",
        "const a = 1; exports.b = a;",
        "declare module 'x' { const a: A; export = a; }",
    ],
)
def test_every_way_to_export_a_variable(source: str) -> None:
    """One case per option of the query: tree-sitter can skip one without any error."""
    [symbol] = extract(source.encode(), "a.ts", "typescript").symbols
    assert (symbol.kind, symbol.name) == ("constant", "a")


@pytest.mark.parametrize(
    "source",
    [
        "const a = 1;",
        "const a = 1; export { b as a };",
        "const a = 1; export { a } from './a';",
        "const a = 1; export default f(a);",
        "const a = 1; exports.b = { a };",
        "const a = 1; other.exports = a;",
        "const { a: b } = c; export { a };",
        "declare global { var a: A; }",
    ],
)
def test_variables_that_are_not_exported(source: str) -> None:
    assert not extract(source.encode(), "a.ts", "typescript").symbols


@pytest.mark.parametrize(
    "block",
    [
        "{ const a = 2; }",
        "if (x) { const a = 2; }",
        "if (x) {} else { const a = 2; }",
        "if (x) { if (y) {} const a = 2; }",
        "for (let a = 0; a < 1; a++) {}",
        "for (const b of c) { const a = 2; }",
        "while (x) { const a = 2; }",
        "do { const a = 2; } while (x);",
        "try {} catch { const a = 2; }",
        "switch (x) { case 1: const a = 2; }",
        "with (x) { const a = 2; }",
        "b: { const a = 2; }",
    ],
)
def test_a_variable_inside_a_block_is_not_the_exported_one(block: str) -> None:
    source = f"export {{ a }};\n{block}\nconst a = 1;\n"
    assert [s.line for s in extract(source.encode(), "a.js", "javascript").symbols] == [3]


@pytest.mark.parametrize(
    ("value", "shown"),
    [
        ("f(1)", "a = f(...)"),
        ("f(/* nothing */)", "a = f()"),
        ("(f(1))", "a = f(...)"),
        ("f`x`", "a = f(...)"),
        ("new F", "a = new F"),
        ("(new F(1))", "a = new F(...)"),
        ("f<A, B>()(1)", "a = f<A, B>()(...)"),
        ("b?.c['d']!.e(1)", "a = b?.c['d']!.e(...)"),
        ("f (1).\n  g() // why\n  .h()", "a = f(...).g().h()"),
        ("b[f('secret')](1)", "a = b[f(...)](...)"),
        # Not a call, or one that starts with a value.
        ("b.c", "a"),
        ("await f(1)", "a"),
        ("f(1) as A", "a"),
        ("f(1) ?? 2", "a"),
        ("(b || c)(1)", "a"),
        ("this.f(1)", "a"),
        ("'secret'.split('')", "a"),
        ("[1, 2].map(f)", "a"),
    ],
)
def test_what_creates_a_constant(value: str, shown: str) -> None:
    assert signatures(f"export const a = {value};", "a.ts", "typescript") == [shown]


def test_a_written_type_goes_before_what_creates_the_constant() -> None:
    source = "export const a: A = f(1);\nexport let b!: B;"
    assert signatures(source, "a.ts", "typescript") == ["a: A", "b!: B"]
    assert signatures("a: A = f(1)", "a.py", "python") == ["a: A"]


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("a.ts", "export const key: Key 'secret';"),  # the "=" is missing
        ("a.ts", "export const key: { a: A = 'secret' };"),
        ("a.ts", "export const key = f<({ a: 'secret' }).g();"),
        ("a.ts", "class A { key: Key 'secret'; }"),
        ("a.py", "key: str as = 'secret'"),
        ("a.py", "class A:\n    key: str as = 'secret'"),
    ],
)
def test_values_are_not_shown_even_when_the_parser_gets_lost(path: str, source: str) -> None:
    language = languages.by_extension(path)
    assert language
    result = extract(source.encode(), path, language.id)
    assert result.symbols[-1].signature == "key"
    assert result.partial


def test_every_name_of_a_destructuring_is_a_constant() -> None:
    source = "export const { a, b = 1, c: d, e: f = 1, ...g } = h(), [i, j = 1, ...k] = l();"
    assert signatures(source, "a.ts", "typescript") == ["a", "b", "d", "f", "g", "i", "j", "k"]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("export const { a: { b, c: [d] } } = f();", ["b", "d"]),
        ("export const [a, [, { b }]] = f();", ["a", "b"]),
        ("export const { a: { b } = {}, ...c } = f();", ["b", "c"]),
        ("const { a: { b }, c: [d] } = f();\nexport { b };", ["b"]),
        # Default values and computed keys are not names.
        ("export const { a = b, c: { d = e } = g, [h]: i } = f();", ["a", "d", "i"]),
        ("export const [a = ({ b }) => b] = f();", ["a"]),
        # Parameters are not variables.
        ("export const f = ({ a: { b } }) => b;", ["f({ a: { b } })"]),
    ],
)
def test_nested_destructuring(source: str, expected: list[str]) -> None:
    assert signatures(source, "a.ts", "typescript") == expected


def test_destructuring_deeper_than_the_recursion_limit() -> None:
    depth = 2 * sys.getrecursionlimit()
    source = f"export const {'[' * depth}a{']' * depth} = f();"
    assert signatures(source, "a.ts", "typescript") == ["a"]


def test_a_nested_name_spans_its_whole_declaration() -> None:
    [_, symbol] = extract(b"a, (\n    b,\n) = f(\n    1,\n)\n", "a.py", "python").symbols
    assert (symbol.name, symbol.line, symbol.end_line) == ("b", 2, 5)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("a = f(x for x in y)", ["a = f(...)"]),
        ("a = f(  # nothing\n)", ["a = f()"]),
        ("a = (f(1))", ["a = f(...)"]),
        ("a = 'secret'.split()", ["a"]),
        ("a = f() or 1", ["a"]),
        ("(a, _b) = [c, d] = f()", ["a", "c", "d"]),
        ("_a = b = f()", ["b"]),
        ("a, (b, [c, _d]) = f()", ["a", "b", "c"]),
        ("a, *b = c, (*_d, e) = f()", ["a", "b", "c", "e"]),
        ("a.b, (c[d], e) = f()", ["e"]),
        ("for a, (b, c) in d: pass", []),
        ("class A:\n    a, (b, *_c) = f()", ["class A", "a", "b", "_c"]),
        ("class A:\n    a = f()\n    _b: B = f()", ["class A", "a", "_b: B"]),
        ("if __name__ == '__main__':\n    a = 1", []),
        ("if x:\n    a = 1\nelif __name__ == '__main__':\n    b = f()\n    c = 1", ["a"]),
        ("if __name__ == '__main__':\n    class A:\n        a = 1", ["class A", "a"]),
        ("if __name__ != '__main__':\n    a = 1", ["a"]),
        ("if __name__ == 'other':\n    a = 1", ["a"]),
        ("if name == '__main__':\n    a = 1", ["a"]),
    ],
)
def test_python_variables(source: str, expected: list[str]) -> None:
    assert signatures(source, "a.py", "python") == expected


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
    "names",
    "signature",
    "signature.tight",
    "signature.parameter",
    "signature.call",
    "export",
    "scope.local",
    "scope.block",
    "scope.namespace",
    "definition.variable",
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
