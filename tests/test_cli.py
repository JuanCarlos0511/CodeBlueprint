from __future__ import annotations

import json

import pytest

from benchmarks.goldens import FIXTURES_DIR
from codeblueprint import __version__
from codeblueprint.cli import main


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"codeblueprint {__version__}"


def test_scan_prints_v1_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["scan", str(FIXTURES_DIR / "projects" / "nestjs-api")]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["detected_environment"]["framework"] == "NestJS"
    assert {"project_root", "folder_structure", "skeleton"} <= data.keys()


def test_scan_writes_output_file(tmp_path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "out.json"
    assert main(["scan", str(FIXTURES_DIR / "lang" / "python"), "-o", str(out)]) == 0
    assert capsys.readouterr().out == ""
    assert json.loads(out.read_text(encoding="utf-8"))["project_root"] == "python"


def test_scan_rejects_missing_directory(tmp_path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["scan", str(tmp_path / "missing")]) == 2
    assert "not a directory" in capsys.readouterr().err
