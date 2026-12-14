# 4. Symbol model: normalised kinds, signatures as written, fields included

- Status: accepted
- Date: 2026-12-14

## Context

The plan sketched `Symbol(kind, name, signature, container, file, start_line,
end_line, exported, doc)` with kinds `class | interface | type | enum |
function | method | component | route`. Writing the golden fixtures for seven
languages left open how to name language-specific declarations (Go and Rust
`struct`, Rust `trait`, Java and C# `record`), whether types get a signature,
and whether fields and properties are part of the outline.

## Decision

1. **`kind` is normalised** to `class`, `interface`, `type`, `enum`,
   `function`, `method` and the new `field`, so filters work the same in every
   language: a Go `struct` and a Java `record` are `class`, a Rust `trait` is
   `interface`. `component` and `route` stay reserved for the framework
   enrichers (F2); routes get their own model.
2. **Every symbol has a signature, written as in the source** (rules in
   `tests/fixtures/README.md`). For types it keeps the language's keyword:
   `type Server struct`, `trait Shape`, `record UserDto(long id, String email)`.
   The kind is for filtering; the signature is what the reader sees.
3. **Fields are symbols** (`kind=field`): class and struct fields, C#
   properties, interface members, enum members and Python class attributes,
   signed as name plus type, without the initializer. DTOs and models are much
   of what an agent asks about.
4. `start_line` is called `line` (the line of the name) and `end_line` covers
   the body, so a declaration's exact range can be read.
5. `exported` and `doc` are deferred: "exported" means something different in
   each language, and both can be added later without breaking the schema.

## Alternatives considered

- **Language-specific kinds** (`struct`, `trait`, `record`): more faithful, but
  `kind=class` would no longer find Go structs and the MCP schema grows.
- **Mapping without type signatures:** simplest, but the reader would see
  `class Server` for a Go struct.
- **Leaving fields out until after the MVP:** smaller outlines, but DTO classes
  would show up empty.

## Consequences

- Outlines get longer; the cost is measured in the B2 benchmark.
- Every fixture is relabelled with type signatures and fields, and the v1
  baseline is regenerated against the new labels.
