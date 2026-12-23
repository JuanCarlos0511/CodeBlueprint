# 6. Parse JavaScript with the TSX grammar

- Status: accepted (supersedes the JavaScript row of ADR-0002)
- Date: 2026-12-22

## Context

TypeScript is a superset of JavaScript, and the TSX grammar in
`tree-sitter-typescript` also accepts JSX. A separate JavaScript grammar needs
its own query, because some node names differ (`field_definition` against
`public_field_definition`), although the patterns are otherwise the same.

Both options were measured on 5,942 plain JavaScript files from npm packages, at
most 25 per package, with the TypeScript compiler as the referee:

| | TSX grammar (0.23.2) | JavaScript grammar (0.25.0) |
|---|--:|--:|
| Symbols extracted exactly, of 42,025 | 41,984 | 41,910 |
| Files with syntax errors | 6 | 34 |

The JavaScript grammar loses mostly on files with Flow type annotations and on
exports renamed to a keyword (`export { fn as function }`).

## Decision

Parse `.js`, `.jsx`, `.mjs` and `.cjs` with the TSX grammar and the TypeScript
query. Drop the `tree-sitter-javascript` dependency.

## Consequences

- One query covers both languages, so a rule cannot drift between them.
- Files are still reported as `javascript`: the grammar is an implementation
  detail of `languages.py`.
- `tree-sitter-typescript` was last released in November 2024, against September
  2025 for `tree-sitter-javascript`. New JavaScript syntax may arrive later; a
  file that uses it outside function bodies is marked `partial` (ADR-0005).
- Going back costs one registry entry, one dependency and a copy of the query.
