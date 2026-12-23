# 7. Build signatures from query captures; one engine for every language

- Status: accepted
- Date: 2026-12-22

## Context

ADR-0001 chose tree-sitter with one query file per language, so that a language
is data and not a class. A query points at nodes, but two parts of the contract
are not nodes:

- a signature is text with rules: no modifiers or body, normalised whitespace;
- nesting: queries match at any depth and cannot say "not inside a function".

Something has to hold those rules without bringing back code per language.

## Options for the signature

| Option | How it works | Trade-off |
|---|---|---|
| **Pieces captured by the query** | The query marks the name, the parameters, the return type...; the engine joins them in source order | A piece that nobody captures is missing |
| Cut from the name to the body | The engine copies everything in between and removes modifiers from a global list | Cannot split `int x, y` into two fields or handle Go's grouped declarations; lets unlisted modifiers through |
| A Python function per language | Full control | The class per language of v1 again |

Zed builds its editor outline from the first option (`outline.scm`, with
`@item`, `@name` and `@context`).

## Decision

1. Queries capture the signature piece by piece. What is not captured is not
   shown, so modifiers, decorators, bodies and initializers need no removal.
2. The engine works out nesting from the byte ranges of the matches, in one pass
   over the matches sorted by position, like matching brackets.
3. The captures listed in `engine.py` are the whole interface between a query
   and the engine. A test rejects any other capture name.

## Evidence

The engine was compared, symbol by symbol, with an independent parser. A symbol
counts as identical when its kind, name, container, line and signature match,
and for TypeScript its last line too.

| Code | Referee | Symbols | Identical |
|---|---|--:|--:|
| Python 3.12 standard library and its bundled pip (1,088 files) | `ast` | 27,515 | 27,515 |
| TS/JS in eight repositories (1,343 files) | TypeScript compiler 5.9 | 8,045 | 8,044 |
| TypeScript in npm packages (4,706 files) | TypeScript compiler 5.9 | 115,099 | 115,041 |
| JavaScript in npm packages (5,942 files) | TypeScript compiler 5.9 | 42,039 | 41,998 |

Every difference is in a file marked `partial` or is one of these: Flow types
that the compiler drops, a stray space that the comparison script left in six
signatures, and nine functions whose last line covers a comment that starts on
the line where they end.

The comparison also found mistakes that the fixtures had missed, such as local
functions leaking out of object-literal methods. They are fixtures now.

## Consequences

- A new language needs a grammar, a query and fixtures. Python code changes only
  if the language needs a new kind of capture.
- Forgetting a piece is the likely mistake, so compare a new language with an
  independent parser, or a labelled sample, before calling it tier 1.
- "Everything up to the end" cannot be written as a wildcard with an end anchor
  (`. _* @signature .`): tree-sitter skips some anonymous tokens without a
  warning (`x?: number` lost its `?`). Queries list their pieces.
- The TypeScript compiler is now a benchmark referee (`benchmarks/typescript`,
  run by `benchmarks/accuracy.py`), so the benchmark tooling needs Node.js. The
  package does not. The figures for npm packages come from local copies and are
  not reproducible from the repository.
