import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import PipelineConfig
from app.metadata_store import MetadataStore

from app.main import app
import app.main as app_main
from app.auth import issue_access_token, validate_auth_config


SAMPLE_TEXT = b"""
HSIE API SMOKE

1 Overview
DMA module controls AXI transfer.

2 Register Table
Register | Address | Reset | Access | Description
CTRL | 0x00 | 0x0 | RW | Control register

3 Signal Table
Signal | Direction | Type | Reset | Description
dma_req | input | logic | 0 | DMA request
""".strip()


def test_primary_upload_endpoints_smoke() -> None:
    client = TestClient(app)

    health_v1_response = client.get("/api/v1/health")
    assert health_v1_response.status_code == 200
    assert health_v1_response.json().get("status") == "ok"

    compile_response = client.post(
        "/documents/compile",
        files={"file": ("smoke.txt", SAMPLE_TEXT, "text/plain")},
    )
    assert compile_response.status_code == 200
    compile_payload = compile_response.json()
    assert compile_payload["hir"]["run_metadata"]["run_id"]

    outputs_response = client.post(
        "/documents/outputs",
        files={"file": ("smoke.txt", SAMPLE_TEXT, "text/plain")},
    )
    assert outputs_response.status_code == 200
    outputs_payload = outputs_response.json()
    assert outputs_payload["json"]["run_metadata"]["run_id"]
    for required_key in [
        "worker_summary",
        "relationship_resolution",
        "validator_review",
        "output_refinement",
        "hybrid_observability",
    ]:
        assert required_key in outputs_payload
    for required_json_key in [
        "worker_summary",
        "relationship_resolution",
        "validator_review",
    ]:
        assert required_json_key in outputs_payload["json"]


def test_run_report_path_smoke() -> None:
    client = TestClient(app)
    report_response = client.post(
        "/documents/run-report-path",
        json={"path": "Parsing Document/ds3231.pdf"},
    )
    assert report_response.status_code == 200
    payload = report_response.json()
    assert "run_metadata" in payload
    assert "hybrid_observability" in payload
    assert "stage_statuses" in payload
    assert "artifact_record" in payload

    run_id = payload.get("run_metadata", {}).get("run_id", "")
    artifact_lookup = client.get(f"/documents/artifacts/{run_id}")
    assert artifact_lookup.status_code == 200
    artifact_payload = artifact_lookup.json()
    assert artifact_payload["exists"] is True
    assert artifact_payload["run_id"] == run_id

    rerun_plan_response = client.post(
        "/documents/rerun-plan",
        files={"file": ("smoke.txt", SAMPLE_TEXT, "text/plain")},
    )
    assert rerun_plan_response.status_code == 200
    assert "plan_items" in rerun_plan_response.json()

    rerun_execution_response = client.post(
        "/documents/rerun-execution",
        files={"file": ("smoke.txt", SAMPLE_TEXT, "text/plain")},
    )
    assert rerun_execution_response.status_code == 200
    assert "executed_steps" in rerun_execution_response.json()


def test_upload_rejects_unsupported_extension() -> None:
    client = TestClient(app)
    response = client.post(
        "/documents/compile",
        files={"file": ("bad.exe", b"MZ", "application/octet-stream")},
    )
    assert response.status_code == 415


def test_artifact_history_and_async_compile_job_smoke() -> None:
    client = TestClient(app)

    outputs = client.post(
        "/documents/outputs-path",
        json={"path": "Parsing Document/ds3231.pdf"},
    )
    assert outputs.status_code == 200

    history = client.get("/documents/artifacts")
    assert history.status_code == 200
    history_payload = history.json()
    assert history_payload["total"] >= 1
    assert isinstance(history_payload["runs"], list)

    submitted = client.post(
        "/documents/jobs/compile-path",
        json={"path": "Parsing Document/ds3231.pdf"},
    )
    assert submitted.status_code == 200
    job_id = submitted.json()["job_id"]

    terminal_status = None
    for _ in range(40):
        status = client.get(f"/documents/jobs/{job_id}")
        assert status.status_code == 200
        payload = status.json()
        terminal_status = payload["status"]
        if terminal_status in {"completed", "failed"}:
            break
        time.sleep(0.05)

    assert terminal_status == "completed"


