"""Measure the v1 baseline for benchmarks B1 and B2 and write benchmarks/results/.

    uv run --group bench python -m benchmarks.run_baseline \\
        [--local NAME=PATH ...] [--skip-repos]

``--local`` adds repositories that are not public (only their numbers are
written, never file or symbol names). See benchmarks/README.md.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import platform
import subprocess
import sys
from collections import Counter
from importlib.metadata import version
from pathlib import Path

from benchmarks.goldens import Fixture, iter_fixtures
from benchmarks.metrics import LINE_WINDOW, Score, score_file
from benchmarks.oracle_python import python_symbols
from benchmarks.sources import SOURCE_LANGUAGE_BY_EXTENSION, list_source_files
from benchmarks.tokens import ENCODING, count_tokens
from benchmarks.v1 import v1_best_case, v1_project
from codeblueprint.models import CALLABLE_KINDS

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent


# --------------------------------------------------------------------------- #
# Measurements                                                                #
# --------------------------------------------------------------------------- #


def measure_fixture_files(fixtures: list[Fixture]) -> list[dict]:
    """B1, best case: v1's regex applied directly to every fixture file."""
    rows = []
    for fixture in fixtures:
        for path, expected in fixture.files.items():
            reported = v1_best_case(fixture.root / path)
            score = score_file(expected.symbols, reported or [])
            rows.append(
                {
                    "fixture": fixture.name,
                    "file": path,
                    "language": expected.language,
                    "v1_has_parser": reported is not None,
                    **score.as_dict(),
                }
            )
    return rows


def measure_projects(fixtures: list[Fixture]) -> list[dict]:
    """B1, end to end: v1 as shipped, run at each project root and package."""
    rows = []
    for fixture in fixtures:
        if not fixture.packages:
            continue
        for pkg in fixture.packages:
            scan_root = fixture.root / pkg.path
            prefix = "" if pkg.path == "." else pkg.path + "/"
            v1 = v1_project(scan_root)
            score = Score()
            in_scope = {p: e for p, e in fixture.files.items() if p.startswith(prefix)}
            for path, expected in in_scope.items():
                score += score_file(expected.symbols, v1.files.get(path[len(prefix) :], []))
            expected_pkgs = [p for p in fixture.packages if pkg.path == "." or p.path == pkg.path]
            rows.append(
                {
                    "project": fixture.name,
                    "scan_root": pkg.path,
                    "v1_detected": f"{v1.language}/{v1.framework}",
                    "expected_packages": [
                        {
                            "path": p.path,
                            "languages": list(p.languages),
                            "frameworks": [list(f) for f in p.frameworks],
                        }
                        for p in expected_pkgs
                    ],
                    "source_files": len(in_scope),
                    "files_with_v1_symbols": sum(
                        bool(v1.files.get(p[len(prefix) :])) for p in in_scope
                    ),
                    **score.as_dict(),
                }
            )
    return rows


def measure_repo(name: str, root: Path, stack: str, public: bool) -> dict:
    files = list_source_files(root)
    v1 = v1_project(root)

    by_language: dict[str, dict[str, int]] = {}
    source_tokens = 0
    python_shipped, python_best = Score(), Score()
    python_files = python_skipped = 0
    for rel in files:
        language = SOURCE_LANGUAGE_BY_EXTENSION[rel.suffix.lower()]
        text = (root / rel).read_text(encoding="utf-8", errors="replace")
        source_tokens += count_tokens(text)
        stats = by_language.setdefault(language, {"files": 0, "files_with_v1_symbols": 0})
        stats["files"] += 1
        stats["files_with_v1_symbols"] += bool(v1.files.get(rel.as_posix()))
        if language == "python":
            try:
                expected = python_symbols(text)
            except (SyntaxError, ValueError):
                python_skipped += 1
                continue
            python_files += 1
            python_shipped += score_file(expected, v1.files.get(rel.as_posix(), []))
            python_best += score_file(expected, v1_best_case(root / rel) or [])

    v1_json = json.dumps(v1.json, indent=2, ensure_ascii=False)
    tree_json = json.dumps(v1.json["folder_structure"], indent=2, ensure_ascii=False)
    result = {
        "name": name,
        "stack": stack,
        "public": public,
        "v1_detected": f"{v1.language}/{v1.framework}",
        "v1_functions": sum(len(fns) for fns in v1.files.values()),
        "source_files": len(files),
        "by_language": dict(sorted(by_language.items())),
        "b2": {
            "source_tokens": source_tokens,
            "v1_json_tokens": count_tokens(v1_json),
            "v1_tree_tokens": count_tokens(tree_json),
        },
    }
    if python_files:
        result["b1_python"] = {
            "files": python_files,
            "skipped_unparsable": python_skipped,
            "as_shipped": _strip_names(python_shipped.as_dict()),
            "regex_best_case": _strip_names(python_best.as_dict()),
        }
        if public:
            fps = Counter(fp.split(":")[0] for fp in python_best.false_positives)
            result["b1_python"]["top_false_positive_names"] = fps.most_common(10)
    return result


