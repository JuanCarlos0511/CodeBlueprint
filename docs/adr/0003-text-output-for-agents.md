# 3. Compact text as the default output, JSON on request

- Status: accepted
- Date: 2026-12-14

## Context

The outline is read mostly by language models, where every token counts
against the context window, and sometimes by programs. v1 writes indented JSON
whose keys repeat on every symbol, plus a full folder tree that is 85–98% of
the file on presencia, tivotreact and taxonomy.

## Decision

Text is the default; `--format json` gives the same content as versioned JSON.
The exact formats are in `docs/output-format.md`. Measured on the golden
fixtures with the `o200k_base` tokenizer (a throwaway prototype rendering the
fixture labels):

| Variant | Tokens | Relative |
|---|--:|--:|
| JSON, `indent=2` (v1 style) | 8,930 | 3.89x |
| JSON, minified | 5,310 | 2.31x |
| **Text (chosen)** | **2,296** | **1.00x** |
| Text without line ranges | 1,998 | 0.87x |
| Text with aligned columns | 2,423 | 1.06x |

Within the text format:

- **Line ranges are kept** (`:9-13`, 13% of its cost): they let an agent read
  exactly one declaration instead of the whole file.
- **No column alignment:** padding costs tokens and does not help a model.
- **Repository-relative paths** even under a package heading, so a path can be
  opened as printed; package-relative paths would save a few tokens but make
  the agent join paths.
- **Semantic nesting:** members go under their container even when declared
  elsewhere in the file. Indenting by position put a Go method under the
  previous function in the prototype.
- **No folder tree by default:** the file list already gives the structure of
  the code; a condensed tree belongs to `get_overview` (F3).

## Consequences

- Two renderers to keep in sync; both are tested against the same fixtures.
- JSON consumers get a `schema_version` and an additive-only change policy.
