from fastapi.testclient import TestClient

from hardware_spec_compiler.api import create_app
from hardware_spec_compiler.config.settings import CompilerConfig


def test_api_compiles_upload_and_serves_artifact(tmp_path) -> None:
    app = create_app(CompilerConfig(output_dir=tmp_path / "runs", _env_file=None))
    client = TestClient(app)

    response = client.post(
        "/api/v1/compile",
        files={"file": ("example.txt", b"1 Overview\nDMA uses AWADDR[39:0].\n", "text/plain")},
    )

    assert response.status_code == 202
    payload = response.json()
    assert payload["status"] == "PARTIAL_SUCCESS"
    assert "structured_markdown.md" in payload["artifacts"]

    run_response = client.get(f"/api/v1/runs/{payload['run_id']}")
    assert run_response.status_code == 200
    assert run_response.json()["run_id"] == payload["run_id"]

    artifact_response = client.get(
        f"/api/v1/runs/{payload['run_id']}/artifacts/structured_markdown.md"
    )
    assert artifact_response.status_code == 200
    assert "# example" in artifact_response.text


def test_api_rejects_unsupported_upload_extension(tmp_path) -> None:
    app = create_app(CompilerConfig(output_dir=tmp_path / "runs", _env_file=None))
    client = TestClient(app)

    response = client.post(
        "/api/v1/compile",
        files={"file": ("example.csv", b"name,value\n", "text/csv")},
    )

    assert response.status_code == 415
