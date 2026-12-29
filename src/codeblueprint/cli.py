"""Command-line interface: ``codeblueprint <command>``."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from codeblueprint import __version__
from codeblueprint.render import to_json, to_text
from codeblueprint.scan import scan

_RENDERERS = {"text": to_text, "json": to_json}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="codeblueprint",
        description="Extract a compact outline of a repository for AI coding agents.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    command = commands.add_parser(
        "scan",
        help="outline a repository",
        description="Outline a repository: its packages, files and symbols with signatures "
        "and line ranges. The repository is only read, never executed.",
    )
    command.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    command.add_argument(
        "--format",
        choices=tuple(_RENDERERS),
        default="text",
        help="text for language models (default), or json for programs",
    )
    command.add_argument(
        "-o", "--output", metavar="FILE", type=Path, help="write to FILE instead of stdout"
    )

    command = commands.add_parser(
        "mcp",
        help="serve outlines to coding agents over MCP",
        description="MCP server for coding agents, over standard input and output. It is "
        "started by the agent, not by hand. The repository is only read, never executed.",
    )
    command.add_argument(
        "root", nargs="?", default=".", help="the only directory it can read (default: .)"
    )
    return parser


def _cmd_scan(args: argparse.Namespace) -> int:
    try:
        outline = scan(args.path)
    except (FileNotFoundError, NotADirectoryError):
        print(f"codeblueprint: not a directory: {args.path}", file=sys.stderr)
        return 2
    # Always UTF-8, whatever the locale. File names that are not valid text are escaped.
    data = _RENDERERS[args.format](outline).encode("utf-8", "backslashreplace")
    if args.output:
        args.output.write_bytes(data)
    else:
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
    return 0


def _cmd_mcp(args: argparse.Namespace) -> int:
    root = Path(args.root).absolute()
    if not root.is_dir():
        print(f"codeblueprint: not a directory: {args.root}", file=sys.stderr)
        return 2
    # Imported here: the SDK takes longer to load than a whole scan.
    from codeblueprint.server import create_server

    create_server(root).run("stdio")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "scan":
            return _cmd_scan(args)
        if args.command == "mcp":
            return _cmd_mcp(args)
    except BrokenPipeError:  # the reader closed the pipe early, as "| head" does
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 1
    raise AssertionError(f"unhandled command: {args.command}")  # argparse enforces choices


if __name__ == "__main__":
    sys.exit(main())
