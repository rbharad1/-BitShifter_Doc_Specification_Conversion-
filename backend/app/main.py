from __future__ import annotations

import json
import logging
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock, Thread
from uuid import uuid4

from pydantic import BaseModel
from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import JSONResponse, PlainTextResponse

from app.api_contracts import (
    AlertNotificationDispatchRequest,
    AlertNotificationDispatchResponse,
    AlertNotificationHistoryResponse,
    AlertNotificationPlanResponse,
    AlertReconcileResponse,
    AlertStateActionRequest,
    AlertStateRecordResponse,
    AlertStatesResponse,
    AuditLogsResponse,
    ArtifactHistoryResponse,
    ArtifactLookupResponse,
    BatchJobStatusResponse,
    BatchJobSubmitResponse,
    BatchOutputsPathResponse,
    JobHistoryResponse,
    JobStatusResponse,
    JobSubmitResponse,
    OperationsAlertsResponse,
    OperationsSummaryResponse,
    CompilePathResponse,
    ErrorResponse,
    HealthResponse,
    OutputsPathResponse,
    OutputsResponse,
    RerunExecutionPathResponse,
    RerunExecutionResponse,
    RerunPlanPathResponse,
    RerunPlanResponse,
    RetrievePathResponse,
    RetentionCleanupResponse,
    RunHistoryResponse,
    RunReportResponse,
    SchemaVersionResponse,
    TokenRequest,
    TokenResponse,
)
from app.auth import authorize_request, issue_access_token, require_roles, validate_auth_config
from app.artifact_store import ArtifactStore
from app.config import DEFAULT_CONFIG
from app.job_queue import build_job_queue
from app.metadata_store import MetadataStore

from app.llm_gateway import reset_force_deterministic, set_force_deterministic
from app.output.generators import OutputGenerator
from app.pipeline.service import PipelineService
from app.schemas import CompilationResult

logger = logging.getLogger("hsie.api")
if not logger.handlers:
    logging.basicConfig(level=getattr(logging, DEFAULT_CONFIG.log_level.upper(), logging.INFO))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    validate_auth_config(DEFAULT_CONFIG)
    yield


app = FastAPI(title="HSIE Compiler", version="0.1.0", lifespan=lifespan)
pipeline_service = PipelineService()
output_generator = OutputGenerator()
REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
artifact_store = ArtifactStore(
    root=((REPOSITORY_ROOT / DEFAULT_CONFIG.artifact_root).resolve() if not Path(DEFAULT_CONFIG.artifact_root).is_absolute() else Path(DEFAULT_CONFIG.artifact_root)),
    enabled=DEFAULT_CONFIG.artifact_persistence_enabled,
)
job_queue = build_job_queue(DEFAULT_CONFIG)
metadata_store = MetadataStore(
    db_path=((REPOSITORY_ROOT / DEFAULT_CONFIG.metadata_db_path).resolve() if not Path(DEFAULT_CONFIG.metadata_db_path).is_absolute() else Path(DEFAULT_CONFIG.metadata_db_path))
)
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class CompilePathRequest(BaseModel):
    path: str
    hybrid: bool | None = None


class RetrievePathRequest(BaseModel):
    path: str
    query: str
    top_k: int = 8
    kind_filter: list[str] = []
    section_hint: str | None = None


class CompileAsyncPathRequest(BaseModel):
    path: str


class CleanupRequest(BaseModel):
    dry_run: bool = True


class BatchCompilePathRequest(BaseModel):
    paths: list[str]
    hybrid: bool | None = None


class BatchCompileAsyncPathRequest(BaseModel):
    paths: list[str]
    hybrid: bool | None = None


COMMON_ERROR_RESPONSES = {
    400: {"model": ErrorResponse, "description": "Bad request"},
    404: {"model": ErrorResponse, "description": "Not found"},
    413: {"model": ErrorResponse, "description": "Payload too large"},
    415: {"model": ErrorResponse, "description": "Unsupported media type"},
    401: {"model": ErrorResponse, "description": "Unauthorized"},
    403: {"model": ErrorResponse, "description": "Forbidden"},
}


_BATCH_JOBS: dict[str, dict] = {}
_BATCH_LOCK = Lock()


def _request_id_from(request: Request) -> str:
    header_name = (DEFAULT_CONFIG.request_id_header or "x-request-id").strip() or "x-request-id"
    inbound = request.headers.get(header_name, "").strip()
    if inbound:
        return inbound
    return str(uuid4())


def _log_request_event(request: Request, status_code: int, duration_ms: float) -> None:
    request_id = getattr(request.state, "request_id", "")
    payload = {
        "event": "request_completed",
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "status_code": int(status_code),
        "duration_ms": round(float(duration_ms), 3),
    }
    logger.info(json.dumps(payload, ensure_ascii=True))


