from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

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
            "mermaid_has_knowledge_graph": "graph TD" in mermaid_payload.get("knowledge_graph", ""),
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
        lines = ["graph TD"]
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
