from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.output.contracts import CanonicalOutputJSON
from app.schemas import CompilationResult, RetrievalHit


class ErrorResponse(BaseModel):
    detail: str


class HealthResponse(BaseModel):
    status: str


class CompilePathResponse(CompilationResult):
    source_path: str


class MermaidOutputs(BaseModel):
    architecture: str
    dependency: str
    data_flow: str
    knowledge_graph: str


class ValidationIssue(BaseModel):
    issue_id: str
    issue_type: str
    severity: str
    message: str
    affected_hir_paths: list[str] = Field(default_factory=list)
    candidate_object_ids: list[str] = Field(default_factory=list)
    recommended_action: str
    context: dict[str, Any] = Field(default_factory=dict)


class RerunCandidate(BaseModel):
    candidate_id: str
    target: str
    reason: str
    issue_type: str
    severity: str
    affected_hir_paths: list[str] = Field(default_factory=list)
    candidate_object_ids: list[str] = Field(default_factory=list)
    recommended_action: str


class QualityValidationResponse(BaseModel):
    validation_version: str
    status: str
    confidence_score: float
    issue_count: int
    severity_counts: dict[str, int] = Field(default_factory=dict)
    issues: list[ValidationIssue] = Field(default_factory=list)
    rerun_candidates: list[RerunCandidate] = Field(default_factory=list)


class RerunPlanItem(BaseModel):
    step: int
    candidate_id: str
    scope: str
    target: str
    issue_type: str
    severity: str
    reason: str
    affected_hir_paths: list[str] = Field(default_factory=list)
    candidate_object_ids: list[str] = Field(default_factory=list)
    recommended_action: str
    strategy: str
    status: str


class RerunExecutionStep(BaseModel):
    step: int
    candidate_id: str
    scope: str
    target: str
    issue_type: str
    severity: str
    affected_hir_paths: list[str] = Field(default_factory=list)
    candidate_object_ids: list[str] = Field(default_factory=list)
    recommended_action: str
    strategy: str
    status: str
    targeted_sections: list[dict[str, Any]] = Field(default_factory=list)
    targeted_objects: list[dict[str, Any]] = Field(default_factory=list)


class ValidationReportResponse(BaseModel):
    status: str
    schema_version: str
    checks: dict[str, bool] = Field(default_factory=dict)


class ArtifactRecordResponse(BaseModel):
    persisted: bool = False
    run_id: str = ""
    artifact_dir: str | None = None
    index_file: str | None = None


class OutputsResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    json_payload: CanonicalOutputJSON = Field(alias="json")
    markdown: str
    mermaid: MermaidOutputs
    knowledge_graph: dict[str, Any]
    discovery: dict[str, Any]
    worker_summary: dict[str, Any]
    relationship_resolution: dict[str, Any]
    quality_validation: QualityValidationResponse
    validator_review: dict[str, Any]
    rerun_plan: "RerunPlanResponse"
    rerun_execution_preview: "RerunExecutionResponse"
    output_refinement: dict[str, Any]
    hybrid_observability: dict[str, Any]
    artifact_record: ArtifactRecordResponse | None = None
    validation_report: ValidationReportResponse


class OutputsPathResponse(OutputsResponse):
    source_path: str


class RerunPlanResponse(BaseModel):
    rerun_plan_version: str
    status: str
    plan_item_count: int
    plan_items: list[RerunPlanItem] = Field(default_factory=list)


class RerunPlanPathResponse(RerunPlanResponse):
    source_path: str


class RerunExecutionResponse(BaseModel):
    rerun_execution_preview_version: str
    status: str
    planned_steps: int
    previewed_steps: int
    executed_steps: list[RerunExecutionStep] = Field(default_factory=list)


class RerunExecutionPathResponse(RerunExecutionResponse):
    source_path: str


class RetrievePathResponse(BaseModel):
    source_path: str
    query: str
    retrieval_mode: str
    total_hits: int
    hits: list[RetrievalHit] = Field(default_factory=list)


class RunReportResponse(BaseModel):
    source_path: str
    run_metadata: dict[str, Any] = Field(default_factory=dict)
    hybrid_observability: dict[str, Any] = Field(default_factory=dict)
    stage_statuses: dict[str, str] = Field(default_factory=dict)
    artifact_record: ArtifactRecordResponse | None = None


class ArtifactLookupResponse(BaseModel):
    run_id: str
    exists: bool
    index: dict[str, Any] = Field(default_factory=dict)


class ArtifactHistoryResponse(BaseModel):
    total: int
    runs: list[dict[str, Any]] = Field(default_factory=list)


class JobSubmitResponse(BaseModel):
    job_id: str
    job_type: str
    status: str
    created_at: str