def test_api_v1_auth_guard_when_enabled(monkeypatch) -> None:
    client = TestClient(app)

    secured_config = PipelineConfig(
        runtime_mode=app_main.DEFAULT_CONFIG.runtime_mode,
        llm_provider=app_main.DEFAULT_CONFIG.llm_provider,
        llm_provider_enabled=app_main.DEFAULT_CONFIG.llm_provider_enabled,
        llm_model=app_main.DEFAULT_CONFIG.llm_model,
        llm_timeout_seconds=app_main.DEFAULT_CONFIG.llm_timeout_seconds,
        llm_max_retries=app_main.DEFAULT_CONFIG.llm_max_retries,
        llm_stub_mode=app_main.DEFAULT_CONFIG.llm_stub_mode,
        llm_copilot_cli_command=app_main.DEFAULT_CONFIG.llm_copilot_cli_command,
        llm_force_deterministic=app_main.DEFAULT_CONFIG.llm_force_deterministic,
        llm_stage_discovery_enabled=app_main.DEFAULT_CONFIG.llm_stage_discovery_enabled,
        llm_stage_worker_enabled=app_main.DEFAULT_CONFIG.llm_stage_worker_enabled,
        llm_stage_relationship_enabled=app_main.DEFAULT_CONFIG.llm_stage_relationship_enabled,
        llm_stage_validator_enabled=app_main.DEFAULT_CONFIG.llm_stage_validator_enabled,
        llm_stage_refinement_enabled=app_main.DEFAULT_CONFIG.llm_stage_refinement_enabled,
        max_upload_bytes=app_main.DEFAULT_CONFIG.max_upload_bytes,
        artifact_persistence_enabled=app_main.DEFAULT_CONFIG.artifact_persistence_enabled,
        artifact_root=app_main.DEFAULT_CONFIG.artifact_root,
        api_key_auth_enabled=True,
        api_key_value="phase8-test-key",
        job_history_limit=app_main.DEFAULT_CONFIG.job_history_limit,
    )
    monkeypatch.setattr(app_main, "DEFAULT_CONFIG", secured_config)

    unauthorized = client.get("/api/v1/documents/artifacts")
    assert unauthorized.status_code == 401

    authorized = client.get("/api/v1/documents/artifacts", headers={"x-api-key": "phase8-test-key"})
    assert authorized.status_code == 200


def test_phase9_run_and_job_history_endpoints() -> None:
    client = TestClient(app)

    submit = client.post(
        "/documents/jobs/compile-path",
        json={"path": "Parsing Document/ds3231.pdf"},
    )
    assert submit.status_code == 200

    runs = client.get("/documents/runs")
    assert runs.status_code == 200
    assert "runs" in runs.json()

    jobs = client.get("/documents/jobs")
    assert jobs.status_code == 200
    assert "jobs" in jobs.json()


def test_phase9_issue_jwt_token_endpoint(monkeypatch) -> None:
    client = TestClient(app)
    jwt_config = PipelineConfig(
        runtime_mode=app_main.DEFAULT_CONFIG.runtime_mode,
        llm_provider=app_main.DEFAULT_CONFIG.llm_provider,
        llm_provider_enabled=app_main.DEFAULT_CONFIG.llm_provider_enabled,
        llm_model=app_main.DEFAULT_CONFIG.llm_model,
        llm_timeout_seconds=app_main.DEFAULT_CONFIG.llm_timeout_seconds,
        llm_max_retries=app_main.DEFAULT_CONFIG.llm_max_retries,
        llm_stub_mode=app_main.DEFAULT_CONFIG.llm_stub_mode,
        llm_copilot_cli_command=app_main.DEFAULT_CONFIG.llm_copilot_cli_command,
        llm_force_deterministic=app_main.DEFAULT_CONFIG.llm_force_deterministic,
        llm_stage_discovery_enabled=app_main.DEFAULT_CONFIG.llm_stage_discovery_enabled,
        llm_stage_worker_enabled=app_main.DEFAULT_CONFIG.llm_stage_worker_enabled,
        llm_stage_relationship_enabled=app_main.DEFAULT_CONFIG.llm_stage_relationship_enabled,
        llm_stage_validator_enabled=app_main.DEFAULT_CONFIG.llm_stage_validator_enabled,
        llm_stage_refinement_enabled=app_main.DEFAULT_CONFIG.llm_stage_refinement_enabled,
        max_upload_bytes=app_main.DEFAULT_CONFIG.max_upload_bytes,
        artifact_persistence_enabled=app_main.DEFAULT_CONFIG.artifact_persistence_enabled,
        artifact_root=app_main.DEFAULT_CONFIG.artifact_root,
        api_key_auth_enabled=app_main.DEFAULT_CONFIG.api_key_auth_enabled,
        api_key_value=app_main.DEFAULT_CONFIG.api_key_value,
        job_history_limit=app_main.DEFAULT_CONFIG.job_history_limit,
        auth_mode="jwt",
        jwt_secret="phase9-secret-value-0123456789012345678901",
        jwt_exp_minutes=app_main.DEFAULT_CONFIG.jwt_exp_minutes,
        queue_backend=app_main.DEFAULT_CONFIG.queue_backend,
        redis_url=app_main.DEFAULT_CONFIG.redis_url,
        metadata_db_path=app_main.DEFAULT_CONFIG.metadata_db_path,
        retention_days=app_main.DEFAULT_CONFIG.retention_days,
        environment="dev",
        jwt_min_secret_len=app_main.DEFAULT_CONFIG.jwt_min_secret_len,
    )
    monkeypatch.setattr(app_main, "DEFAULT_CONFIG", jwt_config)
    token_response = client.post(
        "/api/v1/auth/token",
        json={"subject": "tester", "role": "operator"},
    )
    assert token_response.status_code == 200
    payload = token_response.json()
    assert payload["access_token"]
    assert payload["token_type"] == "bearer"


