from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.config import DEFAULT_CONFIG
from app.llm_gateway import LLMGateway, LLMRequest
from app.prompt_registry import prompt_version_for
from app.schemas import HardwareIR


class RelationshipHint(BaseModel):
    source: str = Field(min_length=1)
    target: str = Field(min_length=1)
    relation_type: str = Field(min_length=1)
    confidence: float = 0.5


class RelationshipResolverLLMResult(BaseModel):
    hints: list[RelationshipHint] = Field(default_factory=list)


class RelationshipResolver:
    def __init__(self) -> None:
        self.config = DEFAULT_CONFIG
        self.llm_gateway = LLMGateway(self.config)

    def resolve(self, hir: HardwareIR, run_metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        unresolved = [
            relationship
            for relationship in hir.relationships
            if relationship.source_entity_id not in {entity.id for entity in hir.entities}
            or relationship.target_entity_id not in {entity.id for entity in hir.entities}
        ]
        if not unresolved:
            return {
                "resolution_version": "1.0.0",
                "status": "not_required",
                "ambiguous_count": 0,
                "resolved_hints": [],
            }

        if self.config.hybrid_mode_enabled and self.config.llm_provider_enabled and not self.config.llm_stage_relationship_enabled:
            return {
                "resolution_version": "1.0.0",
                "status": "disabled",
                "ambiguous_count": len(unresolved),
                "resolved_hints": [],
            }

        if not (self.config.llm_global_enabled and self.config.llm_stage_relationship_enabled):
            return {
                "resolution_version": "1.0.0",
                "status": "deterministic_only",
                "ambiguous_count": len(unresolved),
                "resolved_hints": [],
            }

        response = self.llm_gateway.generate(
            LLMRequest(
                stage_name="relationship_resolver",
                prompt=self._build_prompt(unresolved),
                prompt_version=prompt_version_for("relationship_resolver"),
                metadata={"ambiguous_relationships": len(unresolved)},
            )
        )
        if run_metadata is not None:
            run_metadata.setdefault("llm_calls", []).append(response.record.model_dump())

        if response.content.status != "success":
            return {
                "resolution_version": "1.0.0",
                "status": response.content.status,
                "ambiguous_count": len(unresolved),
                "resolved_hints": [],
                "error": response.content.error,
            }

        try:
            parsed = RelationshipResolverLLMResult.model_validate(response.content.result)
        except ValidationError as exc:
            return {
                "resolution_version": "1.0.0",
                "status": "invalid_llm_payload",
                "ambiguous_count": len(unresolved),
                "resolved_hints": [],
                "error": str(exc),
            }

        return {
            "resolution_version": "1.0.0",
            "status": "success",
            "ambiguous_count": len(unresolved),
            "resolved_hints": [hint.model_dump() for hint in parsed.hints[:16]],
        }

    @staticmethod
    def _build_prompt(unresolved: list[Any]) -> str:
        serialized = [
            {
                "source": relationship.source_entity_id,
                "target": relationship.target_entity_id,
                "relation_type": relationship.relation_type,
            }
            for relationship in unresolved[:24]
        ]
        return (
            "Resolve ambiguous hardware relationships. Return strict JSON with key hints. "
            "Each hint must include source, target, relation_type, confidence. "
            f"Ambiguous relationships: {serialized}."
        )
