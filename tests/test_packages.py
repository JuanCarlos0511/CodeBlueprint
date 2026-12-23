"""Packages and frameworks read from manifests (ADR-0008)."""

from __future__ import annotations

from pathlib import Path

import pytest

from codeblueprint.packages import declared_version, nearest_package, read_packages

GO_MOD = """module example.com/shop
go 1.21
require github.com/labstack/echo/v4 v4.11.1
require (
\tgithub.com/gin-gonic/gin v1.10.0
\tgithub.com/go-chi/chi/v5 v5.0.1 // indirect
)
"""
POM = """<project><parent>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-parent</artifactId>
  <version>{version}</version>
</parent></project>"""
PUBSPEC = """name: shop
environment:
  sdk: ^3.9.2
{constraint}
dependencies:
  flutter:
    sdk: flutter
"""


@pytest.mark.parametrize(
    ("manifest", "text", "frameworks"),
    [
        # Next.js is built on React, so it goes first whatever the order in the file.
        (
            "package.json",
            '{"dependencies": {"react": "^18.2.0", "next": "13.3.2-canary.13"}}',
            [("Next.js", "13.3.2-canary.13"), ("React", "18.2.0")],
        ),
        # A component library declares React as a peer; Express is only its test server.
        (
            "package.json",
            '{"peerDependencies": {"react": ">=18"}, "devDependencies": {"express": "^4.18.0"}}',
            [("React", "18")],
        ),
        (
            "package.json",
            '{"dependencies": {"react": "^19.1.0"}, "peerDependencies": {"react": ">=18"}}',
            [("React", "19.1.0")],
        ),
        (
            "package.json",
            '{"dependencies": {"vue": "workspace:*"}, "peerDependencies": null}',
            [("Vue", None)],
        ),
        (
            "pyproject.toml",
            "[project]\ndependencies = [\"fastapi[standard]>=0.115,<1; python_version > '3.9'\"]\n",
            [("FastAPI", "0.115")],
        ),
        (
            "pyproject.toml",
            '[tool.poetry.dependencies]\nDjango = {version = "~5.1", extras = ["argon2"]}\n',
            [("Django", "5.1")],
        ),
        (
            "requirements.txt",
            "# web\n-r base.txt\nDjango >= 4.2, < 5  # LTS\nflask\ngit+https://x.test/fastapi.git\n",
            [("Django", "4.2"), ("Flask", None)],
        ),
        ("go.mod", GO_MOD, [("Gin", "1.10.0"), ("Echo", "4.11.1")]),
        (
            "Cargo.toml",
            '[dependencies]\naxum = { workspace = true }\nactix-web = "4.9"\n',
            [("Actix Web", "4.9"), ("Axum", None)],
        ),
        ("pom.xml", POM.format(version="4.2.0"), [("Spring Boot", "4.2.0")]),
        ("pom.xml", POM.format(version="${boot3.version}"), [("Spring Boot", None)]),
        (
            "pom.xml",  # with the parent of a company instead of Spring's
            "<dependency><groupId>org.springframework.boot</groupId></dependency>",
            [("Spring Boot", None)],
        ),
        ("pom.xml", "<project><artifactId>shop</artifactId></project>", []),
        (
            "build.gradle",
            "plugins {\n  id 'java'\n  id 'org.springframework.boot' version '4.2.0'\n}\n",
            [("Spring Boot", "4.2.0")],
        ),
        (
            "build.gradle.kts",
            'plugins { id("org.springframework.boot") version "4.2.0" }\n',
            [("Spring Boot", "4.2.0")],
        ),
        ("pubspec.yaml", PUBSPEC.format(constraint=""), [("Flutter", None)]),
        (
            "pubspec.yaml",
            PUBSPEC.format(constraint='  flutter: ">=3.32.0"'),
            [("Flutter", "3.32.0")],
        ),
        ("pubspec.yaml", "name: cli\ndependencies:\n  args: ^2.5.0\n", []),
        ("Shop.csproj", "<Project/>", []),
    ],
)
def test_frameworks_of_a_manifest(
    manifest: str, text: str, frameworks: list[tuple[str, str | None]], tmp_path: Path
) -> None:
    (tmp_path / manifest).write_text(text, encoding="utf-8")
    [package] = read_packages(tmp_path, [manifest]).values()
    assert (package.path, package.manifests) == (".", (manifest,))
    assert [(f.name, f.version) for f in package.frameworks] == frameworks


@pytest.mark.parametrize(
    ("manifest", "content"),
    [
        ("package.json", b"{ not json"),
        ("package.json", b"[]"),
        ("package.json", b'{"dependencies": ["react"]}'),
        ("package.json", b"[" * 100_000),  # deeper than the recursion limit
        ("pyproject.toml", b"[project\n"),
        ("pyproject.toml", b"[project]\ndependencies = 3\n"),
        ("Cargo.toml", b"\xff\xfe\x00"),
    ],
)
def test_a_broken_manifest_still_marks_a_package(
    manifest: str, content: bytes, tmp_path: Path
) -> None:
    (tmp_path / manifest).write_bytes(content)
    [package] = read_packages(tmp_path, [manifest]).values()
    assert package.manifests == (manifest,)
    assert package.frameworks == ()


def test_several_manifests_make_one_package(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text('{"dependencies": {"react": "^19.0.0"}}')
    (tmp_path / "pyproject.toml").write_text('[project]\ndependencies = ["django"]\n')
    (tmp_path / "requirements.txt").write_text("django==5.1.2\n")
    names = ("package.json", "pyproject.toml", "requirements.txt")
    [package] = read_packages(tmp_path, names).values()
    assert package.manifests == names
    # Only requirements.txt gives a version of Django.
    assert [(f.name, f.version) for f in package.frameworks] == [
        ("React", "19.0.0"),
        ("Django", "5.1.2"),
    ]


@pytest.mark.parametrize(
    ("path", "package"),
    [
        ("apps/api/src/server.ts", "apps/api"),
        ("apps/api/plugins/auth.ts", "apps/api/plugins"),
        ("apps/api-client/index.ts", "."),  # not inside apps/api
        ("main.py", "."),
    ],
)
def test_nearest_package(path: str, package: str) -> None:
    assert nearest_package(path, {".", "apps/api", "apps/api/plugins"}) == package


@pytest.mark.parametrize(
    ("spec", "version"),
    [
        ("^4.28.1", "4.28.1"),
        ("~=0.115", "0.115"),
        ("==0.115.6", "0.115.6"),
        (">=0.141.1,<1.0.0", "0.141.1"),
        (">= 18 < 20", "18"),
        ("18 || 19", "18"),
        ("18.x", "18"),
        ("1.*", "1"),
        ("!=1.0,>=0.9", "0.9"),
        ("v1.10.0", "1.10.0"),
        ("5.0.0-rc.1", "5.0.0-rc.1"),
        # Nothing to show: no number, only an upper bound, or not a version.
        ("*", None),
        ("latest", None),
        ("canary-3", None),
        ("< 2.0", None),
        ("workspace:^1.0.0", None),
        ("https://x.test/pkg-1.2.3.tgz", None),
        ("", None),
        (None, None),
        (3, None),
        ("1" + ".x" * 200_000 + "y", None),  # must not take quadratic time
    ],
)
def test_declared_version(spec: object, version: str | None) -> None:
    assert declared_version(spec) == version
