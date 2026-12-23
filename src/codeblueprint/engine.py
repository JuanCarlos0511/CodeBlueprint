"""tree-sitter engine: from the source of one file to its symbols.

This is the only module that uses tree-sitter. What is specific to a language
lives in ``queries/<language>.scm``, which speaks to the engine through these
captures (ADR-0007):

``@definition.<kind>``      a declaration; ``<kind>`` is a ``models.Kind``
``@name``                   its name, which also gives ``Symbol.line``
``@signature``              a piece of its signature; pieces are joined in source order
``@signature.tight``        a piece joined without a space, like the parameters of an
                            arrow function after the variable name
``@signature.parameter``    a lone parameter without parentheses; they are added
``@scope.local``            a region whose declarations are not outlined
``@scope.namespace``        a region whose ``@name`` joins the container of its members

Captures that start with ``_`` only serve predicates. When several patterns
match the same name, the first one in the file wins, so specific patterns go
before general ones.

Queries match at any depth and say nothing about nesting. The engine works it
out from the byte ranges of the matches: functions are opaque, types and
namespaces name the container of what they enclose, a function directly inside a
type is a method, and a field outside a type is not a symbol.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
from importlib import import_module, resources
from importlib.resources.abc import Traversable
from typing import NamedTuple, cast

from tree_sitter import Language, Node, Parser, Query, QueryCursor

from codeblueprint import languages
from codeblueprint.languages import Grammar
from codeblueprint.models import CALLABLE_KINDS, TYPE_KINDS, Kind, Symbol


@dataclass(frozen=True, slots=True)
class Extraction:
    symbols: tuple[Symbol, ...]  # sorted by line
    partial: bool  # see FileOutline.partial


class _Region(NamedTuple):
    """What one pattern matched: a declaration or a scope."""

    kind: str  # a models.Kind, "namespace" or "local"
    node: Node
    name: Node | None  # only local scopes have none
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

    symbols: list[Symbol] = []
    containers: list[_Container] = []  # those still open, outermost first
    bodies: list[tuple[int, int]] = []  # byte ranges not outlined: sorted, never overlapping

    for kind, node, name_node, captures in _regions(root, _query(grammar, spec.query)):
        if bodies and node.start_byte < bodies[-1][1]:
            continue
        if name_node is None:
            bodies.append((node.start_byte, node.end_byte))
            continue

        while containers and containers[-1].end <= node.start_byte:
            containers.pop()
        container = containers[-1].path if containers else None
        in_type = bool(containers) and containers[-1].is_type
        name = _text(name_node)
        if kind == "namespace" or kind in TYPE_KINDS:
            dotted = f"{container}.{name}" if container else name
            containers.append(_Container(node.end_byte, dotted, kind != "namespace"))
        if kind == "namespace" or (kind == "field" and not in_type):
            continue
        if kind == "function" and in_type:
            kind = "method"

        pieces = _pieces(captures)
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
        label = next(c for c in captures if c.startswith(("definition.", "scope.")))
        name = captures["name"][0] if "name" in captures else None
        if name is not None:
            made_up = name.start_byte == name.end_byte  # by the parser, to recover from an error
            if made_up or name.start_byte in names:
                continue
            names.add(name.start_byte)
        regions.append(_Region(label.partition(".")[2], captures[label][0], name, captures))

    def position(region: _Region) -> tuple[int, int, int]:
        node = region.node
        return node.start_byte, -node.end_byte, (region.name or node).start_byte

    return sorted(regions, key=position)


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


def _pieces(captures: dict[str, list[Node]]) -> list[_Piece]:
    """Captured pieces of the signature, in source order."""
    styles = ("signature", "signature.tight", "signature.parameter")
    pieces = [_Piece(node, style) for style in styles for node in captures.get(style, ())]
    return sorted(pieces, key=lambda piece: piece.node.start_byte)


def _signature(pieces: list[_Piece]) -> str:
    """The pieces as one line, with normalised whitespace and brackets."""
    tokens: list[tuple[bool, str]] = []  # (space before it, text)
    end = 0
    for node, style in pieces:
        for i, leaf in enumerate(_leaves(node)):
            glued = i == 0 and style != "signature"
            tokens.append((leaf.start_byte > end and not glued, _text(leaf)))
            end = leaf.end_byte
        if style == "signature.parameter":
            tokens[-1] = (False, f"({tokens[-1][1]})")

    out: list[str] = []
    previous = ""
    for i, (spaced, token) in enumerate(tokens):
        following = tokens[i + 1][1] if i + 1 < len(tokens) else ""
        if token == "," and following in {")", "]"}:
            continue
        if spaced and out and previous not in {"(", "["} and token not in {")", "]", ","}:
            out.append(" ")
        out.append(token)
        previous = token
    return "".join(out)


def _leaves(node: Node) -> Iterator[Node]:
    """Tokens under *node* in source order, without comments; a string is one token.

    Not recursive: trees can be deeper than Python's recursion limit, because a
    union type nests one level per member.
    """
    stack = [node]
    while stack:
        node = stack.pop()
        if "comment" in node.type or node.type == "line_continuation":
            continue
        if node.child_count and "string" not in node.type:
            stack.extend(reversed(node.children))
        elif node.end_byte > node.start_byte:
            yield node


def _text(node: Node) -> str:
    text = (node.text or b"").decode("utf-8", "replace")
    return " ".join(text.split()) if "\n" in text else text
