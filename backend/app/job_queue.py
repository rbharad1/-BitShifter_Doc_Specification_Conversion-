from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
from threading import Lock, Thread
from typing import Any
from uuid import uuid4

from app.config import PipelineConfig
from app.pipeline.service import PipelineService


@dataclass
class JobRecord:
    job_id: str
    job_type: str
    status: str
    created_at: str
    updated_at: str
    source_path: str
    run_id: str | None = None
    result: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class InMemoryJobQueue:
    def __init__(self, history_limit: int = 200) -> None:
        self.history_limit = max(10, history_limit)
        self._records: dict[str, JobRecord] = {}
        self._order: list[str] = []
        self._lock = Lock()

    def submit_compile_path(self, source_path: Path, pipeline_service: PipelineService) -> JobRecord:
        now = datetime.now(timezone.utc).isoformat()
        job = JobRecord(
            job_id=str(uuid4()),
            job_type="compile_path",
            status="queued",
            created_at=now,
            updated_at=now,
            source_path=str(source_path),
        )
        with self._lock:
            self._records[job.job_id] = job
            self._order.append(job.job_id)
            self._trim_history_locked()

        worker = Thread(target=self._run_compile_path, args=(job.job_id, source_path, pipeline_service), daemon=True)
        worker.start()
        return job

    def get(self, job_id: str) -> JobRecord | None:
        with self._lock:
            return self._records.get(job_id)

    def _run_compile_path(self, job_id: str, source_path: Path, pipeline_service: PipelineService) -> None:
        self._set_status(job_id, "running")
        try:
            payload = source_path.read_bytes()
            result = pipeline_service.compile(source_path.name, payload)
            run_id = result.hir.run_metadata.run_id
            summary = {
                "source_path": str(source_path),
                "register_entries": len(result.hir.register_entries),
                "signal_entries": len(result.hir.signal_entries),
                "entities": len(result.hir.entities),
                "relationships": len(result.hir.relationships),
            }
            self._set_completed(job_id, run_id=run_id, result=summary)
        except Exception as exc:  # noqa: BLE001 - background worker stores failure state.
            self._set_failed(job_id, str(exc))

    def _set_status(self, job_id: str, status: str) -> None:
        with self._lock:
            record = self._records.get(job_id)
            if record is None:
                return
            record.status = status
            record.updated_at = datetime.now(timezone.utc).isoformat()

    def _set_completed(self, job_id: str, run_id: str, result: dict[str, Any]) -> None:
        with self._lock:
            record = self._records.get(job_id)
            if record is None:
                return
            record.status = "completed"
            record.run_id = run_id
            record.result = result
            record.updated_at = datetime.now(timezone.utc).isoformat()

    def _set_failed(self, job_id: str, error: str) -> None:
        with self._lock:
            record = self._records.get(job_id)
            if record is None:
                return
            record.status = "failed"
            record.error = error
            record.updated_at = datetime.now(timezone.utc).isoformat()

    def _trim_history_locked(self) -> None:
        while len(self._order) > self.history_limit:
            oldest = self._order.pop(0)
            self._records.pop(oldest, None)


def _rq_compile_job(source_path: str) -> dict[str, Any]:
    path = Path(source_path)
    payload = path.read_bytes()
    result = PipelineService().compile(path.name, payload)
    return {
        "run_id": result.hir.run_metadata.run_id,
        "source_path": str(path),
        "register_entries": len(result.hir.register_entries),
        "signal_entries": len(result.hir.signal_entries),
        "entities": len(result.hir.entities),
        "relationships": len(result.hir.relationships),
    }


class RedisRQJobQueue:
    def __init__(self, redis_url: str, max_retries: int = 2, retry_intervals: tuple[int, ...] = (10, 30)) -> None:
        try:
            from redis import Redis
            from rq import Queue
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"Redis/RQ not available: {exc}") from exc

        self.redis = Redis.from_url(redis_url)
        self.queue = Queue("hsie-jobs", connection=self.redis)
        self.max_retries = max(0, int(max_retries))
        self.retry_intervals = tuple(max(1, int(v)) for v in retry_intervals if int(v) > 0)

    def submit_compile_path(self, source_path: Path, _pipeline_service: PipelineService) -> JobRecord:
        retry_obj = None
        if self.max_retries > 0:
            try:
                from rq import Retry

                retry_obj = Retry(max=self.max_retries, interval=list(self.retry_intervals) or [10])
            except Exception:
                retry_obj = None
        now = datetime.now(timezone.utc).isoformat()
        rq_job = self.queue.enqueue(_rq_compile_job, str(source_path), job_timeout=600, retry=retry_obj)
        return JobRecord(
            job_id=rq_job.id,
            job_type="compile_path",
            status="queued",
            created_at=now,
            updated_at=now,
            source_path=str(source_path),
        )

    def get(self, job_id: str) -> JobRecord | None:
        try:
            from rq.job import Job
        except Exception:  # noqa: BLE001
            return None

        try:
            rq_job = Job.fetch(job_id, connection=self.redis)
        except Exception:  # noqa: BLE001
            return None

        status = rq_job.get_status(refresh=True)
        result_payload: dict[str, Any] = {}
        run_id: str | None = None
        error: str | None = None
        if status == "finished" and isinstance(rq_job.result, dict):
            result_payload = rq_job.result
            run_id = str(rq_job.result.get("run_id", "")) or None
        if status == "failed":
            error = str(rq_job.exc_info or "job_failed")
            result_payload = {"dead_letter": True}

        created_at = datetime.fromtimestamp(rq_job.created_at.timestamp(), timezone.utc).isoformat() if rq_job.created_at else datetime.now(timezone.utc).isoformat()
        updated_at = datetime.now(timezone.utc).isoformat()
        return JobRecord(
            job_id=job_id,
            job_type="compile_path",
            status="completed" if status == "finished" else status,
            created_at=created_at,
            updated_at=updated_at,
            source_path=str(rq_job.args[0]) if rq_job.args else "",
            run_id=run_id,
            result=result_payload,
            error=error,
        )


def build_job_queue(config: PipelineConfig) -> Any:
    backend = (config.queue_backend or "memory").strip().lower()
    if backend == "redis":
        try:
            return RedisRQJobQueue(
                config.redis_url,
                max_retries=config.queue_max_retries,
                retry_intervals=config.queue_retry_intervals_seconds,
            )
        except Exception:
            return InMemoryJobQueue(history_limit=config.job_history_limit)
    return InMemoryJobQueue(history_limit=config.job_history_limit)
