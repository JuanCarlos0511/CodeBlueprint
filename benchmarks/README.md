# Benchmarks

Numbers behind the README claims. Benchmark IDs follow `docs/PLAN_V2.md` (section 4).

| ID | Question | Ground truth |
|---|---|---|
| B1 | Does the outline contain the right symbols, and only those? | Golden fixtures (`tests/fixtures/`, hand-labelled) and, in real repositories, independent parsers: the standard library's `ast` for Python (`oracle_python.py`) and the TypeScript compiler for TypeScript and JavaScript (`oracle_typescript.py`). |
| B2 | How many tokens does the outline cost compared with the source? | `tiktoken` `o200k_base`, a public approximation of the tokenizers agents use. |

The current results are the **v1 baseline** (the "before"): `results/v1_baseline.md`
(tables) and `results/v1_baseline.json` (every number, plus the false positives
and misses for each fixture file).

## Accuracy of the engine (B1)

```bash
npm ci --prefix benchmarks/typescript        # once; needs Node.js
uv run python -m benchmarks.accuracy         # the public repositories
uv run python -m benchmarks.accuracy PATH    # any other project
```

It prints, for each project, how many symbols the referees find, how many the
engine reports identically (kind, name, container, line and signature) and every
difference. `rejected` counts the files that the referee itself cannot parse. The
referees share no code with the engine. The version of the TypeScript compiler is
pinned in `typescript/package-lock.json`.

## Reproduce the v1 baseline

```bash
uv sync --group bench
uv run --group bench python -m benchmarks.run_baseline            # fixtures + public repos
uv run --group bench python -m benchmarks.run_baseline --skip-repos
uv run --group bench python -m benchmarks.run_baseline --local NAME=PATH   # add a private repo
```

Public repositories are listed in `repos.json`, pinned by commit, and checked out
shallowly into `benchmarks/.cache/` (git-ignored). They are only read, never
built or executed. Private repositories passed with `--local` contribute numbers
only: no file or symbol names are written for them.

## Method

**Matching (B1).** v1 reports `(name, line)` per function. A report matches an
expected symbol with the same name whose line is at most 5 lines after the
reported one, because v1 reports where its regex match starts (a decorator, or
a blank line before the definition). Each expected symbol matches once, closest
first. Then:

- *precision* = matched / reported;
- *recall (callables)* = matched functions and methods / expected functions and methods;
- *recall (all)* = matched / all expected symbols, including classes,
  interfaces, types, enums and fields, which v1 cannot report;
- *exact line* = matches on the exact line / matches.

**Best case vs as shipped.** "Best case" skips v1's project detection and sends
each file to the v1 parser for its extension, to isolate the regexes. "As
shipped" runs v1 the way a user does: one environment detected at the root.

**What counts as source (B2 and coverage).** Files tracked by git or untracked
but not ignored, in the tier-1 languages (TypeScript, JavaScript, Python, Go,
Java, Rust, C#, Dart), outside the same ignored directories v1 uses, excluding
`*.min.js` and files over 1 MB. "v1 JSON tokens" counts the file v1 writes,
exactly as written (`indent=2`); "folder tree" is the `folder_structure` part
of it.

**Limits.** The fixtures are small and were written to contain v1's known
failure modes, so their totals describe those failure modes, not an average
repository. Outside Python there is no oracle for real repositories yet, so
those rows report coverage (files with at least one symbol), not precision or
recall.
