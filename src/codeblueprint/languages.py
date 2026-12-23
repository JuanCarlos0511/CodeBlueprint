"""Language registry: the language of each file and the grammar that parses it.

Adding a language is a data change in ``LANGUAGES`` plus a grammar dependency,
a query (``queries/<id>.scm``, or one it shares) and golden fixtures; there is
no per-language code. Languages registered without a grammar are recognised, so
their files are counted as unsupported instead of disappearing, but they are
not outlined.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePath


@dataclass(frozen=True, slots=True)
class Grammar:
    """Where a tree-sitter grammar lives: ``getattr(import_module(module), function)()``."""

    module: str
    function: str = "language"


@dataclass(frozen=True, slots=True)
class Language:
    id: str  # stable identifier used in outputs and as the query file name
    extensions: tuple[str, ...]  # lower case, with the dot
    grammar: Grammar | None = None  # None: recognised but not outlined (yet)
    dialects: tuple[tuple[str, Grammar], ...] = ()  # extension -> grammar override (TSX)
    interpreters: tuple[str, ...] = ()  # shebang interpreter names, without version suffix
    shares_query_with: str | None = None  # id of the language whose query file it uses

    @property
    def query(self) -> str:
        """Name of its query file, without the extension."""
        return self.shares_query_with or self.id

    def grammar_for(self, path: str | PurePath) -> Grammar | None:
        suffix = PurePath(path).suffix.lower()
        return next((g for ext, g in self.dialects if ext == suffix), self.grammar)


_TS = Grammar("tree_sitter_typescript", "language_typescript")
_TSX = Grammar("tree_sitter_typescript", "language_tsx")

LANGUAGES: tuple[Language, ...] = (
    # Tier 1: grammar wheel installed with the package (ADR-0002).
    Language(
        "typescript",
        (".ts", ".tsx", ".mts", ".cts"),
        _TS,
        dialects=((".tsx", _TSX),),
        interpreters=("ts-node", "tsx", "deno"),
    ),
    Language(
        "javascript",
        (".js", ".jsx", ".mjs", ".cjs"),
        _TSX,  # a superset of JavaScript, JSX included (ADR-0006)
        interpreters=("node", "nodejs"),
        shares_query_with="typescript",
    ),
    Language(
        "python",
        (".py", ".pyi"),
        Grammar("tree_sitter_python"),
        interpreters=("python", "pypy"),
    ),
    Language("go", (".go",), Grammar("tree_sitter_go")),
    Language("java", (".java",), Grammar("tree_sitter_java")),
    Language("rust", (".rs",), Grammar("tree_sitter_rust")),
    Language("csharp", (".cs",), Grammar("tree_sitter_c_sharp")),
    # Recognised, no grammar yet: counted as unsupported.
    Language("dart", (".dart",)),  # grammar packaging still open (ADR-0002)
    Language("c", (".c", ".h")),
    Language("cpp", (".cc", ".cpp", ".cxx", ".c++", ".hh", ".hpp", ".hxx", ".h++")),
    Language("kotlin", (".kt", ".kts")),
    Language("swift", (".swift",)),
    Language("ruby", (".rb",), interpreters=("ruby",)),
    Language("php", (".php",), interpreters=("php",)),
    Language("scala", (".scala", ".sc")),
    Language("elixir", (".ex", ".exs"), interpreters=("elixir",)),
    Language("erlang", (".erl", ".hrl"), interpreters=("escript",)),
    Language("haskell", (".hs",)),
    Language("clojure", (".clj", ".cljs", ".cljc")),
    Language("lua", (".lua",), interpreters=("lua",)),
    Language("perl", (".pl", ".pm"), interpreters=("perl",)),
    Language("r", (".r",), interpreters=("rscript",)),
    Language("shell", (".sh", ".bash", ".zsh"), interpreters=("sh", "bash", "zsh", "dash", "ksh")),
    Language("vue", (".vue",)),
    Language("svelte", (".svelte",)),
    Language("zig", (".zig",)),
)

_BY_ID = {lang.id: lang for lang in LANGUAGES}
_BY_EXTENSION = {ext: lang for lang in LANGUAGES for ext in lang.extensions}
_BY_INTERPRETER = {name: lang for lang in LANGUAGES for name in lang.interpreters}
_VERSION_SUFFIX = re.compile(r"[\d.]+$")  # python3.12 -> python


def get(language_id: str) -> Language:
    return _BY_ID[language_id]


def by_extension(path: str | PurePath) -> Language | None:
    """Language of *path* from its extension, or ``None``."""
    return _BY_EXTENSION.get(PurePath(path).suffix.lower())


def by_shebang(first_line: bytes) -> Language | None:
    """Language named by a ``#!`` line (``#!/usr/bin/env -S python3 -u``), or ``None``."""
    if not first_line.startswith(b"#!"):
        return None
    words = first_line[2:].decode("utf-8", "replace").split()
    if words and PurePath(words[0]).name == "env":
        # env's own options and VAR=value assignments come before the program.
        words = [w for w in words[1:] if not w.startswith("-") and "=" not in w]
    if not words:
        return None
    program = _VERSION_SUFFIX.sub("", PurePath(words[0]).name.lower())
    return _BY_INTERPRETER.get(program)
