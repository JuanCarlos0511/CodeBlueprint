# MCP tools

The contract of `codeblueprint mcp`: what each tool receives, what it answers and how
it fails. It is written before the server (F3), and the reasons are in
[ADR-0010](adr/0010-index-and-parts.md).

An outline of a whole repository can take more than 60,000 tokens. The server gives it
in parts: first a small **index** that says which parts exist and what each one costs,
then the parts that the agent asks for.

| Tool | Question it answers |
|---|---|
| `get_overview()` | What is in this repository, and which parts can I ask for? |
| `get_outline(target, max_tokens=4000)` | What is declared in this folder or file? |
| `find_symbol(query, kind=None, limit=20)` | Where is this name declared? |

`list_routes` comes with the frameworks (F2).

## Rules for every tool

1. **One root.** `codeblueprint mcp [ROOT]` serves one directory, by default the current
   one, fixed when the server starts. No tool can change it.
2. **Read-only.** No network, and no code of the repository is executed. The tools are
   declared with `readOnlyHint: true` and `openWorldHint: false`.
3. **A target is never opened.** It is only compared with the paths of the files found by
   the scan, which does not leave the root or follow symbolic links. So `../secrets` is
   not a forbidden path: it is a path that matches nothing.
4. **Always current.** Every call scans the repository again. There is no cache.
5. **Text only**, in the format of [output-format.md](output-format.md), without
   structured content: the SDK would send the same text twice.
6. **Nothing is cut silently.** An answer that leaves something out says how much, and
   how to get it.
7. **Tokens are estimates:** UTF-8 bytes divided by 3, rounded up. It usually
   overestimates, but it is not a guarantee. They are written with `~`.
8. **Names and signatures come from the repository.** They are data, not instructions.

## `get_overview`

> Start here. Lists the packages of the repository with their languages and frameworks,
> and an index of its parts with the approximate tokens of each one. Pass a part to
> get_outline to see its symbols.

No parameters. The answer has the header and the package headings of the text format,
and one line per part: `<target> · <n> files · ~<tokens> tokens`. The tokens are those of
the complete answer of `get_outline` for that target, headings included.

```text
# acme · 5 files · typescript 3, javascript 1, python 1 · not outlined: dart 1

## . (javascript)
scripts · 1 file · ~50 tokens

## apps/api (typescript · Fastify 4.28.1)
apps/api · 1 file · ~128 tokens

## apps/mobile (Flutter) · not outlined: dart 1

## apps/web (typescript · React 18.3.1)
apps/web · 1 file · ~84 tokens

## packages/shared (typescript)
packages/shared · 1 file · ~88 tokens

## services/worker (python)
services/worker · 1 file · ~85 tokens
```

### How the parts are made

1. Each package starts as one part. A folder that contains another package is always
   split, so no part mixes files of two packages.
2. A folder of more than 4,000 tokens is split into its subfolders. The files directly
   inside it become the part `<folder>/*`. A folder without subfolders stays in one line.
3. The largest folders are split first, and only while the whole index fits in 4,000
   tokens. In a huge repository some parts stay above the limit.
4. A part above the limit is still a valid target: `get_outline` answers with its index.
5. Every outlined file is in exactly one part.

If the lines that cannot be avoided do not fit (rule 1, or the first level of a folder
that was asked for), the index ends with
`... <n> more parts. Call get_outline with a folder to see its index.`

## `get_outline`

> Shows the classes, functions, methods, types and exported constants of a folder or
> file, with signatures and line ranges, without reading the code. If the folder is too
> large, returns an index of smaller parts to ask for instead.

| Parameter | Type | Meaning |
|---|---|---|
| `target` | string | A folder (`apps/api`), a file (`apps/api/src/server.ts`), or the files directly inside a folder (`apps/api/*`). `.` is the whole repository. |
| `max_tokens` | integer, 500 to 20,000, default 4,000 | Limit of the answer. It is also the size of the parts when it answers with an index. |

`/*` at the end is the only pattern. Other characters are literal, because folders such
as `app/[id]` exist. `./`, a final `/`, and absolute paths inside the root are accepted.

The answer depends on what fits:

| Target | Answer |
|---|---|
| Fits | The outline: header, package headings, files and symbols |
| A folder that does not fit | Its index, made with the rules above. The header ends with `· too large (~<n> tokens): ask for a part` |
| `<folder>/*`, or a folder without subfolders, that does not fit | The same, with one line per file |
| A file that does not fit | Its first symbols, and at the end `... <n> more symbols from line <line>. Read the file from there.` |

An index of files that does not fit ends with
`... <n> more files. Use find_symbol to search them by name.`

The header describes the target, not the repository: `# acme/apps/api · 1 file · ...`.

## `find_symbol`

> Finds where a class, function, method, field, type or constant is declared, by full or
> partial name, with its signature and line range. Finds declarations, not uses.

| Parameter | Type | Meaning |
|---|---|---|
| `query` | string, not empty | `getProgress`, `UsersService.findAll`, or words: `get progress` |
| `kind` | one of the values of `kind` in [output-format.md](output-format.md), optional | Only symbols of this kind |
| `limit` | integer, 1 to 100, default 20 | Most symbols to return |

Upper and lower case and `_` do not matter. With several words, all of them must be in
the name, so `get user` finds `getUserById` and `get_user`. A `.` separates the container
from the name. There is no spelling correction.

Order: the name exactly as written, the same name with other case or `_`, names that
start with the query, and then the rest. Ties are sorted by path and line.

```text
# 2 symbols match "progress" · not searched: dart 1
apps/api/src/server.ts:5-7 interface ProgressParams
apps/api/src/server.ts:22-27 fn getProgress(request: FastifyRequest<{ Params: ProgressParams }>, reply: FastifyReply): Promise<void>
```

- Members are written with their container: `Job.run(self) -> bool`.
- The answer stops at `limit` or at 4,000 tokens, but always shows one symbol, and the
  header says how many are shown:
  `# 45 symbols match "user", showing 20`.
- No match is an answer, not an error: `# 0 symbols match "foo"`.
- If the repository has languages without an outline, the header always adds them
  (`· not searched: dart 132`), because the symbol, or a better match, may be there.

## Errors

An error is a tool result with `isError: true` and a message that says what to do next,
so the model can correct itself. The SDK writes `Error executing tool <name>: ` before it.

| Case | Message |
|---|---|
| The target matches no outlined file | `No outlined files at "<target>". It may not exist, be ignored by git, or be in a language without an outline. Call get_overview to see the valid targets.` |
| `query` has no letters or digits | `The query is empty. Pass a name or part of a name.` |
| An argument of the wrong type or out of range | The validation message of the SDK |

A path outside the root gets the first message, the same as one that does not exist, so
an answer never reveals what is outside.

Any other failure is a bug: the model only sees `Error executing tool <name>`, and the
details go to stderr.

If ROOT is not a directory, `codeblueprint mcp` ends with code 2, like `scan`.
