# BitShifter — Doc Specification Conversion

**Silicon Design Domain — Agent-Friendly Hardware Specification Conversion**

## Objective

Convert hardware specification documents into structured, machine-consumable
formats suitable for AI agents.

## Challenge Overview

Hardware specifications are commonly authored as PDFs, Word documents, or
unstructured text, making them difficult for AI systems to consume effectively.

The challenge is to build a system that **extracts, normalizes, and transforms**
hardware specifications into structured documentation and visual
representations.

## Input Formats

- PDF
- Microsoft Word
- Plain Text

## Expected Outputs

- Structured Markdown
- Mermaid Architecture Diagrams
- Data Flow Diagrams
- Dependency Graphs

## Expected Capabilities

- Information extraction
- Document normalization
- Relationship identification
- Diagram generation
- Hierarchical organization of specifications

## Dataset & Evaluation

- 2–3 sample specifications for development
- 2–3 unseen specifications for evaluation

## Success Criteria

- Accuracy and completeness of extracted data
- Readability and organization of Markdown output
- Correctness of generated visualizations
- Robustness across varying document styles

## Repository Structure

```
.
├── backend/               # HSIE backend compiler scaffold
├── frontend/              # Streamlit shell for upload and result review
├── Problem Statement/     # Original challenge problem statement (PDF)
└── Parsing Document/      # Sample hardware specification(s) used for parsing
```

## Implementation Status

The repository now includes the first compiler slice through Phase 17:

- FastAPI backend scaffold
- Streamlit frontend shell for document upload and result inspection
- Deterministic PDF, DOCX, and TXT ingestion
- Raw document object model
- Layout and structure analysis
- Semantic object extraction
- Rule-based HIR assembly for registers, timing tables, signal tables, and boilerplate filtering

## Architecture Baseline (Current)

- Compiler-first pipeline with Hardware IR (HIR) as the single source of truth
- Deterministic extraction path is the default runtime mode
- LLM usage is optional and reserved for ambiguity handling in future phases
- Streamlit remains the active demo UI for this repository
- React + Vite is planned as a production-facing frontend migration

## Contract and Provenance Policy

- Every deterministic register, timing, and signal entry includes provenance metadata
	- source_object_ids
	- page_span
	- extraction_method
	- confidence
- Canonical JSON output validation enforces provenance-aware entry schemas
- Re-run planning and execution preview are generated from HIR-derived validation outputs

## Tracked Roadmap

Execution checklist for active implementation phases:

- `IMPLEMENTATION_CHECKLIST.md`

## Operational Metadata and Contracts

- Primary API endpoints now declare strict response models.
- Compile and output artifacts now include run-level metadata:
	- run_id
	- compiled_at
	- parser_pack_version
	- rule_pack_version
	- stage_timings_ms
- Backend smoke tests cover upload endpoints for compile, outputs, rerun-plan, and rerun-execution.
- CI workflow runs backend tests on push and pull requests under `.github/workflows/backend-ci.yml`.

## Release Notes

- Phase 1 complete: architecture baseline, provenance contract, and compiler metadata contract.
- Phase 2 complete: deterministic object indexing and retrieval-first API path.
- Phase 3 complete: standardized validation issue schema and actionable rerun contract hardening.
- Phase 4 complete: strict primary endpoint response models, run metadata, smoke tests, and CI test gate.
- Phase 5 complete: full hybrid stage integration (worker, relationship resolver, validator, refinement), API/JSON contract extension, and Streamlit demo exposure.
- Phase 6 complete: hybrid reliability controls, observability artifact, run-report endpoint, golden-set evaluation gate, and UI hybrid status telemetry.
- Phase 7 complete: API v1 aliases, upload security guardrails, prompt governance fingerprints, artifact lineage persistence, and container deployment baseline.
- Phase 8 complete: API key guard for `/api/v1/*`, async compile job queue endpoints, and artifact run-history listing.
- Phase 9 complete: JWT RBAC mode, SQLite run/job history, retention cleanup endpoint, Redis/RQ durable queue option, and frontend operations console.
- Phase 10 complete: startup JWT config hardening, endpoint-level role checks for privileged actions, API audit logging, and CI migration/API contract gates.
- Phase 11 complete: lifespan startup validation, request ID propagation, structured request logging, retry-aware Redis queue settings, and expanded CI release gates.
- Phase 12 complete: frontend preflight diagnostics, automatic Streamlit port fallback launcher, and clearer operator-visible startup health.
- Phase 13 complete: admin operations summary analytics, filtered audit inspection, CSV audit export, and Operations Console admin workflows.
- Phase 14 complete: threshold-based operational alerts, stale-job detection, and admin alert monitoring in the Operations Console.
- Phase 15 complete: persisted alert acknowledgement/suppression lifecycle, alert state history, and admin alert action workflows.
- Phase 16 complete: automatic alert-state reconciliation, suppression expiry handling, and admin-triggered state hygiene workflows.
- Phase 17 complete: alert notification planning, simulated dispatch history, and escalation visibility workflows.

