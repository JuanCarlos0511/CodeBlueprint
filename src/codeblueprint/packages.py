"""Packages: the directories with a manifest, and the frameworks they declare (ADR-0008).

Manifests are read as data and never executed, so whatever only a build tool can
work out (variables, version catalogs, ``setup.py``) is left out. A manifest that
cannot be read still marks a package, just without frameworks.
"""

from __future__ import annotations

import json
import re
import tomllib
from collections import defaultdict
from collections.abc import Callable, Container, Iterable
from pathlib import Path, PurePosixPath
from typing import Any

from codeblueprint.models import Framework, Package

# Ecosystem -> dependency -> framework, in the order they are shown: frameworks
# built on others go first (Next.js before React).
FRAMEWORKS: dict[str, dict[str, str]] = {
    "npm": {
        "next": "Next.js",
        "nuxt": "Nuxt",
        "expo": "Expo",
        "react-native": "React Native",
        "react": "React",
        "vue": "Vue",
        "@angular/core": "Angular",
        "astro": "Astro",
        "@nestjs/core": "NestJS",
        "fastify": "Fastify",
        "express": "Express",
        "hono": "Hono",
        "koa": "Koa",
    },
    "pypi": {"fastapi": "FastAPI", "django": "Django", "flask": "Flask"},
    "go": {
        "github.com/gin-gonic/gin": "Gin",
        "github.com/labstack/echo": "Echo",
        "github.com/gofiber/fiber": "Fiber",
        "github.com/go-chi/chi": "Chi",
    },
    "cargo": {"actix-web": "Actix Web", "axum": "Axum", "rocket": "Rocket"},
    "maven": {"org.springframework.boot": "Spring Boot"},
    "pub": {"flutter": "Flutter"},
}

# Dependency name -> version as the manifest writes it (usually a string).
Dependencies = dict[str, Any]


def _package_json(text: str) -> Dependencies:
    """Not ``devDependencies``: a test server does not make a library an Express app."""
    data = json.loads(text)
    return {**(data.get("peerDependencies") or {}), **(data.get("dependencies") or {})}


def _pyproject(text: str) -> Dependencies:
    data = tomllib.loads(text)
    found = _requirements("\n".join(data.get("project", {}).get("dependencies", [])))
    poetry = _toml_table(data.get("tool", {}).get("poetry", {}).get("dependencies", {}))
    return {**found, **{_pypi_name(name): spec for name, spec in poetry.items()}}


def _requirements(text: str) -> Dependencies:
    """``fastapi[standard]>=0.115,<1 ; python_version > "3.9"  # why`` and the like."""
    found = {}
    for line in text.splitlines():
        if match := re.match(r"\s*([A-Za-z0-9][\w.-]*)\s*(?:\[[^\]]*\])?([^;#]*)", line):
            found[_pypi_name(match[1])] = match[2]
    return found


