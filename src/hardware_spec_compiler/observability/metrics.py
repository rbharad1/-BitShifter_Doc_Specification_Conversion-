"""Lightweight metrics containers for pipeline observability."""

from pydantic import BaseModel, ConfigDict, Field


class PipelineMetrics(BaseModel):
    """Counters and durations collected during one compilation run."""

    model_config = ConfigDict(extra="forbid")

    parsing_duration: float = Field(default=0.0, ge=0.0)
    agent_call_duration: float = Field(default=0.0, ge=0.0)
    candidate_entity_count: int = Field(default=0, ge=0)
    verified_entity_count: int = Field(default=0, ge=0)
    rejected_candidate_count: int = Field(default=0, ge=0)
    candidate_relationship_count: int = Field(default=0, ge=0)
    verified_relationship_count: int = Field(default=0, ge=0)
    validation_issue_count: int = Field(default=0, ge=0)
    diagram_generation_status: str = "NOT_STARTED"
