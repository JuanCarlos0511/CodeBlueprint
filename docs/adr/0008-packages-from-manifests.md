# 8. Packages and frameworks come from manifests, read as data

- Status: accepted (refines the `packages` of ADR-0004's model)
- Date: 2026-12-23

## Context

v1 looked for one framework at the root of the repository, so monorepos came out
as "vanilla" or "unknown". v2 splits a repository into packages. The manifests of
ten real repositories raised the questions this record settles: one has 20
packages, two have a directory with two manifests, and two Flutter apps hold a
third of the source files of a repository, almost all of them in languages
without an outline.

## Decision

1. **A package is a directory with a manifest,** and each file belongs to the
   nearest one above it. Files above every manifest belong to the root.
2. **All the manifests of a directory count.** The model lists them in
   `manifests`, instead of one in `manifest`, and frameworks come from all.
3. **A framework is a known dependency that a manifest declares.** The list is
   data (`FRAMEWORKS` in `packages.py`). `devDependencies` do not count: a library
   that tests itself with Express is not an Express application.
4. **The version is the declared one,** not the one a lockfile resolves, so it
   does not depend on which package manager is used.
5. **Manifests are untrusted data.** Nothing is executed and sizes are limited.
   Spring Boot is found with a pattern instead of an XML parser. A manifest that
   cannot be read still marks a package.
6. **Packages without an outline are shown** with a count of their files per
   language, so a reader knows that a Flutter app exists and where.

## Alternatives considered

- **Workspace definitions** (`workspaces`, `pnpm-workspace.yaml`, Cargo
  members...): exact for one tool, but each tool has its own, and mixed
  repositories have none that covers everything.
- **One manifest by priority:** hides the others from the reader.
- **Running the package manager** (`npm ls`, `gradle dependencies`): precise, but
  it executes code of the repository.
- **Showing packages without an outline only in the totals:** saves one line per
  package and hides whole applications.

## Consequences

- What only a build tool knows is missing: Gradle version catalogs, versions kept
  in variables (shown without a number), dependencies in `setup.py`.
- Svelte is not listed because its projects declare it in `devDependencies`.
- A new framework is one line in `FRAMEWORKS` and one test case.
