from __future__ import annotations

import importlib
from collections import Counter

import pytest
import tree_sitter

from benchmarks.goldens import iter_fixtures
from codeblueprint import languages
from codeblueprint.languages import LANGUAGES, by_extension, by_shebang


def test_ids_and_extensions_are_unique_and_lower_case() -> None:
    ids = Counter(lang.id for lang in LANGUAGES)
    extensions = Counter(ext for lang in LANGUAGES for ext in lang.extensions)
    assert [i for i, n in ids.items() if n > 1] == []
    assert [e for e, n in extensions.items() if n > 1] == []
    assert all(e.startswith(".") and e == e.lower() for e in extensions)
    for lang in LANGUAGES:
        assert {ext for ext, _ in lang.dialects} <= set(lang.extensions), lang.id


GRAMMARS = sorted(
    {
        (g.module, g.function)
        for lang in LANGUAGES
        for g in (lang.grammar, *(grammar for _, grammar in lang.dialects))
        if g
    }
)


@pytest.mark.parametrize(("module", "function"), GRAMMARS, ids=[f"{m}.{f}" for m, f in GRAMMARS])
def test_every_registered_grammar_loads(module: str, function: str) -> None:
    pointer = getattr(importlib.import_module(module), function)()
    assert tree_sitter.Language(pointer).abi_version > 0


def test_languages_share_queries_only_with_the_same_grammar_package() -> None:
    for lang in LANGUAGES:
        owner = languages.get(lang.query)
        if owner is not lang:
            assert lang.grammar and owner.grammar, lang.id
            assert lang.grammar.module == owner.grammar.module, lang.id


def test_every_fixture_language_has_a_grammar() -> None:
    used = {f.language for fx in iter_fixtures() for f in fx.files.values()}
    assert all(languages.get(lang).grammar for lang in used), used


@pytest.mark.parametrize(
    ("path", "language", "grammar"),
    [
        ("src/app.ts", "typescript", "language_typescript"),
        ("src/App.tsx", "typescript", "language_tsx"),
        ("types/index.d.ts", "typescript", "language_typescript"),
        ("web/main.jsx", "javascript", "language_tsx"),
        ("pkg/STUB.PYI", "python", "language"),
        ("lib/main.dart", "dart", None),
        ("README.md", None, None),
        ("Makefile", None, None),
    ],
)
def test_by_extension(path: str, language: str | None, grammar: str | None) -> None:
    found = by_extension(path)
    assert (found.id if found else None) == language
    if found:
        g = found.grammar_for(path)
        assert (g.function if g else None) == grammar


@pytest.mark.parametrize(
    ("line", "language"),
    [
        (b"#!/usr/bin/env python3", "python"),
        (b"#!/usr/bin/python3.12 -u", "python"),
        (b"#!/usr/bin/env -S node --experimental-strip-types", "javascript"),
        (b"#!/usr/bin/env FOO=1 ruby", "ruby"),
        (b"#!/bin/bash", "shell"),
        (b"#!/usr/bin/env some-unknown-tool", None),
        (b"#!", None),
        (b"print('no shebang')", None),
    ],
)
def test_by_shebang(line: bytes, language: str | None) -> None:
    found = by_shebang(line)
    assert (found.id if found else None) == language