def test_schema_version_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/documents/admin/schema-version")
    assert response.status_code == 200
    assert response.json().get("schema_version", 0) >= 1


def test_phase10_jwt_role_matrix_for_admin_and_operator_endpoints(monkeypatch) -> None:
    client = TestClient(app)
    jwt_config = PipelineConfig(
        runtime_mode=app_main.DEFAULT_CONFIG.runtime_mode,
        llm_provider=app_main.DEFAULT_CONFIG.llm_provider,
        llm_provider_enabled=app_main.DEFAULT_CONFIG.llm_provider_enabled,
        llm_model=app_main.DEFAULT_CONFIG.llm_model,
        llm_timeout_seconds=app_main.DEFAULT_CONFIG.llm_timeout_seconds,
        llm_max_retries=app_main.DEFAULT_CONFIG.llm_max_retries,
        llm_stub_mode=app_main.DEFAULT_CONFIG.llm_stub_mode,
        llm_copilot_cli_command=app_main.DEFAULT_CONFIG.llm_copilot_cli_command,
        llm_force_deterministic=app_main.DEFAULT_CONFIG.llm_force_deterministic,
        llm_stage_discovery_enabled=app_main.DEFAULT_CONFIG.llm_stage_discovery_enabled,
        llm_stage_worker_enabled=app_main.DEFAULT_CONFIG.llm_stage_worker_enabled,
        llm_stage_relationship_enabled=app_main.DEFAULT_CONFIG.llm_stage_relationship_enabled,
        llm_stage_validator_enabled=app_main.DEFAULT_CONFIG.llm_stage_validator_enabled,
        llm_stage_refinement_enabled=app_main.DEFAULT_CONFIG.llm_stage_refinement_enabled,
        max_upload_bytes=app_main.DEFAULT_CONFIG.max_upload_bytes,
        artifact_persistence_enabled=app_main.DEFAULT_CONFIG.artifact_persistence_enabled,
        artifact_root=app_main.DEFAULT_CONFIG.artifact_root,
        api_key_auth_enabled=False,
        api_key_value=app_main.DEFAULT_CONFIG.api_key_value,
        job_history_limit=app_main.DEFAULT_CONFIG.job_history_limit,
        auth_mode="jwt",
        jwt_secret="phase10-secret-value-012345678901234567890",
        jwt_exp_minutes=app_main.DEFAULT_CONFIG.jwt_exp_minutes,
        queue_backend=app_main.DEFAULT_CONFIG.queue_backend,
        redis_url=app_main.DEFAULT_CONFIG.redis_url,
        metadata_db_path=app_main.DEFAULT_CONFIG.metadata_db_path,
        retention_days=app_main.DEFAULT_CONFIG.retention_days,
        environment="dev",
        jwt_min_secret_len=app_main.DEFAULT_CONFIG.jwt_min_secret_len,
    )
    monkeypatch.setattr(app_main, "DEFAULT_CONFIG", jwt_config)

    viewer_token = issue_access_token(jwt_config, "viewer-user", "viewer")
    operator_token = issue_access_token(jwt_config, "operator-user", "operator")
    admin_token = issue_access_token(jwt_config, "admin-user", "admin")

    viewer_schema = client.get("/api/v1/admin/schema-version", headers={"authorization": f"Bearer {viewer_token}"})
    assert viewer_schema.status_code == 403

    admin_schema = client.get("/api/v1/admin/schema-version", headers={"authorization": f"Bearer {admin_token}"})
    assert admin_schema.status_code == 200

    viewer_job_submit = client.post(
        "/api/v1/documents/jobs/compile-path",
        json={"path": "Parsing Document/ds3231.pdf"},
        headers={"authorization": f"Bearer {viewer_token}"},
    )
    assert viewer_job_submit.status_code == 403

    operator_job_submit = client.post(
        "/api/v1/documents/jobs/compile-path",
        json={"path": "Parsing Document/ds3231.pdf"},
        headers={"authorization": f"Bearer {operator_token}"},
    )
    assert operator_job_submit.status_code == 200


