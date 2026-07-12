from __future__ import annotations

from collections import Counter

from app.config import DEFAULT_CONFIG
from app.pipeline.entities import EntityDetector
from app.pipeline.normalization import normalize_access, normalize_hex, normalize_signal_direction, normalize_timing_value
from app.schemas import HardwareEntity, HardwareIR, HardwareRelationship, ObjectKind, RawDocument, RegisterEntry, SemanticObject, SignalEntry, TimingConstraint
from app.versioning import HIR_SCHEMA_VERSION, OUTPUT_SCHEMA_VERSION, PARSER_PACK_VERSION, RULE_PACK_VERSION


class RuleEngine:
    def __init__(self) -> None:
        self.entity_detector = EntityDetector()

    def apply(
        self,
        raw_document: RawDocument,
        semantic_objects: list[SemanticObject],
        structure_nodes: list,
        run_metadata: dict[str, object] | None = None,
    ) -> HardwareIR:
        register_entries: list[RegisterEntry] = []
        timing_constraints: list[TimingConstraint] = []
        signal_entries: list[SignalEntry] = []
        entities: list[HardwareEntity] = []
        relationships: list[HardwareRelationship] = []
        memory_maps: list[dict[str, object]] = []
        boilerplate: list[str] = []

        for semantic_object in semantic_objects:
            if semantic_object.kind == ObjectKind.register_table:
                register_entries.extend(self._extract_register_entries(semantic_object))
            elif semantic_object.kind == ObjectKind.timing_table:
                timing_constraints.extend(self._extract_timing_constraints(semantic_object))
            elif semantic_object.kind == ObjectKind.signal_table:
                signal_entries.extend(self._extract_signal_entries(semantic_object))
            elif semantic_object.kind == ObjectKind.memory_map:
                memory_maps.append(self._extract_memory_map(semantic_object))
            elif semantic_object.kind == ObjectKind.boilerplate:
                boilerplate.append(semantic_object.content)

        entities, relationships = self.entity_detector.detect(semantic_objects)

        counts = Counter(object_item.kind.value for object_item in semantic_objects)
        statistics = {
            "semantic_object_counts": dict(counts),
            "page_count": raw_document.metadata.page_count,
            "ignored_boilerplate_terms": list(DEFAULT_CONFIG.ignore_boilerplate_terms),
            "hardware_term_dictionary_size": len(DEFAULT_CONFIG.hardware_terms),
            "detected_entities": len(entities),
            "detected_relationships": len(relationships),
        }
        compiler_metadata = {
            "hir_schema_version": HIR_SCHEMA_VERSION,
            "output_schema_version": OUTPUT_SCHEMA_VERSION,
            "parser_pack_version": PARSER_PACK_VERSION,
            "rule_pack_version": RULE_PACK_VERSION,
        }
        return HardwareIR(
            document_metadata=raw_document.metadata,
            structure=structure_nodes,
            objects=semantic_objects,
            register_entries=register_entries,
            timing_constraints=timing_constraints,
            signal_entries=signal_entries,
            entities=entities,
            relationships=relationships,
            compiler_metadata=compiler_metadata,
            run_metadata=run_metadata or {},
            memory_maps=memory_maps,
            boilerplate=boilerplate,
            statistics=statistics,
        )

    def _extract_register_entries(self, semantic_object: SemanticObject) -> list[RegisterEntry]:
        rows = semantic_object.raw_content.get("rows") or []
        headers = self._normalize_headers(rows[0] if rows else [])
        entries: list[RegisterEntry] = []
        for row in rows[1:]:
            cells = [str(cell).strip() for cell in row]
            record = self._map_row(headers, cells)
            name = record.get("name") or record.get("register") or record.get("signal") or self._fallback_name(cells)
            if not name:
                continue
            entries.append(
                RegisterEntry(
                    name=name,
                    address=normalize_hex(record.get("address")),
                    offset=normalize_hex(record.get("offset")),
                    reset=normalize_hex(record.get("reset")) or record.get("reset"),
                    access=normalize_access(record.get("access")),
                    description=record.get("description") or record.get("desc"),
                    provenance={
                        "source_object_ids": [semantic_object.id],
                        "page_span": [semantic_object.page, semantic_object.page],
                        "extraction_method": "deterministic_table_parser+normalization",
                        "confidence": semantic_object.confidence,
                    },
                )
            )
        return entries

    def _extract_timing_constraints(self, semantic_object: SemanticObject) -> list[TimingConstraint]:
        rows = semantic_object.raw_content.get("rows") or []
        headers = self._normalize_headers(rows[0] if rows else [])
        entries: list[TimingConstraint] = []
        for row in rows[1:]:
            cells = [str(cell).strip() for cell in row]
            record = self._map_row(headers, cells)
            name = record.get("name") or record.get("signal") or self._fallback_name(cells)
            if not name:
                continue
            entries.append(
                TimingConstraint(
                    name=name,
                    minimum=str(
                        normalize_timing_value(record.get("min") or record.get("minimum"), record.get("units")).get("value")
                        if normalize_timing_value(record.get("min") or record.get("minimum"), record.get("units")).get("value") is not None
                        else (record.get("min") or record.get("minimum") or "")
                    )
                    or None,
                    typical=str(
                        normalize_timing_value(record.get("typ") or record.get("typical"), record.get("units")).get("value")
                        if normalize_timing_value(record.get("typ") or record.get("typical"), record.get("units")).get("value") is not None
                        else (record.get("typ") or record.get("typical") or "")
                    )
                    or None,
                    maximum=str(
                        normalize_timing_value(record.get("max") or record.get("maximum"), record.get("units")).get("value")
                        if normalize_timing_value(record.get("max") or record.get("maximum"), record.get("units")).get("value") is not None
                        else (record.get("max") or record.get("maximum") or "")
                    )
                    or None,
                    units=(record.get("units") or "").strip().lower() or None,
                    description=record.get("description") or record.get("desc"),
                    provenance={
                        "source_object_ids": [semantic_object.id],
                        "page_span": [semantic_object.page, semantic_object.page],
                        "extraction_method": "deterministic_timing_parser+normalization",
                        "confidence": semantic_object.confidence,
                    },
                )
            )
        return entries

    def _extract_signal_entries(self, semantic_object: SemanticObject) -> list[SignalEntry]:
        rows = semantic_object.raw_content.get("rows") or []
        headers = self._normalize_headers(rows[0] if rows else [])
        entries: list[SignalEntry] = []
        for row in rows[1:]:
            cells = [str(cell).strip() for cell in row]
            record = self._map_row(headers, cells)
            name = record.get("name") or record.get("signal") or self._fallback_name(cells)
            if not name:
                continue
            entries.append(
                SignalEntry(
                    name=name,
                    direction=normalize_signal_direction(record.get("direction") or record.get("dir")),
                    signal_type=record.get("type") or record.get("signal_type"),
                    reset=normalize_hex(record.get("reset")) or record.get("reset"),
                    description=record.get("description") or record.get("desc"),
                    provenance={
                        "source_object_ids": [semantic_object.id],
                        "page_span": [semantic_object.page, semantic_object.page],
                        "extraction_method": "deterministic_signal_parser+normalization",
                        "confidence": semantic_object.confidence,
                    },
                )
            )
        return entries

    def _extract_memory_map(self, semantic_object: SemanticObject) -> dict[str, object]:
        rows = semantic_object.raw_content.get("rows") or []
        return {
            "section_id": semantic_object.section_id,
            "page": semantic_object.page,
            "rows": rows,
            "text": semantic_object.content,
        }

    @staticmethod
    def _normalize_headers(row: list[str]) -> list[str]:
        return [str(cell).strip().lower().replace(" ", "_") for cell in row]

    @staticmethod
    def _map_row(headers: list[str], cells: list[str]) -> dict[str, str]:
        record: dict[str, str] = {}
        for index, header in enumerate(headers):
            if index >= len(cells):
                continue
            record[header] = cells[index]
        return record

    @staticmethod
    def _fallback_name(cells: list[str]) -> str | None:
        for cell in cells:
            if cell and cell.lower() not in {"n/a", "na", "-"}:
                return cell
        return None