def _strip_names(score: dict) -> dict:
    score = dict(score)
    score["false_positives"] = len(score["false_positives"])
    score["missed"] = len(score["missed"])
    return score


# --------------------------------------------------------------------------- #
# Repositories                                                                #
# --------------------------------------------------------------------------- #


def ensure_repo(spec: dict, cache_dir: Path) -> Path:
    """Shallow checkout of ``spec['commit']`` in its own directory under *cache_dir*."""
    dest = cache_dir / spec["name"]
    if (dest / ".git").is_dir() and _git(dest, "rev-parse", "HEAD") == spec["commit"]:
        return dest
    if not (dest / ".git").is_dir():
        dest.mkdir(parents=True, exist_ok=True)
        _git(dest, "init", "-q")
        _git(dest, "remote", "add", "origin", spec["url"])
    _git(dest, "fetch", "-q", "--depth", "1", "origin", spec["commit"])
    _git(dest, "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", "FETCH_HEAD")
    return dest


def _git(cwd: Path, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed in {cwd}: {out.stderr.strip()}")
    return out.stdout.strip()


# --------------------------------------------------------------------------- #
# Report                                                                      #
# --------------------------------------------------------------------------- #


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.0f}%"


def _score_of(rows: list[dict]) -> Score:
    total = Score()
    for r in rows:
        total += Score(
            expected=r["expected"],
            expected_callables=r["expected_callables"],
            reported=r["reported"],
            matched=r["matched"],
            matched_callables=r["matched_callables"],
            exact_line=r["exact_line"],
        )
    return total


def render_markdown(results: dict) -> str:
    meta = results["meta"]
    out = [
        "# v1 baseline",
        "",
        'The "before" numbers for the README: the v1 regex engine '
        "(`src/codeblueprint/legacy/`) measured against the golden fixtures and real "
        "repositories. Generated by `benchmarks/run_baseline.py`; method in "
        "`benchmarks/README.md`.",
        "",
        f"- Date: {meta['date']} · CodeBlueprint commit `{meta['commit']}` · "
        f"Python {meta['python']} · tiktoken {meta['tiktoken']} (`{meta['encoding']}`)",
        f"- Matching window: a reported name may sit up to {meta['line_window']} lines "
        "before the real one; exact-line accuracy is counted separately.",
        "- By construction v1 reports **no classes, interfaces, types, enums or fields, no "
        "containers and no parameters**: those are 0% for every row below.",
        "",
        "## B1 · Golden fixtures, v1 regex applied to each file (best case)",
        "",
        "Detection is skipped: each file goes straight to the v1 parser for its "
        "extension (`.ts` → NestJS parser; `.tsx` has none).",
        "",
        "| File | Symbols | Callables | v1 reported | Precision | Recall (callables) "
        "| Recall (all) | Exact line |",
        "|---|--:|--:|--:|--:|--:|--:|--:|",
    ]
    rows = results["b1_fixtures"]
    for r in rows:
        reported = str(r["reported"]) if r["v1_has_parser"] else "no parser"
        out.append(
            f"| `{r['fixture']}/{r['file']}` | {r['expected']} | {r['expected_callables']} "
            f"| {reported} | {_pct(r['precision'])} | {_pct(r['recall_callables'])} "
            f"| {_pct(r['recall'])} | {_pct(r['line_accuracy'])} |"
        )
    total = _score_of(rows)
    out.append(
        f"| **Total** | **{total.expected}** | **{total.expected_callables}** "
        f"| **{total.reported}** | **{_pct(total.precision)}** "
        f"| **{_pct(total.recall_callables)}** | **{_pct(total.recall)}** "
        f"| **{_pct(total.line_accuracy)}** |"
    )

    out += ["", "### What v1 gets wrong, per file", ""]
    for r in rows:
        if not r["false_positives"] and not r["missed"]:
            continue
        out.append(f"- `{r['fixture']}/{r['file']}`")
        if r["false_positives"]:
            out.append(f"  - False positives: {', '.join(r['false_positives'])}")
        if r["missed"]:
            out.append(f"  - Missed: {', '.join(r['missed'])}")

    out += [
        "",
        "## B1 · Project fixtures, v1 as shipped (end to end)",
        "",
        "v1 run at the project root and at each package directory, like the "
        "measurements in `docs/PLAN_V2.md`.",
        "",
        "| Scan root | v1 detected | Expected | Files with v1 symbols | Precision "
        "| Recall (callables) | Recall (all) |",
        "|---|---|---|--:|--:|--:|--:|",
    ]
    for r in results["b1_projects"]:
        expected = "; ".join(
            "·".join(p["languages"] + [f"{n} {v}" for n, v in p["frameworks"]])
            for p in r["expected_packages"]
        )
        root = r["project"] + ("" if r["scan_root"] == "." else "/" + r["scan_root"])
        out.append(
            f"| `{root}` | {r['v1_detected']} | {expected} "
            f"| {r['files_with_v1_symbols']}/{r['source_files']} | {_pct(r['precision'])} "
            f"| {_pct(r['recall_callables'])} | {_pct(r['recall'])} |"
        )

    repos = results["repos"]
    if repos:
        out += [
            "",
            "## B1 · Python in real repositories (oracle: `ast`)",
            "",
            "Every `.py` file of each repository, labelled by `benchmarks/oracle_python.py`.",
            "",
            "| Repository | .py files | Symbols | As shipped: precision · recall (callables) "
            "· exact line | Regex best case: precision · recall (callables) · exact line |",
            "|---|--:|--:|---|---|",
        ]
        for repo in repos:
            b1 = repo.get("b1_python")
            if not b1:
                continue
            s, b = b1["as_shipped"], b1["regex_best_case"]
            out.append(
                f"| {_repo_label(repo)} | {b1['files']} | {s['expected']} "
                f"| {_pct(s['precision'])} · {_pct(s['recall_callables'])} · "
                f"{_pct(s['line_accuracy'])} "
                f"| {_pct(b['precision'])} · {_pct(b['recall_callables'])} · "
                f"{_pct(b['line_accuracy'])} |"
            )

        out += [
            "",
            "## Coverage in real repositories: files v1 outlines",
            "",
            "Source files (tracked, not ignored, tier-1 languages) with at least one "
            "symbol in v1's output. No oracle yet for non-Python languages, so this is "
            "coverage, not recall.",
            "",
            "| Repository | Stack | v1 detected | v1 functions | Files with v1 symbols, "
            "by language |",
            "|---|---|---|--:|---|",
        ]
        for repo in repos:
            langs = ", ".join(
                f"{lang} {s['files_with_v1_symbols']}/{s['files']}"
                for lang, s in repo["by_language"].items()
            )
            out.append(
                f"| {_repo_label(repo)} | {repo['stack']} | {repo['v1_detected']} "
                f"| {repo['v1_functions']} | {langs} |"
            )

        out += [
            "",
            f"## B2 · Tokens (`{meta['encoding']}`, an approximation)",
            "",
            "Read together with the coverage table: v1's JSON is small partly because "
            "it leaves most of the code out.",
            "",
            "| Repository | Source files | Source tokens | v1 JSON tokens | of which "
            "folder tree | v1 JSON / source |",
            "|---|--:|--:|--:|--:|--:|",
        ]
        for repo in repos:
            b2 = repo["b2"]
            ratio = b2["v1_json_tokens"] / b2["source_tokens"] if b2["source_tokens"] else None
            tree = b2["v1_tree_tokens"] / b2["v1_json_tokens"] if b2["v1_json_tokens"] else None
            out.append(
                f"| {_repo_label(repo)} | {repo['source_files']:,} | {b2['source_tokens']:,} "
                f"| {b2['v1_json_tokens']:,} | {b2['v1_tree_tokens']:,} ({_pct(tree)}) "
                f"| {_pct(ratio)} |"
            )
        out += ["", "Repositories:", ""]
        for repo in repos:
            if repo["public"]:
                out.append(f"- {repo['name']}: {repo['url']} @ `{repo['commit'][:12]}`")
            else:
                out.append(f"- {repo['name']}: private, measured locally; numbers only.")
    out.append("")
    return "\n".join(out)


