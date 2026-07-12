from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.output.contracts import OUTPUT_SCHEMA_VERSION, CanonicalOutputJSON
from app.pipeline.discovery import DiscoveryEngine
from app.pipeline.observability import build_hybrid_observability
from app.pipeline.output_refinement import OutputRefinementEngine
from app.pipeline.quality_validation import QualityValidationEngine
from app.pipeline.relationship_resolver import RelationshipResolver
from app.pipeline.rerun_execution import RerunExecutionPreviewEngine
from app.pipeline.rerun_orchestration import RerunOrchestrator
from app.pipeline.validator_agent import ValidatorAgent
from app.pipeline.worker_agent import WorkerAgent
from app.schemas import CompilationResult, StructureNode
from app.versioning import HIR_SCHEMA_VERSION


logger = logging.getLogger("hsie.output")


class OutputGenerator:
    def __init__(self) -> None:
        self.discovery_engine = DiscoveryEngine()
        self.quality_validation_engine = QualityValidationEngine()
        self.rerun_orchestrator = RerunOrchestrator()
        self.rerun_execution_preview_engine = RerunExecutionPreviewEngine()
        self.worker_agent = WorkerAgent()
        self.relationship_resolver = RelationshipResolver()
        self.validator_agent = ValidatorAgent()
        self.output_refinement_engine = OutputRefinementEngine()

    def generate_all(self, result: CompilationResult) -> dict[str, Any]:
        run_metadata = self._run_metadata_dict(result)
        try:
            graph_payload = self.generate_graph_json(result)
            discovery_payload = self.generate_discovery_summary(result, run_metadata=run_metadata)
            worker_payload = self.generate_worker_summary(result, run_metadata=run_metadata)
            relationship_resolution_payload = self.generate_relationship_resolution(result, run_metadata=run_metadata)
            quality_validation_payload = self.generate_quality_validation(result)
            validator_review_payload = self.generate_validator_review(result, quality_validation_payload, run_metadata=run_metadata)
            rerun_plan_payload = self.generate_rerun_plan(result, quality_validation_payload)
            rerun_execution_preview_payload = self.generate_rerun_execution_preview(result, rerun_plan_payload)
            markdown_payload = self.generate_markdown(result)
            mermaid_payload = {
                "architecture": self.generate_mermaid_architecture(result),
                "dependency": self.generate_mermaid_dependency(result),
                "data_flow": self.generate_mermaid_data_flow(result),
                "knowledge_graph": self.generate_mermaid_knowledge_graph(result),
            }

            markdown_payload, markdown_refinement = self.output_refinement_engine.refine_markdown(markdown_payload, run_metadata=run_metadata)
            mermaid_payload, mermaid_refinement = self.output_refinement_engine.refine_mermaid(mermaid_payload, run_metadata=run_metadata)
            hybrid_observability = build_hybrid_observability(
                run_metadata,
                stage_statuses={
                    "discovery": str(discovery_payload.get("llm_status", "unknown")),
                    "worker": str(worker_payload.get("status", "unknown")),
                    "relationship": str(relationship_resolution_payload.get("status", "unknown")),
                    "validator": str(validator_review_payload.get("status", "unknown")),
                    "refinement_markdown": str(markdown_refinement.get("status", "unknown")),
                    "refinement_mermaid": str(mermaid_refinement.get("status", "unknown")),
                },
            )
            json_payload = self.generate_json(
                result,
                discovery_summary=discovery_payload,
                quality_validation=quality_validation_payload,
                rerun_plan=rerun_plan_payload,
                rerun_execution_preview=rerun_execution_preview_payload,
                knowledge_graph=graph_payload,
                worker_summary=worker_payload,
                relationship_resolution=relationship_resolution_payload,
                validator_review=validator_review_payload,
                hybrid_observability=hybrid_observability,
            )
            self._sync_run_metadata(result, run_metadata)

            return {
                "json": json_payload,
                "markdown": markdown_payload,
                "mermaid": mermaid_payload,
                "knowledge_graph": graph_payload,
                "discovery": discovery_payload,
                "worker_summary": worker_payload,
                "relationship_resolution": relationship_resolution_payload,
                "quality_validation": quality_validation_payload,
                "validator_review": validator_review_payload,
                "rerun_plan": rerun_plan_payload,
                "rerun_execution_preview": rerun_execution_preview_payload,
                "output_refinement": {
                    "markdown": markdown_refinement,
                    "mermaid": mermaid_refinement,
                },
                "hybrid_observability": hybrid_observability,
                "validation_report": self.generate_validation_report(json_payload, markdown_payload, mermaid_payload),
            }
        except Exception as exc:  # noqa: BLE001
            logger.exception("artifact_generation_degraded", extra={"error": str(exc)})
            fallback = self._build_degraded_outputs(result, run_metadata, str(exc))
            self._sync_run_metadata(result, run_metadata)
            return fallback

    def _build_degraded_outputs(self, result: CompilationResult, run_metadata: dict[str, Any], error: str) -> dict[str, Any]:
        safe_run_metadata = self._normalize_run_metadata(run_metadata)
        compiler_metadata = result.hir.compiler_metadata or {
            "hir_schema_version": HIR_SCHEMA_VERSION,
            "output_schema_version": OUTPUT_SCHEMA_VERSION,
            "parser_pack_version": "1.0.0",
            "rule_pack_version": "1.0.0",
        }
        metadata = result.hir.document_metadata.model_dump(mode="json")

        json_payload = CanonicalOutputJSON.model_validate(
            {
                "hir_version": compiler_metadata.get("hir_schema_version", HIR_SCHEMA_VERSION),
                "output_schema_version": OUTPUT_SCHEMA_VERSION,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "compiler_metadata": compiler_metadata,
                "run_metadata": safe_run_metadata,
                "source_metadata": metadata,
                "statistics": result.hir.statistics,
                "structure": [node.model_dump(mode="json") for node in result.hir.structure],
                "objects": [obj.model_dump(mode="json") for obj in result.hir.objects],
                "register_entries": [entry.model_dump(mode="json") for entry in result.hir.register_entries],
                "timing_constraints": [entry.model_dump(mode="json") for entry in result.hir.timing_constraints],
                "signal_entries": [entry.model_dump(mode="json") for entry in result.hir.signal_entries],
                "entities": [entry.model_dump(mode="json") for entry in result.hir.entities],
                "relationships": [entry.model_dump(mode="json") for entry in result.hir.relationships],
                "hardware_knowledge_graph": {
                    "graph_version": "1.0.0",
                    "node_count": 0,
                    "edge_count": 0,
                    "nodes": [],
                    "edges": [],
                },
                "discovery_summary": {"status": "fallback", "error": error},
                "worker_summary": {"status": "fallback", "error": error, "modules": []},
                "relationship_resolution": {"status": "fallback", "error": error, "resolved_relationships": []},
                "quality_validation": {
                    "validation_version": "1.0.0",
                    "status": "degraded",
                    "confidence_score": 0.0,
                    "issue_count": 0,
                    "severity_counts": {},
                    "issues": [],
                    "rerun_candidates": [],
                },
                "validator_review": {
                    "validator_agent_version": "1.0.0",
                    "status": "fallback",
                    "error": error,
                    "review": {
                        "verdict": "fallback",
                        "summary": "Artifact generation degraded due to an internal stage error.",
                        "high_priority_actions": [],
                    },
                },
                "hybrid_observability": build_hybrid_observability(
                    safe_run_metadata,
                    stage_statuses={
                        "discovery": "fallback",
                        "worker": "fallback",
                        "relationship": "fallback",
                        "validator": "fallback",
                        "refinement_markdown": "not_used",
                        "refinement_mermaid": "not_used",
                    },
                ),
                "rerun_plan": {
                    "rerun_plan_version": "1.0.0",
                    "status": "fallback",
                    "plan_item_count": 0,
                    "plan_items": [],
                },
                "rerun_execution_preview": {
                    "rerun_execution_preview_version": "1.0.0",
                    "status": "fallback",
                    "planned_steps": 0,
                    "previewed_steps": 0,
                    "executed_steps": [],
                },
                "memory_maps": result.hir.memory_maps,
            }
        ).model_dump()

        markdown_payload = self.generate_markdown(result)
        mermaid_payload = {
            "architecture": self.generate_mermaid_architecture(result),
            "dependency": self.generate_mermaid_dependency(result),
            "data_flow": self.generate_mermaid_data_flow(result),
            "knowledge_graph": self.generate_mermaid_knowledge_graph(result),
        }
        return {
            "json": json_payload,
            "markdown": markdown_payload,
            "mermaid": mermaid_payload,
            "knowledge_graph": {
                "graph_version": "1.0.0",
                "node_count": 0,
                "edge_count": 0,
                "nodes": [],
                "edges": [],
            },
            "discovery": {"status": "fallback", "error": error},
            "worker_summary": {"status": "fallback", "error": error, "modules": []},
            "relationship_resolution": {"status": "fallback", "error": error, "resolved_relationships": []},
            "quality_validation": {
                "validation_version": "1.0.0",
                "status": "degraded",
                "confidence_score": 0.0,
                "issue_count": 0,
                "severity_counts": {},
                "issues": [],
                "rerun_candidates": [],
            },
            "validator_review": {
                "validator_agent_version": "1.0.0",
                "status": "fallback",
                "error": error,
                "review": {
                    "verdict": "fallback",
                    "summary": "Artifact generation degraded due to an internal stage error.",
                    "high_priority_actions": [],
                },
            },
            "rerun_plan": {
                "rerun_plan_version": "1.0.0",
                "status": "fallback",
                "plan_item_count": 0,
                "plan_items": [],
            },
            "rerun_execution_preview": {
                "rerun_execution_preview_version": "1.0.0",
                "status": "fallback",
                "planned_steps": 0,
                "previewed_steps": 0,
                "executed_steps": [],
            },
            "output_refinement": {
                "markdown": {"status": "not_used"},
                "mermaid": {"status": "not_used"},
            },
            "hybrid_observability": build_hybrid_observability(
                safe_run_metadata,
                stage_statuses={
                    "discovery": "fallback",
                    "worker": "fallback",
                    "relationship": "fallback",
                    "validator": "fallback",
                    "refinement_markdown": "not_used",
                    "refinement_mermaid": "not_used",
                },
            ),
            "validation_report": self.generate_validation_report(json_payload, markdown_payload, mermaid_payload),
        }

    def _normalize_run_metadata(self, run_metadata: dict[str, Any]) -> dict[str, Any]:
        normalized = dict(run_metadata or {})
        if not normalized.get("run_id"):
            normalized["run_id"] = str(uuid4())
        if not normalized.get("compiled_at"):
            normalized["compiled_at"] = datetime.now(timezone.utc).isoformat()
        if not normalized.get("parser_pack_version"):
            normalized["parser_pack_version"] = "1.0.0"
        if not normalized.get("rule_pack_version"):
            normalized["rule_pack_version"] = "1.0.0"
        if not normalized.get("runtime_mode"):
            normalized["runtime_mode"] = "deterministic"
        if not normalized.get("llm_provider"):
            normalized["llm_provider"] = "copilot_cli"
        normalized["llm_provider_enabled"] = bool(normalized.get("llm_provider_enabled", False))
        if not normalized.get("llm_model"):
            normalized["llm_model"] = "unknown"
        if not normalized.get("llm_copilot_cli_command"):
            normalized["llm_copilot_cli_command"] = "N/A"
        normalized["llm_timeout_seconds"] = int(normalized.get("llm_timeout_seconds", 0) or 0)
        normalized["llm_max_retries"] = int(normalized.get("llm_max_retries", 0) or 0)
        normalized["llm_force_deterministic"] = bool(normalized.get("llm_force_deterministic", False))
        if not isinstance(normalized.get("llm_stage_flags"), dict):
            normalized["llm_stage_flags"] = {}
        if not isinstance(normalized.get("stage_timings_ms"), dict):
            normalized["stage_timings_ms"] = {}
        if not isinstance(normalized.get("llm_calls"), list):
            normalized["llm_calls"] = []
        return normalized

    def generate_validation_report(self, json_payload: dict[str, Any], markdown_payload: str, mermaid_payload: dict[str, str]) -> dict[str, Any]:
        checks = {
            "json_contract_valid": bool(json_payload.get("output_schema_version") == OUTPUT_SCHEMA_VERSION),
            "json_has_compiler_metadata": "compiler_metadata" in json_payload,
            "json_has_hir_schema_version": bool(json_payload.get("compiler_metadata", {}).get("hir_schema_version")),
            "json_has_parser_pack_version": bool(json_payload.get("compiler_metadata", {}).get("parser_pack_version")),
            "json_has_rule_pack_version": bool(json_payload.get("compiler_metadata", {}).get("rule_pack_version")),
            "json_has_run_metadata": "run_metadata" in json_payload,
            "json_has_run_id": bool(json_payload.get("run_metadata", {}).get("run_id")),
            "json_has_stage_timings": bool(json_payload.get("run_metadata", {}).get("stage_timings_ms")),
            "json_has_source_metadata": "source_metadata" in json_payload,
            "json_has_generated_at": bool(json_payload.get("generated_at")),
            "json_has_entities": "entities" in json_payload,
            "json_has_relationships": "relationships" in json_payload,
            "json_has_knowledge_graph": "hardware_knowledge_graph" in json_payload,
            "json_has_discovery_summary": "discovery_summary" in json_payload,
            "json_has_worker_summary": "worker_summary" in json_payload,
            "json_has_relationship_resolution": "relationship_resolution" in json_payload,
            "json_has_quality_validation": "quality_validation" in json_payload,
            "json_has_validator_review": "validator_review" in json_payload,
            "json_has_hybrid_observability": "hybrid_observability" in json_payload,
            "json_has_rerun_plan": "rerun_plan" in json_payload,
            "json_has_rerun_execution_preview": "rerun_execution_preview" in json_payload,
            "markdown_has_overview": "## Overview" in markdown_payload,
            "markdown_has_registers": "## Registers" in markdown_payload,
            "markdown_has_entities": "## Entities" in markdown_payload,
            "mermaid_has_architecture": "flowchart TD" in mermaid_payload.get("architecture", ""),
            "mermaid_has_dependency": "graph LR" in mermaid_payload.get("dependency", ""),
            "mermaid_has_data_flow": "flowchart LR" in mermaid_payload.get("data_flow", ""),
            "mermaid_has_knowledge_graph": "flowchart TD" in mermaid_payload.get("knowledge_graph", ""),
        }
        return {
            "status": "pass" if all(checks.values()) else "fail",
            "schema_version": OUTPUT_SCHEMA_VERSION,
            "checks": checks,
        }

    def generate_json(
        self,
        result: CompilationResult,
        discovery_summary: dict[str, Any] | None = None,
        quality_validation: dict[str, Any] | None = None,
        rerun_plan: dict[str, Any] | None = None,
        rerun_execution_preview: dict[str, Any] | None = None,
        knowledge_graph: dict[str, Any] | None = None,
        worker_summary: dict[str, Any] | None = None,
        relationship_resolution: dict[str, Any] | None = None,
        validator_review: dict[str, Any] | None = None,
        hybrid_observability: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        hir = result.hir
        metadata = hir.document_metadata.model_dump()
        compiler_metadata = hir.compiler_metadata or {
            "hir_schema_version": HIR_SCHEMA_VERSION,
            "output_schema_version": OUTPUT_SCHEMA_VERSION,
            "parser_pack_version": "1.0.0",
            "rule_pack_version": "1.0.0",
        }
        run_metadata = hir.run_metadata.model_dump() if hasattr(hir.run_metadata, "model_dump") else {}
        structure = sorted(
            [node.model_dump() for node in hir.structure],
            key=lambda node: (int(node.get("level", 0)), int(node.get("page_start", 0)), str(node.get("title", ""))),
        )
        objects = sorted(
            [obj.model_dump() for obj in hir.objects],
            key=lambda obj: (int(obj.get("page", 0)), str(obj.get("kind", "")), str(obj.get("id", ""))),
        )
        registers = sorted([entry.model_dump() for entry in hir.register_entries], key=lambda item: str(item.get("name", "")))
        timing = sorted([entry.model_dump() for entry in hir.timing_constraints], key=lambda item: str(item.get("name", "")))
        signals = sorted([entry.model_dump() for entry in hir.signal_entries], key=lambda item: str(item.get("name", "")))
        entities = sorted([entry.model_dump() for entry in hir.entities], key=lambda item: str(item.get("canonical_name", "")))
        relationships = sorted(
            [entry.model_dump() for entry in hir.relationships],
            key=lambda item: (str(item.get("source_entity_id", "")), str(item.get("target_entity_id", "")), str(item.get("relation_type", ""))),
        )
        knowledge_graph = knowledge_graph if knowledge_graph is not None else self.generate_graph_json(result)
        discovery_summary = discovery_summary if discovery_summary is not None else self.generate_discovery_summary(result)
        quality_validation = quality_validation if quality_validation is not None else self.generate_quality_validation(result)
        rerun_plan = rerun_plan if rerun_plan is not None else self.generate_rerun_plan(result)
        rerun_execution_preview = rerun_execution_preview if rerun_execution_preview is not None else self.generate_rerun_execution_preview(result)
        worker_summary = worker_summary if worker_summary is not None else self.generate_worker_summary(result)
        relationship_resolution = relationship_resolution if relationship_resolution is not None else self.generate_relationship_resolution(result)
        validator_review = validator_review if validator_review is not None else self.generate_validator_review(result, quality_validation)
        hybrid_observability = hybrid_observability if hybrid_observability is not None else build_hybrid_observability(
            run_metadata,
            stage_statuses={
                "discovery": str(discovery_summary.get("llm_status", "unknown")),
                "worker": str(worker_summary.get("status", "unknown")),
                "relationship": str(relationship_resolution.get("status", "unknown")),
                "validator": str(validator_review.get("status", "unknown")),
                "refinement_markdown": "not_computed",
                "refinement_mermaid": "not_computed",
            },
        )

        # Capture latest run metadata after any LLM-enabled stage side effects.
        run_metadata = hir.run_metadata.model_dump() if hasattr(hir.run_metadata, "model_dump") else run_metadata
        
        # Fill in default values for empty run_metadata fields to satisfy validation
        if not run_metadata.get("run_id"):
            run_metadata["run_id"] = str(uuid4())
        if not run_metadata.get("compiled_at"):
            run_metadata["compiled_at"] = datetime.now(timezone.utc).isoformat()
        if not run_metadata.get("parser_pack_version"):
            run_metadata["parser_pack_version"] = "1.0.0"
        if not run_metadata.get("rule_pack_version"):
            run_metadata["rule_pack_version"] = "1.0.0"
        if not run_metadata.get("llm_model"):
            run_metadata["llm_model"] = "unknown"
        if not run_metadata.get("llm_copilot_cli_command"):
            run_metadata["llm_copilot_cli_command"] = "N/A"

        payload = {
            "hir_version": compiler_metadata.get("hir_schema_version", HIR_SCHEMA_VERSION),
            "output_schema_version": OUTPUT_SCHEMA_VERSION,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "compiler_metadata": compiler_metadata,
            "run_metadata": run_metadata,
            "source_metadata": metadata,
            "statistics": hir.statistics,
            "structure": structure,
            "objects": objects,
            "register_entries": registers,
            "timing_constraints": timing,
            "signal_entries": signals,
            "entities": entities,
            "relationships": relationships,
            "hardware_knowledge_graph": knowledge_graph,
            "discovery_summary": discovery_summary,
            "worker_summary": worker_summary,
            "relationship_resolution": relationship_resolution,
            "quality_validation": quality_validation,
            "validator_review": validator_review,
            "hybrid_observability": hybrid_observability,
            "rerun_plan": rerun_plan,
            "rerun_execution_preview": rerun_execution_preview,
            "memory_maps": hir.memory_maps,
        }
        # Fail fast if generated artifact drifts from the canonical contract.
        return CanonicalOutputJSON.model_validate(payload).model_dump()

    def generate_markdown(self, result: CompilationResult) -> str:
        hir = result.hir
        metadata = hir.document_metadata
        lines: list[str] = []
        lines.append(f"# {metadata.filename}")
        lines.append("")
        lines.append("## Overview")
        lines.append(f"- Source format: {metadata.source_format.value}")
        lines.append(f"- Page count: {metadata.page_count}")
        lines.append(f"- Register entries: {len(hir.register_entries)}")
        lines.append(f"- Signal entries: {len(hir.signal_entries)}")
        lines.append(f"- Timing constraints: {len(hir.timing_constraints)}")
        lines.append("")

        lines.append("## Structure")
        for node in self._sorted_nodes(hir.structure):
            if node.level == 0:
                continue
            indent = "  " * max(node.level - 1, 0)
            lines.append(f"{indent}- {node.title} (pages {node.page_start}-{node.page_end})")
        lines.append("")

        lines.append("## Registers")
        if not hir.register_entries:
            lines.append("- None detected")
        for entry in sorted(hir.register_entries, key=lambda item: item.name):
            details = [
                f"address={entry.address or 'n/a'}",
                f"offset={entry.offset or 'n/a'}",
                f"access={entry.access or 'n/a'}",
                f"reset={entry.reset or 'n/a'}",
            ]
            lines.append(f"- {entry.name}: {', '.join(details)}")
            if entry.description:
                lines.append(f"  - description: {entry.description}")
        lines.append("")

        lines.append("## Signals")
        if not hir.signal_entries:
            lines.append("- None detected")
        for signal in sorted(hir.signal_entries, key=lambda item: item.name):
            details = [
                f"direction={signal.direction or 'n/a'}",
                f"type={signal.signal_type or 'n/a'}",
                f"reset={signal.reset or 'n/a'}",
            ]
            lines.append(f"- {signal.name}: {', '.join(details)}")
            if signal.description:
                lines.append(f"  - description: {signal.description}")
        lines.append("")

        lines.append("## Timing")
        if not hir.timing_constraints:
            lines.append("- None detected")
        for timing in sorted(hir.timing_constraints, key=lambda item: item.name):
            details = [
                f"min={timing.minimum or 'n/a'}",
                f"typ={timing.typical or 'n/a'}",
                f"max={timing.maximum or 'n/a'}",
                f"units={timing.units or 'n/a'}",
            ]
            lines.append(f"- {timing.name}: {', '.join(details)}")
            if timing.description:
                lines.append(f"  - description: {timing.description}")
        lines.append("")

        lines.append("## Entities")
        if not hir.entities:
            lines.append("- None detected")
        for entity in sorted(hir.entities, key=lambda item: item.canonical_name):
            lines.append(
                f"- {entity.name} ({entity.entity_type}): canonical={entity.canonical_name}, mentions={entity.mentions}, confidence={entity.confidence}"
            )
        lines.append("")

        lines.append("## Relationships")
        if not hir.relationships:
            lines.append("- None detected")
        for relationship in sorted(hir.relationships, key=lambda item: (item.source_entity_id, item.target_entity_id, item.relation_type)):
            lines.append(
                f"- {relationship.source_entity_id} --{relationship.relation_type}--> {relationship.target_entity_id} (confidence={relationship.confidence})"
            )
        lines.append("")

        lines.append("## Hardware Knowledge Graph")
        lines.append(f"- Nodes: {len(hir.entities)}")
        lines.append(f"- Edges: {len(hir.relationships)}")
        lines.append("")

        lines.append("## Provenance")
        for semantic_object in sorted(hir.objects, key=lambda item: (item.page, item.id))[:30]:
            content_preview = semantic_object.content.replace("\n", " ")[:80]
            lines.append(
                f"- {semantic_object.id}: page={semantic_object.page}, section={semantic_object.section_id}, kind={semantic_object.kind.value}, content={content_preview}"
            )

        return "\n".join(lines)

    def generate_mermaid_architecture(self, result: CompilationResult) -> str:
        nodes = [node for node in self._sorted_nodes(result.hir.structure) if node.level > 0]
        lines = ["flowchart TD"]
        lines.append('  root["Document"]')
        for node in nodes:
            node_id = self._safe_node_id(node.id)
            lines.append(f'  {node_id}["{self._escape_label(node.title)}"]')
            parent_id = self._safe_node_id(node.parent_id) if node.parent_id else "root"
            if parent_id == self._safe_node_id(result.structure.root_id):
                parent_id = "root"
            lines.append(f"  {parent_id} --> {node_id}")
        if len(lines) == 2:
            lines.append('  root --> empty["No structure detected"]')
        return "\n".join(lines)

    def generate_mermaid_dependency(self, result: CompilationResult) -> str:
        lines = ["graph LR"]
        lines.append('  doc["HIR"]')
        registers = sorted({entry.name for entry in result.hir.register_entries if entry.name})
        signals = sorted({entry.name for entry in result.hir.signal_entries if entry.name})

        if not registers and not signals:
            lines.append('  doc --> none["No explicit dependencies detected"]')
            return "\n".join(lines)

        for name in registers[:40]:
            node_id = self._safe_node_id(f"reg_{name}")
            lines.append(f'  {node_id}["REG: {self._escape_label(name)}"]')
            lines.append(f"  doc --> {node_id}")

        for name in signals[:40]:
            node_id = self._safe_node_id(f"sig_{name}")
            lines.append(f'  {node_id}["SIG: {self._escape_label(name)}"]')
            lines.append(f"  doc --> {node_id}")

        return "\n".join(lines)

    def generate_mermaid_data_flow(self, result: CompilationResult) -> str:
        lines = ["flowchart LR"]
        lines.append('  source["Specification"] --> parser["Parser"]')
        lines.append('  parser --> structure["Structure"]')
        lines.append('  structure --> objects["Semantic Objects"]')
        lines.append('  objects --> hir["Hardware IR"]')
        lines.append('  hir --> markdown["Markdown"]')
        lines.append('  hir --> json["JSON"]')
        lines.append('  hir --> mermaid["Mermaid"]')
        return "\n".join(lines)

    def generate_graph_json(self, result: CompilationResult) -> dict[str, Any]:
        hir = result.hir
        nodes = [
            {
                "id": entity.id,
                "label": entity.name,
                "canonical_name": entity.canonical_name,
                "type": entity.entity_type,
                "confidence": entity.confidence,
                "mentions": entity.mentions,
            }
            for entity in sorted(hir.entities, key=lambda item: item.canonical_name)
        ]
        edges = [
            {
                "id": relationship.id,
                "source": relationship.source_entity_id,
                "target": relationship.target_entity_id,
                "type": relationship.relation_type,
                "confidence": relationship.confidence,
            }
            for relationship in sorted(hir.relationships, key=lambda item: (item.source_entity_id, item.target_entity_id, item.relation_type))
        ]
        return {
            "graph_version": "1.0.0",
            "node_count": len(nodes),
            "edge_count": len(edges),
            "nodes": nodes,
            "edges": edges,
        }

    def generate_mermaid_knowledge_graph(self, result: CompilationResult) -> str:
        lines = ["flowchart TD"]
        
        # If no structure nodes, fall back to entity-relationship model
        if not result.structure.nodes:
            if not result.hir.entities:
                lines.append('  empty["No entities detected"]')
                return "\n".join(lines)

            for entity in sorted(result.hir.entities, key=lambda item: item.canonical_name):
                node_id = self._safe_node_id(entity.id)
                node_label = f"{entity.name} ({entity.entity_type})"
                lines.append(f'  {node_id}["{self._escape_label(node_label)}"]')

            if not result.hir.relationships:
                lines.append('  info["No relationships detected"]')
                return "\n".join(lines)

            for relationship in sorted(result.hir.relationships, key=lambda item: (item.source_entity_id, item.target_entity_id, item.relation_type)):
                source_id = self._safe_node_id(relationship.source_entity_id)
                target_id = self._safe_node_id(relationship.target_entity_id)
                relation_label = self._escape_label(relationship.relation_type)
                lines.append(f"  {source_id} -- {relation_label} --> {target_id}")
            return "\n".join(lines)
        
        # Build semantic concept tree from document structure
        semantic_tree = self._build_concept_tree(result.structure.nodes)
        
        if not semantic_tree:
            lines.append('  empty["No semantic structure detected"]')
            return "\n".join(lines)
        
        # Generate Mermaid nodes and edges from semantic tree
        for node_id, concept_data in semantic_tree.items():
            label = concept_data.get("label", "Unknown")
            lines.append(f'  {node_id}["{self._escape_label(label)}"]')
        
        # Create edges for parent-child relationships
        for node_id, concept_data in semantic_tree.items():
            parent_id = concept_data.get("parent_id")
            if parent_id and parent_id in semantic_tree:
                lines.append(f"  {parent_id} --> {node_id}")
        
        if not lines[1:]:
            lines.append('  empty["No concepts detected"]')
        
        return "\n".join(lines)
    
    def _build_concept_tree(self, raw_nodes: list[StructureNode]) -> dict[str, dict]:
        """Build a semantic concept tree from document structure."""
        # Step 1: Filter noise and extract semantic nodes
        semantic_nodes = self._extract_semantic_nodes(raw_nodes)
        
        if not semantic_nodes:
            return {}
        
        # Step 2: Build hierarchical structure
        hierarchy = self._build_hierarchy(semantic_nodes, raw_nodes)
        
        # Step 3: Detect and apply semantic patterns
        hierarchy = self._apply_semantic_patterns(hierarchy)
        
        # Step 4: Collapse duplicates
        hierarchy = self._collapse_duplicates(hierarchy)
        
        return hierarchy
    
    def _extract_semantic_nodes(self, raw_nodes: list[StructureNode]) -> list[dict]:
        """Extract semantic nodes, filtering noise and normalizing labels."""
        semantic_nodes = []
        seen_concepts = set()
        
        for node in raw_nodes:
            # Skip noise nodes
            if self._is_noise_node(node):
                continue
            
            # Normalize label
            normalized_label = self._normalize_label(node.title)
            
            # Skip if label is empty after normalization
            if not normalized_label or len(normalized_label) < 2:
                continue
            
            # Skip duplicates
            label_lower = normalized_label.lower()
            if label_lower in seen_concepts:
                continue
            
            seen_concepts.add(label_lower)
            
            semantic_nodes.append({
                "id": node.id,
                "original_id": node.id,
                "label": normalized_label,
                "level": node.level,
                "parent_id": node.parent_id,
                "page_start": node.page_start,
                "page_end": node.page_end,
            })
        
        return semantic_nodes
    
    def _build_hierarchy(self, semantic_nodes: list[dict], raw_nodes: list[StructureNode]) -> dict[str, dict]:
        """Build hierarchical structure from semantic nodes."""
        # Create mapping of semantic node IDs
        id_map = {node["id"]: node for node in semantic_nodes}
        semantic_ids = set(id_map.keys())
        raw_map = {node.id: node for node in raw_nodes}
        
        hierarchy = {}
        for node in semantic_nodes:
            # Find parent in semantic nodes
            parent_id = node.get("parent_id")
            while parent_id and parent_id not in semantic_ids:
                # Find next parent in raw hierarchy
                if parent_id in raw_map:
                    parent_id = raw_map[parent_id].parent_id
                else:
                    parent_id = None
                    break
            
            hierarchy[node["id"]] = {
                "label": node["label"],
                "parent_id": parent_id,
                "level": node["level"],
                "type": "concept",
            }
        
        return hierarchy
    
    def _apply_semantic_patterns(self, hierarchy: dict[str, dict]) -> dict[str, dict]:
        """Detect and apply semantic relationship patterns."""
        # Patterns that indicate parent-child relationships:
        # - "consists of", "includes", "contains"
        # - "types of", "kinds of", "classes of"
        # - "examples of", "such as"
        
        relationship_patterns = [
            (r"(?:consists|made)\s+of", "contains"),
            (r"includes?", "includes"),
            (r"contains?", "contains"),
            (r"types?\s+of", "category"),
            (r"kinds?\s+of", "category"),
            (r"classes?\s+of", "category"),
            (r"examples?\s+of", "examples"),
            (r"such\s+as", "examples"),
            (r"variants?\s+of", "variants"),
            (r"(?:is|are)\s+(?:a|an)\s+type\s+of", "is_type_of"),
        ]
        
        for node_id, concept_data in hierarchy.items():
            label_lower = concept_data["label"].lower()
            
            # Check if this label indicates a relationship
            for pattern, rel_type in relationship_patterns:
                if re.search(pattern, label_lower):
                    concept_data["relationship_type"] = rel_type
                    break
        
        return hierarchy
    
    def _collapse_duplicates(self, hierarchy: dict[str, dict]) -> dict[str, dict]:
        """Collapse duplicate or near-duplicate concepts."""
        # Group by normalized label similarity
        cleaned = {}
        seen_normalized = {}
        
        for node_id, concept_data in hierarchy.items():
            label = concept_data["label"]
            # Normalize for comparison (lowercase, remove articles)
            normalized = re.sub(r"\b(the|a|an)\b", "", label.lower()).strip()
            normalized = re.sub(r"\s+", " ", normalized)
            
            if normalized not in seen_normalized:
                seen_normalized[normalized] = node_id
                cleaned[node_id] = concept_data
            else:
                # Keep the longer, more descriptive label
                existing_id = seen_normalized[normalized]
                if len(label) > len(cleaned[existing_id]["label"]):
                    del cleaned[existing_id]
                    cleaned[node_id] = concept_data
        
        return cleaned
    
    @staticmethod
    def _is_noise_node(node: StructureNode) -> bool:
        """Filter out noise: page numbers, fragments, repeated text, artifacts."""
        title_lower = node.title.lower().strip()
        
        # Skip page numbers and page references
        if title_lower.isdigit() or len(title_lower) < 2:
            return True
        
        # Skip common artifacts and fragments using regex patterns
        noise_patterns = [
            r"^page\s+\d+",           # "Page 5"
            r"^p\.\s*\d+",            # "p. 123"
            r"^figure\s+\d+",         # "Figure 1", "Figure 2: ..."
            r"^fig\.\s*\d+",          # "Fig. 1"
            r"^table\s+\d+",          # "Table 1"
            r"^tbl\.\s*\d+",          # "Tbl. 1"
            r"^image\s+\d+",          # "Image 1"
            r"^img\.\s*\d+",          # "Img. 1"
            r"^continued",            # "continued"
            r"^continued from",       # "continued from page"
            r"^see page",             # "see page X"
            r"^reference",            # "reference"
            r"^note:",                # "Note:"
            r"^example:",             # "Example:"
            r"^definition:",          # "Definition:"
            r"^caption",              # "Caption"
            r"^source:",              # "Source:"
        ]
        
        for pattern in noise_patterns:
            if re.match(pattern, title_lower, re.IGNORECASE):
                return True
        
        # Skip very short titles that are likely fragments
        if len(title_lower) < 3 and node.level > 2:
            return True
        
        return False
    
    @staticmethod
    def _normalize_label(title: str) -> str:
        """Convert raw title to concise, semantic label."""
        title = title.strip()
        
        # Remove common prefixes that add no semantic value
        prefixes_to_remove = [
            "^Chapter \\d+[:\\-]* *",
            "^Section \\d+[:\\-]* *",
            "^Part \\d+[:\\-]* *",
            "^\\d+[.)] *",
        ]
        
        for pattern in prefixes_to_remove:
            title = re.sub(pattern, "", title, flags=re.IGNORECASE)
        
        # Remove trailing metadata like "(Page X)" or "(continued)"
        title = re.sub(r"\s*\(.*page.*\)\s*$", "", title, flags=re.IGNORECASE)
        title = re.sub(r"\s*\(continued\)\s*$", "", title, flags=re.IGNORECASE)
        
        # Truncate overly long titles to key concepts
        if len(title) > 60:
            # Take first meaningful phrase
            parts = title.split(" – ")
            if len(parts) > 1:
                title = parts[0]
            else:
                # Take first clause
                parts = title.split(" - ")
                if len(parts) > 1:
                    title = parts[0]
        
        return title.strip()
    

    def generate_discovery_summary(self, result: CompilationResult, run_metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        run_metadata = run_metadata if run_metadata is not None else self._run_metadata_dict(result)
        summary = self.discovery_engine.summarize(result.hir, run_metadata=run_metadata)
        self._sync_run_metadata(result, run_metadata)
        return summary

    def generate_worker_summary(self, result: CompilationResult, run_metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        run_metadata = run_metadata if run_metadata is not None else self._run_metadata_dict(result)
        payload = self.worker_agent.extract(result.hir, result.object_index, run_metadata=run_metadata)
        self._sync_run_metadata(result, run_metadata)
        return payload

    def generate_relationship_resolution(self, result: CompilationResult, run_metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        run_metadata = run_metadata if run_metadata is not None else self._run_metadata_dict(result)
        payload = self.relationship_resolver.resolve(result.hir, run_metadata=run_metadata)
        self._sync_run_metadata(result, run_metadata)
        return payload

    def generate_quality_validation(self, result: CompilationResult) -> dict[str, Any]:
        return self.quality_validation_engine.analyze(result.hir)

    def generate_validator_review(
        self,
        result: CompilationResult,
        quality_validation: dict[str, Any],
        run_metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        run_metadata = run_metadata if run_metadata is not None else self._run_metadata_dict(result)
        payload = self.validator_agent.review(result.hir, quality_validation, run_metadata=run_metadata)
        self._sync_run_metadata(result, run_metadata)
        return payload

    def generate_rerun_plan(self, result: CompilationResult, quality_validation: dict[str, Any] | None = None) -> dict[str, Any]:
        quality_validation = quality_validation if quality_validation is not None else self.generate_quality_validation(result)
        return self.rerun_orchestrator.build_plan(quality_validation)

    def generate_rerun_execution_preview(self, result: CompilationResult, rerun_plan: dict[str, Any] | None = None) -> dict[str, Any]:
        rerun_plan = rerun_plan if rerun_plan is not None else self.generate_rerun_plan(result)
        return self.rerun_execution_preview_engine.preview(result, rerun_plan)

    @staticmethod
    def _run_metadata_dict(result: CompilationResult) -> dict[str, Any]:
        return result.hir.run_metadata.model_dump() if hasattr(result.hir.run_metadata, "model_dump") else {}

    @staticmethod
    def _sync_run_metadata(result: CompilationResult, run_metadata: dict[str, Any]) -> None:
        if hasattr(result.hir.run_metadata, "llm_calls"):
            result.hir.run_metadata.llm_calls = run_metadata.get("llm_calls", [])

    @staticmethod
    def _sorted_nodes(nodes: list[StructureNode]) -> list[StructureNode]:
        return sorted(nodes, key=lambda node: (node.level, node.page_start, node.title))

    @staticmethod
    def _safe_node_id(raw_id: str | None) -> str:
        if not raw_id:
            return "root"
        cleaned = "".join(ch if ch.isalnum() else "_" for ch in raw_id)
        if cleaned and cleaned[0].isdigit():
            cleaned = f"n_{cleaned}"
        return cleaned or "node"

    @staticmethod
    def _escape_label(text: str) -> str:
        return text.replace('"', "'")