## Hybrid Runtime Scaffold (Phase 0)

- Runtime mode controls are now available via configuration:
	- `HSIE_RUNTIME_MODE=deterministic|hybrid`
	- `HSIE_LLM_PROVIDER=copilot_cli`
	- `HSIE_LLM_PROVIDER_ENABLED=true|false`
	- `HSIE_LLM_MODEL=<model-name>`
	- `HSIE_LLM_TIMEOUT_SECONDS=<int>`
	- `HSIE_LLM_MAX_RETRIES=<int>`
	- `HSIE_LLM_STUB_MODE=true|false`
- A unified LLM gateway interface is wired in the pipeline with safe stub behavior.
- Structured LLM call logging fields are attached to run metadata under `run_metadata.llm_calls`.
- Deterministic mode remains unchanged and is still the default.

## Copilot CLI Adapter (Phase 1)

- Copilot CLI adapter is now implemented behind the unified LLM gateway.
- Provider invocation is enabled only when all are true:
	- `HSIE_RUNTIME_MODE=hybrid`
	- `HSIE_LLM_PROVIDER_ENABLED=true`
	- `HSIE_LLM_STUB_MODE=false`
- Gateway behavior includes:
	- strict request validation
	- timeout and retry handling
	- strict JSON object response validation
	- deterministic fallback payload on provider errors
	- structured call audit records per invocation

## Discovery Agent (Phase 2)

- Discovery stage now supports optional hybrid LLM enrichment through the unified gateway.
- Discovery LLM output is validated against a strict schema:
	- `document_type`
	- `important_modules`
	- `relationships`
	- `task_priority`
- On invalid payload or provider failure, the system falls back to deterministic discovery output.
- Discovery status is exposed in artifact payload as `discovery.llm_status` with optional `discovery.llm_error`.

## Remaining Hybrid Stages (Completed Scaffold)

- Worker Agent stage is integrated with strict schema validation and deterministic fallback output (`worker_summary`).
- Relationship ambiguity resolver is integrated for unresolved relationships (`relationship_resolution`).
- Validator Agent stage is integrated as an optional semantic review layer (`validator_review`).
- Optional output refinement hooks for Markdown and Mermaid are integrated (`output_refinement`).
- All stages append structured LLM call records into `run_metadata.llm_calls` when invoked.

## Backend Entry Points

- API health check: `backend/app/main.py`
- Pipeline service: `backend/app/pipeline/service.py`
- Parser layer: `backend/app/pipeline/parsers.py`
- Structure analysis: `backend/app/pipeline/structure.py`
- Semantic object extraction: `backend/app/pipeline/objects.py`
- Rule engine and HIR assembly: `backend/app/pipeline/rules.py`

## Output Generation (Phase 9)

The backend now exposes output generation endpoints derived strictly from HIR:

- `POST /documents/outputs` (upload)
- `POST /documents/outputs-path` (workspace file path)
- `POST /documents/rerun-plan` (upload)
- `POST /documents/rerun-plan-path` (workspace file path)
- `POST /documents/rerun-execution` (upload)
- `POST /documents/rerun-execution-path` (workspace file path)
- `POST /documents/retrieve-path` (deterministic object retrieval from indexed semantic objects)
- `POST /documents/run-report-path` (run metadata and hybrid observability diagnostics)
- `GET /documents/artifacts/{run_id}` (artifact lineage index lookup)
- `GET /documents/artifacts` (artifact run-history listing)
- `POST /documents/jobs/compile-path` (submit async compile-path job)
- `GET /documents/jobs/{job_id}` (async job status)
- `GET /documents/runs` (metadata-backed run history)
- `GET /documents/jobs` (metadata-backed job history)
- `POST /documents/admin/cleanup` (retention cleanup)
- `GET /documents/admin/schema-version` (metadata schema version)
- `GET /documents/admin/audit-logs` (admin audit export)
- `GET /documents/admin/audit-logs/export` (admin audit CSV export)
- `GET /documents/admin/operations-summary` (admin operations analytics)
- `GET /documents/admin/alerts` (admin operational alerts)
- `GET /documents/admin/alerts/notification-plan` (admin notification eligibility preview)
- `GET /documents/admin/alerts/notifications` (admin notification history)
- `POST /documents/admin/alerts/notifications/dispatch` (admin notification dispatch log)

API v1 aliases are also available for primary endpoints, for example:

- `GET /api/v1/health`
- `POST /api/v1/documents/compile`
- `POST /api/v1/documents/outputs`
- `POST /api/v1/documents/outputs-path`
- `POST /api/v1/documents/retrieve-path`
- `POST /api/v1/documents/run-report-path`
- `GET /api/v1/documents/artifacts/{run_id}`
- `GET /api/v1/documents/artifacts`
- `POST /api/v1/documents/jobs/compile-path`
- `GET /api/v1/documents/jobs/{job_id}`
- `POST /api/v1/auth/token`
- `GET /api/v1/runs`
- `GET /api/v1/jobs`
- `GET /api/v1/admin/schema-version`
- `GET /api/v1/admin/audit-logs`
- `GET /api/v1/admin/audit-logs/export`
- `GET /api/v1/admin/operations-summary`
- `GET /api/v1/admin/alerts`
- `GET /api/v1/admin/alerts/notification-plan`
- `GET /api/v1/admin/alerts/notifications`
- `POST /api/v1/admin/alerts/notifications/dispatch`

Generated artifacts:

- Canonical JSON
- Structured Markdown
- Mermaid Architecture Diagram
- Mermaid Dependency Graph
- Mermaid Data Flow Diagram
- Hardware Knowledge Graph JSON
- Mermaid Hardware Knowledge Graph
- Discovery Summary JSON
- Worker Summary JSON
- Relationship Resolution JSON
- Quality Validation JSON
- Validator Review JSON
- Re-run Plan JSON
- Re-run Execution Preview JSON
- Output Refinement JSON
- Hybrid Observability JSON

## Phase 6 Reliability Controls

- Global deterministic fail-safe: `HSIE_FORCE_DETERMINISTIC=true|false`
- Stage-level hybrid toggles:
	- `HSIE_LLM_STAGE_DISCOVERY_ENABLED=true|false`
	- `HSIE_LLM_STAGE_WORKER_ENABLED=true|false`
	- `HSIE_LLM_STAGE_RELATIONSHIP_ENABLED=true|false`
	- `HSIE_LLM_STAGE_VALIDATOR_ENABLED=true|false`
	- `HSIE_LLM_STAGE_REFINEMENT_ENABLED=true|false`
- Golden-set evaluation gate:
	- `python backend/evaluate_phase6.py`

## Phase 7 Governance and Security Controls

- Upload type enforcement: only `.pdf`, `.docx`, `.txt`
- Upload size cap: `HSIE_MAX_UPLOAD_BYTES` (default 20MB)
- Artifact persistence controls:
	- `HSIE_ARTIFACT_PERSISTENCE_ENABLED=true|false`
	- `HSIE_ARTIFACT_ROOT=<path>`
- Prompt governance metadata in LLM call records:
	- `prompt_fingerprint`
	- `prompt_characters`

## Phase 8 API Security and Async Controls

- Optional API key guard for versioned routes:
	- `HSIE_API_KEY_AUTH_ENABLED=true|false`
	- `HSIE_API_KEY_VALUE=<key>`
- Async compile queue controls:
	- `HSIE_JOB_HISTORY_LIMIT=<int>`

## Phase 9 Auth, Storage, and Queue Controls

- Auth mode selection:
	- `HSIE_AUTH_MODE=api_key|jwt`
	- `HSIE_JWT_SECRET=<secret>`
	- `HSIE_JWT_EXP_MINUTES=<int>`
- Durable queue selection:
	- `HSIE_QUEUE_BACKEND=memory|redis`
	- `HSIE_REDIS_URL=redis://...`
- Metadata persistence:
	- `HSIE_METADATA_DB_PATH=<sqlite-path>`
	- `HSIE_RETENTION_DAYS=<int>`

Metadata DB now uses ordered migrations tracked in `schema_migrations`.

## Container Deployment

- Backend container file: `backend/Dockerfile`
- Frontend container file: `frontend/Dockerfile`
- Compose stack: `docker-compose.yml`

## Frontend Entry Point

- Streamlit app: `frontend/app.py`

## Installation

Use the repository-level setup script to create `.venv` and install every dependency in one pass:

```powershell
.
setup.ps1
```

If you need to point pip at a different mirror or internal package index, set `HSIE_PYPI_INDEX_URL` before running the setup script.

If you prefer running the commands manually:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip setuptools wheel
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

Start the backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Start the Streamlit frontend in a second terminal:

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend\app.py
```

Or start both backend and frontend together from Git Bash or WSL:

```bash
./run_full_stack.sh
```

From PowerShell, use the native launcher:

```powershell
.\run_full_stack.ps1
```

To start the full stack in hybrid mode from PowerShell:

```powershell
.\run_full_stack.ps1 -Hybrid
```

If your environment requires an outbound proxy for GitHub/Copilot access, pass it explicitly:

```powershell
.\run_full_stack.ps1 -Hybrid -ProxyUrl http://proxy-dmz.intel.com:912
```

The hybrid provider path requires a valid Copilot CLI authentication context. If hybrid stages report auth/network fallback errors, validate from the same shell with:

```powershell
copilot.bat --model auto --output-format json -p "Return JSON object only: {\"ok\": true}" --allow-all-tools
```

To start the Bash launcher in hybrid mode:

```bash
./run_full_stack.sh --hybrid
```



