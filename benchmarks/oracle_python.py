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
_NO_SPACE_AFTER = {"(", "[", "."}
_NO_SPACE_BEFORE = {")", "]", ",", "."}
_SKIPPED_TOKENS = {
    tokenize.COMMENT,
    tokenize.NL,
    tokenize.NEWLINE,
    tokenize.INDENT,
    tokenize.DEDENT,
}


def python_symbols(source: str) -> list[ExpectedSymbol]:
    """Classes, functions, methods, fields, constants and type aliases of *source*, by line.

    Follows the fixture rules: definitions inside function bodies are
    skipped, but definitions inside module- or class-level ``if``/``try``/
    ``with``/loop blocks are included. Class-level assignments are fields, and
    module-level ones are constants when another module can import the name.
    """
    tree = ast.parse(source)
    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    at = {tok.start: i for i, tok in enumerate(tokens)}  # (line, col) -> token index
    lines = source.split("\n")
    symbols: list[ExpectedSymbol] = []

    def add(kind: str, name: str, container: str | None, node: ast.AST, signature: str) -> None:
        symbols.append(ExpectedSymbol(kind, name, container, node.lineno, signature))

    def visit(
        statements: list[ast.stmt], container: str | None, in_class: bool, script: bool = False
    ) -> None:
        for node in statements:
            before = lines[node.lineno - 1].encode()[: node.col_offset]  # ast counts bytes
            start = at[(node.lineno, len(before.decode()))]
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
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                name = node.target.id
                if in_class or _is_public(name, script):
                    kind = "field" if in_class else "constant"
                    add(kind, name, container, node, _header(tokens, start, {"="}))
            elif isinstance(node, ast.Assign):
                names = [name for target in node.targets for name in _assigned_names(target)]
                for name in names:
                    if in_class:
                        add("field", name.id, container, name, name.id)
                    elif _is_public(name.id, script):
                        created = None
                        if node.targets == [name]:  # it does not share the value
                            created = _creation(source, node.value)
                        signature = f"{name.id} = {created}" if created else name.id
                        add("constant", name.id, container, name, signature)
            else:
                for block in _nested_blocks(node):
                    main = isinstance(node, ast.If) and block is node.body and _is_main_guard(node)
                    visit(block, container, in_class, script or main)

    visit(tree.body, None, in_class=False)
    symbols.sort(key=lambda s: s.line)
    return symbols


def _is_public(name: str, script: bool) -> bool:
    """Whether another module can import a module-level *name*; *script*: it is only
    assigned when the file is executed."""
    return not script and not name.startswith("_")


def _is_main_guard(node: ast.If) -> bool:
    """``if __name__ == "__main__":``"""
    return ast.unparse(node.test) == "__name__ == '__main__'"


def _creation(source: str, value: ast.expr) -> str | None:
    """A call that starts with a name, with its arguments hidden:
    ``Path(...).resolve()``. ``None`` for any other value."""

    def text(node: ast.expr) -> str | None:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            base, rest = node.value, f".{node.attr}"
        elif isinstance(node, ast.Subscript):
            base, rest = node.value, f"[{_index(source, node.slice)}]"
        elif isinstance(node, ast.Call):
            base, rest = node.func, "(...)" if node.args or node.keywords else "()"
        else:
            return None
        start = text(base)
        return start and start + rest

    return text(value) if isinstance(value, ast.Call) else None


def _index(source: str, index: ast.expr) -> str:
    """The text between the brackets of ``a[...]``, with the arguments of its calls hidden."""
    text = ast.get_source_segment(source, index) or ""
    for node in ast.walk(index):  # outer calls first: what is inside goes with their arguments
        if isinstance(node, ast.Call) and (node.args or node.keywords):
            call, called = (ast.get_source_segment(source, n) or "" for n in (node, node.func))
            text = text.replace(call, f"{called}(...)")
    return " ".join(text.split())


def _assigned_names(target: ast.expr) -> list[ast.Name]:
    """Plain names bound by an assignment target (``a``, ``a, (b, *c)``); not ``self.a``."""
    if isinstance(target, ast.Name):
        return [target]
    if isinstance(target, ast.Starred):
        return _assigned_names(target.value)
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
    none right inside brackets, before a comma or around a dot, and no trailing
    comma before a closing bracket."""
    out: list[str] = []
    for i, tok in enumerate(tokens):
        nxt = tokens[i + 1] if i + 1 < len(tokens) else None
        if tok.string == "," and (nxt is None or nxt.string in {")", "]"}):
            continue
        if out:
            prev = tokens[i - 1]
            tight = prev.string in _NO_SPACE_AFTER or tok.string in _NO_SPACE_BEFORE
            if prev.end != tok.start and not tight:
                out.append(" ")
        out.append(tok.string)
    return "".join(out)
