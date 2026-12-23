"""Ground-truth symbols for Python source, built on the standard library.

``ast`` decides what the symbols are (the plan's oracle for Python, benchmark
B1); ``tokenize`` recovers each function header as written so signatures follow
the rules in ``tests/fixtures/README.md``.
"""

from __future__ import annotations

import ast
import io
import tokenize

from benchmarks.goldens import ExpectedSymbol

_FUNCTION_NODES = (ast.FunctionDef, ast.AsyncFunctionDef)
_TYPE_ALIAS = getattr(ast, "TypeAlias", None)  # "type X = ..." statements, Python 3.12+
_OPEN = {"(", "[", "{"}
_CLOSE = {")", "]", "}"}
_SKIPPED_TOKENS = {
    tokenize.COMMENT,
    tokenize.NL,
    tokenize.NEWLINE,
    tokenize.INDENT,
    tokenize.DEDENT,
}


def python_symbols(source: str) -> list[ExpectedSymbol]:
    """Classes, functions, methods, fields and type aliases of *source*, by line.

    Follows the fixture rules: definitions inside function bodies are
    skipped, but definitions inside module- or class-level ``if``/``try``/
    ``with``/loop blocks are included. Class-level assignments are fields.
    """
    tree = ast.parse(source)
    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    at = {tok.start: i for i, tok in enumerate(tokens)}  # (line, col) -> token index
    symbols: list[ExpectedSymbol] = []

    def add(kind: str, name: str, container: str | None, node: ast.AST, signature: str) -> None:
        symbols.append(ExpectedSymbol(kind, name, container, node.lineno, signature))

    def visit(statements: list[ast.stmt], container: str | None, in_class: bool) -> None:
        for node in statements:
            start = at[(node.lineno, node.col_offset)]
            if isinstance(node, ast.ClassDef):  # position of the "class" keyword
                add("class", node.name, container, node, _header(tokens, start, {":"}))
                inner = f"{container}.{node.name}" if container else node.name
                visit(node.body, inner, in_class=True)
            elif isinstance(node, _FUNCTION_NODES):  # position of "async" or "def"
                while tokens[start].string in {"async", "def"}:
                    start += 1
                kind = "method" if in_class else "function"
                add(kind, node.name, container, node, _header(tokens, start, {":"}))
            elif _TYPE_ALIAS is not None and isinstance(node, _TYPE_ALIAS):
                add("type", node.name.id, container, node, _header(tokens, start, set()))
            elif in_class and isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                add("field", node.target.id, container, node, _header(tokens, start, {"="}))
            elif in_class and isinstance(node, ast.Assign):
                for target in node.targets:
                    for name in _assigned_names(target):
                        add("field", name.id, container, name, name.id)
            else:
                for block in _nested_blocks(node):
                    visit(block, container, in_class)

    visit(tree.body, None, in_class=False)
    symbols.sort(key=lambda s: s.line)
    return symbols


def _assigned_names(target: ast.expr) -> list[ast.Name]:
    """Plain names bound by an assignment target (``a``, ``a, b``); not ``self.a``."""
    if isinstance(target, ast.Name):
        return [target]
    if isinstance(target, ast.Tuple | ast.List):
        return [n for elt in target.elts for n in _assigned_names(elt)]
    return []


def _nested_blocks(node: ast.stmt) -> list[list[ast.stmt]]:
    """Statement lists inside a compound statement that is not a def/class."""
    blocks = []
    for attr in ("body", "orelse", "finalbody"):
        value = getattr(node, attr, None)
        if isinstance(value, list) and value and isinstance(value[0], ast.stmt):
            blocks.append(value)
    for handler in getattr(node, "handlers", []):  # try / try*
        blocks.append(handler.body)
    for case in getattr(node, "cases", []):  # match
        blocks.append(case.body)
    return blocks


def _header(tokens: list[tokenize.TokenInfo], start: int, stops: set[str]) -> str:
    """Normalised text from ``tokens[start]`` up to the first token in *stops* at
    bracket depth 0 (``:`` before a body, ``=`` before a value) or the end of
    the logical line."""
    out: list[tokenize.TokenInfo] = []
    depth = 0
    for tok in tokens[start:]:
        if tok.type == tokenize.NEWLINE or (depth == 0 and tok.string in stops):
            break
        if tok.string in _OPEN:
            depth += 1
        elif tok.string in _CLOSE:
            depth -= 1
        if tok.type not in _SKIPPED_TOKENS:
            out.append(tok)
    return _join(out)


def _join(tokens: list[tokenize.TokenInfo]) -> str:
    """Rebuild text from tokens: one space where the source had any whitespace,
    none right inside brackets or before a comma, and no trailing comma before a
    closing bracket."""
    out: list[str] = []
    for i, tok in enumerate(tokens):
        nxt = tokens[i + 1] if i + 1 < len(tokens) else None
        if tok.string == "," and (nxt is None or nxt.string in {")", "]"}):
            continue
        if out:
            prev = tokens[i - 1]
            separated = prev.end != tok.start
            if separated and prev.string not in {"(", "["} and tok.string not in {")", "]", ","}:
                out.append(" ")
        out.append(tok.string)
    return "".join(out)
