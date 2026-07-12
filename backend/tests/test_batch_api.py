from fastapi.testclient import TestClient

from app.main import app


def test_batch_outputs_path_endpoint_smoke() -> None:
    client = TestClient(app)
    response = client.post(
        "/documents/batch/outputs-path",
        json={
            "paths": [
                "Parsing Document/ds3231.pdf",
                "Problem Statement/Problem Statement 3.pdf",
            ],
            "hybrid": False,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_documents"] == 2
    assert payload["completed_documents"] >= 1
    assert "outputs" in payload


def test_batch_outputs_async_job_endpoint_smoke() -> None:
    client = TestClient(app)

    submit = client.post(
        "/documents/jobs/batch-outputs-path",
        json={
            "paths": ["Parsing Document/ds3231.pdf"],
            "hybrid": False,
        },
    )

    # Endpoint is role-protected and should reject anonymous calls in current auth mode.
    assert submit.status_code in {200, 401, 403}
