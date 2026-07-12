from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
backend_root_str = str(BACKEND_ROOT)
if backend_root_str not in sys.path:
    sys.path.insert(0, backend_root_str)

from app.metadata_store import MetadataStore


if __name__ == "__main__":
    db_path = Path(tempfile.gettempdir()) / "hsie_migration_check.db"
    if db_path.exists():
        db_path.unlink(missing_ok=True)
    store = MetadataStore(db_path)
    version = store.schema_version()
    if version < 4:
        raise SystemExit(f"Migration check failed: expected >=4, got {version}")
    print(f"Migration check passed: schema_version={version}")
    try:
        os.remove(db_path)
    except OSError:
        pass
