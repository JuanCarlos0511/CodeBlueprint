"""The MCP server: offers the functions of ``tools.py`` to agents.

Only the connection lives here: names, descriptions, limits of the arguments and errors.
The descriptions are what a model reads to choose a tool, so they are part of the contract
(``docs/mcp-tools.md``).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError as VisibleError
from mcp.types import ToolAnnotations
from pydantic import Field

from codeblueprint import __version__, tools
from codeblueprint.models import Kind

INSTRUCTIONS = (
    "Outlines of the code of this repository: packages, files and declarations with "
    "signatures and line ranges. Use it to find where something is before reading files."
)


def create_server(root: Path) -> MCPServer:
    """A server for the repository at *root*, which no request can change."""
    # Logs go to stderr. A line for every request would only be noise there.
    server = MCPServer(
        "codeblueprint", version=__version__, instructions=INSTRUCTIONS, log_level="WARNING"
    )
    # Without structured output: the same text would be sent twice.
    tool = server.tool(
        annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
        structured_output=False,
    )

    @tool
    def get_overview() -> str:
        """Start here. Lists the packages of the repository with their languages and frameworks,
        and an index of its parts with the approximate tokens of each one. Pass a part to
        get_outline to see its symbols."""
        return _answer(lambda: tools.get_overview(root))

    @tool
    def get_outline(
        target: Annotated[
            str,
            Field(
                description="A folder (apps/api), a file (apps/api/src/server.ts), or the files "
                'directly inside a folder (apps/api/*). "." is the whole repository.'
            ),
        ],
        max_tokens: Annotated[
            int, Field(ge=500, le=20_000, description="Limit of the answer.")
        ] = tools.MAX_TOKENS,
    ) -> str:
        """Shows the classes, functions, methods, types and exported constants of a folder or
        file, with signatures and line ranges, without reading the code. If the folder is too
        large, returns an index of smaller parts to ask for instead."""
        return _answer(lambda: tools.get_outline(root, target, max_tokens))

    @tool
    def find_symbol(
        query: Annotated[
            str,
            Field(description="A name (getProgress, UsersService.findAll) or words of it."),
        ],
        kind: Annotated[Kind | None, Field(description="Only symbols of this kind.")] = None,
        limit: Annotated[int, Field(ge=1, le=100, description="Most symbols to return.")] = 20,
    ) -> str:
        """Finds where a class, function, method, field, type or constant is declared, by full or
        partial name, with its signature and line range. Finds declarations, not uses."""
        return _answer(lambda: tools.find_symbol(root, query, kind, limit))

    return server


def _answer(call: Callable[[], str]) -> str:
    """The SDK only shows the model the text of its own error. It hides any other, because it
    could say something about the computer."""
    try:
        return call()
    except tools.ToolError as error:
        raise VisibleError(str(error)) from error