class BatchOutputsPathResponse(BaseModel):
    total_documents: int
    completed_documents: int
    failed_documents: int
    outputs: list[dict[str, Any]] = Field(default_factory=list)
    errors: list[dict[str, str]] = Field(default_factory=list)


class BatchJobSubmitResponse(BaseModel):
    batch_job_id: str
    status: str
    total_documents: int
    created_at: str


class BatchJobStatusResponse(BaseModel):
    batch_job_id: str
    status: str
    total_documents: int
    completed_documents: int
    failed_documents: int
    created_at: str
    updated_at: str
    outputs: list[dict[str, Any]] = Field(default_factory=list)
    errors: list[dict[str, str]] = Field(default_factory=list)


class JobStatusResponse(BaseModel):
    job_id: str
    job_type: str
    status: str
    source_path: str
    created_at: str
    updated_at: str
    run_id: str | None = None
    result: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None


class TokenRequest(BaseModel):
    subject: str
    role: str = "viewer"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RunHistoryResponse(BaseModel):
    total: int
    runs: list[dict[str, Any]] = Field(default_factory=list)


class JobHistoryResponse(BaseModel):
    total: int
    jobs: list[dict[str, Any]] = Field(default_factory=list)


class RetentionCleanupResponse(BaseModel):
    deleted_runs: int = 0
    deleted_jobs: int = 0


class SchemaVersionResponse(BaseModel):
    schema_version: int


class AuditLogsResponse(BaseModel):
    total: int
    logs: list[dict[str, Any]] = Field(default_factory=list)


class OperationsSummaryResponse(BaseModel):
    window_hours: int
    run_total: int
    job_total: int
    audit_total: int
    run_status_counts: dict[str, int] = Field(default_factory=dict)
    job_status_counts: dict[str, int] = Field(default_factory=dict)
    audit_status_counts: dict[str, int] = Field(default_factory=dict)
    recent_failed_jobs: list[dict[str, Any]] = Field(default_factory=list)
    top_audit_paths: list[dict[str, Any]] = Field(default_factory=list)


class OperationsAlertItem(BaseModel):
    alert_id: str
    severity: str
    category: str
    message: str
    metric_value: int
    threshold: int
    status: str = "open"
    acknowledged_by: str | None = None
    note: str | None = None
    suppressed_until: str | None = None
    is_suppressed_active: bool = False
    context: dict[str, Any] = Field(default_factory=dict)


class OperationsAlertsResponse(BaseModel):
    window_hours: int
    total_alerts: int
    alerts: list[OperationsAlertItem] = Field(default_factory=list)


class AlertStateActionRequest(BaseModel):
    actor: str
    note: str = ""
    duration_minutes: int | None = None


class AlertStateRecordResponse(BaseModel):
    alert_id: str
    status: str
    acknowledged_by: str | None = None
    note: str | None = None
    updated_at: str
    suppressed_until: str | None = None


class AlertStatesResponse(BaseModel):
    total: int
    states: list[AlertStateRecordResponse] = Field(default_factory=list)


class AlertReconcileResponse(BaseModel):
    total_states: int
    removed_states: int
    normalized_states: int
    states: list[AlertStateRecordResponse] = Field(default_factory=list)


class AlertNotificationPlanItem(BaseModel):
    alert_id: str
    severity: str
    channel: str
    should_notify: bool
    cooldown_active: bool = False
    escalation_due: bool = False
    escalation_level: int = 0
    notification_count: int = 0
    last_notified_at: str | None = None
    reason: str = ""
    context: dict[str, Any] = Field(default_factory=dict)


class AlertNotificationPlanResponse(BaseModel):
    window_hours: int
    total_candidates: int
    total_eligible: int
    policy: dict[str, Any] = Field(default_factory=dict)
    notifications: list[AlertNotificationPlanItem] = Field(default_factory=list)


class AlertNotificationDispatchRequest(BaseModel):
    actor: str
    channel: str = "ops_log"
    note: str = ""


class AlertNotificationRecordResponse(BaseModel):
    id: int
    alert_id: str
    channel: str
    severity: str
    actor: str
    note: str | None = None
    dispatched_at: str
    delivery_status: str
    escalation_level: int = 0
    reason: str = ""
    payload: dict[str, Any] = Field(default_factory=dict)


class AlertNotificationHistoryResponse(BaseModel):
    total: int
    notifications: list[AlertNotificationRecordResponse] = Field(default_factory=list)


class AlertNotificationDispatchResponse(BaseModel):
    window_hours: int
    dispatched_count: int
    total_candidates: int
    total_eligible: int
    notifications: list[AlertNotificationRecordResponse] = Field(default_factory=list)


OutputsResponse.model_rebuild()
OutputsPathResponse.model_rebuild()
