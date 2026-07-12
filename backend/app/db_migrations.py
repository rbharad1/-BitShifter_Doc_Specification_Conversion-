from __future__ import annotations

import sqlite3
from datetime import datetime, timezone


Migration = tuple[int, str, list[str]]


MIGRATIONS: list[Migration] = [
    (
        1,
        "create_runs_and_jobs",
        [
            """
            CREATE TABLE IF NOT EXISTS runs (
                run_id TEXT PRIMARY KEY,
                source_path TEXT,
                created_at TEXT,
                status TEXT,
                score REAL,
                artifact_dir TEXT,
                metadata_json TEXT
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS jobs (
                job_id TEXT PRIMARY KEY,
                job_type TEXT,
                status TEXT,
                source_path TEXT,
                run_id TEXT,
                created_at TEXT,
                updated_at TEXT,
                error TEXT,
                result_json TEXT
            )
            """,
        ],
    ),
    (
        2,
        "add_history_indexes",
        [
            "CREATE INDEX IF NOT EXISTS idx_runs_created_at ON runs(created_at)",
            "CREATE INDEX IF NOT EXISTS idx_runs_status ON runs(status)",
            "CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at)",
            "CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)",
            "CREATE INDEX IF NOT EXISTS idx_jobs_run_id ON jobs(run_id)",
        ],
    ),
    (
        3,
        "create_audit_logs",
        [
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor TEXT,
                role TEXT,
                action TEXT,
                method TEXT,
                path TEXT,
                status_code INTEGER,
                created_at TEXT,
                metadata_json TEXT
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON audit_logs(created_at)",
            "CREATE INDEX IF NOT EXISTS idx_audit_logs_path ON audit_logs(path)",
            "CREATE INDEX IF NOT EXISTS idx_audit_logs_actor ON audit_logs(actor)",
        ],
    ),
    (
        4,
        "create_alert_states",
        [
            """
            CREATE TABLE IF NOT EXISTS alert_states (
                alert_id TEXT PRIMARY KEY,
                status TEXT,
                acknowledged_by TEXT,
                note TEXT,
                updated_at TEXT,
                suppressed_until TEXT
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_alert_states_status ON alert_states(status)",
            "CREATE INDEX IF NOT EXISTS idx_alert_states_updated_at ON alert_states(updated_at)",
        ],
    ),
    (
        5,
        "create_alert_notifications",
        [
            """
            CREATE TABLE IF NOT EXISTS alert_notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_id TEXT,
                channel TEXT,
                severity TEXT,
                actor TEXT,
                note TEXT,
                dispatched_at TEXT,
                delivery_status TEXT,
                escalation_level INTEGER,
                reason TEXT,
                payload_json TEXT
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_alert_notifications_alert_id ON alert_notifications(alert_id)",
            "CREATE INDEX IF NOT EXISTS idx_alert_notifications_dispatched_at ON alert_notifications(dispatched_at)",
            "CREATE INDEX IF NOT EXISTS idx_alert_notifications_severity ON alert_notifications(severity)",
        ],
    ),
]


def ensure_migration_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )
        """
    )


def applied_versions(conn: sqlite3.Connection) -> set[int]:
    rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
    return {int(row[0]) for row in rows}


def current_schema_version(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
    if row is None or row[0] is None:
        return 0
    return int(row[0])


def run_migrations(conn: sqlite3.Connection) -> int:
    ensure_migration_table(conn)
    already_applied = applied_versions(conn)

    for version, name, statements in MIGRATIONS:
        if version in already_applied:
            continue
        for statement in statements:
            conn.execute(statement)
        conn.execute(
            "INSERT INTO schema_migrations(version, name, applied_at) VALUES(?, ?, ?)",
            (version, name, datetime.now(timezone.utc).isoformat()),
        )

    return current_schema_version(conn)
