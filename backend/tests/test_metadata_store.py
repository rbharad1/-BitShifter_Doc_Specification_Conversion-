from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.metadata_store import MetadataStore


def test_metadata_store_run_and_job_lists(tmp_path: Path) -> None:
    store = MetadataStore(tmp_path / "meta.db")

    store.upsert_run(
        run_id="run-1",
        source_path="sample.pdf",
        status="completed",
        artifact_dir="artifacts/run-1",
        metadata_json='{"run_id":"run-1"}',
    )
    store.upsert_job(
        {
            "job_id": "job-1",
            "job_type": "compile_path",
            "status": "completed",
            "source_path": "sample.pdf",
            "run_id": "run-1",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:01Z",
            "error": None,
            "result_json": "{}",
        }
    )

    runs = store.list_runs(limit=10)
    jobs = store.list_jobs(limit=10)
    assert len(runs) == 1
    assert runs[0]["run_id"] == "run-1"
    assert len(jobs) == 1
    assert jobs[0]["job_id"] == "job-1"


def test_metadata_store_audit_logs(tmp_path: Path) -> None:
    store = MetadataStore(tmp_path / "meta.db")
    store.add_audit_log(
        actor="admin-user",
        role="admin",
        action="admin_action",
        method="GET",
        path="/api/v1/admin/schema-version",
        status_code=200,
        metadata={"k": "v"},
    )

    logs = store.list_audit_logs(limit=10)
    assert len(logs) == 1
    assert logs[0]["actor"] == "admin-user"
    assert logs[0]["role"] == "admin"
    assert logs[0]["metadata"].get("k") == "v"


def test_metadata_store_audit_log_filters_and_summary(tmp_path: Path) -> None:
    store = MetadataStore(tmp_path / "meta.db")
    store.upsert_run(
        run_id="run-2",
        source_path="sample-2.pdf",
        status="completed",
        artifact_dir="artifacts/run-2",
        metadata_json='{"run_id":"run-2"}',
    )
    store.upsert_job(
        {
            "job_id": "job-2",
            "job_type": "compile_path",
            "status": "failed",
            "source_path": "sample-2.pdf",
            "run_id": "run-2",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:01Z",
            "error": "boom",
            "result_json": "{}",
        }
    )
    store.add_audit_log(
        actor="admin-user",
        role="admin",
        action="admin_action",
        method="GET",
        path="/api/v1/admin/audit-logs",
        status_code=200,
        metadata={"request_id": "req-1"},
    )
    store.add_audit_log(
        actor="viewer-user",
        role="viewer",
        action="api_call",
        method="GET",
        path="/api/v1/jobs",
        status_code=403,
        metadata={"request_id": "req-2"},
    )

    filtered = store.list_audit_logs(limit=10, role="admin", path_prefix="/api/v1/admin")
    assert len(filtered) == 1
    assert filtered[0]["actor"] == "admin-user"

    summary = store.summarize_operations(window_hours=24 * 365 * 5)
    assert summary["run_total"] >= 1
    assert summary["job_total"] >= 1
    assert summary["audit_total"] >= 2
    assert summary["job_status_counts"].get("failed", 0) >= 1
    assert len(summary["top_audit_paths"]) >= 1


def test_metadata_store_operations_alerts(tmp_path: Path) -> None:
    store = MetadataStore(tmp_path / "meta.db")
    store.upsert_job(
        {
            "job_id": "job-alert-failed",
            "job_type": "compile_path",
            "status": "failed",
            "source_path": "sample.pdf",
            "run_id": None,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "error": "boom",
            "result_json": "{}",
        }
    )
    stale_time = (datetime.now(timezone.utc) - timedelta(minutes=90)).isoformat()
    store.upsert_job(
        {
            "job_id": "job-alert-stale",
            "job_type": "compile_path",
            "status": "queued",
            "source_path": "sample.pdf",
            "run_id": None,
            "created_at": stale_time,
            "updated_at": stale_time,
            "error": None,
            "result_json": "{}",
        }
    )
    store.add_audit_log(
        actor="viewer-user",
        role="viewer",
        action="api_call",
        method="GET",
        path="/api/v1/jobs",
        status_code=500,
        metadata={"request_id": "req-err"},
    )

    alerts = store.evaluate_operations_alerts(
        window_hours=24,
        failed_jobs_threshold=1,
        audit_error_threshold=1,
        stale_job_minutes=30,
    )
    assert alerts["total_alerts"] >= 3
    alert_ids = {item["alert_id"] for item in alerts["alerts"]}
    assert "failed_jobs_threshold" in alert_ids
    assert "audit_error_threshold" in alert_ids
    assert "stale_jobs_detected" in alert_ids