def _repo_label(repo: dict) -> str:
    return repo["name"] if repo["public"] else f"{repo['name']} (private)"


# --------------------------------------------------------------------------- #
# Entry point                                                                 #
# --------------------------------------------------------------------------- #


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--local",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help="also measure a private local repository (numbers only)",
    )
    parser.add_argument("--skip-repos", action="store_true", help="fixtures only")
    parser.add_argument("--cache-dir", type=Path, default=HERE / ".cache" / "repos")
    parser.add_argument("--out-dir", type=Path, default=HERE / "results")
    args = parser.parse_args(argv)

    fixtures = iter_fixtures()
    results: dict = {
        "meta": {
            "date": dt.date.today().isoformat(),
            "commit": _git(REPO_ROOT, "describe", "--always", "--dirty"),
            "python": platform.python_version(),
            "tiktoken": version("tiktoken"),
            "encoding": ENCODING,
            "line_window": LINE_WINDOW,
            "callable_kinds": sorted(CALLABLE_KINDS),
        },
        "b1_fixtures": measure_fixture_files(fixtures),
        "b1_projects": measure_projects(fixtures),
        "repos": [],
    }

    if not args.skip_repos:
        specs = json.loads((HERE / "repos.json").read_text(encoding="utf-8"))["repos"]
        for spec in specs:
            print(f"· {spec['name']}", file=sys.stderr)
            root = ensure_repo(spec, args.cache_dir)
            row = measure_repo(spec["name"], root, spec["stack"], public=True)
            row.update(url=spec["url"], commit=spec["commit"])
            results["repos"].append(row)
        for item in args.local:
            name, _, path = item.partition("=")
            print(f"· {name} (local)", file=sys.stderr)
            results["repos"].append(measure_repo(name, Path(path), "private", public=False))

    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "v1_baseline.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (args.out_dir / "v1_baseline.md").write_text(render_markdown(results), encoding="utf-8")
    print(f"wrote {args.out_dir / 'v1_baseline.md'}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
