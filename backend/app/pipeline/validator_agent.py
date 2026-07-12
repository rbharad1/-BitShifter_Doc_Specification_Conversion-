from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.config import DEFAULT_CONFIG
from app.llm_gateway import LLMGateway, LLMRequest
from app.prompt_registry import prompt_version_for
from app.schemas import HardwareIR


class ValidatorReview(BaseModel):
    verdict: str = Field(min_length=1)
    summary: str = ""
    high_priority_actions: list[str] = Field(default_factory=list)


class ValidatorAgent:
    def __init__(self) -> None:
        self.config = DEFAULT_CONFIG
        self.llm_gateway = LLMGateway(self.config)

    def review(
        self,
        hir: HardwareIR,
        quality_validation: dict[str, Any],
        run_metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if self.config.hybrid_mode_enabled and self.config.llm_provider_enabled and not self.config.llm_stage_validator_enabled:
            return {
                "validator_agent_version": "1.0.0",
                "status": "disabled",
                "review": {
                    "verdict": "deterministic_only",
                    "summary": "Validator stage disabled by configuration.",
                    "high_priority_actions": [],
                },
            }

        if not (self.config.llm_global_enabled and self.config.llm_stage_validator_enabled):
            return {
                "validator_agent_version": "1.0.0",
                "status": "not_used",
                "review": {
                    "verdict": "deterministic_only",
                    "summary": "Validator agent not enabled; deterministic quality validation is active.",
                    "high_priority_actions": [],
                },
            }

        response = self.llm_gateway.generate(
            LLMRequest(
                stage_name="validator_agent",
                prompt=self._build_prompt(hir, quality_validation),
                prompt_version=prompt_version_for("validator_agent"),
                metadata={
                    "issue_count": quality_validation.get("issue_count", 0),
                    "entity_count": len(hir.entities),
                    "relationship_count": len(hir.relationships),
                },
            )
        )
        if run_metadata is not None:
            run_metadata.setdefault("llm_calls", []).append(response.record.model_dump())

        if response.content.status != "success":
            return {
                "validator_agent_version": "1.0.0",
                "status": response.content.status,
                "error": response.content.error,
                "review": {
                    "verdict": "fallback",
                    "summary": "Validator fallback to deterministic result.",
                    "high_priority_actions": [],
                },
            }

        try:
            parsed = ValidatorReview.model_validate(response.content.result)
        except ValidationError as exc:
            return {
                "validator_agent_version": "1.0.0",
                "status": "invalid_llm_payload",
                "error": str(exc),
                "review": {
                    "verdict": "fallback",
                    "summary": "Validator payload invalid; deterministic result kept.",
                    "high_priority_actions": [],
                },
            }

        return {
            "validator_agent_version": "1.0.0",
            "status": "success",
            "review": parsed.model_dump(),
        }

    @staticmethod
    def _build_prompt(hir: HardwareIR, quality_validation: dict[str, Any]) -> str:
        return (
            "You are a hardware validator agent. Return strict JSON with keys: verdict, summary, high_priority_actions. "
            f"Issue count: {quality_validation.get('issue_count', 0)}. "
            f"Entities: {len(hir.entities)}. Relationships: {len(hir.relationships)}."
        )
