from __future__ import annotations

import re

from app.config import DEFAULT_CONFIG
from app.schemas import BlockKind, RawBlock, RawDocument, StructureAnalysisResult, StructureNode


class LayoutAnalyzer:
    def analyze(self, raw_document: RawDocument) -> StructureAnalysisResult:
        heading_candidates = self._extract_heading_candidates(raw_document)
        root_id = "section_root"
        nodes: list[StructureNode] = []
        block_to_section: dict[str, str] = {}
        node_stack: list[StructureNode] = []
        node_counter = 0

        root_node = StructureNode(
            id=root_id,
            title=raw_document.metadata.filename,
            level=0,
            page_start=1,
            page_end=max(raw_document.metadata.page_count, 1),
            parent_id=None,
            section_path=[],
        )
        nodes.append(root_node)
        node_stack.append(root_node)

        heading_map = {block.id: level for block, level in heading_candidates}

        ordered_blocks = sorted(
            (block for page in raw_document.pages for block in page.blocks),
            key=lambda block: (block.page, block.bbox.y0, block.bbox.x0),
        )

        current_node = root_node
        for block in ordered_blocks:
            level = heading_map.get(block.id)
            if level is not None:
                node_counter += 1
                while len(node_stack) > level:
                    node_stack.pop()
                parent_node = node_stack[-1]
                section_path = [*parent_node.section_path, block.text.strip()]
                node = StructureNode(
                    id=f"section_{node_counter}",
                    title=block.text.strip(),
                    level=level,
                    page_start=block.page,
                    page_end=block.page,
                    parent_id=parent_node.id,
                    heading_block_id=block.id,
                    section_path=section_path,
                )
                parent_node.children.append(node.id)
                nodes.append(node)
                node_stack.append(node)
                current_node = node
                block_to_section[block.id] = node.id
                continue

            block_to_section[block.id] = current_node.id
            if current_node.page_start > block.page:
                current_node.page_start = block.page
            if current_node.page_end < block.page:
                current_node.page_end = block.page

        return StructureAnalysisResult(root_id=root_id, nodes=nodes, block_to_section=block_to_section)

    def _extract_heading_candidates(self, raw_document: RawDocument) -> list[tuple[RawBlock, int]]:
        candidates: list[tuple[RawBlock, int]] = []
        font_sizes = [size for page in raw_document.pages for block in page.blocks for size in block.font_sizes]
        size_thresholds = self._build_size_thresholds(font_sizes)

        for page in raw_document.pages:
            for block in page.blocks:
                level = self._detect_heading_level(block, size_thresholds)
                if level is not None:
                    candidates.append((block, level))
        return candidates

    def _build_size_thresholds(self, font_sizes: list[float]) -> dict[int, float]:
        if not font_sizes:
            return {}
        sorted_sizes = sorted(font_sizes)
        return {
            1: sorted_sizes[int(max(len(sorted_sizes) * 0.9 - 1, 0))],
            2: sorted_sizes[int(max(len(sorted_sizes) * 0.75 - 1, 0))],
            3: sorted_sizes[int(max(len(sorted_sizes) * 0.6 - 1, 0))],
        }

    def _detect_heading_level(self, block: RawBlock, thresholds: dict[int, float]) -> int | None:
        if block.kind != BlockKind.text:
            return None

        text = block.text.strip()
        if not text:
            return None

        style_name = (block.style_name or "").lower()
        if style_name.startswith("heading"):
            match = re.search(r"(\d+)", style_name)
            if match:
                return min(max(int(match.group(1)), 1), DEFAULT_CONFIG.max_heading_level)
            return 1

        if text.startswith("#"):
            return min(max(text.count("#"), 1), DEFAULT_CONFIG.max_heading_level)

        if re.match(r"^\d+(?:\.\d+)*\s+[A-Z0-9][A-Za-z0-9\-/,: ()]+$", text):
            return min(text.count(".") + 1, DEFAULT_CONFIG.max_heading_level)

        if len(text.split()) <= DEFAULT_CONFIG.heading_word_limit:
            if text.upper() == text and any(ch.isalpha() for ch in text):
                return 1
            if thresholds:
                max_size = max(block.font_sizes) if block.font_sizes else 0.0
                if max_size >= thresholds.get(1, 0.0):
                    return 1
                if max_size >= thresholds.get(2, 0.0):
                    return 2
                if max_size >= thresholds.get(3, 0.0):
                    return 3

        return None
