"""The data model is the public contract: keep it in sync with its documentation."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import get_args

from codeblueprint.models import (
    KINDS,
    SCHEMA_VERSION,
    FileOutline,
    Framework,
    Kind,
    Outline,
    Package,
    Symbol,
)

DOC = Path(__file__).resolve().parent.parent / "docs" / "output-format.md"


def _sample() -> Outline:
    symbol = Symbol("function", "f", "f(): void", None, "src/a.ts", 3, 5)
    return Outline(
        root="repo",
        packages=(
            Package(
                ".", ("package.json",), (Framework("Fastify", "4.28.1"),), ("typescript",), {"c": 1}
            ),
        ),
        files=(FileOutline("src/a.ts", "typescript", ".", (symbol,)),),
        unsupported={"dart": 2},
        skipped={"too_large": 1},
    )


def _documented_json() -> dict:
    block = re.search(r"```json\n(.*?)\n```", DOC.read_text(encoding="utf-8"), re.S)
    assert block, "docs/output-format.md has no JSON example"
    return json.loads(block.group(1))


def test_kind_literal_and_tuple_agree() -> None:
    assert get_args(Kind) == KINDS


def test_json_matches_the_documented_example() -> None:
    ours = _sample().to_dict(generator="codeblueprint test")
    doc = _documented_json()
    assert ours.keys() == doc.keys()
    assert ours["packages"][0].keys() == doc["packages"][0].keys()
    assert ours["packages"][0]["frameworks"][0].keys() == doc["packages"][1]["frameworks"][0].keys()
    assert ours["files"][0].keys() == doc["files"][0].keys()
    assert ours["files"][0]["symbols"][0].keys() == doc["files"][0]["symbols"][0].keys()
    assert doc["schema_version"] == SCHEMA_VERSION
    assert {s["kind"] for s in doc["files"][0]["symbols"]} <= set(KINDS)


def test_symbol_json_omits_the_file_path() -> None:
    [file] = _sample().to_dict(generator="x")["files"]
    assert "file" not in file["symbols"][0]
    assert file["path"] == "src/a.ts"
