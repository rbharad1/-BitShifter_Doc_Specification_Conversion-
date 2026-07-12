# HSIE Backend

This package contains the compiler pipeline for phases 0 through 16.

## Included

- FastAPI API gateway
- PDF, DOCX, and TXT parsers
- Optional OCR fallback for low-text PDF pages
- Raw document object model
- Layout and structure analysis
- Semantic object extraction
- Rule engine for HIR assembly with value/unit normalization
- Hybrid runtime gateway with optional Copilot CLI provider
- Discovery, worker, relationship resolver, validator, and refinement hybrid stages with deterministic fallback
- Hybrid observability artifact and run report endpoint
- Golden-set evaluation runner (`evaluate_phase6.py`)
- Multi-criteria evaluation protocol and thresholds (`evaluation/EVALUATION_PROTOCOL.md`)
- Dataset split/format governance checks (`evaluation/dataset_manifest.json`, `dataset_coverage` report)
- API version aliases under `/api/v1/*`
- Artifact persistence and lineage lookup endpoint
- Upload type and size guardrails for production hardening
- API key guard support for versioned routes
- Async compile job queue endpoints (`/documents/jobs/*`)
- Batch outputs endpoints (`/documents/batch/outputs-path`, `/documents/jobs/batch-outputs-path`)
- Artifact run-history listing endpoint (`/documents/artifacts`)
- JWT RBAC auth mode and token issuance endpoint
- SQLite metadata store with run/job history endpoints
- Migration-tracked SQLite schema with version endpoint
- Retention cleanup endpoint for metadata lifecycle
- Redis/RQ durable queue option with memory fallback
- Lifespan-based startup validation for auth policy enforcement
- Request ID propagation and structured API request completion logging
- Retry-aware Redis queue submission settings and failed-job dead-letter signal
- Admin operations summary endpoint for run/job/audit analytics
- Filtered audit log inspection and CSV export endpoints
- Threshold-based admin alerts for failed jobs, stale jobs, and audit error spikes
- Persisted alert acknowledgement and suppression lifecycle endpoints
- Automatic alert-state reconciliation and suppression expiry normalization

## Development Notes

Install the backend dependencies from the repository root with `requirements.txt`, then run the FastAPI app from the root using `--app-dir backend`.

Example:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

