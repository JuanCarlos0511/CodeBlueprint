# CodeBlueprint

Context engineering tool for AI coding agents: it extracts a compact outline of a repository (packages, files, and symbols with signatures and line ranges) so agents don't have to read every file. HTTP routes are planned. v1 is a regex-based engine, now kept in `src/codeblueprint/legacy/` only as the benchmark baseline. v2 replaces it with a tree-sitter engine and an MCP server.

**The plan, the v1 diagnosis and every agreed decision live in `docs/PLAN_V2.md`. Read it before starting any task.**

## Current state

- v2 lives on `main` since F1.4; v1 is kept under the tag `legacy-v1`. Branches start from `main`, one PR per step. The order of work is at the top of section 6 of the plan.
- Setup: `uv sync`. Run: `uv run codeblueprint scan <project> [--format json] [-o FILE]` (v2 engine; TypeScript, JavaScript and Python so far). MCP server over stdio: `uv run codeblueprint mcp [ROOT]`; its contract is `docs/mcp-tools.md`.
- Checks: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run pyright`. CI runs the same four on every PR (`.github/workflows/ci.yml`).
- Golden fixtures and their format: `tests/fixtures/README.md`. Accuracy against independent parsers and v1 baseline: `benchmarks/README.md`.
- Don't edit `src/codeblueprint/legacy/`: it is the frozen "before" of the benchmark and gets deleted after the evaluation.

## Decisions already made (don't reopen them without asking)

- Engine: tree-sitter with the **official per-language grammar wheels** from PyPI (`tree-sitter-typescript`, `tree-sitter-python`, ...). Do not use `tree-sitter-language-pack` 2.x, which downloads grammars at runtime.
- Language is detected **per file**; frameworks are detected **per package** (nearest manifest) and are additive.
- Adding a language means a grammar dependency + `queries/<lang>.scm` + golden fixtures, not a new Python class.
- Package name `codeblueprint` with a `src/` layout; a single CLI `codeblueprint` with `scan` and `mcp` subcommands. MIT license. README in English.
- The MCP server is read-only: no network, no executing repo code, never reads outside the allowed root.
- MVP order: TypeScript/TSX/JavaScript and Python first, then Go, Java, Rust, C#, Dart.

## How we work

- Contract first: write the data model or tool schema (input/output) before implementing it.
- Every behavior change comes with golden-fixture tests. A language is "tier 1" only when its fixture suite passes.
- Small commits and one PR per phase step. Don't commit, push or publish without the owner's OK.
- Record important decisions as short ADRs in `docs/adr/`.
- Talk to the owner in Spanish. Code, comments, commit messages and public docs (README, ADRs, CONTRIBUTING) are in English. `docs/PLAN_V2.md` is an internal working plan and stays in Spanish.
