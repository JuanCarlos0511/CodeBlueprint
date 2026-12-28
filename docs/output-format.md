# Output format

`codeblueprint scan` produces an **outline**: the packages of a repository, and
for each source file its symbols with signatures and line ranges. It has two
serialised forms with the same content:

- **Text** (default): written for language models; about 4x fewer tokens than
  indented JSON on the golden fixtures (ADR-0003).
- **JSON** (`--format json`): for integrations; stable, versioned schema.

The data model is `src/codeblueprint/models.py`; what counts as a symbol and how
signatures are written is defined in `tests/fixtures/README.md`.

## JSON

```json
{
  "schema_version": 1,
  "generator": "codeblueprint 0.1.0",
  "root": "acme",
  "packages": [
    {"path": ".", "manifests": ["package.json"], "languages": ["javascript"],
     "frameworks": [], "unsupported": {}},
    {"path": "apps/api", "manifests": ["package.json"], "languages": ["typescript"],
     "frameworks": [{"name": "Fastify", "version": "4.28.1"}], "unsupported": {}},
    {"path": "apps/mobile", "manifests": ["pubspec.yaml"], "languages": [],
     "frameworks": [{"name": "Flutter", "version": null}], "unsupported": {"dart": 1}}
  ],
  "files": [
    {
      "path": "apps/api/src/server.ts",
      "language": "typescript",
      "package": "apps/api",
      "partial": false,
      "symbols": [
        {"kind": "interface", "name": "ProgressParams", "signature": "interface ProgressParams",
         "container": null, "line": 5, "end_line": 7},
        {"kind": "field", "name": "professorId", "signature": "professorId: string",
         "container": "ProgressParams", "line": 6, "end_line": 6},
        {"kind": "function", "name": "buildServer", "signature": "buildServer(): FastifyInstance",
         "container": null, "line": 9, "end_line": 13}
      ]
    }
  ],
  "unsupported": {"dart": 1},
  "skipped": {"too_large": 1}
}
```

| Key | Meaning |
|---|---|
| `schema_version` | Bumped only on breaking changes (a key renamed or removed). New keys, and new values of `kind`, may appear at any time. |
| `packages` | Directories with a manifest (`package.json`, `pyproject.toml`, `requirements.txt`, `go.mod`, `Cargo.toml`, `pom.xml`, `build.gradle(.kts)`, `*.csproj`, `pubspec.yaml`), sorted by path. Every file belongs to its nearest one. If the root has no manifest, a package `"."` with no `manifests` collects the files outside any other package. |
| `frameworks` | Known frameworks among the dependencies that the package's manifests declare. `version` is the declared one without range operators, or `null` when no number is declared (ADR-0008). |
| `files` | Every file in a supported language, sorted by path, including files with no symbols. |
| `partial` | `true` when a syntax error, or valid syntax the grammar does not know, may have hidden or misplaced symbols: read the file itself. A one-line error inside a function body does not count, because bodies are not outlined. |
| `symbols` | Sorted by `line`. Fields as in `Symbol`: `kind` is one of `class`, `interface`, `type`, `enum`, `function`, `method`, `field`, `constant`. |
| `unsupported` | Files in a recognised programming language that has no outline yet, counted per language: in total, and in each package. |
| `skipped` | Files left out, counted per reason: `vendored`, `generated`, `too_large`, `binary`, `symlink`, `unreadable`. |

## Text

```text
# acme · 5 files · typescript 3, javascript 1, python 1 · not outlined: dart 1

## . (javascript)
scripts/release.mjs
  fn currentVersion() :5-7
  fn bump(version, part = 'patch') :9-14

## apps/api (typescript · Fastify 4.28.1)
apps/api/src/server.ts
  interface ProgressParams :5-7
    professorId: string :6
  fn buildServer(): FastifyInstance :9-13
  fn registerSyncRoutes(app: FastifyInstance): void :15-20
  fn getProgress(request: FastifyRequest<{ Params: ProgressParams }>, reply: FastifyReply): Promise<void> :22-27

## apps/mobile (Flutter) · not outlined: dart 1

## apps/web (typescript · React 18.3.1)
apps/web/src/App.tsx
  type Tab = 'today' | 'history' :5
  fn App(): JSX.Element :7-10
  fn Header({ tab, onChange }: { tab: Tab; onChange: (t: Tab) => void }) :12-21

## packages/shared (typescript)
packages/shared/src/format.ts
  fn formatDate(date: Date, locale = 'es-MX'): string :2-4
  fn pad(n: number, width = 2): string :6
  const currency = new Intl.NumberFormat(...) :8

## services/worker (python)
services/worker/worker.py
  class Job :6-11
    __init__(self, name: str) -> None :7-8
    run(self) -> bool :10-11
  fn loop(jobs: list[Job], interval: float = 1.0) -> None :14-18
```

Rules:

1. **Header:** root name, outlined file count, files per language, then the
   `unsupported` languages ("not outlined") and the `skipped` files if there
   are any, so the reader knows what is missing.
2. **One section per package** that has source files:
   `## <path> (<languages> · <framework> <version>, ...)`. Files without an
   outline are counted at the end of the heading, so a package made only of
   them still shows where it is. Files without symbols are listed too: they
   often hold configuration.
3. **Paths are repository-relative**, even inside a package section, so they can
   be opened as they are. A partial file says so after its path:
   `src/Editor.tsx (partial: syntax errors)`.
4. **Symbol lines:** in every language, functions are prefixed with `fn ` and
   constants with `const `; every other kind prints its signature, which for types
   already starts with the language's keyword (`class`, `struct`, `trait`,
   `record`...). Then ` :<line>` or ` :<line>-<end_line>` when the declaration
   spans several lines. A constant shows its type or what creates it, never its
   value: `(...)` stands for arguments that are not shown (ADR-0009).
5. **Nesting is semantic, not positional.** Members are printed indented under
   their container, right after it, even when they are declared elsewhere in
   the file (Go methods, Rust `impl` blocks). Each line keeps its real line
   number. A member whose container is not declared in the same file is
   printed at the top level as `Container.member`.
6. No column alignment and no truncation; budgets (`max_tokens`) belong to the
   MCP tools (F3).
