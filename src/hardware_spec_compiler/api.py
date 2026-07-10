"""FastAPI application entry point."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, UploadFile, status
from fastapi.responses import FileResponse, HTMLResponse
from starlette.concurrency import run_in_threadpool

from hardware_spec_compiler.config.settings import CompilerConfig
from hardware_spec_compiler.pipeline.compiler import HardwareSpecCompiler
from hardware_spec_compiler.pipeline.run_index import RunIndex, RunRecord
from hardware_spec_compiler.web.ui import render_console_html


def create_app(config: CompilerConfig | None = None) -> FastAPI:
    """Create the FastAPI app with injectable runtime configuration."""

    runtime_config = config or CompilerConfig()
    app = FastAPI(title="Hardware Specification Compiler", version="0.1.0")
    app.state.config = runtime_config
    app.state.run_index = RunIndex(runtime_config.output_dir)

    @app.get("/", response_class=HTMLResponse)
    def web_console() -> str:
        """Serve the web console."""

        return render_console_html()

    @app.get("/api/v1/health")
    def health() -> dict[str, str]:
        """Return service health."""

        return {"status": "ok"}

    @app.post("/api/v1/compile", status_code=status.HTTP_202_ACCEPTED)
    async def compile_document(file: UploadFile) -> dict[str, object]:
        """Compile an uploaded document and persist run artifacts."""

        filename = _validated_filename(file.filename)
        payload = await file.read()
        max_bytes = runtime_config.max_upload_size_mb * 1024 * 1024
        if len(payload) > max_bytes:
            raise HTTPException(status_code=413, detail="Uploaded file exceeds configured limit")

        uploads_dir = runtime_config.output_dir / "uploads" / uuid4().hex
        uploads_dir.mkdir(parents=True, exist_ok=True)
        source_path = uploads_dir / filename.name
        source_path.write_bytes(payload)

        compiler = HardwareSpecCompiler(runtime_config)
        result = await run_in_threadpool(compiler.compile, source_path)
        record = RunIndex(runtime_config.output_dir).get_run(result.run_id)
        return {
            "run_id": result.run_id,
            "status": result.status.value,
            "output_directory": str(result.output_directory),
            "warnings": result.warnings,
            "artifacts": record.artifacts if record is not None else [],
        }

    @app.get("/api/v1/runs")
    def list_runs() -> list[dict[str, object]]:
        """List indexed compiler runs."""

        return [_run_payload(record) for record in RunIndex(runtime_config.output_dir).list_runs()]

    @app.get("/api/v1/runs/{run_id}")
    def get_run(run_id: str) -> dict[str, object]:
        """Return indexed run metadata."""

        record = RunIndex(runtime_config.output_dir).get_run(run_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Run not found")
        return _run_payload(record)

    @app.get("/api/v1/runs/{run_id}/artifacts/{artifact_path:path}")
    def download_artifact(run_id: str, artifact_path: str) -> FileResponse:
        """Download one generated artifact by run-relative path."""

        path = RunIndex(runtime_config.output_dir).artifact_path(run_id, artifact_path)
        if path is None:
            raise HTTPException(status_code=404, detail="Artifact not found")
        return FileResponse(path, filename=Path(artifact_path).name)

    return app


def _validated_filename(filename: str | None) -> Path:
    if filename is None:
        raise HTTPException(status_code=400, detail="Uploaded file must include a filename")
    path = Path(filename).name
    if not path:
        raise HTTPException(status_code=400, detail="Uploaded file must include a filename")
    source_path = Path(path)
    if source_path.suffix.lower() not in {".pdf", ".docx", ".txt"}:
        raise HTTPException(
            status_code=415,
            detail="Supported extensions are .pdf, .docx, and .txt",
        )
    return source_path


def _run_payload(record: RunRecord) -> dict[str, object]:
    return {
        "run_id": record.run_id,
        "status": record.status.value,
        "output_directory": str(record.output_directory),
        "created_at": record.created_at.isoformat(),
        "warnings": record.warnings,
        "artifacts": record.artifacts,
    }


app = create_app()
