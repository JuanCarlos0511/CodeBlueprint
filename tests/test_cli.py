from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from benchmarks.goldens import FIXTURES_DIR
from codeblueprint import __version__
from codeblueprint.cli import main

MONOREPO = str(FIXTURES_DIR / "projects" / "monorepo")


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"codeblueprint {__version__}"


def test_scan_prints_text_by_default(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["scan", MONOREPO]) == 0
    out = capsys.readouterr().out
    assert out.startswith("# monorepo · 5 files · ")
    assert "\n## apps/api (typescript · Fastify 4.28.1)\n" in out


def test_scan_prints_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["scan", MONOREPO, "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert (data["schema_version"], data["root"], len(data["files"])) == (1, "monorepo", 5)


def test_scan_writes_a_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    output = tmp_path / "outline.txt"
    assert main(["scan", MONOREPO, "-o", str(output)]) == 0
    assert capsys.readouterr().out == ""
    assert output.read_text(encoding="utf-8").startswith("# monorepo · 5 files · ")


@pytest.mark.parametrize("name", ["missing", "file.py"])
def test_scan_needs_a_directory(
    name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "file.py").write_text("x = 1\n")
    assert main(["scan", str(tmp_path / name)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "not a directory" in captured.err


def test_output_is_utf8_whatever_the_locale() -> None:
    env = {**os.environ, "LC_ALL": "C", "PYTHONIOENCODING": "ascii", "PYTHONUTF8": "0"}
    command = [sys.executable, "-m", "codeblueprint", "scan", MONOREPO]
    out = subprocess.run(command, capture_output=True, check=True, env=env).stdout
    assert "·" in out.decode("utf-8")


def test_a_closed_pipe_is_not_an_error_message() -> None:
    """What ``codeblueprint scan | head -1`` does."""
    command = [sys.executable, "-m", "codeblueprint", "scan", "."]
    root = Path(__file__).resolve().parent.parent
    process = subprocess.Popen(command, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert process.stdout and process.stderr
    process.stdout.close()
    assert process.stderr.read() == b""
    process.wait()
