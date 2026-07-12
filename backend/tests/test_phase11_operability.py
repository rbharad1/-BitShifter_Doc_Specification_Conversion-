from fastapi.testclient import TestClient

from app.main import app


def test_phase11_request_id_header_is_emitted() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers.get("x-request-id", "").strip()


def test_phase11_request_id_header_is_preserved_when_provided() -> None:
    client = TestClient(app)
    response = client.get("/health", headers={"x-request-id": "phase11-fixed-id"})
    assert response.status_code == 200
    assert response.headers.get("x-request-id") == "phase11-fixed-id"


def test_phase11_audit_log_captures_request_id_metadata() -> None:
    client = TestClient(app)
    phase_id = "phase11-audit-id"

    auth_call = client.get("/api/v1/jobs", headers={"x-request-id": phase_id})
    assert auth_call.status_code == 200

    audit = client.get("/documents/admin/audit-logs")
    assert audit.status_code == 200
    payload = audit.json()
    assert payload["total"] >= 1

    request_ids = [
        str(item.get("metadata", {}).get("request_id", ""))
        for item in payload.get("logs", [])
    ]
    assert phase_id in request_ids
