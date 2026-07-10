from fastapi.testclient import TestClient

from hardware_spec_compiler.api import create_app
from hardware_spec_compiler.config.settings import CompilerConfig
from hardware_spec_compiler.web.ui import render_console_html


def test_web_console_contains_phase_ten_views() -> None:
    html = render_console_html()

    for expected in (
        "Upload",
        "Progress",
        "Hierarchy",
        "Entities",
        "Relationships",
        "Evidence",
        "JSON",
        "Markdown",
        "Diagrams",
        "Validation",
        "Downloads",
    ):
        assert expected in html

    assert "/api/v1/compile" in html
    assert "/api/v1/runs" in html


def test_api_serves_web_console(tmp_path) -> None:
    app = create_app(CompilerConfig(output_dir=tmp_path / "runs", _env_file=None))
    client = TestClient(app)

    response = client.get("/")

    assert response.status_code == 200
    assert "Hardware Specification Compiler" in response.text
    assert "text/html" in response.headers["content-type"]
