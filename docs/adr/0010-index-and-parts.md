# 10. MCP answers: an index first, then the parts

- Status: accepted
- Date: 2026-12-28

## Context

The MCP server gives outlines to agents with a limit of about 4,000 tokens per answer.
The outline of a real repository is far larger: 64,889 tokens in one of the private
monorepos used for testing (337 files). Something has to decide what an agent sees first.

## Decision

1. `get_overview` returns an **index**: one line per part with its path, number of files
   and approximate tokens. `get_outline` returns a part, with every symbol. A folder that
   does not fit gets its own index instead of a cut outline.
2. Parts are folders, split by size and never across packages. The rules are in
   `docs/mcp-tools.md`.
3. An index line has no symbol names. `find_symbol` covers the search by name.
4. Tokens are estimated as UTF-8 bytes divided by 3.
5. No cache: every call scans the repository.
6. Tools answer with text only.

## Alternatives considered

**When the answer does not fit:**

| Option | For | Against |
|---|---|---|
| Cut at the limit | Simplest | Shows only the first files in alphabetical order |
| Hide members, then symbols | The whole folder is visible | Loses detail, and needs several levels of rendering |
| Numbered pages | Nothing is lost | The agent must read all the pages to find one thing |
| **Index and parts** | Nothing is lost, and the agent chooses | At least two calls; depends on folders with good names |

**Names of the main classes and functions in each line.** In a first prototype, the index
of the monorepo above grew from 1,118 to 4,014 tokens, over the limit by itself.

**A real tokenizer.** Each model has its own, and `tiktoken` downloads its vocabulary when
it is first used, which breaks the promise of no network.

**A cache by modification time.** It was in the plan. A scan takes 0.35 s in that monorepo
and 0.12 s in another of 204 files, but 7 s in the largest
one measured (4,248 files). A cache adds state and can return old data. It will be
added if the evaluation with an agent shows that it is needed.

**Glob patterns.** `[id]` is a real folder in Next.js and a character class in a glob.

## Evidence

The answer of `get_overview`, counted with `o200k_base`:

| Repository | Files | Outline | Index | Parts |
|---|--:|--:|--:|--:|
| Private monorepo, TypeScript | 337 | 64,889 | 1,672 | 83 |
| Private, React and FastAPI | 204 | 27,997 | 555 | 33 |
| full-stack-fastapi-template | 152 | 20,623 | 368 | 22 |
| taxonomy | 131 | 7,556 | 156 | 9 |
| Python 3.14 standard library and system packages | 4,248 | 2,260,902 | 3,658 | 225 |

In the first one, 4 of the 83 parts are above the limit by the estimate and need one more
call. The final index costs more than the 1,118 tokens of the first prototype because it
also has the package headings and never mixes two packages.

The estimate was 26% above the real count in the first repository and 18% in the second.
It can also fall short: in the standard library, the worst part had 31% fewer
estimated tokens than real ones.

With version 2.4.1 of the MCP SDK, a tool that returns `str` sends the text twice, in
`content` and in `structuredContent`, unless structured output is turned off.

## Consequences

- An agent that knows nothing needs two calls to see a signature, and one if it knows a name.
- The index says where things are, not how they are connected: imports between folders
  are not extracted. The evaluation will tell if agents need them.
- Folders with names such as `utils` give little information. This is also something to
  look at in the evaluation.
- The size of a part in the index is measured on the answer that `get_outline` would give,
  headings included. Counting only the symbols, a part close to the limit would be
  announced as one that fits and then be answered with an index.
