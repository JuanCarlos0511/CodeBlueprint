"""The text format, against its specification in docs/output-format.md."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path

from benchmarks.goldens import FIXTURES_DIR
from codeblueprint.models import FileOutline, Framework, Kind, Outline, Package, Symbol
from codeblueprint.render import to_json, to_text
from codeblueprint.scan import scan

SPEC = Path(__file__).resolve().parent.parent / "docs" / "output-format.md"


def symbol(
    kind: Kind, name: str, container: str | None, line: int, end: int, signature: str = ""
) -> Symbol:
    return Symbol(kind, name, signature or f"{name}()", container, "a", line, end)


def lines(*symbols: Symbol) -> list[str]:
    """What one file with these symbols looks like, without the headings."""
    file = FileOutline("a", "go", ".", symbols)
    text = to_text(Outline("repo", (Package(".", (), languages=("go",)),), (file,)))
    return text.splitlines()[4:]


def test_the_example_in_the_specification_is_real_output() -> None:
    documented = re.search(r"```text\n(.*?)```", SPEC.read_text(encoding="utf-8"), re.DOTALL)
    assert documented
    outline = scan(FIXTURES_DIR / "projects" / "monorepo")
    assert to_text(replace(outline, root="acme")) == documented[1]


def test_the_example_in_the_readme_is_an_excerpt_of_real_output() -> None:
    readme = SPEC.parent.parent / "README.md"
    example = re.search(r"```text\n(.*?)```", readme.read_text(encoding="utf-8"), re.DOTALL)
    assert example
    outline = scan(FIXTURES_DIR / "projects" / "monorepo")
    assert set(example[1].splitlines()) <= set(to_text(replace(outline, root="acme")).splitlines())


def test_members_go_under_their_container_wherever_they_are_written() -> None:
    """A Go method is declared after its type, and other functions may come in between."""
    assert lines(
        symbol("class", "Server", None, 1, 3, "type Server struct"),
        symbol("field", "addr", "Server", 2, 2, "addr string"),
        symbol("function", "NewServer", None, 5, 7),
        symbol("method", "Start", "Server", 9, 12, "Start(addr string) error"),
    ) == [
        "  type Server struct :1-3",
        "    addr string :2",
        "    Start(addr string) error :9-12",
        "  fn NewServer() :5-7",
    ]


def test_members_of_a_container_declared_elsewhere_are_qualified() -> None:
    assert lines(
        symbol("method", "Stop", "Server", 1, 2, "Stop() error"),
        symbol("interface", "Options", "Format", 4, 6, "interface Options"),
        symbol("field", "locale", "Format.Options", 5, 5, "locale: string"),
        symbol("constant", "cache", "Format", 8, 8, "cache = new Map()"),
    ) == [
        "  Server.Stop() error :1-2",
        "  interface Format.Options :4-6",
        "    locale: string :5",
        "  const Format.cache = new Map() :8",
    ]


def test_members_of_a_type_declared_twice_go_under_their_own_declaration() -> None:
    """Merged TypeScript interfaces, or a Python class defined in both branches of an if."""
    assert lines(
        symbol("interface", "A", None, 1, 3, "interface A"),
        symbol("field", "x", "A", 2, 2, "x: number"),
        symbol("interface", "A", None, 5, 7, "interface A"),
        symbol("field", "y", "A", 6, 6, "y: number"),
    ) == ["  interface A :1-3", "    x: number :2", "  interface A :5-7", "    y: number :6"]


def test_nesting_deeper_than_the_recursion_limit() -> None:
    depth, path, nested = 3000, None, []
    for line in range(1, depth + 1):
        nested.append(symbol("class", "C", path, line, depth, "class C"))
        path = f"{path}.C" if path else "C"
    assert len(lines(*nested)) == depth


def test_headings_say_what_is_missing() -> None:
    outline = Outline(
        root="repo",
        packages=(
            Package(".", ("package.json",)),  # no source code: not shown
            Package("app", ("pubspec.yaml",), (Framework("Flutter", None),), (), {"dart": 9}),
            Package("app/android", ("build.gradle.kts",), unsupported={"java": 1, "kotlin": 2}),
            Package(
                "web",
                ("package.json",),
                (Framework("Next.js", "15.1"), Framework("React", "19.0")),
                ("javascript", "typescript"),
            ),
        ),
        files=(FileOutline("web/page.tsx", "typescript", "web", (), partial=True),),
        unsupported={"java": 1, "kotlin": 2, "dart": 9},
        skipped={"generated": 3},
    )
    assert to_text(outline) == (
        "# repo · 1 file · typescript 1 · not outlined: dart 9, kotlin 2, java 1"
        " · skipped: generated 3\n"
        "\n"
        "## app (Flutter) · not outlined: dart 9\n"
        "\n"
        "## app/android · not outlined: kotlin 2, java 1\n"
        "\n"
        "## web (javascript, typescript · Next.js 15.1, React 19.0)\n"
        "web/page.tsx (partial: syntax errors)\n"
    )


def test_json_keeps_text_readable() -> None:
    file = FileOutline("año.py", "python", ".", ())
    text = to_json(Outline("repo", (), (file,)))
    assert '"año.py"' in text
    assert json.loads(text)["generator"].startswith("codeblueprint ")
