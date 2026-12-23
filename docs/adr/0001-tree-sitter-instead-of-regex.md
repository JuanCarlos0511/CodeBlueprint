# 1. Extract symbols with tree-sitter instead of regular expressions

- Status: accepted
- Date: 2026-12-14

## Context

v1 extracts functions with one regular expression per language and framework.
Measured against the golden fixtures (baseline at commit `9264635`,
`benchmarks/results/v1_baseline.md`), it finds 63% of functions and methods,
47% of all symbols, with 80% precision. It reports control flow and call sites
as functions (`if`, `for`, `new X(`), misses multi-line and generic
signatures, shifts line numbers onto preceding blank lines (0% exact lines on
the NestJS fixture), cannot represent classes, containers or parameters, and
has no parser at all for `.tsx`. Each new language costs a 150–200 line class.

## Options

| Option | Accuracy | Languages | Cost per language |
|---|---|---|---|
| Regex (v1) | Low (above) | 6 | ~150–200 line Python class |
| A native parser per language (`ast`, TypeScript compiler...) | Exact | One each | A different toolchain per language |
| Language servers (LSP) | Exact, with types | Many | Installing and starting a server per language |
| universal-ctags | Medium, poor signatures | 100+ | None, but an external binary |
| **tree-sitter + queries** | **High** | **Every grammar** | **A grammar dependency and a `.scm` query** |

## Decision

Parse every file with tree-sitter and extract symbols with one query file per
language (`queries/<lang>.scm`). All tree-sitter calls live in one module, so
API changes between py-tree-sitter versions are contained.

## Consequences

- Real syntax trees: no matches inside comments or strings, exact lines,
  containers and full signatures.
- A language without a hand-written query can still get names, kinds and lines
  from the `tags.scm` its grammar ships (tier 2). Probed on the fixtures with
  no project code: 14 of 17 symbols in `users.service.ts` and 13 of 15 in
  `server.go`, no false positives, every line exact.
- Fast enough from Python: parsing presencia's 316 TypeScript files (1.7 MB)
  took 208 ms and running a symbol query 53 ms (tree-sitter 0.27). The parser
  runs in C, so another host language would only speed up the glue code.
- "Zero dependencies" is gone: one wheel per grammar (see ADR-0002).
