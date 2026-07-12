from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ArtifactStore:
    def __init__(self, root: Path, enabled: bool = True) -> None:
        self.root = root
        self.enabled = enabled

    def persist_outputs(self, run_id: str, source_path: str, outputs: dict[str, Any]) -> dict[str, Any]:
        if not self.enabled or not run_id.strip():
            return {"persisted": False, "run_id": run_id, "artifact_dir": None}

        run_dir = self._run_dir(run_id)
        run_dir.mkdir(parents=True, exist_ok=True)

        outputs_file = run_dir / "outputs.json"
        run_metadata_file = run_dir / "run_metadata.json"
        index_file = run_dir / "index.json"

        outputs_file.write_text(json.dumps(outputs, indent=2), encoding="utf-8")
        run_metadata = outputs.get("json", {}).get("run_metadata", {}) if isinstance(outputs, dict) else {}
        run_metadata_file.write_text(json.dumps(run_metadata, indent=2), encoding="utf-8")
        index_file.write_text(
            json.dumps(
                {
                    "stored_at": datetime.now(timezone.utc).isoformat(),
                    "run_id": run_id,
                    "source_path": source_path,
                    "files": {
                        "outputs": str(outputs_file.name),
                        "run_metadata": str(run_metadata_file.name),
                    },
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        return {
            "persisted": True,
            "run_id": run_id,
            "artifact_dir": str(run_dir),
            "index_file": str(index_file),
        }

    def get_run_index(self, run_id: str) -> dict[str, Any] | None:
        run_dir = self._run_dir(run_id)
        index_file = run_dir / "index.json"
        if not index_file.exists():
            return None
        return json.loads(index_file.read_text(encoding="utf-8"))

    def list_run_indices(self, limit: int = 50) -> list[dict[str, Any]]:
        if not self.enabled or not self.root.exists():
            return []

        indices: list[dict[str, Any]] = []
        for index_file in sorted(self.root.glob("*/index.json"), key=lambda item: item.stat().st_mtime, reverse=True):
            try:
                payload = json.loads(index_file.read_text(encoding="utf-8"))
                indices.append(payload)
            except Exception:  # noqa: BLE001 - ignore malformed historical records.
                continue
            if len(indices) >= max(1, limit):
                break
        return indices

    def _run_dir(self, run_id: str) -> Path:
        safe = "".join(ch for ch in run_id if ch.isalnum() or ch in {"-", "_"})
        return self.root / safe
