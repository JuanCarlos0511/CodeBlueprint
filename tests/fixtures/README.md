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
  // Only if there are any: source files in languages without an outline, which must be counted.
  "unsupported": {"dart": 1},
  // Every other source file in the fixture, keyed by path relative to the fixture root.
  "files": {
    "users.service.ts": {
      "language": "typescript",
      "symbols": [
        {"kind": "class", "name": "UsersService", "container": null, "line": 19,
         "signature": "class UsersService"},
        {"kind": "field", "name": "cache", "container": "UsersService", "line": 20,
         "signature": "cache"},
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
| `kind` | `class`, `interface`, `type`, `enum`, `function`, `method`, `field`, `constant` (`Kind` in `src/codeblueprint/models.py`; `component` and `route` belong to the F2 framework enrichers). |
| `name` | Identifier as written. Constructors use the language's name: `constructor` (TS/JS), `__init__` (Python), the class name (Java, C#). |
| `container` | Dotted path of enclosing types and TypeScript namespaces (`"UserController.UserDto"`), or `null` at top level. Go methods use the receiver type, Rust methods the `impl` type. Fields always have one. |
| `line` | 1-based line of the symbol's **name** (not of its decorators or doc comment). |
| `signature` | Required for every symbol; rules below. |
| `packages[].frameworks` | `[name, version]` pairs; the version is the declared one without range operators (`^4.28.1` → `4.28.1`), or `null` when none is declared. |

`end_line` is part of the model but not labelled here: the Python oracle checks
it, and the engine tests check that it never precedes `line`.

### What is a symbol

- **Types:** classes, interfaces, type aliases and enums, at module level or
  nested in types. Kinds are normalised (ADR-0004): Go, Rust and C# `struct`
  and Java/C# `record` → `class`; Rust `trait` → `interface`; Go named types
  and Rust/TS/Python type aliases → `type`. Python `Enum` subclasses stay
  `class`, as the syntax says.
- **Functions and methods,** including those inside module- or class-level
  `if`/`try` blocks and signatures without a body (overloads, abstract,
  interface and trait methods). Getters and setters are `method`s.
- **Functions stored in a value** (arrow functions, function expressions):
  assigned to a top-level `const`/`let`/`var`, or passed inline to React's
  `forwardRef` or `memo` there, they are `function`s; assigned to a class
  field, they are `method`s.
- **Fields** (`kind=field`), one per declared name:

  | Language | Fields |
  |---|---|
  | TypeScript/JavaScript | class fields that do not hold a function, interface property signatures, enum members |
  | Python | class-level assignments, annotated or not (dataclass and Pydantic fields, Django model fields, `Enum` members) |
  | Go | struct fields |
  | Java | field declarations, enum constants |
  | Rust | named struct fields, enum variants |
  | C# | fields, properties, enum members |

- **Constants** (`kind=constant`): module-level variables that another file can
  import and that do not hold a function, one per name, also when the names are
  nested (`{ data: { user } }`, `a, (b, *rest)`). The name says how they are used,
  not that the language protects them: `export let` counts too.

  | Language | Constants |
  |---|---|
  | TypeScript/JavaScript | variables exported in any form: `export const a`, `export { a }`, `export default a`, `export = a`, `module.exports = a`, `module.exports = { a }`, `exports.b = a` |
  | Python | assignments, annotated or not, to a name without a leading underscore, except under `if __name__ == "__main__"`, which does not run on import |

- **Namespaces:** a TypeScript `namespace` is not a symbol, but it names the
  container of its members (`Format.Options`). `declare global` and
  `declare module 'x'` blocks are transparent.
- **Excluded:** anything declared inside a function body (closures, local
  helpers and classes), callbacks, object-literal members, lambdas and class
  expressions (a constant that holds one is still a constant), functions assigned
  to properties (`exports.f = ...`, `A.prototype.f = ...`), module-level
  variables that are not exported, imports and names that are only re-exported,
  attributes assigned in methods (`self.x = ...`, `this.x = ...`), TS
  constructor parameter properties (they are in the constructor's signature),
  TS call, construct and index signatures and anonymous default exports (they
  have no name), record components (they are in the record's signature),
  tuple-struct fields, Go embedded interfaces.

### Signatures

The declaration as written, without the body, with these rules:

1. Drop modifiers (`export`, `default`, `declare`, `async`, `static`,
   `public`, `private`, `protected`, `internal`, `readonly`, `abstract`,
   `override`, `virtual`, `sealed`, `partial`, `final`, `pub`, `pub(crate)`,
   `const`, `unsafe`), decorators, annotations and attributes on the
   declaration itself, and the trailing `{`, `;`, `,`, `:` (Python) or `=>`.
2. **Types keep their keyword:** `class UsersService extends Base<T>`,
   `interface Props`, `type UserId = string`, `enum Role`, `type Server struct`,
   `trait Shape`, `record UserDto(long id, String email)`,
   `class Repository(Protocol[T])`. Bases, type parameters and the right-hand
   side of aliases are kept; struct, interface and enum bodies are not.
3. **Functions and methods drop their keyword** (`def`, `function`, `fn`,
   `func`) and the Go receiver; they keep type parameters, parameter
   annotations and decorators, default values, `self`, return types, `throws`
   and `where` clauses. Java and C# keep the return type in front:
   `List<User> findAll()`. Accessors keep `get`/`set`: `get size(): number`.
4. **Functions stored in a value** use the name of the variable or class field
   followed by the function's own parameters and return type:
   `sleep(ms: number): Promise<void>`. A lone arrow parameter gets its
   parentheses: `const double = n => n * 2` is `double(n)`.
5. **Fields** are the name with its type as written and **without the
   initializer**: `email: string`, `UserService service`, `ID string`,
   `roles: tuple[Role, ...]`, `cache` (no annotation), `Polygon { sides: u32 }`
   (Rust variant). C# properties keep their accessor list (`string Name { get;
   set; }`); several names declared together become one field each
   (`int x, y` → `int x`, `int y`).
6. **Constants** are the name and, after it, the first of these that applies:
   - its type as written: `authOptions: NextAuthOptions`, `TIMEOUT: int`;
   - what creates it, when the value is a call or a `new` that starts with a
     name, as written but **with the arguments hidden**:
     `loginSchema = z.object(...).strict()`, `router = APIRouter(...)`,
     `sessions = new Map<string, Session>()`. Empty parentheses stay empty, the
     template of a tag counts as arguments (`Title = styled.h1(...)`), and
     parentheses around the whole value do not count;
   - nothing: `siteConfig`.

   No other value is shown, because it may be a secret. For the same reason, a
   type or a call with a syntax error is not shown either, also in fields. Names
   that share one value (`a, b = f()`, `a = b = f()`, `const { a, b } = f()`) show
   only the name.
7. Normalise whitespace: comments are dropped and every run of whitespace
   becomes one space; no space right after `(`, `[` or `.`, or right before `)`,
   `]`, `,` or `.`; trailing commas right before `)` or `]` or at the end are dropped.
   Braces keep their spacing (`{ users }`). String literals are kept verbatim,
   unless they span several lines: a signature is always one line.

## Still open

- Rust `mod` blocks: whether their members get the module as container, like TS
  namespaces. No fixture covers them yet.
- Values written directly in a CommonJS export (`exports.f = (req, res) => ...`,
  `module.exports = { port: 3000 }`): not symbols yet, so files written that way
  have empty outlines.
- Go and Rust constants (`const MaxRetries = 3`, `pub const MAX: u32 = 3`): the same
  idea applies, but no fixture covers them yet. They come with F1.5.
- Members of object-type aliases (`type Props = { a: string }`): not fields yet.
- `exported` and `doc` (deferred by ADR-0004).
