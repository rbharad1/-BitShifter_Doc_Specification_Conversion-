from __future__ import annotations

import runpy
import sys
from pathlib import Path


def test_packaging_assets_are_present() -> None:
    root = Path.cwd()

    assert (root / "Dockerfile").is_file()
    assert (root / "docker-compose.yml").is_file()
    assert (root / ".dockerignore").is_file()
    assert (root / "Makefile").is_file()
    assert (root / "examples" / "demo_hardware_spec.txt").is_file()
    assert (root / "examples" / "demo_gold.template.json").is_file()
    assert (root / "scripts" / "demo.py").is_file()
    assert "COPY examples ./examples" in (root / "Dockerfile").read_text(encoding="utf-8")


def test_demo_script_runs_end_to_end(tmp_path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "demo.py",
            "--output",
            str(tmp_path / "output"),
            "--evaluation-output",
            str(tmp_path / "evaluation"),
        ],
    )

    runpy.run_path("scripts/demo.py", run_name="__main__")

    assert "status=PARTIAL_SUCCESS" in capsys.readouterr().out
    assert (tmp_path / "evaluation" / "evaluation_report.json").is_file()
    assert (tmp_path / "evaluation" / "evaluation_report.md").is_file()
