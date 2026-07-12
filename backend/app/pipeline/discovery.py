from __future__ import annotations

from collections import Counter
from typing import Any
from pydantic import BaseModel, Field, ValidationError

from app.config import DEFAULT_CONFIG
from app.llm_gateway import LLMGateway, LLMRequest
from app.prompt_registry import prompt_version_for
from app.schemas import HardwareIR


class DiscoveryLLMResult(BaseModel):
    document_type: str = Field(min_length=1)
    important_modules: list[str] = Field(default_factory=list)
    relationships: list[str] = Field(default_factory=list)
    task_priority: list[str] = Field(default_factory=list)


class DiscoveryEngine:
    def __init__(self) -> None:
        self.config = DEFAULT_CONFIG
        self.llm_gateway = LLMGateway(self.config)

    def summarize(self, hir: HardwareIR, run_metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        document_type = self._document_type(hir)
        module_candidates = self._important_modules(hir)
        relation_summary = self._relationship_summary(hir)
        tasks = self._tasks(module_candidates)

        llm_status = "not_used"
        llm_error: str | None = None
        if self.config.hybrid_mode_enabled and self.config.llm_provider_enabled and not self.config.llm_stage_discovery_enabled:
            llm_status = "disabled"
        elif self._llm_enabled():
            llm_result, llm_status, llm_error = self._llm_discovery(hir, run_metadata)
            if llm_result is not None:
                document_type = llm_result.document_type
                module_candidates = self._merge_llm_modules(module_candidates, llm_result.important_modules)
                relation_summary = self._merge_llm_relationships(relation_summary, llm_result.relationships)
                tasks = self._merge_llm_tasks(module_candidates, llm_result.task_priority)

        return {
            "discovery_version": "1.0.0",
            "document_type": document_type,
            "important_modules": module_candidates,
            "relationship_summary": relation_summary,
            "task_priority": tasks,
            "llm_status": llm_status,
            "llm_error": llm_error,
        }

    def _llm_enabled(self) -> bool:
        return bool(self.config.llm_global_enabled and self.config.llm_stage_discovery_enabled)

    def _llm_discovery(self, hir: HardwareIR, run_metadata: dict[str, Any] | None) -> tuple[DiscoveryLLMResult | None, str, str | None]:
        prompt = self._build_discovery_prompt(hir)
        response = self.llm_gateway.generate(
            LLMRequest(
                stage_name="discovery_agent",
                prompt=prompt,
                prompt_version=prompt_version_for("discovery_agent"),
                metadata={
                    "structure_nodes": len(hir.structure),
                    "entities": len(hir.entities),
                    "relationships": len(hir.relationships),
                },
            )
        )
        if run_metadata is not None:
            run_metadata.setdefault("llm_calls", []).append(response.record.model_dump())

        if response.content.status != "success":
            return None, response.content.status, response.content.error

        try:
            parsed = DiscoveryLLMResult.model_validate(self._coerce_discovery_payload(response.content.result))
        except ValidationError as exc:
            return None, "invalid_llm_payload", str(exc)
        return parsed, "success", None

    @staticmethod
    def _coerce_discovery_payload(raw: dict[str, Any]) -> dict[str, Any]:
        def _as_str_list(value: Any) -> list[str]:
            if value is None:
                return []
            if isinstance(value, str):
                return [value] if value.strip() else []
            if not isinstance(value, list):
                value = [value]
            items: list[str] = []
            for entry in value:
                if isinstance(entry, str):
                    text = entry.strip()
                elif isinstance(entry, dict):
                    text = str(
                        entry.get("name")
                        or entry.get("canonical_name")
                        or entry.get("title")
                        or entry.get("value")
                        or entry.get("module")
                        or ""
                    ).strip()
                else:
                    text = str(entry).strip()
                if text:
                    items.append(text)
            return items

        if not isinstance(raw, dict):
            raw = {}
        document_type = str(raw.get("document_type") or raw.get("type") or "specification").strip() or "specification"
        return {
            "document_type": document_type,
            "important_modules": _as_str_list(raw.get("important_modules") or raw.get("modules")),
            "relationships": _as_str_list(raw.get("relationships")),
            "task_priority": _as_str_list(raw.get("task_priority") or raw.get("tasks")),
        }

    @staticmethod
    def _build_discovery_prompt(hir: HardwareIR) -> str:
        sections = [node.title for node in hir.structure if node.level > 0][:20]
        entities = [entity.canonical_name for entity in hir.entities][:20]
        return (
            "You are a hardware specification discovery agent. "
            "Return strict JSON with keys: document_type, important_modules, relationships, task_priority. "
            f"Sections: {sections}. Entities: {entities}."
        )

    @staticmethod
    def _merge_llm_modules(existing: list[dict[str, Any]], llm_modules: list[str]) -> list[dict[str, Any]]:
        merged = list(existing)
        seen = {str(item.get("canonical_name", "")).lower() for item in merged}
        for name in llm_modules:
            normalized = name.strip()
            if not normalized:
                continue
            key = normalized.lower()
            if key in seen:
                continue
            merged.append(
                {
                    "entity_id": f"llm::{key}",
                    "name": normalized,
                    "canonical_name": key,
                    "entity_type": "llm_candidate",
                    "mentions": 0,
                    "confidence": 0.5,
                }
            )
            seen.add(key)
        return merged[:12]

    @staticmethod
    def _merge_llm_relationships(existing: dict[str, Any], llm_relationships: list[str]) -> dict[str, Any]:
        merged = dict(existing)
        merged["llm_relationship_hints"] = [value for value in llm_relationships if value][:16]
        return merged

    @staticmethod
    def _merge_llm_tasks(modules: list[dict[str, Any]], llm_tasks: list[str]) -> list[dict[str, Any]]:
        if not llm_tasks:
            return DiscoveryEngine._default_tasks(modules)
        tasks: list[dict[str, Any]] = []
        for index, task in enumerate(llm_tasks, start=1):
            task_name = task.strip()
            if not task_name:
                continue
            tasks.append(
                {
                    "priority": index,
                    "task": task_name,
                    "target_entity_id": None,
                    "reason": "llm_discovery_priority",
                }
            )
        return tasks if tasks else DiscoveryEngine._default_tasks(modules)

    @staticmethod
    def _default_tasks(modules: list[dict[str, Any]]) -> list[dict[str, Any]]:
        tasks: list[dict[str, Any]] = []
        for index, module in enumerate(modules, start=1):
            task_name = f"Extract {module.get('name', module.get('canonical_name', 'module'))}"
            tasks.append(
                {
                    "priority": index,
                    "task": task_name,
                    "target_entity_id": module.get("entity_id"),
                    "reason": f"mentions={module.get('mentions', 0)}, confidence={module.get('confidence', 0.0)}",
                }
            )
        return tasks

    def _document_type(self, hir: HardwareIR) -> str:
        register_count = len(hir.register_entries)
        timing_count = len(hir.timing_constraints)
        signal_count = len(hir.signal_entries)
        entity_types = Counter(entity.entity_type for entity in hir.entities)

        if register_count >= 8 or entity_types.get("register", 0) >= 4:
            return "register-heavy hardware specification"
        if timing_count >= 4:
            return "timing-centric hardware specification"
        if signal_count >= 8:
            return "interface and signal specification"
        if entity_types.get("interface", 0) >= 2 and entity_types.get("controller", 0) >= 1:
            return "architecture and interface specification"
        return "general hardware specification"

    def _important_modules(self, hir: HardwareIR) -> list[dict[str, Any]]:
        modules: list[dict[str, Any]] = []
        for entity in sorted(hir.entities, key=lambda item: (-item.mentions, -item.confidence, item.canonical_name)):
            modules.append(
                {
                    "entity_id": entity.id,
                    "name": entity.name,
                    "canonical_name": entity.canonical_name,
                    "entity_type": entity.entity_type,
                    "mentions": entity.mentions,
                    "confidence": entity.confidence,
                }
            )
        return modules[:12]

    def _relationship_summary(self, hir: HardwareIR) -> dict[str, Any]:
        relation_counter = Counter(relationship.relation_type for relationship in hir.relationships)
        return {
            "relation_counts": dict(sorted(relation_counter.items(), key=lambda item: item[0])),
            "total_relationships": len(hir.relationships),
        }

    def _tasks(self, modules: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return self._default_tasks(modules)
