from __future__ import annotations

from datetime import datetime, timezone
from time import perf_counter
from typing import Any
from uuid import uuid4

from app.config import DEFAULT_CONFIG
from app.llm_gateway import LLMGateway, LLMRequest
from app.pipeline.indexing import DeterministicRetriever, ObjectIndexer
from app.pipeline.objects import SemanticObjectExtractor
from app.pipeline.parsers import DocumentParser
from app.pipeline.rules import RuleEngine
from app.pipeline.structure import LayoutAnalyzer
from app.schemas import CompilationResult, RetrievalHit
from app.versioning import PARSER_PACK_VERSION, RULE_PACK_VERSION


class PipelineService:
    def __init__(self) -> None:
        self.parser = DocumentParser()
        self.layout_analyzer = LayoutAnalyzer()
        self.semantic_extractor = SemanticObjectExtractor()
        self.rule_engine = RuleEngine()
        self.object_indexer = ObjectIndexer()
        self.retriever = DeterministicRetriever()
        self.config = DEFAULT_CONFIG
        self.llm_gateway = LLMGateway(self.config)

    def compile(self, filename: str, payload: bytes) -> CompilationResult:
        run_id = str(uuid4())
        t0 = perf_counter()
        parsed_document = self.parser.parse(filename, payload).raw_document
        t1 = perf_counter()
        structure = self.layout_analyzer.analyze(parsed_document)
        t2 = perf_counter()
        semantic_objects = self.semantic_extractor.extract(parsed_document, structure)
        t3 = perf_counter()
        object_index = self.object_indexer.build(semantic_objects, structure.nodes)
        t4 = perf_counter()
        run_metadata = {
            "run_id": run_id,
            "compiled_at": datetime.now(timezone.utc).isoformat(),
            "parser_pack_version": PARSER_PACK_VERSION,
            "rule_pack_version": RULE_PACK_VERSION,
            "stage_timings_ms": {
                "parse": round((t1 - t0) * 1000, 3),
                "layout": round((t2 - t1) * 1000, 3),
                "semantic_extract": round((t3 - t2) * 1000, 3),
                "index": round((t4 - t3) * 1000, 3),
            },
            "llm_calls": [],
            "runtime_mode": self.config.runtime_mode,
            "llm_provider": self.config.llm_provider,
            "llm_provider_enabled": self.config.llm_provider_enabled,
            "llm_model": self.config.llm_model,
            "llm_copilot_cli_command": self.config.llm_copilot_cli_command,
            "llm_timeout_seconds": self.config.llm_timeout_seconds,
            "llm_max_retries": self.config.llm_max_retries,
            "llm_force_deterministic": self.config.llm_force_deterministic,
            "llm_stage_flags": {
                "discovery": self.config.llm_stage_discovery_enabled,
                "worker": self.config.llm_stage_worker_enabled,
                "relationship": self.config.llm_stage_relationship_enabled,
                "validator": self.config.llm_stage_validator_enabled,
                "refinement": self.config.llm_stage_refinement_enabled,
            },
        }
        hir = self.rule_engine.apply(parsed_document, semantic_objects, structure.nodes, run_metadata=run_metadata)
        return CompilationResult(
            raw_document=parsed_document,
            structure=structure,
            semantic_objects=semantic_objects,
            hir=hir,
            object_index=object_index,
        )

    def retrieve_from_result(
        self,
        result: CompilationResult,
        query: str,
        top_k: int = 8,
        kind_filter: list[str] | None = None,
        section_hint: str | None = None,
    ) -> list[RetrievalHit]:
        return self.retriever.retrieve(
            object_index=result.object_index,
            query=query,
            top_k=top_k,
            kind_filter=kind_filter,
            section_hint=section_hint,
        )

    def call_llm_stage(
        self,
        run_metadata: dict[str, Any],
        stage_name: str,
        prompt: str,
        prompt_version: str = "v1",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        response = self.llm_gateway.generate(
            LLMRequest(
                stage_name=stage_name,
                prompt=prompt,
                prompt_version=prompt_version,
                metadata=metadata or {},
            )
        )
        run_metadata.setdefault("llm_calls", []).append(response.record.model_dump())
        return response.content.model_dump()
