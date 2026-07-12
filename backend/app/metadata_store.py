from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any

from app.db_migrations import current_schema_version, run_migrations


class MetadataStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._schema_version = self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> int:
        with self._connect() as conn:
            return run_migrations(conn)

    def schema_version(self) -> int:
        with self._connect() as conn:
            self._schema_version = current_schema_version(conn)
        return self._schema_version

    def upsert_run(
        self,
        run_id: str,
        source_path: str,
        status: str,
        artifact_dir: str | None,
        metadata_json: str,
        score: float | None = None,
        created_at: str | None = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO runs(run_id, source_path, created_at, status, score, artifact_dir, metadata_json)
                VALUES(?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    source_path=excluded.source_path,
                    status=excluded.status,
                    score=excluded.score,
                    artifact_dir=excluded.artifact_dir,
                    metadata_json=excluded.metadata_json
                """,
                (
                    run_id,
                    source_path,
                    created_at or datetime.now(timezone.utc).isoformat(),
                    status,
                    score,
                    artifact_dir,
                    metadata_json,
                ),
            )

    def upsert_job(self, job: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO jobs(job_id, job_type, status, source_path, run_id, created_at, updated_at, error, result_json)
                VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    status=excluded.status,
                    run_id=excluded.run_id,
                    updated_at=excluded.updated_at,
                    error=excluded.error,
                    result_json=excluded.result_json
                """,
                (
                    str(job.get("job_id", "")),
                    str(job.get("job_type", "")),
                    str(job.get("status", "")),
                    str(job.get("source_path", "")),
                    str(job.get("run_id", "")) or None,
                    str(job.get("created_at", datetime.now(timezone.utc).isoformat())),
                    str(job.get("updated_at", datetime.now(timezone.utc).isoformat())),
                    str(job.get("error", "")) or None,
                    str(job.get("result_json", "{}")),
                ),
            )

    def list_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT run_id, source_path, created_at, status, score, artifact_dir FROM runs ORDER BY created_at DESC LIMIT ?",
                (max(1, limit),),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_jobs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT job_id, job_type, status, source_path, run_id, created_at, updated_at, error FROM jobs ORDER BY created_at DESC LIMIT ?",
                (max(1, limit),),
            ).fetchall()
        return [dict(row) for row in rows]

    def summarize_operations(self, window_hours: int = 24) -> dict[str, Any]:
        bounded_window = max(1, int(window_hours))
        threshold = (datetime.now(timezone.utc) - timedelta(hours=bounded_window)).isoformat()

        with self._connect() as conn:
            run_total = conn.execute("SELECT COUNT(*) FROM runs WHERE created_at >= ?", (threshold,)).fetchone()[0]
            job_total = conn.execute("SELECT COUNT(*) FROM jobs WHERE created_at >= ?", (threshold,)).fetchone()[0]
            audit_total = conn.execute("SELECT COUNT(*) FROM audit_logs WHERE created_at >= ?", (threshold,)).fetchone()[0]

            run_status_rows = conn.execute(
                "SELECT status, COUNT(*) AS count FROM runs WHERE created_at >= ? GROUP BY status",
                (threshold,),
            ).fetchall()
            job_status_rows = conn.execute(
                "SELECT status, COUNT(*) AS count FROM jobs WHERE created_at >= ? GROUP BY status",
                (threshold,),
            ).fetchall()
            audit_status_rows = conn.execute(
                "SELECT status_code, COUNT(*) AS count FROM audit_logs WHERE created_at >= ? GROUP BY status_code",
                (threshold,),
            ).fetchall()
            recent_failed_jobs = conn.execute(
                "SELECT job_id, status, source_path, updated_at, error FROM jobs WHERE created_at >= ? AND status = 'failed' ORDER BY updated_at DESC LIMIT 5",
                (threshold,),
            ).fetchall()
            top_audit_paths = conn.execute(
                "SELECT path, COUNT(*) AS count FROM audit_logs WHERE created_at >= ? GROUP BY path ORDER BY count DESC, path ASC LIMIT 5",
                (threshold,),
            ).fetchall()

        return {
            "window_hours": bounded_window,
            "run_total": int(run_total),
            "job_total": int(job_total),
            "audit_total": int(audit_total),
            "run_status_counts": {str(row[0] or "unknown"): int(row[1]) for row in run_status_rows},
            "job_status_counts": {str(row[0] or "unknown"): int(row[1]) for row in job_status_rows},
            "audit_status_counts": {str(row[0]): int(row[1]) for row in audit_status_rows},
            "recent_failed_jobs": [dict(row) for row in recent_failed_jobs],
            "top_audit_paths": [dict(row) for row in top_audit_paths],
        }

    def list_stale_jobs(self, stale_job_minutes: int = 30, limit: int = 10) -> list[dict[str, Any]]:
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=max(1, int(stale_job_minutes)))).isoformat()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT job_id, status, source_path, updated_at FROM jobs WHERE status IN ('queued', 'running') AND updated_at < ? ORDER BY updated_at ASC LIMIT ?",
                (cutoff, max(1, int(limit))),
            ).fetchall()
        return [dict(row) for row in rows]

    def _notification_summary_map(self, alert_ids: list[str]) -> dict[str, dict[str, Any]]:
        normalized = [str(alert_id) for alert_id in alert_ids if str(alert_id).strip()]
        if not normalized:
            return {}
        placeholders = ",".join("?" for _ in normalized)
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT alert_id, COUNT(*) AS notification_count, MAX(dispatched_at) AS last_notified_at
                FROM alert_notifications
                WHERE alert_id IN ({placeholders})
                GROUP BY alert_id
                """,
                tuple(normalized),
            ).fetchall()
        return {
            str(row["alert_id"]): {
                "notification_count": int(row["notification_count"] or 0),
                "last_notified_at": row["last_notified_at"],
            }
            for row in rows
        }

    def evaluate_operations_alerts(
        self,
        window_hours: int = 24,
        failed_jobs_threshold: int = 1,
        audit_error_threshold: int = 3,
        stale_job_minutes: int = 30,
    ) -> dict[str, Any]:
        summary = self.summarize_operations(window_hours=window_hours)
        alerts: list[dict[str, Any]] = []
        now = datetime.now(timezone.utc)

        failed_jobs = int(summary.get("job_status_counts", {}).get("failed", 0))
        if failed_jobs >= max(1, int(failed_jobs_threshold)):
            alerts.append(
                {
                    "alert_id": "failed_jobs_threshold",
                    "severity": "high",
                    "category": "jobs",
                    "message": f"Failed jobs in the last {window_hours}h reached {failed_jobs}",
                    "metric_value": failed_jobs,
                    "threshold": max(1, int(failed_jobs_threshold)),
                    "context": {"recent_failed_jobs": summary.get("recent_failed_jobs", [])},
                }
            )

        audit_error_total = 0
        for status_code, count in summary.get("audit_status_counts", {}).items():
            try:
                numeric_status = int(status_code)
            except ValueError:
                continue
            if numeric_status >= 400:
                audit_error_total += int(count)
        if audit_error_total >= max(1, int(audit_error_threshold)):
            alerts.append(
                {
                    "alert_id": "audit_error_threshold",
                    "severity": "medium",
                    "category": "audit",
                    "message": f"HTTP 4xx/5xx audit events in the last {window_hours}h reached {audit_error_total}",
                    "metric_value": audit_error_total,
                    "threshold": max(1, int(audit_error_threshold)),
                    "context": {"audit_status_counts": summary.get("audit_status_counts", {})},
                }
            )

        stale_jobs = self.list_stale_jobs(stale_job_minutes=stale_job_minutes, limit=10)
        if stale_jobs:
            alerts.append(
                {
                    "alert_id": "stale_jobs_detected",
                    "severity": "medium",
                    "category": "jobs",
                    "message": f"Detected {len(stale_jobs)} queued/running jobs older than {stale_job_minutes} minutes",
                    "metric_value": len(stale_jobs),
                    "threshold": max(1, int(stale_job_minutes)),
                    "context": {"stale_jobs": stale_jobs},
                }
            )

        state_map = self.get_alert_state_map([str(item.get("alert_id", "")) for item in alerts])
        for alert in alerts:
            state = state_map.get(str(alert.get("alert_id", "")))
            if state is None:
                continue
            suppressed_until_raw = state.get("suppressed_until")
            suppressed_active = False
            if suppressed_until_raw:
                try:
                    suppressed_active = datetime.fromisoformat(str(suppressed_until_raw)) > now
                except ValueError:
                    suppressed_active = False
            alert["status"] = str(state.get("status", "open") or "open")
            alert["acknowledged_by"] = state.get("acknowledged_by")
            alert["note"] = state.get("note")
            alert["suppressed_until"] = suppressed_until_raw
            alert["is_suppressed_active"] = suppressed_active

        return {
            "window_hours": max(1, int(window_hours)),
            "total_alerts": len(alerts),
            "alerts": alerts,
        }

    def plan_alert_notifications(
        self,
        window_hours: int = 24,
        failed_jobs_threshold: int = 1,
        audit_error_threshold: int = 3,
        stale_job_minutes: int = 30,
        notify_on_severities: tuple[str, ...] = ("high", "medium"),
        cooldown_minutes: int = 60,
        escalation_minutes: int = 120,
        channel: str = "ops_log",
    ) -> dict[str, Any]:
        alerts_payload = self.evaluate_operations_alerts(
            window_hours=window_hours,
            failed_jobs_threshold=failed_jobs_threshold,
            audit_error_threshold=audit_error_threshold,
            stale_job_minutes=stale_job_minutes,
        )
        allowed_severities = {item.strip().lower() for item in notify_on_severities if item.strip()}
        notification_map = self._notification_summary_map([str(item.get("alert_id", "")) for item in alerts_payload.get("alerts", [])])
        now = datetime.now(timezone.utc)
        notification_items: list[dict[str, Any]] = []
        eligible = 0

        for alert in alerts_payload.get("alerts", []):
            alert_id = str(alert.get("alert_id", ""))
            severity = str(alert.get("severity", "info")).lower()
            status = str(alert.get("status", "open") or "open").lower()
            summary = notification_map.get(alert_id, {})
            last_notified_at_raw = summary.get("last_notified_at")
            notification_count = int(summary.get("notification_count", 0))
            cooldown_active = False
            escalation_due = False
            escalation_level = 0
            reason = "eligible"

            last_notified_at: datetime | None = None
            if last_notified_at_raw:
                try:
                    last_notified_at = datetime.fromisoformat(str(last_notified_at_raw))
                except ValueError:
                    last_notified_at = None

            if last_notified_at is not None:
                cooldown_active = last_notified_at > (now - timedelta(minutes=max(1, int(cooldown_minutes))))
                escalation_due = last_notified_at <= (now - timedelta(minutes=max(1, int(escalation_minutes))))

            if notification_count > 0:
                escalation_level = 2 if escalation_due else 1

            suppressed_active = bool(alert.get("is_suppressed_active", False))
            should_notify = True
            if severity not in allowed_severities:
                should_notify = False
                reason = "severity not configured"
            elif suppressed_active:
                should_notify = False
                reason = "suppressed"
            elif cooldown_active:
                should_notify = False
                reason = "cooldown active"
            elif status == "acknowledged" and severity != "high":
                should_notify = False
                reason = "acknowledged without escalation"
            elif escalation_due:
                escalation_level = max(escalation_level, 2)
                reason = "escalation due"

            if should_notify:
                eligible += 1

            notification_items.append(
                {
                    "alert_id": alert_id,
                    "severity": severity,
                    "channel": channel,
                    "should_notify": should_notify,
                    "cooldown_active": cooldown_active,
                    "escalation_due": escalation_due,
                    "escalation_level": escalation_level,
                    "notification_count": notification_count,
                    "last_notified_at": last_notified_at_raw,
                    "reason": reason,
                    "context": {
                        "message": alert.get("message", ""),
                        "status": status,
                        "metric_value": alert.get("metric_value"),
                        "threshold": alert.get("threshold"),
                    },
                }
            )

        return {
            "window_hours": max(1, int(window_hours)),
            "total_candidates": len(notification_items),
            "total_eligible": eligible,
            "policy": {
                "notify_on_severities": sorted(allowed_severities),
                "cooldown_minutes": max(1, int(cooldown_minutes)),
                "escalation_minutes": max(1, int(escalation_minutes)),
                "channel": channel,
            },
            "notifications": notification_items,
        }

    def record_alert_notification(
        self,
        alert_id: str,
        channel: str,
        severity: str,
        actor: str,
        note: str,
        delivery_status: str,
        escalation_level: int,
        reason: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        record = {
            "alert_id": str(alert_id),
            "channel": str(channel),
            "severity": str(severity),
            "actor": str(actor),
            "note": str(note),
            "dispatched_at": datetime.now(timezone.utc).isoformat(),
            "delivery_status": str(delivery_status),
            "escalation_level": int(escalation_level),
            "reason": str(reason),
            "payload": payload or {},
        }
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO alert_notifications(
                    alert_id, channel, severity, actor, note, dispatched_at, delivery_status, escalation_level, reason, payload_json
                )
                VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record["alert_id"],
                    record["channel"],
                    record["severity"],
                    record["actor"],
                    record["note"],
                    record["dispatched_at"],
                    record["delivery_status"],
                    record["escalation_level"],
                    record["reason"],
                    json.dumps(record["payload"], ensure_ascii=True),
                ),
            )
            record["id"] = int(cursor.lastrowid or 0)
        return record

    def list_alert_notifications(self, limit: int = 100, alert_id: str | None = None) -> list[dict[str, Any]]:
        conditions: list[str] = []
        params: list[Any] = []
        if alert_id:
            conditions.append("alert_id = ?")
            params.append(str(alert_id))
        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT id, alert_id, channel, severity, actor, note, dispatched_at, delivery_status, escalation_level, reason, payload_json FROM alert_notifications {where_clause} ORDER BY dispatched_at DESC LIMIT ?",
                (*params, max(1, int(limit))),
            ).fetchall()
        payloads: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            raw_payload = str(item.get("payload_json", "{}") or "{}")
            try:
                item["payload"] = json.loads(raw_payload)
            except json.JSONDecodeError:
                item["payload"] = {}
            item.pop("payload_json", None)
            payloads.append(item)
        return payloads

    def dispatch_alert_notifications(
        self,
        actor: str,
        note: str,
        window_hours: int = 24,
        failed_jobs_threshold: int = 1,
        audit_error_threshold: int = 3,
        stale_job_minutes: int = 30,
        notify_on_severities: tuple[str, ...] = ("high", "medium"),
        cooldown_minutes: int = 60,
        escalation_minutes: int = 120,
        channel: str = "ops_log",
    ) -> dict[str, Any]:
        plan = self.plan_alert_notifications(
            window_hours=window_hours,
            failed_jobs_threshold=failed_jobs_threshold,
            audit_error_threshold=audit_error_threshold,
            stale_job_minutes=stale_job_minutes,
            notify_on_severities=notify_on_severities,
            cooldown_minutes=cooldown_minutes,
            escalation_minutes=escalation_minutes,
            channel=channel,
        )
        dispatched: list[dict[str, Any]] = []
        for item in plan.get("notifications", []):
            if not bool(item.get("should_notify", False)):
                continue
            dispatched.append(
                self.record_alert_notification(
                    alert_id=str(item.get("alert_id", "")),
                    channel=channel,
                    severity=str(item.get("severity", "info")),
                    actor=actor,
                    note=note,
                    delivery_status="simulated",
                    escalation_level=int(item.get("escalation_level", 0)),
                    reason=str(item.get("reason", "eligible")),
                    payload=dict(item.get("context", {})),
                )
            )
        return {
            "window_hours": int(plan.get("window_hours", max(1, int(window_hours)))),
            "dispatched_count": len(dispatched),
            "total_candidates": int(plan.get("total_candidates", 0)),
            "total_eligible": int(plan.get("total_eligible", 0)),
            "notifications": dispatched,
        }

    def upsert_alert_state(
        self,
        alert_id: str,
        status: str,
        actor: str,
        note: str = "",
        suppressed_until: str | None = None,
    ) -> dict[str, Any]:
        payload = {
            "alert_id": str(alert_id),
            "status": str(status),
            "acknowledged_by": str(actor),
            "note": str(note),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "suppressed_until": suppressed_until,
        }
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO alert_states(alert_id, status, acknowledged_by, note, updated_at, suppressed_until)
                VALUES(?, ?, ?, ?, ?, ?)
                ON CONFLICT(alert_id) DO UPDATE SET
                    status=excluded.status,
                    acknowledged_by=excluded.acknowledged_by,
                    note=excluded.note,
                    updated_at=excluded.updated_at,
                    suppressed_until=excluded.suppressed_until
                """,
                (
                    payload["alert_id"],
                    payload["status"],
                    payload["acknowledged_by"],
                    payload["note"],
                    payload["updated_at"],
                    payload["suppressed_until"],
                ),
            )
        return payload

    def clear_alert_state(self, alert_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM alert_states WHERE alert_id = ?", (str(alert_id),))

    def list_alert_states(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT alert_id, status, acknowledged_by, note, updated_at, suppressed_until FROM alert_states ORDER BY updated_at DESC LIMIT ?",
                (max(1, int(limit)),),
            ).fetchall()
        return [dict(row) for row in rows]

    def normalize_alert_states(self, active_alert_ids: set[str], auto_clear_acknowledged: bool = True) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        states = self.list_alert_states(limit=1000)
        removed_states = 0
        normalized_states = 0

        for state in states:
            alert_id = str(state.get("alert_id", ""))
            status = str(state.get("status", "open") or "open")
            suppressed_until = state.get("suppressed_until")

            if status == "suppressed" and suppressed_until:
                try:
                    if datetime.fromisoformat(str(suppressed_until)) <= now:
                        self.upsert_alert_state(alert_id=alert_id, status="acknowledged", actor=str(state.get("acknowledged_by", "system") or "system"), note=str(state.get("note", "suppression expired") or "suppression expired"), suppressed_until=None)
                        normalized_states += 1
                        continue
                except ValueError:
                    self.upsert_alert_state(alert_id=alert_id, status="acknowledged", actor=str(state.get("acknowledged_by", "system") or "system"), note=str(state.get("note", "invalid suppression timestamp cleared") or "invalid suppression timestamp cleared"), suppressed_until=None)
                    normalized_states += 1
                    continue

            if alert_id not in active_alert_ids and (status == "suppressed" or (status == "acknowledged" and auto_clear_acknowledged)):
                self.clear_alert_state(alert_id)
                removed_states += 1

        refreshed_states = self.list_alert_states(limit=1000)
        return {
            "total_states": len(refreshed_states),
            "removed_states": removed_states,
            "normalized_states": normalized_states,
            "states": refreshed_states,
        }

    def get_alert_state_map(self, alert_ids: list[str]) -> dict[str, dict[str, Any]]:
        normalized = [str(alert_id) for alert_id in alert_ids if str(alert_id).strip()]
        if not normalized:
            return {}
        placeholders = ",".join("?" for _ in normalized)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT alert_id, status, acknowledged_by, note, updated_at, suppressed_until FROM alert_states WHERE alert_id IN ({placeholders})",
                tuple(normalized),
            ).fetchall()
        return {str(row["alert_id"]): dict(row) for row in rows}

    def add_audit_log(
        self,
        actor: str,
        role: str,
        action: str,
        method: str,
        path: str,
        status_code: int,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs(actor, role, action, method, path, status_code, created_at, metadata_json)
                VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    actor,
                    role,
                    action,
                    method,
                    path,
                    int(status_code),
                    datetime.now(timezone.utc).isoformat(),
                    json.dumps(metadata or {}, ensure_ascii=True),
                ),
            )

    def list_audit_logs(
        self,
        limit: int = 100,
        role: str | None = None,
        actor: str | None = None,
        path_prefix: str | None = None,
        status_code: int | None = None,
    ) -> list[dict[str, Any]]:
        conditions: list[str] = []
        params: list[Any] = []
        if role:
            conditions.append("role = ?")
            params.append(role)
        if actor:
            conditions.append("actor = ?")
            params.append(actor)
        if path_prefix:
            conditions.append("path LIKE ?")
            params.append(f"{path_prefix}%")
        if status_code is not None:
            conditions.append("status_code = ?")
            params.append(int(status_code))

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT id, actor, role, action, method, path, status_code, created_at, metadata_json FROM audit_logs {where_clause} ORDER BY created_at DESC LIMIT ?",
                (*params, max(1, limit)),
            ).fetchall()
        payloads: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            raw_meta = str(item.get("metadata_json", "{}") or "{}")
            try:
                item["metadata"] = json.loads(raw_meta)
            except json.JSONDecodeError:
                item["metadata"] = {}
            item.pop("metadata_json", None)
            payloads.append(item)
        return payloads

    def cleanup_retention(self, retention_days: int) -> dict[str, int]:
        threshold = datetime.now(timezone.utc) - timedelta(days=max(1, retention_days))
        threshold_iso = threshold.isoformat()
        with self._connect() as conn:
            deleted_runs = conn.execute("DELETE FROM runs WHERE created_at < ?", (threshold_iso,)).rowcount
            deleted_jobs = conn.execute("DELETE FROM jobs WHERE created_at < ?", (threshold_iso,)).rowcount
        return {"deleted_runs": int(deleted_runs), "deleted_jobs": int(deleted_jobs)}
