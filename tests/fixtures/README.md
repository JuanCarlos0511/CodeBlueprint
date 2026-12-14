# Golden fixtures

Hand-labelled ground truth for the outline engine. Each fixture is a directory
with source files and an `expected.json` at its root that lists **every symbol a
correct outline must contain, and nothing else**. The v1 baseline
(`benchmarks/`) is measured against these files, and the v2 engine must match
them exactly before a language counts as tier 1.

```
lang/<language>/      one directory per language: trap cases for symbol extraction
projects/<name>/      small repositories: language/framework detection end to end
```

Source files open with a comment naming the trap cases they contain. Most traps
come from real v1 failures (see `docs/PLAN_V2.md`, section 1).

## `expected.json`

```jsonc
{
  "description": "What this fixture exercises.",
  // Only in projects/: one entry per package (directory with a manifest).
  "packages": [
    {"path": "apps/api", "languages": ["typescript"], "frameworks": [["Fastify", "4.28.1"]]}
  ],
  // Every source file in the fixture, keyed by path relative to the fixture root.
  "files": {
    "users.service.ts": {
      "language": "typescript",
      "symbols": [
        {"kind": "class", "name": "UsersService", "container": null, "line": 19},
        {"kind": "method", "name": "findOne", "container": "UsersService", "line": 32,
         "signature": "findOne(id: string): User | undefined"}
      ]
    }
  }
}
```

### Fields

| Field | Meaning |
|---|---|
| `language` | `typescript` (`.ts`, `.tsx`), `javascript` (`.js`, `.mjs`, `.cjs`, `.jsx`), `python`, `go`, `java`, `rust`, `csharp`. |
| `kind` | `class`, `interface`, `type`, `enum`, `function`, `method` (the `Symbol.kind` values in the plan, minus `component` and `route`, which belong to the F2 framework enrichers). |
| `name` | Identifier as written. Constructors use the language's name: `constructor` (TS/JS), `__init__` (Python), the class name (Java, C#). |
| `container` | Dotted path of enclosing types (`"UserController.UserDto"`), or `null` at top level. Go methods use the receiver type, Rust methods the `impl` type. |
| `line` | 1-based line of the symbol's **name** (not of its decorators or doc comment). |
| `signature` | Required for `function` and `method`; absent for the other kinds in this version. |
| `packages[].frameworks` | `[name, version]` pairs; the version is the declared one without range operators (`^4.28.1` → `4.28.1`). |

### What is a symbol

- **Included:** classes, interfaces, type aliases, enums, functions and methods,
  at module level or nested in types, including those inside top-level
  `if`/`try` blocks (Python) and overload/abstract/interface/trait signatures
  without a body. Functions assigned to a top-level `const`/`let`/`var` (arrow
  functions, function expressions) are `function`s.
- **Excluded:** functions declared inside function bodies (closures, local
  helpers), callbacks, object-literal members, lambdas, fields, properties,
  constants and variables, imports.
- **Kind mapping for languages with other names:** Go and C# `struct`, Rust
  `struct`, Java/C# `record` → `class`; Rust `trait` → `interface`; Go named
  types and Rust/TS type aliases → `type`. Python `Enum` subclasses stay
  `class` (that is what the syntax says).

### Signatures

The declaration header as written, without the body, with these rules:

1. Drop the declaration keyword (`def`, `function`, `fn`, `func`), modifiers
   (`export`, `default`, `async`, `static`, `public`, `private`, `protected`,
   `internal`, `readonly`, `abstract`, `override`, `virtual`, `sealed`,
   `final`, `pub`, `pub(crate)`, `const`, `unsafe`), decorators, annotations
   and attributes on the declaration itself, the Go receiver, and the trailing
   `{`, `;`, `:` (Python) or `=>`.
2. Keep everything else as written: type parameters, parameter annotations and
   decorators, default values, `self`, return types, `throws` and `where`
   clauses. Java and C# keep the return type in front: `List<User> findAll()`.
3. Functions assigned to variables use the variable name followed by the
   function's own parameters and return type: `sleep(ms: number): Promise<void>`.
4. Normalise whitespace: comments are dropped and every run of whitespace
   becomes one space; no space right after `(` or `[` or right before `)` or
   `]`; trailing commas right before `)` or `]` or at the end of the header
   are dropped. Braces keep their spacing (`{ users }`).

## Open questions for the F1 contract

These were decided provisionally to write the fixtures; revisit them when the
`Symbol` model is finalised:

- Kinds for `struct`, `trait`, `record`, `property`, `field` and `module`
  (today mapped or excluded as above).
- Class/interface signatures (bases, `extends`/`implements`): not labelled yet.
- Getters/setters, Rust `mod` blocks and C# properties: kept out of the fixtures
  until there is a kind for them.
- `end_line`, `exported` and `doc` from the plan's `Symbol` are not labelled yet.
