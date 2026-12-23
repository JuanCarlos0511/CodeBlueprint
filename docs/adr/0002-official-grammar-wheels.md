# 2. Use the official per-language grammar wheels; require Python 3.11

- Status: accepted; the JavaScript row is superseded by ADR-0006
- Date: 2026-12-14

## Context

tree-sitter grammars reach Python in two ways: one PyPI package per grammar,
published by the grammar's maintainers (`tree-sitter-python`,
`tree-sitter-typescript`, ...), or a bundle such as
`tree-sitter-language-pack`, whose 2.x line downloads grammars at run time.

CodeBlueprint runs inside AI coding agents on developers' machines and
promises no network access. A run-time download breaks that promise, fails
offline, and adds a supply-chain path that is not pinned by the lockfile.

## Decision

1. Depend on the official per-language wheels. As of 2026-12-14 all of them are
   MIT-licensed `abi3` wheels for Linux, macOS and Windows:

   | Package | Version | Ships `tags.scm` |
   |---|---|---|
   | tree-sitter | 0.27.0 | — |
   | tree-sitter-python | 0.25.0 | yes |
   | tree-sitter-typescript (TS and TSX) | 0.23.2 | yes |
   | tree-sitter-javascript | 0.25.0 | yes |
   | tree-sitter-go | 0.25.0 | yes |
   | tree-sitter-java | 0.23.5 | yes |
   | tree-sitter-rust | 0.24.2 | yes |
   | tree-sitter-c-sharp | 0.24.0 | **no**: needs a hand-written query from the start |

2. Do not use `tree-sitter-language-pack` 2.x.
3. Require **Python 3.11+**. tree-sitter 0.27 dropped 3.10 (0.26 was the last
   release with 3.10 wheels), and Python 3.10 reached end of life in October
   2026. Keeping 3.10 would mean capping tree-sitter below 0.27 for everyone.
   The F4 CI matrix becomes 3.11–3.14.

## Consequences

- Installs work offline once resolved, and every grammar is pinned in `uv.lock`.
- Each language adds one dependency; tier-2 languages go in an optional extra
  (`codeblueprint[extra]`) so the default install stays small.
- Dart is open: `tree-sitter-dart` 0.1.0 on PyPI is not published from the
  grammar's repository. Decide when Dart is added (after the other tier-1
  languages), either verifying that package or vendoring the grammar.
