import sqlite3
from pathlib import Path

from app.db_migrations import current_schema_version, run_migrations
from app.metadata_store import MetadataStore


def test_run_migrations_applies_latest_schema_version(tmp_path: Path) -> None:
    db_path = tmp_path / "mig.db"
    conn = sqlite3.connect(db_path)
    try:
        version = run_migrations(conn)
        assert version >= 5
        assert current_schema_version(conn) == version
    finally:
        conn.close()


def test_metadata_store_initializes_with_migrations(tmp_path: Path) -> None:
    store = MetadataStore(tmp_path / "meta.db")
    assert store.schema_version() >= 5