def test_phase10_admin_audit_logs_endpoint_requires_admin(monkeypatch) -> None:
    client = TestClient(app)
    jwt_config = PipelineConfig(
        runtime_mode=app_main.DEFAULT_CONFIG.runtime_mode,
        llm_provider=app_main.DEFAULT_CONFIG.llm_provider,
        llm_provider_enabled=app_main.DEFAULT_CONFIG.llm_provider_enabled,
        llm_model=app_main.DEFAULT_CONFIG.llm_model,
        llm_timeout_seconds=app_main.DEFAULT_CONFIG.llm_timeout_seconds,
        llm_max_retries=app_main.DEFAULT_CONFIG.llm_max_retries,
        llm_stub_mode=app_main.DEFAULT_CONFIG.llm_stub_mode,
        llm_copilot_cli_command=app_main.DEFAULT_CONFIG.llm_copilot_cli_command,
        llm_force_deterministic=app_main.DEFAULT_CONFIG.llm_force_deterministic,
        llm_stage_discovery_enabled=app_main.DEFAULT_CONFIG.llm_stage_discovery_enabled,
        llm_stage_worker_enabled=app_main.DEFAULT_CONFIG.llm_stage_worker_enabled,
        llm_stage_relationship_enabled=app_main.DEFAULT_CONFIG.llm_stage_relationship_enabled,
        llm_stage_validator_enabled=app_main.DEFAULT_CONFIG.llm_stage_validator_enabled,
        llm_stage_refinement_enabled=app_main.DEFAULT_CONFIG.llm_stage_refinement_enabled,
        max_upload_bytes=app_main.DEFAULT_CONFIG.max_upload_bytes,
        artifact_persistence_enabled=app_main.DEFAULT_CONFIG.artifact_persistence_enabled,
        artifact_root=app_main.DEFAULT_CONFIG.artifact_root,
        api_key_auth_enabled=False,
        api_key_value=app_main.DEFAULT_CONFIG.api_key_value,
        job_history_limit=app_main.DEFAULT_CONFIG.job_history_limit,
        auth_mode="jwt",
        jwt_secret="phase10-secret-value-012345678901234567890",
        jwt_exp_minutes=app_main.DEFAULT_CONFIG.jwt_exp_minutes,
        queue_backend=app_main.DEFAULT_CONFIG.queue_backend,
        redis_url=app_main.DEFAULT_CONFIG.redis_url,
        metadata_db_path=app_main.DEFAULT_CONFIG.metadata_db_path,
        retention_days=app_main.DEFAULT_CONFIG.retention_days,
        environment="dev",
        jwt_min_secret_len=app_main.DEFAULT_CONFIG.jwt_min_secret_len,
    )
    monkeypatch.setattr(app_main, "DEFAULT_CONFIG", jwt_config)

    viewer_token = issue_access_token(jwt_config, "viewer-user", "viewer")
    admin_token = issue_access_token(jwt_config, "admin-user", "admin")

    denied = client.get("/api/v1/admin/audit-logs", headers={"authorization": f"Bearer {viewer_token}"})
    assert denied.status_code == 403

    allowed = client.get("/api/v1/admin/audit-logs", headers={"authorization": f"Bearer {admin_token}"})
    assert allowed.status_code == 200
    payload = allowed.json()
    assert "logs" in payload
    assert payload["total"] >= 1


def test_phase13_admin_summary_and_audit_export(monkeypatch) -> None:
    client = TestClient(app)
    jwt_config = PipelineConfig(
        runtime_mode=app_main.DEFAULT_CONFIG.runtime_mode,
        llm_provider=app_main.DEFAULT_CONFIG.llm_provider,
        llm_provider_enabled=app_main.DEFAULT_CONFIG.llm_provider_enabled,
        llm_model=app_main.DEFAULT_CONFIG.llm_model,
        llm_timeout_seconds=app_main.DEFAULT_CONFIG.llm_timeout_seconds,
        llm_max_retries=app_main.DEFAULT_CONFIG.llm_max_retries,
        llm_stub_mode=app_main.DEFAULT_CONFIG.llm_stub_mode,
        llm_copilot_cli_command=app_main.DEFAULT_CONFIG.llm_copilot_cli_command,
        llm_force_deterministic=app_main.DEFAULT_CONFIG.llm_force_deterministic,
        llm_stage_discovery_enabled=app_main.DEFAULT_CONFIG.llm_stage_discovery_enabled,
        llm_stage_worker_enabled=app_main.DEFAULT_CONFIG.llm_stage_worker_enabled,
        llm_stage_relationship_enabled=app_main.DEFAULT_CONFIG.llm_stage_relationship_enabled,
        llm_stage_validator_enabled=app_main.DEFAULT_CONFIG.llm_stage_validator_enabled,
        llm_stage_refinement_enabled=app_main.DEFAULT_CONFIG.llm_stage_refinement_enabled,
        max_upload_bytes=app_main.DEFAULT_CONFIG.max_upload_bytes,
        artifact_persistence_enabled=app_main.DEFAULT_CONFIG.artifact_persistence_enabled,
        artifact_root=app_main.DEFAULT_CONFIG.artifact_root,
        api_key_auth_enabled=False,
        api_key_value=app_main.DEFAULT_CONFIG.api_key_value,
        job_history_limit=app_main.DEFAULT_CONFIG.job_history_limit,
        auth_mode="jwt",
        jwt_secret="phase13-secret-value-012345678901234567890",
        jwt_exp_minutes=app_main.DEFAULT_CONFIG.jwt_exp_minutes,
        queue_backend=app_main.DEFAULT_CONFIG.queue_backend,
        redis_url=app_main.DEFAULT_CONFIG.redis_url,
        metadata_db_path=app_main.DEFAULT_CONFIG.metadata_db_path,
        retention_days=app_main.DEFAULT_CONFIG.retention_days,
        environment="dev",
        jwt_min_secret_len=app_main.DEFAULT_CONFIG.jwt_min_secret_len,
        log_level=app_main.DEFAULT_CONFIG.log_level,
        request_id_header=app_main.DEFAULT_CONFIG.request_id_header,
        queue_max_retries=app_main.DEFAULT_CONFIG.queue_max_retries,
        queue_retry_intervals_seconds=app_main.DEFAULT_CONFIG.queue_retry_intervals_seconds,
    )
    monkeypatch.setattr(app_main, "DEFAULT_CONFIG", jwt_config)

    admin_token = issue_access_token(jwt_config, "admin-user", "admin")
    headers = {"authorization": f"Bearer {admin_token}"}

    summary_response = client.get("/api/v1/admin/operations-summary?window_hours=87600", headers=headers)
    assert summary_response.status_code == 200
    summary_payload = summary_response.json()
    assert "run_total" in summary_payload
    assert "job_status_counts" in summary_payload
    assert "top_audit_paths" in summary_payload

    audit_response = client.get(
        "/api/v1/admin/audit-logs?path_prefix=/api/v1/admin&limit=20",
        headers=headers,
    )
    assert audit_response.status_code == 200
    assert "logs" in audit_response.json()

    export_response = client.get(
        "/api/v1/admin/audit-logs/export?limit=20",
        headers=headers,
    )
    assert export_response.status_code == 200
    assert "id,actor,role,action,method,path,status_code,created_at,request_id" in export_response.text


