# HSIE Implementation Checklist (Phase 1 -> Phase 17)

## Phase 1 - Architecture Baseline and Contracts

- [x] Confirm compiler-first architecture: deterministic core, optional LLM augmentation
- [x] Keep Streamlit as current demo UI and defer React + Vite to production migration
- [x] Add explicit provenance model for HIR deterministic extraction outputs
- [x] Enforce provenance-aware canonical JSON entry schemas for registers, timing, and signals
- [x] Add regression assertions for provenance presence in output tests
- [x] Add compiler metadata contract (hir_schema_version, output_schema_version, rule_pack_version)

## Phase 2 - Indexing and Retrieval Foundation

- [x] Add Stage 10a object indexing module for normalized object records
- [x] Persist hierarchical IDs and retrieval metadata for section/subsection/object lookup
- [x] Add deterministic retrieval-first path before embedding/vector fallback
- [x] Add pipeline integration points for indexing stage

## Phase 3 - Validation and Rerun Hardening

- [x] Standardize quality validation issue schema with severity and affected_hir_paths
- [x] Include recommended_action and candidate_object_ids for each rerun candidate
- [x] Tighten rerun plan schema checks in tests
- [x] Tighten rerun execution preview schema checks in tests

## Phase 4 - API and Operational Hardening

- [x] Add strict typed response contracts for all primary endpoints
- [x] Add run-level metadata fields (run_id, stage timings, parser/rule versions)
- [x] Add endpoint smoke tests for compile, outputs, rerun-plan, rerun-execution
- [x] Add CI gates for tests and schema contract validation

## Phase 5 - Full Hybrid Integration and Demo Completion

- [x] Integrate Worker Agent stage with strict schema and deterministic fallback (`worker_summary`)
- [x] Integrate Relationship Resolver stage with deterministic fallback (`relationship_resolution`)
- [x] Integrate Validator Agent review stage with deterministic fallback (`validator_review`)
- [x] Integrate output refinement stage for markdown/mermaid (`output_refinement`)
- [x] Extend canonical JSON and API contracts for new hybrid outputs
- [x] Add regression tests for full hybrid artifacts in output and API smoke tests
- [x] Expose full hybrid artifacts in Streamlit demo tabs and downloads

## Acceptance for Phase 5 Completion

- [x] python3 -m pytest -q passes in backend
- [x] /documents/outputs-path returns full hybrid artifact keys (top-level + canonical json)
- [x] Streamlit demo exposes Worker, Relationship, Validator, and Refinement outputs
- [x] README/checklist document full hybrid completion scope

## Phase 6 - Hybrid Reliability and Evaluation

- [x] Add stage-level LLM controls and deterministic fail-safe mode
- [x] Add hybrid observability artifact (call counts, latency, fallback metrics, stage statuses)
- [x] Add run report endpoint for runtime diagnostics (`/documents/run-report-path`)
- [x] Add golden-set evaluation runner and CI gate (`evaluate_phase6.py`)
- [x] Add hybrid reliability regression tests (stage toggles, run report, observability)
- [x] Add Streamlit Hybrid Status panel for stage visibility

## Acceptance for Phase 6 Completion

- [x] python3 -m pytest -q passes in backend with Phase 6 tests
- [x] /documents/run-report-path returns run metadata and hybrid observability fields
- [x] CI includes Phase 6 evaluation gate
- [x] Streamlit UI shows stage statuses and LLM call telemetry

## Phase 7 - Productionization and Governance

- [x] Add API version aliases under `/api/v1/*` for primary endpoints
- [x] Add security guardrails (allowed upload types and payload size limits)
- [x] Add prompt governance metadata (central prompt versions and call fingerprints)
- [x] Add artifact persistence and lineage index by `run_id`
- [x] Add artifact lookup endpoint (`/documents/artifacts/{run_id}`)
- [x] Add container deployment baseline (`backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`)
- [x] Add regression tests for artifact persistence and API governance behavior

## Acceptance for Phase 7 Completion

- [x] python3 -m pytest -q passes in backend with Phase 7 tests
- [x] `/api/v1/health` returns 200 and mirrors base health endpoint
- [x] Outputs and run-report persist run artifacts with retrievable lineage index
- [x] Unsupported upload extension is rejected with 415