def _pypi_name(name: str) -> str:
    """``Django`` and ``django`` are the same project (PEP 503)."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _go_mod(text: str) -> Dependencies:
    found = {}
    for line in text.splitlines():
        match = re.match(r"\s*(?:require\s+)?(\S+)\s+(v\S+)", line)
        if match and "// indirect" not in line:
            found[re.sub(r"/v\d+$", "", match[1])] = match[2]
    return found


def _cargo(text: str) -> Dependencies:
    return _toml_table(tomllib.loads(text).get("dependencies", {}))


def _toml_table(table: dict[str, Any]) -> Dependencies:
    """``name = "1.0"`` or ``name = { version = "1.0", ... }``."""
    return {
        name: spec.get("version") if isinstance(spec, dict) else spec
        for name, spec in table.items()
    }


def _pom(text: str) -> Dependencies:
    """Only Spring Boot. A pattern instead of an XML parser: the file is untrusted."""
    version = re.search(
        r"<artifactId>spring-boot-(?:starter-parent|dependencies)</artifactId>"
        r"\s*<version>([^<]*)</version>",
        text,
    )
    if version is None and "<groupId>org.springframework.boot</groupId>" not in text:
        return {}
    return {"org.springframework.boot": version[1] if version else None}


def _gradle(text: str) -> Dependencies:
    plugin = re.search(
        r"""\bid[\s(]*["']org\.springframework\.boot["'][\s)]*"""
        r"""(?:version[\s(]*["']([^"']*)["'])?""",
        text,
    )
    return {"org.springframework.boot": plugin[1]} if plugin else {}


def _pubspec(text: str) -> Dependencies:
    """Only Flutter, whose version is a constraint of the environment, if any."""
    if not re.search(r"^ +flutter:\s*\n +sdk: *flutter\b", text, re.MULTILINE):
        return {}
    environment = re.search(r"^environment:[^\n]*\n((?:[ \t#][^\n]*\n|\n)*)", text, re.MULTILINE)
    version = re.search(r"^ +flutter: *(.*)", environment[1] if environment else "", re.MULTILINE)
    return {"flutter": version[1].strip("\"' ") if version else None}


# Manifest -> ecosystem and how to read its dependencies.
_READERS: dict[str, tuple[str, Callable[[str], Dependencies]]] = {
    "package.json": ("npm", _package_json),
    "pyproject.toml": ("pypi", _pyproject),
    "requirements.txt": ("pypi", _requirements),
    "go.mod": ("go", _go_mod),
    "Cargo.toml": ("cargo", _cargo),
    "pom.xml": ("maven", _pom),
    "build.gradle": ("maven", _gradle),
    "build.gradle.kts": ("maven", _gradle),
    "pubspec.yaml": ("pub", _pubspec),
}


def is_manifest(path: str) -> bool:
    return PurePosixPath(path).name in _READERS or path.endswith(".csproj")


def read_packages(root: Path, manifests: Iterable[str]) -> dict[str, Package]:
    """Path -> package, for the directories of *manifests* (relative to *root*)."""
    directories: defaultdict[str, list[str]] = defaultdict(list)
    for manifest in sorted(manifests):
        pure = PurePosixPath(manifest)
        directories[str(pure.parent)].append(pure.name)
    return {
        path: Package(path, tuple(names), _frameworks(root / path, names))
        for path, names in sorted(directories.items())
    }


def nearest_package(path: str, packages: Container[str]) -> str:
    """The closest directory above the file *path* that is in *packages*, or the root."""
    parents = map(str, PurePosixPath(path).parents)
    return next((parent for parent in parents if parent in packages), ".")


def _frameworks(directory: Path, manifests: Iterable[str]) -> tuple[Framework, ...]:
    """Frameworks declared by any of the *manifests*; the first version found is shown."""
    declared: defaultdict[tuple[str, str], list[object]] = defaultdict(list)
    for name in manifests:
        if name in _READERS:
            ecosystem, reader = _READERS[name]
            for dependency, spec in _read(directory / name, reader).items():
                declared[ecosystem, dependency].append(spec)
    found = []
    for ecosystem, known in FRAMEWORKS.items():
        for dependency, framework in known.items():
            if (ecosystem, dependency) in declared:
                versions = filter(None, map(declared_version, declared[ecosystem, dependency]))
                found.append(Framework(framework, next(versions, None)))
    return tuple(found)


def _read(manifest: Path, reader: Callable[[str], Dependencies]) -> Dependencies:
    try:
        return reader(manifest.read_text(encoding="utf-8-sig", errors="replace"))
    except (OSError, ValueError, TypeError, AttributeError, RecursionError):
        return {}  # unreadable, or not shaped like a manifest


def declared_version(spec: object) -> str | None:
    """The version in a dependency *spec*, without range operators.

    ``^4.28.1`` is ``4.28.1`` and ``>=0.115,<1`` is ``0.115``. ``None`` when there
    is no number to show: ``*``, ``latest``, ``workspace:*``, a URL, a variable or
    only an upper bound.
    """
    if not isinstance(spec, str):
        return None
    spec = re.sub(r"([<>=!~^])\s+", r"\1", spec)  # ">= 1.2" is one part, not two
    for part in re.split(r"[\s,|]+", spec):
        # The length is limited because manifests are untrusted input.
        if match := re.fullmatch(r"(?:\^|~=?|>=?|={1,3})?v?(\d[\w.*+-]{0,60})", part):
            return re.sub(r"(\.[xX*])+$", "", match[1])
    return None
