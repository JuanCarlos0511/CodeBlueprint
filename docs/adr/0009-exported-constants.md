# 9. Exported constants: shown with their type or what creates them, never their value

- Status: accepted (extends ADR-0004)
- Date: 2026-12-24

## Context

ADR-0004 left module-level constants out, so files that only define schemas,
settings, routers or API clients look empty. Including them, with name and type,
was agreed after F1.4. Before writing the contract, they were counted with
independent parsers (the TypeScript compiler and `ast`) in eight repositories,
four public ones from `benchmarks/repos.json` and four private ones. Two gaps
showed up:

- **Most constants have no written type:** only 57 of the 472 exported ones in
  TypeScript and JavaScript (12%). The other 415 would be a bare name.
- **Python has no `export`,** so "exported" needs a rule.

## Decision

1. A new kind, `constant`: a module-level variable that another file can import
   and that does not hold a function.
2. In TypeScript and JavaScript every form of export counts, not only
   `export const`. One of the repositories, an Express server, exports its seven
   constants with `export default`.
3. In Python every name without a leading underscore counts, which is the
   language's own convention. Names assigned under `if __name__ == "__main__"` do
   not, because that code does not run on import.
4. The signature is the name with its written type; without one, with the call
   that creates it and the arguments hidden (`loginSchema = z.object(...).strict()`);
   otherwise, only the name. **Values are never shown.** For the same reason, a type
   or a call with a syntax error is left out: the parser may have put the value there.

The exact rules are in `tests/fixtures/README.md`.

## Alternatives considered

**What to show.** Token cost over the outlines of the eight repositories
(171,487 tokens before the change), for their 667 constants:

| Option | Lines that say more than the name | Tokens |
|---|--:|--:|
| Name and type | 9% | +3.6% |
| **And what creates it** | 53% | +4.6% |
| And short values (`ALGORITHM = 'HS256'`) | 69% | +5.0% |

Showing values would also print a password or a key written in the code, and it
would end up in the context of a model.

**What counts as exported in Python.** 40 of the names are imported by another
file of their repository, which is the best sign that they matter:

| Rule | Shown | Of the 40 |
|---|--:|--:|
| Only `UPPER_CASE` | 111 | 17 |
| `UPPER_CASE`, and names created by a call | 151 | 37 |
| **Every name without a leading underscore** | 195 | 40 |

`UPPER_CASE` misses `router`, `app` and `settings`, the names imported most often,
and the second rule still misses `SessionDep` and `CurrentUser`, the dependencies that
the endpoints of the FastAPI template share. The sample is small: 113 files.

**Only the first call of a chain** (`z.object(...)` for
`z.object({...}).strict()`): shorter, but it would say that
`getUsers().map(...)` is what `getUsers()` returns. The longest chain in the
sample takes 69 characters.

**Matching each variable with its export inside the query.** A predicate can compare
both names, but tree-sitter then tries every pair: a file with 1,000 constants took
9 seconds instead of 8 milliseconds, and an `export { a }` written before the variable
was missed. The query only marks both things (`@definition.variable`, `@export`), and
the engine crosses them.

## Evidence

Compared with the referees of ADR-0007, constant by constant:

| Code | Constants | Identical |
|---|--:|--:|
| The eight repositories, without a file that `ast` 3.12 cannot read | 663 | 663 |
| Python 3.12 standard library and its bundled pip | 3,416 | 3,416 |
| Python 3.14 standard library and system packages (3,883 files) | 17,824 | 17,823 |
| npm packages, the 59,895 files not marked `partial` | 38,832 | 38,828 |

The one in Python starts with a parenthesis, `(Regex(...)).set_name(...)`, which `ast`
does not show. In the npm packages the engine also reports 135 constants that the
referee does not. The differences are names that another block of a `.d.ts` file exports
(109), functions that a bundler puts behind a comment inside `forwardRef` (22), and Flow
types, which the compiler drops (the other 8). The packages are local copies, so the
last two rows are not reproducible from the repository.

To test that values are never shown, 400,000 copies of a file with fake secrets were
damaged at random. In 3,678 of them the damage itself turned a secret into a valid
type or a name (`KEY: "secret"`), which nothing can tell apart. In the rest, a secret
was shown in 4,013 without the rule about syntax errors and in 37 with it.

## Consequences

- Outlines grow by 4.6% in tokens, and 45 files that were empty show something.
- Some noise comes in, such as the 28 lines that database migrations declare in
  these repositories (`revision`, `down_revision`...).
- A new value of `kind` is an additive change: `schema_version` stays 1.
- Fields do not change: what creates a value is shown for constants only.
- Values written directly in a CommonJS export (`module.exports = { port: 3000 }`)
  are still not symbols, and Go and Rust constants come with their queries (F1.5).
- Names exported apart from their declaration are compared per file, not per block.
  It only matters in `.d.ts` files with several modules or namespaces.
- A tagged template with type arguments (``styled.div<Props>`...` ``) shows only the
  name, or marks the file as `partial`: the grammar (0.23.2, the latest version)
  reads it as a comparison.
- A query cannot follow patterns nested to any depth (`{ a: { b: [c] } }`), so it marks
  the whole pattern with `@names` and the engine walks it. It relies on the names of the
  grammar nodes: the type of every level contains `pattern`.
- For whoever writes the next query: an alternation directly inside another one loses
  every option but the first, unless it comes last (`[[(a) (b)] (c)]` never matches
  `(b)`), and tree-sitter does not complain. Write the options flat and test each one.