def test_metadata_store_alert_state_lifecycle(tmp_path: Path) -> None:
    store = MetadataStore(tmp_path / "meta.db")
    acknowledged = store.upsert_alert_state("failed_jobs_threshold", "acknowledged", "admin-user", "checked")
    assert acknowledged["status"] == "acknowledged"
    state_map = store.get_alert_state_map(["failed_jobs_threshold"])
    assert state_map["failed_jobs_threshold"]["acknowledged_by"] == "admin-user"

    suppressed = store.upsert_alert_state(
        "failed_jobs_threshold",
        "suppressed",
        "admin-user",
        "noise window",
        suppressed_until=(datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat(),
    )
    assert suppressed["status"] == "suppressed"
    listed = store.list_alert_states(limit=10)
    assert len(listed) == 1
    assert listed[0]["alert_id"] == "failed_jobs_threshold"

    store.clear_alert_state("failed_jobs_threshold")
    assert store.get_alert_state_map(["failed_jobs_threshold"]) == {}


def test_metadata_store_alert_state_normalization(tmp_path: Path) -> None:
    store = MetadataStore(tmp_path / "meta.db")
    expired_time = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    store.upsert_alert_state("failed_jobs_threshold", "suppressed", "admin-user", "expired", suppressed_until=expired_time)
    store.upsert_alert_state("orphaned_alert", "acknowledged", "admin-user", "done")

    result = store.normalize_alert_states(active_alert_ids={"failed_jobs_threshold"}, auto_clear_acknowledged=True)
    assert result["normalized_states"] >= 1
    assert result["removed_states"] >= 1
    state_map = store.get_alert_state_map(["failed_jobs_threshold", "orphaned_alert"])
    assert state_map["failed_jobs_threshold"]["status"] == "acknowledged"
    assert "orphaned_alert" not in state_map


def test_metadata_store_alert_notification_plan_and_dispatch(tmp_path: Path) -> None:
    store = MetadataStore(tmp_path / "meta.db")
    store.upsert_job(
        {
            "job_id": "job-alert-phase17",
            "job_type": "compile_path",
            "status": "failed",
            "source_path": "sample.pdf",
            "run_id": None,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "error": "boom",
            "result_json": "{}",
        }
    )

    plan = store.plan_alert_notifications(
        window_hours=24,
        failed_jobs_threshold=1,
        audit_error_threshold=99,
        stale_job_minutes=999,
        notify_on_severities=("high",),
        cooldown_minutes=60,
        escalation_minutes=120,
    )
    assert plan["total_candidates"] >= 1
    assert plan["total_eligible"] >= 1
    assert any(item["alert_id"] == "failed_jobs_threshold" for item in plan["notifications"])

    dispatch = store.dispatch_alert_notifications(
        actor="admin-user",
        note="phase17 dispatch",
        window_hours=24,
        failed_jobs_threshold=1,
        audit_error_threshold=99,
        stale_job_minutes=999,
        notify_on_severities=("high",),
        cooldown_minutes=60,
        escalation_minutes=120,
    )
    assert dispatch["dispatched_count"] >= 1

    history = store.list_alert_notifications(limit=10)
    assert len(history) >= 1
    assert history[0]["delivery_status"] == "simulated"
