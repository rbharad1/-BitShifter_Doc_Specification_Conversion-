from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.config import DEFAULT_CONFIG
from app.llm_gateway import LLMGateway, LLMRequest
from app.prompt_registry import prompt_version_for
from app.schemas import HardwareIR, ObjectIndexSnapshot


class WorkerModuleSummary(BaseModel):
    module: str = Field(min_length=1)
    purpose: str = ""
    signals: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    interfaces: list[str] = Field(default_factory=list)
    registers: list[str] = Field(default_factory=list)
    confidence: float = 0.5


class WorkerLLMResult(BaseModel):
    modules: list[WorkerModuleSummary] = Field(default_factory=list)


class WorkerAgent:
    def __init__(self) -> None:
        self.config = DEFAULT_CONFIG
        self.llm_gateway = LLMGateway(self.config)

    def extract(self, hir: HardwareIR, object_index: ObjectIndexSnapshot, run_metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        deterministic_modules = self._deterministic_modules(hir)
        status = "not_used"
        error: str | None = None

        if self.config.hybrid_mode_enabled and self.config.llm_provider_enabled and not self.config.llm_stage_worker_enabled:
            status = "disabled"
        elif self._llm_enabled():
            llm_result, status, error = self._llm_extract(hir, object_index, run_metadata)
            if llm_result is not None:
                deterministic_modules = self._merge_modules(deterministic_modules, llm_result.modules)

        return {
            "worker_version": "1.0.0",
            "status": status,
            "error": error,
            "module_count": len(deterministic_modules),
            "modules": [module.model_dump() if hasattr(module, "model_dump") else module for module in deterministic_modules],
        }

    def _llm_enabled(self) -> bool:
        return bool(self.config.llm_global_enabled and self.config.llm_stage_worker_enabled)

    def _llm_extract(
        self,
        hir: HardwareIR,
        object_index: ObjectIndexSnapshot,
        run_metadata: dict[str, Any] | None,
    ) -> tuple[WorkerLLMResult | None, str, str | None]:
        prompt = self._build_prompt(hir, object_index)
        response = self.llm_gateway.generate(
            LLMRequest(
                stage_name="worker_agent",
                prompt=prompt,
                prompt_version=prompt_version_for("worker_agent"),
                metadata={
                    "entity_count": len(hir.entities),
                    "object_count": object_index.total_objects,
                },
            )
        )
        if run_metadata is not None:
            run_metadata.setdefault("llm_calls", []).append(response.record.model_dump())

        if response.content.status != "success":
            return None, response.content.status, response.content.error

        try:
            parsed = WorkerLLMResult.model_validate(response.content.result)
        except ValidationError as exc:
            return None, "invalid_llm_payload", str(exc)
        return parsed, "success", None

    @staticmethod
    def _build_prompt(hir: HardwareIR, object_index: ObjectIndexSnapshot) -> str:
        top_entities = [entity.canonical_name for entity in hir.entities[:16]]
        return (
            "You are a hardware worker agent. Return strict JSON with key modules. "
            "Each module must include: module, purpose, signals, dependencies, interfaces, registers, confidence. "
            f"Entities: {top_entities}. Indexed object count: {object_index.total_objects}."
        )

    @staticmethod
    def _deterministic_modules(hir: HardwareIR) -> list[WorkerModuleSummary]:
        modules: list[WorkerModuleSummary] = []
        register_names = [entry.name for entry in hir.register_entries][:12]
        signal_names = [entry.name for entry in hir.signal_entries][:12]
        for entity in sorted(hir.entities, key=lambda item: (-item.mentions, -item.confidence, item.canonical_name))[:8]:
            modules.append(
                WorkerModuleSummary(
                    module=entity.name,
                    purpose=f"Entity type={entity.entity_type}, mentions={entity.mentions}",
                    signals=signal_names[:4],
                    dependencies=[relationship.target_entity_id for relationship in hir.relationships if relationship.source_entity_id == entity.id][:6],
                    interfaces=[alias for alias in entity.aliases[:4]],
                    registers=register_names[:4],
                    confidence=round(float(entity.confidence), 3),
                )
            )
        return modules

    @staticmethod
    def _merge_modules(existing: list[WorkerModuleSummary], llm_modules: list[WorkerModuleSummary]) -> list[WorkerModuleSummary]:
        merged = list(existing)
        seen = {module.module.strip().lower() for module in merged}
        for module in llm_modules:
            key = module.module.strip().lower()
            if not key or key in seen:
                continue
            merged.append(module)
            seen.add(key)
        return merged[:16]