## Phase 8 - Enterprise Readiness and Scale (Core Slice)

- [x] Add API key protection for versioned API routes (`/api/v1/*`)
- [x] Add async compile job queue with submit and status endpoints
- [x] Add artifact run-history listing endpoint
- [x] Add prompt governance metadata assertions in tests
- [x] Add API smoke tests for auth guard, async jobs, and run-history listing

## Acceptance for Phase 8 Completion

- [x] Versioned API routes can be guarded by `x-api-key` when enabled
- [x] Async compile jobs move from queued/running to completed with run summary
- [x] Artifact run-history endpoint returns persisted lineage records
- [x] python3 -m pytest -q passes with Phase 8 tests

## Phase 9 - Durable Operations and Access Control

- [x] Add JWT auth mode with role-aware request authorization (`viewer`, `operator`, `admin`)
- [x] Add token issuance endpoint for JWT mode (`/api/v1/auth/token`)
- [x] Add SQLite metadata store for runs and jobs history
- [x] Add explicit SQLite schema migration registry and version endpoint
- [x] Add run and job history endpoints (`/documents/runs`, `/documents/jobs`)
- [x] Add retention cleanup endpoint (`/documents/admin/cleanup`)
- [x] Add Redis/RQ queue backend option with memory fallback
- [x] Add frontend Operations Console for async jobs and history views

## Acceptance for Phase 9 Completion

- [x] API supports `auth_mode=api_key|jwt` authorization for `/api/v1/*`
- [x] Jobs and runs are queryable from metadata store-backed endpoints
- [x] Metadata schema version is migration-driven and queryable from API
- [x] Retention endpoint can perform dry-run or actual cleanup
- [x] Docker compose includes Redis + worker path for durable queue mode

## Phase 10 - Security Hardening and Governance Gates

- [x] Enforce startup auth config policy for JWT secrets in non-dev environments
- [x] Add endpoint-level role checks for privileged admin and operator actions
- [x] Add audit log persistence for `/api/v1/*` request outcomes
- [x] Add admin audit export endpoint (`/api/v1/admin/audit-logs`)
- [x] Extend metadata migrations with audit table/indexes
- [x] Add migration and API contract validation scripts for CI gating
- [x] Add regression tests for RBAC matrix and production JWT policy

## Acceptance for Phase 10 Completion

- [x] Non-dev JWT mode rejects weak secret configuration at startup
- [x] Viewer role is blocked from admin endpoints and operator-only actions
- [x] Admin endpoints expose audit log export with role enforcement
- [x] CI includes migration integrity and API route contract validation steps
- [x] Phase 10 targeted tests pass (`4 passed` for phase10/scheme smoke subset)

## Phase 11 - Production Reliability and Release Readiness

- [x] Replace deprecated startup event usage with FastAPI lifespan validation flow
- [x] Add request-level correlation IDs for API calls (`x-request-id` default)
- [x] Add structured request completion logs including latency and request IDs
- [x] Persist request IDs into API audit-log metadata for traceability
- [x] Add Redis queue retry policy controls and dead-letter signal in failed job payloads
- [x] Extend CI with frontend shell syntax gate alongside backend checks
- [x] Add regression tests for request ID propagation and audit trace metadata

## Acceptance for Phase 11 Completion

- [x] API responses include request ID header and preserve caller-provided IDs
- [x] Startup auth configuration validation runs through lifespan without deprecated event hooks
- [x] Audit logs include request correlation metadata for `/api/v1/*` calls
- [x] CI verifies backend tests, migration/API contracts, and frontend shell syntax

## Phase 12 - Frontend Operability and Startup Diagnostics

- [x] Add shared frontend preflight checks for backend reachability and sample-document presence
- [x] Add Streamlit launcher wrapper with automatic free-port fallback
- [x] Add in-app diagnostics panel for backend status, endpoint mode, and auth readiness
- [x] Surface backend connectivity guidance directly in the UI when the API is offline
- [x] Update frontend docs with launcher usage and diagnostics behavior
- [x] Expand syntax validation coverage to new frontend support scripts

