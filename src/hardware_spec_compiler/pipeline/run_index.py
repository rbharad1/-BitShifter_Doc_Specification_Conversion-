"""Persistent run index for CLI and API run management."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.orchestration.state import CompilationStatus

INDEX_FILENAME = "run_index.json"


class RunRecord(BaseModel):
    """Metadata for a completed compiler run."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    run_id: str = Field(min_length=1)
    status: CompilationStatus
    output_directory: Path
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    warnings: list[str] = Field(default_factory=list)
    artifacts: list[str] = Field(default_factory=list)


class RunIndex:
    """Small JSON-backed index of compiler runs under one output root."""

    def __init__(self, output_root: Path) -> None:
        self.output_root = output_root
        self.index_path = output_root / INDEX_FILENAME

    def record_run(
        self,
        run_id: str,
        status: CompilationStatus,
        output_directory: Path,
        warnings: list[str],
    ) -> RunRecord:
        """Record a run and its currently available artifacts."""

        records = {record.run_id: record for record in self.list_runs()}
        record = RunRecord(
            run_id=run_id,
            status=status,
            output_directory=output_directory,
            warnings=warnings,
            artifacts=_artifact_paths(output_directory),
        )
        records[run_id] = record
        self._write(list(records.values()))
        return record

    def list_runs(self) -> list[RunRecord]:
        """Return indexed runs sorted by creation time."""

        if not self.index_path.is_file():
            return []
        payload = json.loads(self.index_path.read_text(encoding="utf-8"))
        records = [RunRecord.model_validate(item) for item in payload]
        return sorted(records, key=lambda record: record.created_at)

    def get_run(self, run_id: str) -> RunRecord | None:
        """Return one indexed run if present."""

        for record in self.list_runs():
            if record.run_id == run_id:
                return record
        return None

    def artifact_path(self, run_id: str, artifact: str) -> Path | None:
        """Resolve a known artifact path inside a run directory."""

        record = self.get_run(run_id)
        if record is None:
            return None
        relative = PurePosixPath(artifact)
        if relative.is_absolute() or ".." in relative.parts:
            return None
        normalized = relative.as_posix()
        if normalized not in record.artifacts:
            return None
        path = (record.output_directory / Path(*relative.parts)).resolve()
        run_root = record.output_directory.resolve()
        if path == run_root or run_root not in path.parents:
            return None
        return path if path.is_file() else None

    def _write(self, records: list[RunRecord]) -> None:
        self.output_root.mkdir(parents=True, exist_ok=True)
        payload = [record.model_dump(mode="json") for record in records]
        self.index_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _artifact_paths(run_dir: Path) -> list[str]:
    if not run_dir.is_dir():
        return []
    return sorted(
        path.relative_to(run_dir).as_posix() for path in run_dir.rglob("*") if path.is_file()
    )
