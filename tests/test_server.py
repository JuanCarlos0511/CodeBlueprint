"""The MCP server, seen by a client: docs/mcp-tools.md."""

from __future__ import annotations

import re
import sys
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import anyio
import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from benchmarks.goldens import FIXTURES_DIR
from codeblueprint import tools
from codeblueprint.cli import main
from codeblueprint.models import KINDS
from codeblueprint.server import create_server

MONOREPO = FIXTURES_DIR / "projects" / "monorepo"
CONTRACT = Path(__file__).resolve().parent.parent / "docs" / "mcp-tools.md"


def ask(server: Any, conversation: Callable[[Client], Awaitable[Any]]) -> Any:
    async def run() -> Any:
        with anyio.fail_after(30):
            async with Client(server) as client:
                return await conversation(client)

    return anyio.run(run)


def call(name: str, root: Path = MONOREPO, **arguments: Any) -> Any:
    return ask(create_server(root), lambda client: client.call_tool(name, arguments))


def listed() -> dict[str, Any]:
    result = ask(create_server(MONOREPO), lambda client: client.list_tools())
    return {tool.name: tool for tool in result.tools}


def test_the_tools_and_their_descriptions_are_those_of_the_contract() -> None:
    documented = {
        name: " ".join(text.replace("\n> ", " ").split())
        for name, text in re.findall(
            r"^## `(\w+)`\n\n> (.*?)\n\n", CONTRACT.read_text(encoding="utf-8"), re.M | re.S
        )
    }
    assert {n: " ".join(t.description.split()) for n, t in listed().items()} == documented


def test_the_tools_are_declared_as_read_only_and_text_only() -> None:
    for tool in listed().values():
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.open_world_hint is False
        assert tool.output_schema is None


def test_the_arguments_and_their_limits() -> None:
    schemas = {name: tool.input_schema for name, tool in listed().items()}
    assert schemas["get_overview"]["properties"] == {}

    outline = schemas["get_outline"]
    assert outline["required"] == ["target"]
    limits = outline["properties"]["max_tokens"]
    assert (limits["minimum"], limits["maximum"], limits["default"]) == (500, 20_000, 4000)

    search = schemas["find_symbol"]
    assert search["required"] == ["query"]
    limits = search["properties"]["limit"]
    assert (limits["minimum"], limits["maximum"], limits["default"]) == (1, 100, 20)
    [kinds, _] = search["properties"]["kind"]["anyOf"]
    assert kinds["enum"] == list(KINDS)


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("get_overview", {}),
        ("get_outline", {"target": "apps/api", "max_tokens": 500}),
        ("find_symbol", {"query": "progress", "kind": "function", "limit": 1}),
    ],
)
def test_an_answer_is_the_text_of_the_function_once(name: str, arguments: dict[str, Any]) -> None:
    result = call(name, **arguments)
    assert not result.is_error
    assert [block.text for block in result.content] == [getattr(tools, name)(MONOREPO, **arguments)]
    assert result.structured_content is None


def test_max_tokens_reaches_the_function() -> None:
    source = Path(tools.__file__).parent
    result = call("get_outline", root=source, target=".", max_tokens=500)
    assert result.content[0].text == tools.get_outline(source, ".", 500)
    assert result.content[0].text != tools.get_outline(source, ".")


@pytest.mark.parametrize(
    ("name", "arguments", "message"),
    [
        ("get_outline", {"target": "../secrets"}, "Call get_overview to see the valid targets."),
        ("get_outline", {"target": ".", "max_tokens": 10}, "greater than or equal to 500"),
        ("get_outline", {}, "target"),
        ("find_symbol", {"query": "."}, "The query is empty."),
        ("find_symbol", {"query": "a", "kind": "struct"}, "'class'"),
    ],
)
def test_an_error_tells_the_model_what_to_do(
    name: str, arguments: dict[str, Any], message: str
) -> None:
    result = call(name, **arguments)
    assert result.is_error
    assert message in result.content[0].text


def test_an_unexpected_failure_does_not_show_its_details(tmp_path: Path) -> None:
    result = call("get_overview", root=tmp_path / "deleted")
    assert result.is_error
    assert "deleted" not in result.content[0].text


@pytest.mark.parametrize("arguments", [[], [str(MONOREPO)]])
def test_the_command_serves_the_current_directory_or_the_given_one(
    arguments: list[str], tmp_path: Path
) -> None:
    """The real program, in another process: what an agent starts."""
    command = StdioServerParameters(
        command=sys.executable,
        args=["-m", "codeblueprint", "mcp", *arguments],
        cwd=tmp_path if arguments else MONOREPO,
    )

    async def conversation(client: Client) -> list[Any]:
        overview = await client.call_tool("get_overview", {})
        return [overview, await client.call_tool("find_symbol", {"query": "getProgress"})]

    overview, search = ask(command, conversation)
    assert overview.content[0].text == tools.get_overview(MONOREPO)
    assert "apps/api/src/server.ts:22-27" in search.content[0].text


def test_the_command_needs_a_directory(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["mcp", str(tmp_path / "missing")]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "not a directory" in captured.err
