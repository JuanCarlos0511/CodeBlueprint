"""tree-sitter engine: from the source of one file to its symbols.

This is the only module that uses tree-sitter. What is specific to a language
lives in ``queries/<language>.scm``, which speaks to the engine through these
captures (ADR-0007):

``@definition.<kind>``      a declaration; ``<kind>`` is a ``models.Kind``
``@definition.variable``    a constant if the file exports it, a field inside a type
``@name``                   its name, which also gives ``Symbol.line``
``@names``                  instead of ``@name``, a destructuring: every name that it
                            binds, at any depth, is a declaration of its own
``@signature``              a piece of its signature; pieces are joined in source order
``@signature.tight``        a piece joined without a space, like the parameters of an
                            arrow function after the variable name
``@signature.parameter``    a lone parameter without parentheses; they are added
``@signature.call``         the call that creates a constant, shown with its arguments
                            hidden if the constant has no written type
``@export``                 a name that other files can import, or a declaration whose
                            variables they can
``@scope.local``            a region whose declarations are not outlined
``@scope.block``            a region whose variables are not outlined
``@scope.namespace``        a region whose ``@name`` joins the container of its members

Captures that start with ``_`` only serve predicates. When several patterns
match the same name, the first one in the file wins, so specific patterns go
before general ones.

Queries match at any depth and say nothing about nesting. The engine works it
out from the byte ranges of the matches: functions are opaque, types and
namespaces name the container of what they enclose, and what is directly inside a
type is a member: a function is a method there, and a variable, a field.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
from importlib import import_module, resources
from importlib.resources.abc import Traversable
from itertools import islice
from typing import NamedTuple, cast

from tree_sitter import Language, Node, Parser, Query, QueryCursor

from codeblueprint import languages
from codeblueprint.languages import Grammar
from codeblueprint.models import CALLABLE_KINDS, TYPE_KINDS, Kind, Symbol


@dataclass(frozen=True, slots=True)
class Extraction:
    symbols: tuple[Symbol, ...]  # sorted by line
    partial: bool  # see FileOutline.partial


_MEMBERS = {"function": "method", "variable": "field"}  # what they are inside a type


class _Region(NamedTuple):
    """What one pattern matched: a declaration, a scope or an export."""

    kind: str  # a models.Kind, "variable", "namespace", "local", "block" or "export"
    node: Node
    name: Node | None  # only declarations and namespaces have one
    captures: dict[str, list[Node]]


class _Container(NamedTuple):
    end: int  # byte
    path: str  # dotted
    is_type: bool


class _Piece(NamedTuple):
    node: Node
    style: str  # its capture name


@cache
def can_outline(language: str) -> bool:
    """Whether *language* (a ``languages`` id) has both a grammar and a query."""
    spec = languages.get(language)
    return spec.grammar is not None and _query_file(spec.query).is_file()


def extract(source: bytes, path: str, language: str) -> Extraction:
    """Symbols declared in *source*, a file in *language* (a ``languages`` id).

    *path* only selects the grammar dialect (``.tsx``) and fills ``Symbol.file``;
    the file is not opened.
    """
    spec = languages.get(language)
    grammar = spec.grammar_for(path)
    if grammar is None:
        raise ValueError(f"no grammar for {language}")
    root = Parser(_language(grammar)).parse(source).root_node

    regions = _regions(root, _query(grammar, spec.query))
    # Names exported apart from their declaration; the text of a declaration is never a name.
    exports = {_text(region.node) for region in regions if region.kind == "export"}

    symbols: list[Symbol] = []
    containers: list[_Container] = []  # those still open, outermost first
    bodies: list[tuple[int, int]] = []  # byte ranges not outlined: sorted, never overlapping
    export_end = block_end = 0  # where the last exported declaration and the last block end

    for kind, node, name_node, captures in regions:
        if bodies and node.start_byte < bodies[-1][1]:
            continue
        if kind == "local":
            bodies.append((node.start_byte, node.end_byte))
        elif kind == "block":
            block_end = max(block_end, node.end_byte)
        elif kind == "export":
            export_end = node.end_byte
        if name_node is None:
            continue

        while containers and containers[-1].end <= node.start_byte:
            containers.pop()
        container = containers[-1].path if containers else None
        in_type = bool(containers) and containers[-1].is_type
        name = _text(name_node)
        if kind == "namespace" or kind in TYPE_KINDS:
            dotted = f"{container}.{name}" if container else name
            containers.append(_Container(node.end_byte, dotted, kind != "namespace"))
        exported = node.start_byte < export_end or name in exports
        if in_type:
            kind = _MEMBERS.get(kind, kind)
        elif kind == "variable" and exported and node.start_byte >= block_end:
            kind = "constant"
        if kind in {"namespace", "variable"}:
            continue

        pieces = _pieces(captures, kind)
        if kind in CALLABLE_KINDS:
            bodies.append((pieces[-1].node.end_byte, node.end_byte))
        symbols.append(
            Symbol(
                kind=cast(Kind, kind),
                name=name,
                signature=_signature(pieces),
                container=container,
                file=path,
                line=name_node.start_point.row + 1,
                end_line=node.end_point.row + 1,
            )
        )

    symbols.sort(key=lambda symbol: symbol.line)
    return Extraction(tuple(symbols), partial=_structure_lost(root, grammar, bodies))


# --------------------------------------------------------------------------- #
# Queries                                                                     #
# --------------------------------------------------------------------------- #


@cache
def _language(grammar: Grammar) -> Language:
    return Language(getattr(import_module(grammar.module), grammar.function)())


def _query_file(name: str) -> Traversable:
    return resources.files("codeblueprint").joinpath("queries", f"{name}.scm")


@cache
def _query(grammar: Grammar, name: str) -> Query:
    return Query(_language(grammar), _query_file(name).read_text(encoding="utf-8"))


@cache
def _error_query(grammar: Grammar) -> Query:
    return Query(_language(grammar), "[(ERROR) (MISSING)] @error")


def _regions(root: Node, query: Query) -> list[_Region]:
    """What *query* matched, outermost first and once per name."""
    regions: list[_Region] = []
    names: set[int] = set()
    for _, captures in sorted(QueryCursor(query).matches(root), key=lambda match: match[0]):
        label = next(c for c in captures if c.startswith(("definition.", "scope.", "export")))
        kind, node = label.rpartition(".")[2], captures[label][0]
        if "names" in captures:
            found = list(_bound_names(captures["names"][0]))
        elif "name" in captures:
            found = captures["name"][:1]
        else:
            regions.append(_Region(kind, node, None, captures))
            continue
        for name in found:
            made_up = name.start_byte == name.end_byte  # by the parser, to recover from an error
            if made_up or name.start_byte in names:
                continue
            names.add(name.start_byte)
            own = {"name": [name], "signature": [name]} if "names" in captures else captures
            regions.append(_Region(kind, node, name, own))

    def position(region: _Region) -> tuple[int, int, int]:
        node, name = region.node, region.name
        # A scope goes before a declaration that fills it.
        return node.start_byte, -node.end_byte, name.start_byte if name else -1

    return sorted(regions, key=position)


def _bound_names(pattern: Node) -> Iterator[Node]:
    """The names that a destructuring binds: ``a``, ``b`` and ``c`` in ``{ a, x: [b, c = d] }``.

    A query cannot follow patterns inside patterns to any depth. In the grammars, the type
    of every level contains "pattern", and its ``right`` is a default value.
    """
    stack = [pattern]
    while stack:
        node = stack.pop()
        if node.type in {"identifier", "shorthand_property_identifier_pattern"}:
            yield node
        elif "pattern" in node.type:
            default = node.child_by_field_name("right")
            stack.extend(child for child in node.named_children if child != default)


def _structure_lost(root: Node, grammar: Grammar, bodies: list[tuple[int, int]]) -> bool:
    """Whether a syntax error may have hidden or misplaced declarations.

    Only a one-line error strictly inside a function body is harmless. When a
    bracket is not closed, the parser reports it at the very end of the body
    that swallowed what follows, or skips several lines to recover.
    """
    if not root.has_error:
        return False
    for error in QueryCursor(_error_query(grammar)).captures(root).get("error", []):
        i = bisect_left(bodies, error.start_byte, key=lambda body: body[0]) - 1
        inside_body = i >= 0 and error.end_byte < bodies[i][1]
        if not inside_body or error.start_point.row != error.end_point.row:
            return True
    return False


# --------------------------------------------------------------------------- #
# Signatures (rules: tests/fixtures/README.md)                                #
# --------------------------------------------------------------------------- #

_NO_SPACE_AFTER = {"(", "[", ".", "?."}
_NO_SPACE_BEFORE = {")", "]", ",", ".", "?.", "()", "(...)"}


def _pieces(captures: dict[str, list[Node]], kind: str) -> list[_Piece]:
    """Captured pieces of the signature of a *kind*, in source order."""
    styles = ("signature", "signature.tight", "signature.parameter")
    pieces = [_Piece(node, style) for style in styles for node in captures.get(style, ())]
    if kind == "constant" and len(pieces) == 1:  # only the name: it has no written type
        calls = captures.get("signature.call", ())
        pieces += [_Piece(node, "signature.call") for node in calls if _starts_with_a_name(node)]
    if kind in {"field", "constant"} and any(piece.node.has_error for piece in pieces):
        # The parser got lost, so the type or the call could contain the value.
        return [_Piece(captures["name"][0], "signature")]
    return sorted(pieces, key=lambda piece: piece.node.start_byte)


def _starts_with_a_name(call: Node) -> bool:
    """``z.object(...)`` and ``new Map()`` do; ``"a b".split()`` starts with a value."""
    first = next((leaf for leaf, _ in _leaves(call) if leaf.type != "new"), None)
    return first is not None and first.type == "identifier"


def _signature(pieces: list[_Piece]) -> str:
    """The pieces as one line, with normalised whitespace and brackets."""
    tokens: list[tuple[bool, str]] = []  # (space before it, text)
    end = 0
    for node, style in pieces:
        if style == "signature.call":
            tokens.append((True, "="))
        for i, (leaf, text) in enumerate(_leaves(node, hide_arguments=style == "signature.call")):
            glued = i == 0 and style in {"signature.tight", "signature.parameter"}
            tokens.append((leaf.start_byte > end and not glued, text))
            end = leaf.end_byte
        if style == "signature.parameter":
            tokens[-1] = (False, f"({tokens[-1][1]})")

    out: list[str] = []
    previous = ""
    for i, (spaced, token) in enumerate(tokens):
        following = tokens[i + 1][1] if i + 1 < len(tokens) else ""
        if token == "," and following in {")", "]"}:
            continue
        if spaced and out and previous not in _NO_SPACE_AFTER and token not in _NO_SPACE_BEFORE:
            out.append(" ")
        out.append(token)
        previous = token
    return "".join(out)


def _leaves(node: Node, hide_arguments: bool = False) -> Iterator[tuple[Node, str]]:
    """Tokens under *node* with their text, in source order and without comments; a
    string is one token, and so are the arguments of a call if they are hidden.

    Not recursive: trees can be deeper than Python's recursion limit, because a
    union type nests one level per member.
    """
    stack = [(node, False)]
    while stack:
        node, hidden = stack.pop()
        if "comment" in node.type or node.type == "line_continuation":
            continue
        if hidden:
            first_two = [text for _, text in islice(_leaves(node), 2)]
            yield node, "()" if first_two == ["(", ")"] else "(...)"
        elif node.child_count and "string" not in node.type:
            arguments = node.child_by_field_name("arguments") if hide_arguments else None
            stack.extend((child, child == arguments) for child in reversed(node.children))
        elif node.end_byte > node.start_byte:
            yield node, _text(node)


def _text(node: Node) -> str:
    text = (node.text or b"").decode("utf-8", "replace")
    return " ".join(text.split()) if "\n" in text else text
