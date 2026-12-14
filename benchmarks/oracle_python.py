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
    """Classes, functions and methods of *source*, sorted by line.

    Follows the fixture rules: definitions inside function bodies are
    skipped, but definitions inside module- or class-level ``if``/``try``/
    ``with``/loop blocks are included.
    """
    tree = ast.parse(source)
    tokens = [t for t in tokenize.generate_tokens(io.StringIO(source).readline)]
    symbols: list[ExpectedSymbol] = []

    def visit(statements: list[ast.stmt], container: str | None, in_class: bool) -> None:
        for node in statements:
            if isinstance(node, ast.ClassDef):
                symbols.append(ExpectedSymbol("class", node.name, container, node.lineno))
                inner = f"{container}.{node.name}" if container else node.name
                visit(node.body, inner, in_class=True)
            elif isinstance(node, _FUNCTION_NODES):
                kind = "method" if in_class else "function"
                signature = _signature(tokens, node)
                symbols.append(ExpectedSymbol(kind, node.name, container, node.lineno, signature))
            else:
                for block in _nested_blocks(node):
                    visit(block, container, in_class)

    visit(tree.body, None, in_class=False)
    symbols.sort(key=lambda s: s.line)
    return symbols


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


def _signature(
    tokens: list[tokenize.TokenInfo], node: ast.FunctionDef | ast.AsyncFunctionDef
) -> str:
    """Header from the function name to the ``:`` before the body, normalised."""
    start = next(
        i
        for i, tok in enumerate(tokens)
        if tok.start[0] == node.lineno
        and tok.type == tokenize.NAME
        and tok.string == node.name
        and i > 0
        and tokens[i - 1].string == "def"
    )
    header: list[tokenize.TokenInfo] = []
    depth = 0
    for tok in tokens[start:]:
        if tok.string in _OPEN:
            depth += 1
        elif tok.string in _CLOSE:
            depth -= 1
        elif tok.string == ":" and depth == 0:
            break
        if tok.type not in _SKIPPED_TOKENS:
            header.append(tok)
    return _join(header)


def _join(tokens: list[tokenize.TokenInfo]) -> str:
    """Rebuild text from tokens: one space where the source had any whitespace,
    none right inside brackets, and no trailing comma before a closing bracket."""
    out: list[str] = []
    for i, tok in enumerate(tokens):
        nxt = tokens[i + 1] if i + 1 < len(tokens) else None
        if tok.string == "," and (nxt is None or nxt.string in {")", "]"}):
            continue
        if out:
            prev = tokens[i - 1]
            separated = prev.end != tok.start
            if separated and prev.string not in {"(", "["} and tok.string not in {")", "]"}:
                out.append(" ")
        out.append(tok.string)
    return "".join(out)