## Acceptance for Phase 12 Completion

- [x] Frontend can be launched through a wrapper that avoids common port-collision startup failures
- [x] Operators can see backend/sample readiness before attempting compile actions
- [x] Protected `/api/v1` mode visibly warns when auth headers are absent
- [x] Documentation includes the preferred launcher command for local demo flow

## Phase 13 - Admin Analytics and Export Workflows

- [x] Add operations summary endpoint for run/job/audit aggregation over a configurable time window
- [x] Add filtered audit log queries by role, actor, path prefix, and status code
- [x] Add CSV audit export endpoint for operator download workflows
- [x] Add Streamlit Operations admin analytics panel with summary and audit retrieval/export
- [x] Add regression coverage for summary and export endpoints plus metadata aggregation/filter logic

## Acceptance for Phase 13 Completion

- [x] Admins can retrieve aggregated run/job/audit counts from API and UI
- [x] Audit logs can be filtered by path/role and exported as CSV
- [x] Metadata store provides stable analytics aggregation for recent operational activity
- [x] Phase 13 backend and UI surfaces are covered by focused regression tests

## Phase 14 - Operational Alerts and Threshold Policies

- [x] Add configurable alert thresholds for failed jobs, audit error spikes, and stale queued/running jobs
- [x] Add admin alerts endpoint derived from operations analytics and threshold policy
- [x] Extend Operations Console with active alert retrieval and severity display
- [x] Add regression coverage for metadata alert evaluation and admin alert endpoint behavior
- [x] Extend API contract validation to include alert route

## Acceptance for Phase 14 Completion

- [x] Admins can retrieve active operational alerts from API and UI
- [x] Alert generation respects configurable thresholds and stale-job policy windows
- [x] Alert payloads include severity, category, threshold, and contextual evidence
- [x] Phase 14 surfaces are covered by focused backend regression tests

## Phase 15 - Alert Lifecycle Management

- [x] Add persisted alert state storage for acknowledgement and suppression lifecycle
- [x] Add admin endpoints to acknowledge, suppress, clear, and list alert states
- [x] Overlay alert state onto active alert responses for operator context
- [x] Extend Operations Console with alert lifecycle controls and state history view
- [x] Extend migrations and validation scripts for alert-state storage and endpoints
- [x] Add regression coverage for alert state storage and admin lifecycle endpoints

## Acceptance for Phase 15 Completion

- [x] Admins can acknowledge and suppress alerts from API and UI
- [x] Alert state persists independently of transient alert evaluation results
- [x] Active alert responses include lifecycle state context when available
- [x] Phase 15 storage, routes, and UI controls are covered by focused regression tests

## Phase 16 - Alert Reconciliation and State Hygiene

- [x] Add backend reconciliation for expired suppressions and resolved acknowledged states
- [x] Auto-overlay normalized alert state when alerts are fetched
- [x] Add admin reconcile endpoint for explicit state hygiene runs
- [x] Extend Operations Console with alert reconciliation control and result display
- [x] Add regression coverage for state normalization and reconcile endpoint behavior

## Acceptance for Phase 16 Completion

- [x] Expired suppressed alerts are normalized automatically
- [x] Resolved acknowledged alerts can be auto-cleared when configured
- [x] Admins can trigger and inspect reconcile results from API and UI
- [x] Phase 16 alert hygiene behavior is covered by focused regression tests

## Phase 17 - Alert Notification Planning and Escalation Visibility

- [x] Add persisted alert notification history for operator-visible dispatch events
- [x] Add notification-plan endpoint with severity policy, cooldown, and escalation hints
- [x] Add dispatch endpoint for simulated operator notification delivery records
- [x] Add Streamlit Operations controls for notification plan, dispatch, and history views
- [x] Extend migrations and contract validation for notification endpoints/storage
- [x] Add regression coverage for notification planning and dispatch workflows

## Acceptance for Phase 17 Completion

- [x] Admins can preview which active alerts are currently eligible for notification
- [x] Notification dispatches are persisted with actor, channel, and escalation metadata
- [x] Notification history is queryable from API and UI for operational review
- [x] Phase 17 notification planning and dispatch behavior is covered by focused regression tests
