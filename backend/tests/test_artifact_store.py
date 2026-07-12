from pathlib import Path

from app.artifact_store import ArtifactStore


def test_artifact_store_persist_and_lookup(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / "artifacts", enabled=True)
    outputs = {
        "json": {
            "run_metadata": {
                "run_id": "run-123",
            }
        }
    }

    record = store.persist_outputs("run-123", "sample.txt", outputs)
    assert record["persisted"] is True

    index = store.get_run_index("run-123")
    assert index is not None
    assert index["run_id"] == "run-123"
    assert index["source_path"] == "sample.txt"


def test_artifact_store_disabled_mode(tmp_path: Path) -> None:
    store = ArtifactStore(root=tmp_path / "artifacts", enabled=False)
    record = store.persist_outputs("run-abc", "sample.txt", {"json": {}})

    assert record["persisted"] is False
    assert store.get_run_index("run-abc") is None
