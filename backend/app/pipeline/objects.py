from __future__ import annotations

import re

from app.schemas import BlockKind, ObjectKind, RawBlock, RawDocument, SemanticObject, StructureAnalysisResult


class SemanticObjectExtractor:
    def extract(self, raw_document: RawDocument, structure: StructureAnalysisResult) -> list[SemanticObject]:
        objects: list[SemanticObject] = []
        for page in raw_document.pages:
            for block in page.blocks:
                section_id = structure.block_to_section.get(block.id, structure.root_id)
                section = self._node_path(structure, section_id)
                kind = self._classify_block(block)
                content = block.text.strip()
                raw_content = self._raw_content(block)
                objects.append(
                    SemanticObject(
                        id=f"obj_{block.id}",
                        kind=kind,
                        block_id=block.id,
                        page=block.page,
                        section_id=section_id,
                        section_path=section,
                        content=content,
                        raw_content=raw_content,
                        confidence=self._confidence(kind, block),
                    )
                )
        return objects

    def _classify_block(self, block: RawBlock) -> ObjectKind:
        text = block.text.strip()
        lowered = text.lower()
        if block.kind == BlockKind.table:
            if self._looks_like_register_table(block):
                return ObjectKind.register_table
            if self._looks_like_timing_table(block):
                return ObjectKind.timing_table
            if self._looks_like_signal_table(block):
                return ObjectKind.signal_table
            if self._looks_like_memory_map(block):
                return ObjectKind.memory_map
            return ObjectKind.unknown

        if self._looks_like_boilerplate(lowered):
            return ObjectKind.boilerplate
        if block.metadata.get("line_role") == "heading":
            return ObjectKind.heading
        if self._looks_like_heading_text(block):
            return ObjectKind.heading
        if self._looks_like_caption(text):
            return ObjectKind.caption
        if self._looks_like_equation(text):
            return ObjectKind.equation
        if self._looks_like_list_item(text):
            return ObjectKind.list
        return ObjectKind.paragraph

    def _confidence(self, kind: ObjectKind, block: RawBlock) -> float:
        if kind in {ObjectKind.register_table, ObjectKind.timing_table, ObjectKind.signal_table, ObjectKind.memory_map}:
            return 0.95
        if kind in {ObjectKind.heading, ObjectKind.caption, ObjectKind.boilerplate}:
            return 0.9
        if block.kind == BlockKind.table:
            return 0.75
        return 0.8

    def _raw_content(self, block: RawBlock) -> dict[str, object]:
        return {
            "text": block.text,
            "rows": block.rows,
            "bbox": block.bbox.model_dump(),
            "font_sizes": block.font_sizes,
            "style_name": block.style_name,
            "metadata": block.metadata,
        }

    def _node_path(self, structure: StructureAnalysisResult, node_id: str) -> list[str]:
        node_map = {node.id: node for node in structure.nodes}
        node = node_map.get(node_id)
        if node is None:
            return []
        if node.id == structure.root_id:
            return []
        return node.section_path

    def _looks_like_heading_text(self, block: RawBlock) -> bool:
        text = block.text.strip()
        return bool(text) and (text.startswith("#") or text == text.upper() and len(text.split()) <= 8)

    def _looks_like_caption(self, text: str) -> bool:
        return bool(re.match(r"^(figure|fig\.|table)\s+\d+[:\.\- ]", text.strip(), re.IGNORECASE))

    def _looks_like_equation(self, text: str) -> bool:
        return bool(re.search(r"[=+\-*/^]", text)) and len(text.split()) <= 20 and any(ch.isdigit() for ch in text)

    def _looks_like_list_item(self, text: str) -> bool:
        return bool(re.match(r"^([\-•*]|\d+[.)])\s+", text.strip()))

    def _looks_like_boilerplate(self, lowered: str) -> bool:
        return any(term in lowered for term in ["copyright", "confidential", "all rights reserved", "revision history"])

    def _looks_like_register_table(self, block: RawBlock) -> bool:
        header_text = " ".join(cell.lower() for row in block.rows[:2] for cell in row)
        if "signal" in header_text and any(keyword in header_text for keyword in ["direction", "dir", "type", "width"]):
            return False
        # Require strongly register-specific cues to avoid false positives on signal tables.
        return any(keyword in header_text for keyword in ["address", "offset", "register", "bit"])

    def _looks_like_timing_table(self, block: RawBlock) -> bool:
        header_text = " ".join(cell.lower() for row in block.rows[:2] for cell in row)
        tokens = set(re.findall(r"[a-z0-9_]+", header_text))
        if "signal" in tokens and ("direction" in tokens or "dir" in tokens):
            return False
        return bool(tokens & {"min", "typ", "typical", "max", "ns", "cycle", "delay", "timing"})

    def _looks_like_signal_table(self, block: RawBlock) -> bool:
        header_text = " ".join(cell.lower() for row in block.rows[:2] for cell in row)
        return any(keyword in header_text for keyword in ["signal", "direction", "dir", "description", "width", "reset"])

    def _looks_like_memory_map(self, block: RawBlock) -> bool:
        text = block.text.lower()
        return "memory map" in text or bool(re.search(r"0x[0-9a-f]{3,}", text))