def test_phase14_admin_alerts(monkeypatch) -> None:
    client = TestClient(app)
    jwt_config = PipelineConfig(
        runtime_mode=app_main.DEFAULT_CONFIG.runtime_mode,
        llm_provider=app_main.DEFAULT_CONFIG.llm_provider,
        llm_provider_enabled=app_main.DEFAULT_CONFIG.llm_provider_enabled,
        llm_model=app_main.DEFAULT_CONFIG.llm_model,
        llm_timeout_seconds=app_main.DEFAULT_CONFIG.llm_timeout_seconds,
        llm_max_retries=app_main.DEFAULT_CONFIG.llm_max_retries,
        llm_stub_mode=app_main.DEFAULT_CONFIG.llm_stub_mode,
        llm_copilot_cli_command=app_main.DEFAULT_CONFIG.llm_copilot_cli_command,
        llm_force_deterministic=app_main.DEFAULT_CONFIG.llm_force_deterministic,
        llm_stage_discovery_enabled=app_main.DEFAULT_CONFIG.llm_stage_discovery_enabled,
        llm_stage_worker_enabled=app_main.DEFAULT_CONFIG.llm_stage_worker_enabled,
        llm_stage_relationship_enabled=app_main.DEFAULT_CONFIG.llm_stage_relationship_enabled,
        llm_stage_validator_enabled=app_main.DEFAULT_CONFIG.llm_stage_validator_enabled,
        llm_stage_refinement_enabled=app_main.DEFAULT_CONFIG.llm_stage_refinement_enabled,
        max_upload_bytes=app_main.DEFAULT_CONFIG.max_upload_bytes,
        artifact_persistence_enabled=app_main.DEFAULT_CONFIG.artifact_persistence_enabled,
        artifact_root=app_main.DEFAULT_CONFIG.artifact_root,
        api_key_auth_enabled=False,
        api_key_value=app_main.DEFAULT_CONFIG.api_key_value,
        job_history_limit=app_main.DEFAULT_CONFIG.job_history_limit,
        auth_mode="jwt",
        jwt_secret="phase14-secret-value-012345678901234567890",
        jwt_exp_minutes=app_main.DEFAULT_CONFIG.jwt_exp_minutes,
        queue_backend=app_main.DEFAULT_CONFIG.queue_backend,
        redis_url=app_main.DEFAULT_CONFIG.redis_url,
        metadata_db_path=app_main.DEFAULT_CONFIG.metadata_db_path,
        retention_days=app_main.DEFAULT_CONFIG.retention_days,
        environment="dev",
        jwt_min_secret_len=app_main.DEFAULT_CONFIG.jwt_min_secret_len,
        log_level=app_main.DEFAULT_CONFIG.log_level,
        request_id_header=app_main.DEFAULT_CONFIG.request_id_header,
        queue_max_retries=app_main.DEFAULT_CONFIG.queue_max_retries,
        queue_retry_intervals_seconds=app_main.DEFAULT_CONFIG.queue_retry_intervals_seconds,
        alerts_window_hours=24,
        alerts_failed_jobs_threshold=1,
        alerts_audit_error_threshold=1,
        alerts_stale_job_minutes=30,
    )
    monkeypatch.setattr(app_main, "DEFAULT_CONFIG", jwt_config)

    stale_time = (datetime.now(timezone.utc) - timedelta(minutes=90)).isoformat()
    app_main.metadata_store.upsert_job(
        {
            "job_id": "phase14-failed-job",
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
    app_main.metadata_store.upsert_job(
        {
            "job_id": "phase14-stale-job",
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
    app_main.metadata_store.add_audit_log(
        actor="viewer-user",
        role="viewer",
        action="api_call",
        method="GET",
        path="/api/v1/jobs",
        status_code=500,
        metadata={"request_id": "phase14-req"},
    )

    admin_token = issue_access_token(jwt_config, "admin-user", "admin")
    headers = {"authorization": f"Bearer {admin_token}"}

    alerts_response = client.get("/api/v1/admin/alerts?window_hours=24", headers=headers)
    assert alerts_response.status_code == 200
    payload = alerts_response.json()
    assert payload["total_alerts"] >= 3
    alert_ids = {item["alert_id"] for item in payload["alerts"]}
    assert "failed_jobs_threshold" in alert_ids
    assert "audit_error_threshold" in alert_ids
    assert "stale_jobs_detected" in alert_ids


def test_phase15_alert_state_endpoints(monkeypatch) -> None:
    client = TestClient(app)
    jwt_config = PipelineConfig(
        runtime_mode=app_main.DEFAULT_CONFIG.runtime_mode,
        llm_provider=app_main.DEFAULT_CONFIG.llm_provider,
        llm_provider_enabled=app_main.DEFAULT_CONFIG.llm_provider_enabled,
        llm_model=app_main.DEFAULT_CONFIG.llm_model,
        llm_timeout_seconds=app_main.DEFAULT_CONFIG.llm_timeout_seconds,
        llm_max_retries=app_main.DEFAULT_CONFIG.llm_max_retries,
        llm_stub_mode=app_main.DEFAULT_CONFIG.llm_stub_mode,
        llm_copilot_cli_command=app_main.DEFAULT_CONFIG.llm_copilot_cli_command,
        llm_force_deterministic=app_main.DEFAULT_CONFIG.llm_force_deterministic,
        llm_stage_discovery_enabled=app_main.DEFAULT_CONFIG.llm_stage_discovery_enabled,
        llm_stage_worker_enabled=app_main.DEFAULT_CONFIG.llm_stage_worker_enabled,
        llm_stage_relationship_enabled=app_main.DEFAULT_CONFIG.llm_stage_relationship_enabled,
        llm_stage_validator_enabled=app_main.DEFAULT_CONFIG.llm_stage_validator_enabled,
        llm_stage_refinement_enabled=app_main.DEFAULT_CONFIG.llm_stage_refinement_enabled,
        max_upload_bytes=app_main.DEFAULT_CONFIG.max_upload_bytes,
        artifact_persistence_enabled=app_main.DEFAULT_CONFIG.artifact_persistence_enabled,
        artifact_root=app_main.DEFAULT_CONFIG.artifact_root,
        api_key_auth_enabled=False,
        api_key_value=app_main.DEFAULT_CONFIG.api_key_value,
        job_history_limit=app_main.DEFAULT_CONFIG.job_history_limit,
        auth_mode="jwt",
        jwt_secret="phase15-secret-value-012345678901234567890",
        jwt_exp_minutes=app_main.DEFAULT_CONFIG.jwt_exp_minutes,
        queue_backend=app_main.DEFAULT_CONFIG.queue_backend,
        redis_url=app_main.DEFAULT_CONFIG.redis_url,
        metadata_db_path=app_main.DEFAULT_CONFIG.metadata_db_path,
        retention_days=app_main.DEFAULT_CONFIG.retention_days,
        environment="dev",
        jwt_min_secret_len=app_main.DEFAULT_CONFIG.jwt_min_secret_len,
        log_level=app_main.DEFAULT_CONFIG.log_level,
        request_id_header=app_main.DEFAULT_CONFIG.request_id_header,
        queue_max_retries=app_main.DEFAULT_CONFIG.queue_max_retries,
        queue_retry_intervals_seconds=app_main.DEFAULT_CONFIG.queue_retry_intervals_seconds,
        alerts_window_hours=app_main.DEFAULT_CONFIG.alerts_window_hours,
        alerts_failed_jobs_threshold=1,
        alerts_audit_error_threshold=1,
        alerts_stale_job_minutes=30,
    )
    monkeypatch.setattr(app_main, "DEFAULT_CONFIG", jwt_config)

    admin_token = issue_access_token(jwt_config, "admin-user", "admin")
    headers = {"authorization": f"Bearer {admin_token}"}

    ack = client.post(
        "/api/v1/admin/alerts/failed_jobs_threshold/acknowledge",
        headers=headers,
        json={"actor": "admin-user", "note": "investigating"},
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"

    suppress = client.post(
        "/api/v1/admin/alerts/failed_jobs_threshold/suppress",
        headers=headers,
        json={"actor": "admin-user", "note": "maintenance", "duration_minutes": 45},
    )
    assert suppress.status_code == 200
    assert suppress.json()["status"] == "suppressed"
    assert suppress.json()["suppressed_until"]

    states = client.get("/api/v1/admin/alert-states?limit=20", headers=headers)
    assert states.status_code == 200
    assert states.json()["total"] >= 1

    clear = client.post(
        "/api/v1/admin/alerts/failed_jobs_threshold/clear",
        headers=headers,
        json={"actor": "admin-user", "note": "resolved"},
    )
    assert clear.status_code == 200
    assert clear.json()["status"] == "open"


def test_phase16_alert_reconcile(monkeypatch) -> None:
    client = TestClient(app)
    jwt_config = PipelineConfig(
        runtime_mode=app_main.DEFAULT_CONFIG.runtime_mode,
        llm_provider=app_main.DEFAULT_CONFIG.llm_provider,
        llm_provider_enabled=app_main.DEFAULT_CONFIG.llm_provider_enabled,
        llm_model=app_main.DEFAULT_CONFIG.llm_model,
        llm_timeout_seconds=app_main.DEFAULT_CONFIG.llm_timeout_seconds,
        llm_max_retries=app_main.DEFAULT_CONFIG.llm_max_retries,
        llm_stub_mode=app_main.DEFAULT_CONFIG.llm_stub_mode,
        llm_copilot_cli_command=app_main.DEFAULT_CONFIG.llm_copilot_cli_command,
        llm_force_deterministic=app_main.DEFAULT_CONFIG.llm_force_deterministic,
        llm_stage_discovery_enabled=app_main.DEFAULT_CONFIG.llm_stage_discovery_enabled,
        llm_stage_worker_enabled=app_main.DEFAULT_CONFIG.llm_stage_worker_enabled,
        llm_stage_relationship_enabled=app_main.DEFAULT_CONFIG.llm_stage_relationship_enabled,
        llm_stage_validator_enabled=app_main.DEFAULT_CONFIG.llm_stage_validator_enabled,
        llm_stage_refinement_enabled=app_main.DEFAULT_CONFIG.llm_stage_refinement_enabled,
        max_upload_bytes=app_main.DEFAULT_CONFIG.max_upload_bytes,
        artifact_persistence_enabled=app_main.DEFAULT_CONFIG.artifact_persistence_enabled,
        artifact_root=app_main.DEFAULT_CONFIG.artifact_root,
        api_key_auth_enabled=False,
        api_key_value=app_main.DEFAULT_CONFIG.api_key_value,
        job_history_limit=app_main.DEFAULT_CONFIG.job_history_limit,
        auth_mode="jwt",
        jwt_secret="phase16-secret-value-012345678901234567890",
        jwt_exp_minutes=app_main.DEFAULT_CONFIG.jwt_exp_minutes,
        queue_backend=app_main.DEFAULT_CONFIG.queue_backend,
        redis_url=app_main.DEFAULT_CONFIG.redis_url,
        metadata_db_path=app_main.DEFAULT_CONFIG.metadata_db_path,
        retention_days=app_main.DEFAULT_CONFIG.retention_days,
        environment="dev",
        jwt_min_secret_len=app_main.DEFAULT_CONFIG.jwt_min_secret_len,
        log_level=app_main.DEFAULT_CONFIG.log_level,
        request_id_header=app_main.DEFAULT_CONFIG.request_id_header,
        queue_max_retries=app_main.DEFAULT_CONFIG.queue_max_retries,
        queue_retry_intervals_seconds=app_main.DEFAULT_CONFIG.queue_retry_intervals_seconds,
        alerts_window_hours=24,
        alerts_failed_jobs_threshold=10,
        alerts_audit_error_threshold=10,
        alerts_stale_job_minutes=30,
        alerts_auto_clear_acknowledged=True,
    )
    monkeypatch.setattr(app_main, "DEFAULT_CONFIG", jwt_config)

    app_main.metadata_store.upsert_alert_state("orphaned_alert", "acknowledged", "admin-user", "resolved")

    admin_token = issue_access_token(jwt_config, "admin-user", "admin")
    headers = {"authorization": f"Bearer {admin_token}"}

    reconcile = client.post("/api/v1/admin/alerts/reconcile?window_hours=24", headers=headers)
    assert reconcile.status_code == 200
    payload = reconcile.json()
    assert payload["removed_states"] >= 1


def test_phase17_alert_notification_workflows(monkeypatch, tmp_path: Path) -> None:
    client = TestClient(app)
    jwt_config = PipelineConfig(
        runtime_mode=app_main.DEFAULT_CONFIG.runtime_mode,
        llm_provider=app_main.DEFAULT_CONFIG.llm_provider,
        llm_provider_enabled=app_main.DEFAULT_CONFIG.llm_provider_enabled,
        llm_model=app_main.DEFAULT_CONFIG.llm_model,
        llm_timeout_seconds=app_main.DEFAULT_CONFIG.llm_timeout_seconds,
        llm_max_retries=app_main.DEFAULT_CONFIG.llm_max_retries,
        llm_stub_mode=app_main.DEFAULT_CONFIG.llm_stub_mode,
        llm_copilot_cli_command=app_main.DEFAULT_CONFIG.llm_copilot_cli_command,
        llm_force_deterministic=app_main.DEFAULT_CONFIG.llm_force_deterministic,
        llm_stage_discovery_enabled=app_main.DEFAULT_CONFIG.llm_stage_discovery_enabled,
        llm_stage_worker_enabled=app_main.DEFAULT_CONFIG.llm_stage_worker_enabled,
        llm_stage_relationship_enabled=app_main.DEFAULT_CONFIG.llm_stage_relationship_enabled,
        llm_stage_validator_enabled=app_main.DEFAULT_CONFIG.llm_stage_validator_enabled,
        llm_stage_refinement_enabled=app_main.DEFAULT_CONFIG.llm_stage_refinement_enabled,
        max_upload_bytes=app_main.DEFAULT_CONFIG.max_upload_bytes,
        artifact_persistence_enabled=app_main.DEFAULT_CONFIG.artifact_persistence_enabled,
        artifact_root=app_main.DEFAULT_CONFIG.artifact_root,
        api_key_auth_enabled=False,
        api_key_value=app_main.DEFAULT_CONFIG.api_key_value,
        job_history_limit=app_main.DEFAULT_CONFIG.job_history_limit,
        auth_mode="jwt",
        jwt_secret="phase17-secret-value-012345678901234567890",
        jwt_exp_minutes=app_main.DEFAULT_CONFIG.jwt_exp_minutes,
        queue_backend=app_main.DEFAULT_CONFIG.queue_backend,
        redis_url=app_main.DEFAULT_CONFIG.redis_url,
        metadata_db_path=app_main.DEFAULT_CONFIG.metadata_db_path,
        retention_days=app_main.DEFAULT_CONFIG.retention_days,
        environment="dev",
        jwt_min_secret_len=app_main.DEFAULT_CONFIG.jwt_min_secret_len,
        log_level=app_main.DEFAULT_CONFIG.log_level,
        request_id_header=app_main.DEFAULT_CONFIG.request_id_header,
        queue_max_retries=app_main.DEFAULT_CONFIG.queue_max_retries,
        queue_retry_intervals_seconds=app_main.DEFAULT_CONFIG.queue_retry_intervals_seconds,
        alerts_window_hours=24,
        alerts_failed_jobs_threshold=1,
        alerts_audit_error_threshold=99,
        alerts_stale_job_minutes=999,
        alerts_auto_clear_acknowledged=True,
        alerts_notification_severities=("high",),
        alerts_notification_cooldown_minutes=60,
        alerts_escalation_minutes=120,
    )
    monkeypatch.setattr(app_main, "DEFAULT_CONFIG", jwt_config)
    monkeypatch.setattr(app_main, "metadata_store", MetadataStore(tmp_path / "phase17-meta.db"))

    app_main.metadata_store.upsert_job(
        {
            "job_id": "phase17-failed-job",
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

    admin_token = issue_access_token(jwt_config, "admin-user", "admin")
    headers = {"authorization": f"Bearer {admin_token}"}

    plan = client.get("/api/v1/admin/alerts/notification-plan?window_hours=24", headers=headers)
    assert plan.status_code == 200
    plan_payload = plan.json()
    assert plan_payload["total_candidates"] >= 1
    assert plan_payload["total_eligible"] >= 1

    dispatch = client.post(
        "/api/v1/admin/alerts/notifications/dispatch?window_hours=24",
        headers=headers,
        json={"actor": "admin-user", "channel": "ops_log", "note": "phase17 dispatch"},
    )
    assert dispatch.status_code == 200
    dispatch_payload = dispatch.json()
    assert dispatch_payload["dispatched_count"] >= 1

    history = client.get("/api/v1/admin/alerts/notifications?limit=20", headers=headers)
    assert history.status_code == 200
    history_payload = history.json()
    assert history_payload["total"] >= 1


def test_phase10_validate_auth_config_production_secret_policy() -> None:
    weak_prod = PipelineConfig(auth_mode="jwt", environment="prod", jwt_secret="short", jwt_min_secret_len=32)
    ok_dev = PipelineConfig(auth_mode="jwt", environment="dev", jwt_secret="short", jwt_min_secret_len=32)

    try:
        validate_auth_config(weak_prod)
        raise AssertionError("Expected RuntimeError for weak production JWT secret")
    except RuntimeError:
        pass

    validate_auth_config(ok_dev)
