"""Run artifact directory management."""

from __future__ import annotations

from pathlib import Path

REQUIRED_RUN_DIRECTORIES: tuple[str, ...] = (
    "diagrams/subsystems",
    "intermediate",
    "rendered",
)


class RunArtifactManager:
    """Create and expose the deterministic output package structure."""

    def __init__(self, output_root: Path) -> None:
        self.output_root = output_root

    def create_run_directory(self, run_id: str) -> Path:
        """Create the output package directory for a run."""

        run_dir = self.output_root / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        for relative in REQUIRED_RUN_DIRECTORIES:
            (run_dir / relative).mkdir(parents=True, exist_ok=True)
        return run_dir