def _csv_escape(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _audit_action_for(request: Request) -> str:
    if request.url.path.startswith("/api/v1/admin") or request.url.path.startswith("/documents/admin"):
        return "admin_action"
    if request.url.path.startswith("/api/v1/auth/token"):
        return "token_issue"
    return "api_call"


def _record_audit(request: Request, status_code: int) -> None:
    payload = getattr(request.state, "auth_payload", None) or {}
    actor = str(payload.get("sub", payload.get("auth_type", "anonymous")))
    role = str(payload.get("role", "anonymous"))
    metadata_store.add_audit_log(
        actor=actor,
        role=role,
        action=_audit_action_for(request),
        method=request.method,
        path=request.url.path,
        status_code=status_code,
        metadata={
            "query": str(request.url.query or ""),
            "request_id": str(getattr(request.state, "request_id", "")),
        },
    )


@app.middleware("http")
async def request_context_and_logging(request: Request, call_next):
    request_id = _request_id_from(request)
    request.state.request_id = request_id
    start_time = time.perf_counter()

    response = await call_next(request)
    duration_ms = (time.perf_counter() - start_time) * 1000.0

    header_name = (DEFAULT_CONFIG.request_id_header or "x-request-id").strip() or "x-request-id"
    response.headers[header_name] = request_id
    _log_request_event(request, int(response.status_code), duration_ms)
    return response


@app.middleware("http")
async def api_key_guard(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/v1"):
        try:
            auth_payload = authorize_request(request, DEFAULT_CONFIG)
            if auth_payload is not None:
                request.state.auth_payload = auth_payload
        except HTTPException as exc:
            _record_audit(request, exc.status_code)
            denied = JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
            header_name = (DEFAULT_CONFIG.request_id_header or "x-request-id").strip() or "x-request-id"
            denied.headers[header_name] = str(getattr(request.state, "request_id", ""))
            return denied
    response = await call_next(request)
    if path.startswith("/api/v1"):
        _record_audit(request, int(response.status_code))
    return response


@app.post("/api/v1/auth/token", response_model=TokenResponse, responses=COMMON_ERROR_RESPONSES)
def issue_token(request: TokenRequest) -> dict:
    token = issue_access_token(DEFAULT_CONFIG, request.subject, request.role)
    return {"access_token": token, "token_type": "bearer"}


@app.get("/api/v1/admin/schema-version", response_model=SchemaVersionResponse, responses=COMMON_ERROR_RESPONSES)
@app.get("/documents/admin/schema-version", response_model=SchemaVersionResponse, responses=COMMON_ERROR_RESPONSES)
def get_schema_version(request: Request) -> dict:
    require_roles(request, {"admin"})
    return {"schema_version": metadata_store.schema_version()}


def _validate_filename_extension(filename: str) -> None:
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail=f"Unsupported file extension: {suffix or 'none'}")


def _validate_payload_size(payload: bytes) -> None:
    if len(payload) > DEFAULT_CONFIG.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds max upload bytes ({DEFAULT_CONFIG.max_upload_bytes})")


def _resolve_repository_path(path: str) -> Path:
    resolved_path = Path(path)
    if not resolved_path.is_absolute():
        resolved_path = (REPOSITORY_ROOT / resolved_path).resolve()

    try:
        resolved_path.relative_to(REPOSITORY_ROOT)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Path must stay within the repository root") from exc

    if not resolved_path.exists() or not resolved_path.is_file():
        raise HTTPException(status_code=404, detail=f"File not found: {resolved_path}")

    _validate_filename_extension(resolved_path.name)
    return resolved_path


def _process_outputs_for_path(path: Path, hybrid: bool | None) -> dict:
    payload = path.read_bytes()
    if not payload:
        raise HTTPException(status_code=400, detail=f"File is empty: {path}")
    _validate_payload_size(payload)

    result = pipeline_service.compile(path.name, payload)
    force_deterministic = hybrid is not None and not hybrid
    token = set_force_deterministic(force_deterministic)
    try:
        response = output_generator.generate_all(result)
    finally:
        reset_force_deterministic(token)

    run_id = response.get("json", {}).get("run_metadata", {}).get("run_id", "")
    artifact_record = artifact_store.persist_outputs(run_id, str(path), response)
    response["artifact_record"] = artifact_record
    metadata_store.upsert_run(
        run_id=run_id,
        source_path=str(path),
        status="completed",
        artifact_dir=artifact_record.get("artifact_dir"),
        metadata_json=str(response.get("json", {}).get("run_metadata", {})),
    )
    response["source_path"] = str(path)
    return response


def _run_batch_job(batch_job_id: str, resolved_paths: list[Path], hybrid: bool | None) -> None:
    for resolved_path in resolved_paths:
        try:
            output = _process_outputs_for_path(resolved_path, hybrid)
            with _BATCH_LOCK:
                job = _BATCH_JOBS.get(batch_job_id)
                if job is None:
                    return
                job["outputs"].append(output)
                job["completed_documents"] += 1
                job["updated_at"] = datetime.now(timezone.utc).isoformat()
        except Exception as exc:  # noqa: BLE001
            with _BATCH_LOCK:
                job = _BATCH_JOBS.get(batch_job_id)
                if job is None:
                    return
                job["errors"].append({"path": str(resolved_path), "error": str(exc)})
                job["failed_documents"] += 1
                job["updated_at"] = datetime.now(timezone.utc).isoformat()

    with _BATCH_LOCK:
        job = _BATCH_JOBS.get(batch_job_id)
        if job is None:
            return
        job["status"] = "completed"
        job["updated_at"] = datetime.now(timezone.utc).isoformat()


@app.get("/api/v1/health", response_model=HealthResponse)
@app.get("/health", response_model=HealthResponse)
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/documents/ingest", response_model=CompilationResult, responses=COMMON_ERROR_RESPONSES)
async def ingest_document(file: UploadFile = File(...)) -> dict:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")
    _validate_filename_extension(file.filename)
    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=400, detail="File is empty")
    _validate_payload_size(payload)
    result = pipeline_service.compile(file.filename, payload)
    return result.model_dump()


