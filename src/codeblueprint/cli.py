"""Command-line interface: ``codeblueprint <command>``.

Until the tree-sitter engine lands (phase F1), ``scan`` runs the v1 regex
engine from :mod:`codeblueprint.legacy` and prints its JSON skeleton.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from codeblueprint import __version__


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="codeblueprint",
        description="Extract a compact outline of a repository for AI coding agents.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    scan = commands.add_parser(
        "scan",
        help="outline a repository (v1 regex engine, JSON output)",
        description="Outline a repository. Uses the v1 regex engine until phase F1.",
    )
    scan.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    scan.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        help="write the JSON to FILE instead of stdout",
    )
    scan.add_argument("-v", "--verbose", action="store_true", help="log progress to stderr")
    return parser


def _cmd_scan(args: argparse.Namespace) -> int:
    from codeblueprint.legacy.main import scan_project

    try:
        skeleton = scan_project(args.path)
    except NotADirectoryError:
        print(f"codeblueprint: not a directory: {args.path}", file=sys.stderr)
        return 2

    text = json.dumps(skeleton.to_dict(), indent=2, ensure_ascii=False) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if getattr(args, "verbose", False) else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )
    if args.command == "scan":
        return _cmd_scan(args)
    raise AssertionError(f"unhandled command: {args.command}")  # argparse enforces choices


if __name__ == "__main__":
    sys.exit(main())
