# CodeBlueprint

Compact repository outlines for AI coding agents: every package, file and symbol, with signatures and exact line ranges.

> **Status: pre-alpha.** `codeblueprint scan` already outlines TypeScript,
> JavaScript and Python repositories, and `codeblueprint mcp` serves those outlines to
> coding agents. The first release on PyPI is still to come. Features below are marked **available** or **planned**; see the
> [Roadmap](#roadmap). The original version, based on regular expressions (v1), is
> kept under the tag
> [`legacy-v1`](https://github.com/JuanCarlos0511/CodeBlueprint/tree/legacy-v1).

## Table of contents

- [Why](#why)
- [What the output looks like](#what-the-output-looks-like)
- [Quick start](#quick-start)
- [Security model](#security-model)
- [Supported languages and frameworks](#supported-languages-and-frameworks)
- [How it works](#how-it-works)
- [Benchmarks](#benchmarks)
- [Roadmap](#roadmap)
- [How this project is built](#how-this-project-is-built)
- [Contributing](#contributing)
- [License](#license)

## Why

To answer "where is X handled?", a coding agent either reads files until it finds
out, which spends context on code it does not need, or works from a map of the
repository. CodeBlueprint produces that map: every package, every file and every
class, function, method, field and exported constant, with its signature and the
exact lines it spans, so the agent can open only the part it needs.

v2 exists because the v1 map was unreliable. On the hand-labelled
[golden fixtures](tests/fixtures/README.md), v1 finds 63% of functions and
methods and reports control flow such as `if` as functions. In multi-language
repositories it picks one parser for the whole tree, so TypeScript, TSX and
monorepos go unread (see [Benchmarks](#benchmarks)).

## What the output looks like

Text is the default because it costs about 4x fewer tokens than indented JSON
([ADR-0003](docs/adr/0003-text-output-for-agents.md)); JSON is available for
integrations. An excerpt of a real scan of a
[small monorepo](tests/fixtures/projects/monorepo):

```text
# acme · 5 files · typescript 3, javascript 1, python 1 · not outlined: dart 1

## apps/api (typescript · Fastify 4.28.1)
apps/api/src/server.ts
  interface ProgressParams :5-7
    professorId: string :6
  fn buildServer(): FastifyInstance :9-13
  fn registerSyncRoutes(app: FastifyInstance): void :15-20

## apps/mobile (Flutter) · not outlined: dart 1

## packages/shared (typescript)
packages/shared/src/format.ts
  fn formatDate(date: Date, locale = 'es-MX'): string :2-4
  const currency = new Intl.NumberFormat(...) :8

## services/worker (python)
services/worker/worker.py
  class Job :6-11
    __init__(self, name: str) -> None :7-8
    run(self) -> bool :10-11
```

Each symbol ends with the lines it spans, so an agent can read exactly that
part. A constant shows its type or the call that creates it, never its value,
which could be a password ([ADR-0009](docs/adr/0009-exported-constants.md)). What
has no outline is counted instead of left out in silence. Full specification:
[docs/output-format.md](docs/output-format.md).

## Quick start

Requirements: Python 3.11 or newer and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/JuanCarlos0511/CodeBlueprint.git
cd CodeBlueprint
uv sync
uv run codeblueprint scan path/to/your/project                  # text to stdout
uv run codeblueprint scan path/to/your/project -o outline.txt   # or to a file
uv run codeblueprint scan path/to/your/project --format json
```

### MCP server

It gives an agent three tools: `get_overview`, an index of the repository with the cost
of each part; `get_outline`, the symbols of one part; and `find_symbol`
([contract](docs/mcp-tools.md)). To add it to Claude Code, run this inside your project,
with the path of your clone:

```bash
claude mcp add codeblueprint -- uv run --project /path/to/CodeBlueprint codeblueprint mcp
```

Use `--project` and not `--directory`, which would serve CodeBlueprint itself: the server
reads the directory where it starts.

Planned for the first release (0.1.0): install with `uvx codeblueprint`, and setup guides
for Claude Code, Codex and Gemini CLI.

## Security model

CodeBlueprint is meant to be pointed at any repository, including untrusted
ones. These are design guarantees for v2; each one gets a test before the first
release.

| Guarantee | How |
|---|---|
| **Never runs repository code** | Files are parsed, never imported, built or executed. When git lists files, repository-configured hooks such as `core.fsmonitor` are disabled (a plain `git ls-files` runs them). |
| **No network access** | Grammars ship as pinned wheels installed with the package; nothing is downloaded at run time ([ADR-0002](docs/adr/0002-official-grammar-wheels.md)). |
| **Read-only** | The scanned tree is never written to. `scan -o` writes only the file you name. |
| **Stays inside the root** | The MCP server serves one directory, fixed when it starts. A requested path is only compared with the files found there and never opened, and symbolic links are not followed ([ADR-0010](docs/adr/0010-index-and-parts.md)). |

The benchmark tooling in `benchmarks/` is development-only: it clones public
repositories, downloads tokenizer data and uses Node.js, and it is not part of the
installed package.

## Supported languages and frameworks

| Language | Extensions | Status |
|---|---|---|
| TypeScript, TSX | `.ts` `.tsx` `.mts` `.cts` | Tier 1 · available |
| JavaScript, JSX | `.js` `.jsx` `.mjs` `.cjs` | Tier 1 · available |
| Python | `.py` `.pyi` | Tier 1 · available |
| Go, Java, Rust, C# | `.go` `.java` `.rs` `.cs` | Tier 1 · planned |
| Dart | `.dart` | Tier 1 · planned (grammar packaging still open) |
| Other languages with a tree-sitter grammar | | Tier 2 · planned: names, kinds and lines from the grammar's own `tags.scm` |

**Tier 1** means signatures, containers, fields and line ranges, verified by a
golden fixture suite. Files in languages without an outline are counted in the
output, so nothing disappears silently.

**Frameworks (available):** each package shows the frameworks its manifests
declare, with their versions: Next.js, Nuxt, Expo, React Native, React, Vue,
Angular, Astro, NestJS, Fastify, Express, Hono, Koa, FastAPI, Django, Flask, Gin,
Echo, Fiber, Chi, Actix Web, Axum, Rocket, Spring Boot and Flutter
([ADR-0008](docs/adr/0008-packages-from-manifests.md)).

**Routes and components (planned):** Express, Fastify, NestJS, Next.js App
Router, FastAPI, React and Flutter first; then Spring, Gin, Django and Actix.

## How it works

1. **Discovery:** lists files with `git ls-files` (respecting `.gitignore`) or
   a pruned directory walk, and decides the language of each file by its
   extension or shebang. Vendored, generated, binary and oversized files are
   counted and skipped.
2. **Language packs:** each language is a tree-sitter grammar plus a query file
   (`queries/<language>.scm`), not a Python class. Adding a language means adding
   a dependency, a query and golden fixtures.
3. **Packages:** each file belongs to the closest directory with a manifest
   (`package.json`, `pyproject.toml`, `go.mod`...), which also says what
   frameworks it uses. A monorepo is outlined package by package.
4. **Output:** one data model ([`models.py`](src/codeblueprint/models.py)),
   rendered as text or JSON.
5. **MCP server:** the same outlines in parts, over standard input and output. An agent
   sees an index first and asks for the parts it needs.

Planned: framework enrichers that add routes and components to the symbols.

Design decisions and their alternatives are recorded as ADRs in [docs/adr](docs/adr).

## Benchmarks

Numbers come from [`benchmarks/`](benchmarks/README.md), which explains how to
reproduce them.

**Accuracy of the new engine.** Compared symbol by symbol with independent parsers
(`ast` for Python, the TypeScript compiler for TypeScript and JavaScript), it finds
the same 1,611 symbols in the four public repositories below that use those
languages, with the same signatures and lines, and no others.

**v1 baseline** (the engine being replaced), on the golden fixtures:

| Symbols | Precision | Recall, functions and methods | Recall, all symbols | Exact line |
|--:|--:|--:|--:|--:|
| 185 | 80% | 63% | 38% | 71% |

And on public repositories, pinned by commit:

| Repository | Stack | Source files v1 outlines |
|---|---|--:|
| fastapi/full-stack-fastapi-template | FastAPI + React/TS | 31 of 152 (no TypeScript) |
| lujakob/nestjs-realworld-example-app | NestJS | 20 of 36 |
| gothinkster/node-express-realworld-example-app | Express/TS | 0 of 39 |
| spring-projects/spring-petclinic | Spring Boot | 43 of 50 |
| gothinkster/golang-gin-realworld-example-app | Gin | 18 of 21 |
| shadcn-ui/taxonomy | Next.js | 0 of 131 |

The full comparison of v1 and v2, with token counts, comes with the evaluation, before
the first release. Tables of v1:
[benchmarks/results/v1_baseline.md](benchmarks/results/v1_baseline.md).

## Roadmap

| Step | Scope | Status |
|---|---|---|
| Engine | tree-sitter engine for TypeScript, JavaScript and Python, packages, text and JSON | Done |
| Continuous integration | Tests, style and types are checked on every pull request | Done |
| Constants | Exported constants as symbols, without their values | Done |
| MCP server | `get_overview`, `get_outline` and `find_symbol` for coding agents | Done; to be tried in each agent |
| Evaluation | The same questions with and without the server: right answers, tokens, tool calls | Next |
| Release 0.1.0 | PyPI and setup guides for Claude Code, Codex and Gemini CLI | Planned |
| Later | Go, Java, Rust, C# and Dart; HTTP routes and components | Planned |

## How this project is built

CodeBlueprint is developed with an AI coding agent (Claude Code) under explicit
rules, and the evidence lives in the repository: the working rules in
[CLAUDE.md](CLAUDE.md), contracts written before code
([output format](docs/output-format.md), [MCP tools](docs/mcp-tools.md), [fixtures](tests/fixtures/README.md)),
decisions recorded as [ADRs](docs/adr), and one small pull request per step.

## Contributing

Issues and pull requests are welcome. For questions, open an issue.

```bash
uv sync                      # environment with dev tools
uv run pytest                # tests, including the golden fixtures
uv run ruff check            # lint
uv run ruff format --check   # formatting
uv run pyright               # types
```

The same four checks run on every pull request.

Every behaviour change comes with golden-fixture tests. The fixture format, and
what counts as a symbol in each language, are in
[tests/fixtures/README.md](tests/fixtures/README.md).

## License

[MIT](LICENSE) © 2026 JuanCarlos0511
