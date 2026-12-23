# 5. Contract refinements from real code: functions in values, partial files, namespaces

- Status: accepted (refines ADR-0004)
- Date: 2026-12-22

## Context

The symbol rules of ADR-0004 were written from small fixtures. Before building
the engine, a prototype was run on the 1,343 TypeScript and JavaScript files of
eight repositories (four public ones from `benchmarks/repos.json` and four
private ones) and compared with the TypeScript compiler's own syntax tree.
Three gaps in the rules showed up:

- **Functions stored in values.** Only `const f = () => {}` counted as a
  function. 59 methods written as class fields
  (`save = async (request) => {...}`, common in controllers) came out as fields
  without parameters, and 102 components wrapped in `React.forwardRef` or
  `memo` were missing.
- **Files the grammar cannot parse.** tree-sitter recovers from errors and
  always returns a tree, even when it lost the structure. In one valid 742-line
  component the outline missed the component and listed three of its local
  helpers as top-level functions.
- **TypeScript namespaces** were an open question.

## Decision

1. A class field that holds a function is a `method`, signed with the
   function's own parameters.
2. A function passed inline to React's `forwardRef` or `memo` in a top-level
   `const` is a `function` with that name. The two names are listed in the
   query; functions passed to any other call stay callbacks.
3. File entries get `partial`: a syntax error may have hidden or misplaced
   symbols. A one-line error inside a function body does not count, because
   bodies are not outlined.
4. A namespace is not a symbol, but it is part of its members' `container`.

## Alternatives considered

- **Any `const x = call(() => ...)` as a function:** also catches Express-style
  `asyncHandler`, but 18 of the 120 matches in those repositories would get a
  false signature (`z.preprocess`, `.find`, `defineDocumentType`).
- **Leaving `forwardRef` to the React enricher (F2):** the enricher works on the
  engine's symbols, so it would need its own extraction.
- **Flagging every file with a syntax error:** over 1,465 files (Python
  included) it flags 4, and three of them have complete outlines: the grammar
  rejects an `&` in JSX text, for example. The rule chosen flags just the one
  that is wrong.
- **Skipping files with errors:** loses the symbols that were extracted well.
- **Not flagging them:** the reader cannot tell a wrong outline from a good one.

## Consequences

- `partial` is a new JSON key: an additive change, so `schema_version` stays 1.
- `partial` is a heuristic. After deleting one bracket at random from copies of
  real files, it flags 98.6% of the outlines that came out wrong in TypeScript
  and JavaScript and 99.7% in Python, and also 36% and 40% of those that came
  out intact (flagging every error: 100% of the wrong ones, but 96% and 88% of
  the intact ones).
- CommonJS exports (`exports.f = ...`) are still not symbols; this stays open in
  `tests/fixtures/README.md`.