@app.post("/api/v1/documents/compile", response_model=CompilationResult, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/compile", response_model=CompilationResult, responses=COMMON_ERROR_RESPONSES)
async def compile_document(file: UploadFile = File(...)) -> dict:
    return await ingest_document(file)


@app.post("/api/v1/documents/compile-path", response_model=CompilePathResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/compile-path", response_model=CompilePathResponse, responses=COMMON_ERROR_RESPONSES)
def compile_document_from_path(request: CompilePathRequest) -> dict:
    resolved_path = _resolve_repository_path(request.path)

    payload = resolved_path.read_bytes()
    if not payload:
        raise HTTPException(status_code=400, detail="File is empty")
    _validate_payload_size(payload)

    result = pipeline_service.compile(resolved_path.name, payload)
    response = result.model_dump()
    response["source_path"] = str(resolved_path)
    return response


@app.post("/api/v1/documents/outputs", response_model=OutputsResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/outputs", response_model=OutputsResponse, responses=COMMON_ERROR_RESPONSES)
async def generate_outputs(file: UploadFile = File(...), hybrid: bool = Query(default=True)) -> dict:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")
    _validate_filename_extension(file.filename)
    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=400, detail="File is empty")
    _validate_payload_size(payload)
    result = pipeline_service.compile(file.filename, payload)
    token = set_force_deterministic(not hybrid)
    try:
        outputs = output_generator.generate_all(result)
    finally:
        reset_force_deterministic(token)
    run_id = outputs.get("json", {}).get("run_metadata", {}).get("run_id", "")
    artifact_record = artifact_store.persist_outputs(run_id, file.filename, outputs)
    outputs["artifact_record"] = artifact_record
    metadata_store.upsert_run(
        run_id=run_id,
        source_path=file.filename,
        status="completed",
        artifact_dir=artifact_record.get("artifact_dir"),
        metadata_json=str(outputs.get("json", {}).get("run_metadata", {})),
    )
    return outputs


@app.post("/api/v1/documents/outputs-path", response_model=OutputsPathResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/outputs-path", response_model=OutputsPathResponse, responses=COMMON_ERROR_RESPONSES)
def generate_outputs_from_path(request: CompilePathRequest) -> dict:
    resolved_path = _resolve_repository_path(request.path)

    payload = resolved_path.read_bytes()
    if not payload:
        raise HTTPException(status_code=400, detail="File is empty")
    _validate_payload_size(payload)

    result = pipeline_service.compile(resolved_path.name, payload)
    force_deterministic = request.hybrid is not None and not request.hybrid
    token = set_force_deterministic(force_deterministic)
    try:
        response = output_generator.generate_all(result)
    finally:
        reset_force_deterministic(token)
    run_id = response.get("json", {}).get("run_metadata", {}).get("run_id", "")
    artifact_record = artifact_store.persist_outputs(run_id, str(resolved_path), response)
    response["artifact_record"] = artifact_record
    metadata_store.upsert_run(
        run_id=run_id,
        source_path=str(resolved_path),
        status="completed",
        artifact_dir=artifact_record.get("artifact_dir"),
        metadata_json=str(response.get("json", {}).get("run_metadata", {})),
    )
    response["source_path"] = str(resolved_path)
    return response


@app.post("/api/v1/documents/batch/outputs-path", response_model=BatchOutputsPathResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/batch/outputs-path", response_model=BatchOutputsPathResponse, responses=COMMON_ERROR_RESPONSES)
def generate_batch_outputs_from_path(request: BatchCompilePathRequest) -> dict:
    if not request.paths:
        raise HTTPException(status_code=400, detail="At least one path is required")
    if len(request.paths) > 25:
        raise HTTPException(status_code=400, detail="Batch size exceeds limit (25)")

    outputs: list[dict] = []
    errors: list[dict[str, str]] = []
    for raw_path in request.paths:
        try:
            resolved_path = _resolve_repository_path(raw_path)
            outputs.append(_process_outputs_for_path(resolved_path, request.hybrid))
        except Exception as exc:  # noqa: BLE001
            errors.append({"path": str(raw_path), "error": str(exc)})

    return {
        "total_documents": len(request.paths),
        "completed_documents": len(outputs),
        "failed_documents": len(errors),
        "outputs": outputs,
        "errors": errors,
    }


@app.post("/api/v1/documents/jobs/batch-outputs-path", response_model=BatchJobSubmitResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/jobs/batch-outputs-path", response_model=BatchJobSubmitResponse, responses=COMMON_ERROR_RESPONSES)
def submit_batch_outputs_job(request: BatchCompileAsyncPathRequest, http_request: Request) -> dict:
    require_roles(http_request, {"operator", "admin"})
    if not request.paths:
        raise HTTPException(status_code=400, detail="At least one path is required")
    if len(request.paths) > 25:
        raise HTTPException(status_code=400, detail="Batch size exceeds limit (25)")

    resolved_paths = [_resolve_repository_path(raw_path) for raw_path in request.paths]
    batch_job_id = str(uuid4())
    now = datetime.now(timezone.utc).isoformat()
    with _BATCH_LOCK:
        _BATCH_JOBS[batch_job_id] = {
            "batch_job_id": batch_job_id,
            "status": "running",
            "total_documents": len(resolved_paths),
            "completed_documents": 0,
            "failed_documents": 0,
            "created_at": now,
            "updated_at": now,
            "outputs": [],
            "errors": [],
        }

    Thread(target=_run_batch_job, args=(batch_job_id, resolved_paths, request.hybrid), daemon=True).start()
    return {
        "batch_job_id": batch_job_id,
        "status": "running",
        "total_documents": len(resolved_paths),
        "created_at": now,
    }


@app.get("/api/v1/documents/jobs/batch-outputs-path/{batch_job_id}", response_model=BatchJobStatusResponse, responses=COMMON_ERROR_RESPONSES)
@app.get("/documents/jobs/batch-outputs-path/{batch_job_id}", response_model=BatchJobStatusResponse, responses=COMMON_ERROR_RESPONSES)
def get_batch_outputs_job_status(batch_job_id: str, http_request: Request) -> dict:
    require_roles(http_request, {"operator", "admin"})
    with _BATCH_LOCK:
        job = _BATCH_JOBS.get(batch_job_id)
        if job is None:
            raise HTTPException(status_code=404, detail=f"Batch job not found: {batch_job_id}")
        return dict(job)


@app.post("/api/v1/documents/rerun-plan", response_model=RerunPlanResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/rerun-plan", response_model=RerunPlanResponse, responses=COMMON_ERROR_RESPONSES)
async def generate_rerun_plan(file: UploadFile = File(...)) -> dict:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")
    _validate_filename_extension(file.filename)
    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=400, detail="File is empty")
    _validate_payload_size(payload)
    result = pipeline_service.compile(file.filename, payload)
    return output_generator.generate_rerun_plan(result)


@app.post("/api/v1/documents/rerun-plan-path", response_model=RerunPlanPathResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/rerun-plan-path", response_model=RerunPlanPathResponse, responses=COMMON_ERROR_RESPONSES)
def generate_rerun_plan_from_path(request: CompilePathRequest) -> dict:
    resolved_path = _resolve_repository_path(request.path)

    payload = resolved_path.read_bytes()
    if not payload:
        raise HTTPException(status_code=400, detail="File is empty")
    _validate_payload_size(payload)

    result = pipeline_service.compile(resolved_path.name, payload)
    response = output_generator.generate_rerun_plan(result)
    response["source_path"] = str(resolved_path)
    return response


@app.post("/api/v1/documents/rerun-execution", response_model=RerunExecutionResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/rerun-execution", response_model=RerunExecutionResponse, responses=COMMON_ERROR_RESPONSES)
async def generate_rerun_execution_preview(file: UploadFile = File(...)) -> dict:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")
    _validate_filename_extension(file.filename)
    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=400, detail="File is empty")
    _validate_payload_size(payload)
    result = pipeline_service.compile(file.filename, payload)
    return output_generator.generate_rerun_execution_preview(result)


@app.post("/api/v1/documents/rerun-execution-path", response_model=RerunExecutionPathResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/rerun-execution-path", response_model=RerunExecutionPathResponse, responses=COMMON_ERROR_RESPONSES)
def generate_rerun_execution_preview_from_path(request: CompilePathRequest) -> dict:
    resolved_path = _resolve_repository_path(request.path)

    payload = resolved_path.read_bytes()
    if not payload:
        raise HTTPException(status_code=400, detail="File is empty")
    _validate_payload_size(payload)

    result = pipeline_service.compile(resolved_path.name, payload)
    response = output_generator.generate_rerun_execution_preview(result)
    response["source_path"] = str(resolved_path)
    return response


@app.post("/api/v1/documents/retrieve-path", response_model=RetrievePathResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/retrieve-path", response_model=RetrievePathResponse, responses=COMMON_ERROR_RESPONSES)
def retrieve_document_objects_from_path(request: RetrievePathRequest) -> dict:
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query is required")

    resolved_path = _resolve_repository_path(request.path)

    payload = resolved_path.read_bytes()
    if not payload:
        raise HTTPException(status_code=400, detail="File is empty")
    _validate_payload_size(payload)

    result = pipeline_service.compile(resolved_path.name, payload)
    hits = pipeline_service.retrieve_from_result(
        result=result,
        query=request.query,
        top_k=request.top_k,
        kind_filter=request.kind_filter,
        section_hint=request.section_hint,
    )
    return {
        "source_path": str(resolved_path),
        "query": request.query,
        "retrieval_mode": result.object_index.retrieval_mode,
        "total_hits": len(hits),
        "hits": [hit.model_dump() for hit in hits],
    }


@app.post("/api/v1/documents/run-report-path", response_model=RunReportResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/run-report-path", response_model=RunReportResponse, responses=COMMON_ERROR_RESPONSES)
def run_report_from_path(request: CompilePathRequest) -> dict:
    resolved_path = _resolve_repository_path(request.path)

    payload = resolved_path.read_bytes()
    if not payload:
        raise HTTPException(status_code=400, detail="File is empty")
    _validate_payload_size(payload)

    result = pipeline_service.compile(resolved_path.name, payload)
    outputs = output_generator.generate_all(result)
    run_id = outputs.get("json", {}).get("run_metadata", {}).get("run_id", "")
    artifact_record = artifact_store.persist_outputs(run_id, str(resolved_path), outputs)
    metadata_store.upsert_run(
        run_id=run_id,
        source_path=str(resolved_path),
        status="completed",
        artifact_dir=artifact_record.get("artifact_dir"),
        metadata_json=str(outputs.get("json", {}).get("run_metadata", {})),
    )
    return {
        "source_path": str(resolved_path),
        "run_metadata": outputs.get("json", {}).get("run_metadata", {}),
        "hybrid_observability": outputs.get("hybrid_observability", {}),
        "stage_statuses": outputs.get("hybrid_observability", {}).get("stage_statuses", {}),
        "artifact_record": artifact_record,
    }


@app.get("/api/v1/documents/artifacts/{run_id}", response_model=ArtifactLookupResponse, responses=COMMON_ERROR_RESPONSES)
@app.get("/documents/artifacts/{run_id}", response_model=ArtifactLookupResponse, responses=COMMON_ERROR_RESPONSES)
def get_artifact_index(run_id: str) -> dict:
    index = artifact_store.get_run_index(run_id)
    return {
        "run_id": run_id,
        "exists": index is not None,
        "index": index or {},
    }


@app.get("/api/v1/documents/artifacts", response_model=ArtifactHistoryResponse, responses=COMMON_ERROR_RESPONSES)
@app.get("/documents/artifacts", response_model=ArtifactHistoryResponse, responses=COMMON_ERROR_RESPONSES)
def list_artifact_indices(limit: int = 20) -> dict:
    runs = artifact_store.list_run_indices(limit=max(1, min(limit, 200)))
    return {
        "total": len(runs),
        "runs": runs,
    }


@app.get("/api/v1/runs", response_model=RunHistoryResponse, responses=COMMON_ERROR_RESPONSES)
@app.get("/documents/runs", response_model=RunHistoryResponse, responses=COMMON_ERROR_RESPONSES)
def list_runs(limit: int = 20) -> dict:
    runs = metadata_store.list_runs(limit=max(1, min(limit, 200)))
    return {"total": len(runs), "runs": runs}


@app.get("/api/v1/jobs", response_model=JobHistoryResponse, responses=COMMON_ERROR_RESPONSES)
@app.get("/documents/jobs", response_model=JobHistoryResponse, responses=COMMON_ERROR_RESPONSES)
def list_jobs(limit: int = 20) -> dict:
    jobs = metadata_store.list_jobs(limit=max(1, min(limit, 200)))
    return {"total": len(jobs), "jobs": jobs}


@app.post("/api/v1/documents/jobs/compile-path", response_model=JobSubmitResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/jobs/compile-path", response_model=JobSubmitResponse, responses=COMMON_ERROR_RESPONSES)
def submit_compile_path_job(request: CompileAsyncPathRequest, http_request: Request) -> dict:
    require_roles(http_request, {"operator", "admin"})
    resolved_path = _resolve_repository_path(request.path)
    payload = resolved_path.read_bytes()
    if not payload:
        raise HTTPException(status_code=400, detail="File is empty")
    _validate_payload_size(payload)

    job = job_queue.submit_compile_path(resolved_path, pipeline_service)
    metadata_store.upsert_job(
        {
            "job_id": job.job_id,
            "job_type": job.job_type,
            "status": job.status,
            "source_path": job.source_path,
            "run_id": job.run_id,
            "created_at": job.created_at,
            "updated_at": job.updated_at,
            "error": job.error,
            "result_json": str(job.result),
        }
    )
    return {
        "job_id": job.job_id,
        "job_type": job.job_type,
        "status": job.status,
        "created_at": job.created_at,
    }


@app.get("/api/v1/documents/jobs/{job_id}", response_model=JobStatusResponse, responses=COMMON_ERROR_RESPONSES)
@app.get("/documents/jobs/{job_id}", response_model=JobStatusResponse, responses=COMMON_ERROR_RESPONSES)
def get_job_status(job_id: str) -> dict:
    job = job_queue.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
    metadata_store.upsert_job(
        {
            "job_id": job.job_id,
            "job_type": job.job_type,
            "status": job.status,
            "source_path": job.source_path,
            "run_id": job.run_id,
            "created_at": job.created_at,
            "updated_at": job.updated_at,
            "error": job.error,
            "result_json": str(job.result),
        }
    )
    return {
        "job_id": job.job_id,
        "job_type": job.job_type,
        "status": job.status,
        "source_path": job.source_path,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
        "run_id": job.run_id,
        "result": job.result,
        "error": job.error,
    }


@app.post("/api/v1/admin/cleanup", response_model=RetentionCleanupResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/admin/cleanup", response_model=RetentionCleanupResponse, responses=COMMON_ERROR_RESPONSES)
def cleanup_retention(request: CleanupRequest, http_request: Request) -> dict:
    require_roles(http_request, {"admin"})
    if request.dry_run:
        return {"deleted_runs": 0, "deleted_jobs": 0}
    return metadata_store.cleanup_retention(DEFAULT_CONFIG.retention_days)


@app.get("/api/v1/admin/audit-logs", response_model=AuditLogsResponse, responses=COMMON_ERROR_RESPONSES)
@app.get("/documents/admin/audit-logs", response_model=AuditLogsResponse, responses=COMMON_ERROR_RESPONSES)
def get_audit_logs(
    request: Request,
    limit: int = 100,
    role: str | None = None,
    actor: str | None = None,
    path_prefix: str | None = None,
    status_code: int | None = None,
) -> dict:
    require_roles(request, {"admin"})
    logs = metadata_store.list_audit_logs(
        limit=max(1, min(limit, 500)),
        role=role,
        actor=actor,
        path_prefix=path_prefix,
        status_code=status_code,
    )
    return {"total": len(logs), "logs": logs}


@app.get("/api/v1/admin/audit-logs/export", response_class=PlainTextResponse, responses=COMMON_ERROR_RESPONSES)
@app.get("/documents/admin/audit-logs/export", response_class=PlainTextResponse, responses=COMMON_ERROR_RESPONSES)
def export_audit_logs(
    request: Request,
    limit: int = 100,
    role: str | None = None,
    actor: str | None = None,
    path_prefix: str | None = None,
    status_code: int | None = None,
) -> str:
    require_roles(request, {"admin"})
    logs = metadata_store.list_audit_logs(
        limit=max(1, min(limit, 500)),
        role=role,
        actor=actor,
        path_prefix=path_prefix,
        status_code=status_code,
    )
    header = "id,actor,role,action,method,path,status_code,created_at,request_id"
    lines = [header]
    for log in logs:
        request_id = str(log.get("metadata", {}).get("request_id", ""))
        values = [
            str(log.get("id", "")),
            str(log.get("actor", "")),
            str(log.get("role", "")),
            str(log.get("action", "")),
            str(log.get("method", "")),
            str(log.get("path", "")),
            str(log.get("status_code", "")),
            str(log.get("created_at", "")),
            request_id,
        ]
        escaped = [_csv_escape(value) for value in values]
        lines.append(",".join(escaped))
    return "\n".join(lines)


@app.get("/api/v1/admin/operations-summary", response_model=OperationsSummaryResponse, responses=COMMON_ERROR_RESPONSES)
@app.get("/documents/admin/operations-summary", response_model=OperationsSummaryResponse, responses=COMMON_ERROR_RESPONSES)
def get_operations_summary(request: Request, window_hours: int = 24) -> dict:
    require_roles(request, {"admin"})
    return metadata_store.summarize_operations(window_hours=window_hours)


@app.get("/api/v1/admin/alerts", response_model=OperationsAlertsResponse, responses=COMMON_ERROR_RESPONSES)
@app.get("/documents/admin/alerts", response_model=OperationsAlertsResponse, responses=COMMON_ERROR_RESPONSES)
def get_operations_alerts(request: Request, window_hours: int | None = None) -> dict:
    require_roles(request, {"admin"})
    effective_window = max(1, int(window_hours or DEFAULT_CONFIG.alerts_window_hours))
    payload = metadata_store.evaluate_operations_alerts(
        window_hours=effective_window,
        failed_jobs_threshold=DEFAULT_CONFIG.alerts_failed_jobs_threshold,
        audit_error_threshold=DEFAULT_CONFIG.alerts_audit_error_threshold,
        stale_job_minutes=DEFAULT_CONFIG.alerts_stale_job_minutes,
    )
    metadata_store.normalize_alert_states(
        active_alert_ids={str(item.get("alert_id", "")) for item in payload.get("alerts", [])},
        auto_clear_acknowledged=DEFAULT_CONFIG.alerts_auto_clear_acknowledged,
    )
    return metadata_store.evaluate_operations_alerts(
        window_hours=effective_window,
        failed_jobs_threshold=DEFAULT_CONFIG.alerts_failed_jobs_threshold,
        audit_error_threshold=DEFAULT_CONFIG.alerts_audit_error_threshold,
        stale_job_minutes=DEFAULT_CONFIG.alerts_stale_job_minutes,
    )


@app.get("/api/v1/admin/alert-states", response_model=AlertStatesResponse, responses=COMMON_ERROR_RESPONSES)
@app.get("/documents/admin/alert-states", response_model=AlertStatesResponse, responses=COMMON_ERROR_RESPONSES)
def list_alert_states(request: Request, limit: int = 100) -> dict:
    require_roles(request, {"admin"})
    states = metadata_store.list_alert_states(limit=max(1, min(limit, 500)))
    return {"total": len(states), "states": states}


@app.post("/api/v1/admin/alerts/{alert_id}/acknowledge", response_model=AlertStateRecordResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/admin/alerts/{alert_id}/acknowledge", response_model=AlertStateRecordResponse, responses=COMMON_ERROR_RESPONSES)
def acknowledge_alert(alert_id: str, request: Request, payload: AlertStateActionRequest) -> dict:
    require_roles(request, {"admin"})
    return metadata_store.upsert_alert_state(alert_id=alert_id, status="acknowledged", actor=payload.actor, note=payload.note)


@app.post("/api/v1/admin/alerts/{alert_id}/suppress", response_model=AlertStateRecordResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/admin/alerts/{alert_id}/suppress", response_model=AlertStateRecordResponse, responses=COMMON_ERROR_RESPONSES)
def suppress_alert(alert_id: str, request: Request, payload: AlertStateActionRequest) -> dict:
    require_roles(request, {"admin"})
    duration_minutes = max(1, int(payload.duration_minutes or 60))
    suppressed_until = (datetime.now(timezone.utc) + timedelta(minutes=duration_minutes)).isoformat()
    return metadata_store.upsert_alert_state(
        alert_id=alert_id,
        status="suppressed",
        actor=payload.actor,
        note=payload.note,
        suppressed_until=suppressed_until,
    )


@app.post("/api/v1/admin/alerts/{alert_id}/clear", response_model=AlertStateRecordResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/admin/alerts/{alert_id}/clear", response_model=AlertStateRecordResponse, responses=COMMON_ERROR_RESPONSES)
def clear_alert(alert_id: str, request: Request, payload: AlertStateActionRequest) -> dict:
    require_roles(request, {"admin"})
    metadata_store.clear_alert_state(alert_id)
    return {
        "alert_id": alert_id,
        "status": "open",
        "acknowledged_by": payload.actor,
        "note": payload.note,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "suppressed_until": None,
    }


@app.post("/api/v1/admin/alerts/reconcile", response_model=AlertReconcileResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/admin/alerts/reconcile", response_model=AlertReconcileResponse, responses=COMMON_ERROR_RESPONSES)
def reconcile_alert_states(request: Request, window_hours: int | None = None) -> dict:
    require_roles(request, {"admin"})
    effective_window = max(1, int(window_hours or DEFAULT_CONFIG.alerts_window_hours))
    active = metadata_store.evaluate_operations_alerts(
        window_hours=effective_window,
        failed_jobs_threshold=DEFAULT_CONFIG.alerts_failed_jobs_threshold,
        audit_error_threshold=DEFAULT_CONFIG.alerts_audit_error_threshold,
        stale_job_minutes=DEFAULT_CONFIG.alerts_stale_job_minutes,
    )
    return metadata_store.normalize_alert_states(
        active_alert_ids={str(item.get("alert_id", "")) for item in active.get("alerts", [])},
        auto_clear_acknowledged=DEFAULT_CONFIG.alerts_auto_clear_acknowledged,
    )


@app.get("/api/v1/admin/alerts/notification-plan", response_model=AlertNotificationPlanResponse, responses=COMMON_ERROR_RESPONSES)
@app.get("/documents/admin/alerts/notification-plan", response_model=AlertNotificationPlanResponse, responses=COMMON_ERROR_RESPONSES)
def get_alert_notification_plan(request: Request, window_hours: int | None = None, channel: str = "ops_log") -> dict:
    require_roles(request, {"admin"})
    effective_window = max(1, int(window_hours or DEFAULT_CONFIG.alerts_window_hours))
    return metadata_store.plan_alert_notifications(
        window_hours=effective_window,
        failed_jobs_threshold=DEFAULT_CONFIG.alerts_failed_jobs_threshold,
        audit_error_threshold=DEFAULT_CONFIG.alerts_audit_error_threshold,
        stale_job_minutes=DEFAULT_CONFIG.alerts_stale_job_minutes,
        notify_on_severities=DEFAULT_CONFIG.alerts_notification_severities,
        cooldown_minutes=DEFAULT_CONFIG.alerts_notification_cooldown_minutes,
        escalation_minutes=DEFAULT_CONFIG.alerts_escalation_minutes,
        channel=channel,
    )


@app.get("/api/v1/admin/alerts/notifications", response_model=AlertNotificationHistoryResponse, responses=COMMON_ERROR_RESPONSES)
@app.get("/documents/admin/alerts/notifications", response_model=AlertNotificationHistoryResponse, responses=COMMON_ERROR_RESPONSES)
def list_alert_notification_history(request: Request, limit: int = 100, alert_id: str | None = None) -> dict:
    require_roles(request, {"admin"})
    notifications = metadata_store.list_alert_notifications(limit=max(1, min(limit, 500)), alert_id=alert_id)
    return {"total": len(notifications), "notifications": notifications}


@app.post("/api/v1/admin/alerts/notifications/dispatch", response_model=AlertNotificationDispatchResponse, responses=COMMON_ERROR_RESPONSES)
@app.post("/documents/admin/alerts/notifications/dispatch", response_model=AlertNotificationDispatchResponse, responses=COMMON_ERROR_RESPONSES)
def dispatch_alert_notifications(request: Request, payload: AlertNotificationDispatchRequest, window_hours: int | None = None) -> dict:
    require_roles(request, {"admin"})
    effective_window = max(1, int(window_hours or DEFAULT_CONFIG.alerts_window_hours))
    return metadata_store.dispatch_alert_notifications(
        actor=payload.actor,
        note=payload.note,
        window_hours=effective_window,
        failed_jobs_threshold=DEFAULT_CONFIG.alerts_failed_jobs_threshold,
        audit_error_threshold=DEFAULT_CONFIG.alerts_audit_error_threshold,
        stale_job_minutes=DEFAULT_CONFIG.alerts_stale_job_minutes,
        notify_on_severities=DEFAULT_CONFIG.alerts_notification_severities,
        cooldown_minutes=DEFAULT_CONFIG.alerts_notification_cooldown_minutes,
        escalation_minutes=DEFAULT_CONFIG.alerts_escalation_minutes,
        channel=payload.channel,
    )
