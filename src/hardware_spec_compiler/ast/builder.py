"""Build a hierarchical Document AST from a normalized document."""

from __future__ import annotations

from hardware_spec_compiler.ast.heading_detector import (
    detect_heading_candidates,
    heading_path_title,
    location_sort_key,
)
from hardware_spec_compiler.ast.models import (
    ASTNodeType,
    DetectionMethod,
    DocumentAST,
    DocumentASTNode,
)
from hardware_spec_compiler.ingestion.models import HeadingCandidate, NormalizedDocument, Paragraph
from hardware_spec_compiler.normalization.tables import normalize_table
from hardware_spec_compiler.normalization.text import normalize_text


class DocumentASTBuilder:
    """Construct section hierarchy and attach paragraphs/tables deterministically."""

    def build(self, document: NormalizedDocument) -> DocumentAST:
        """Build a hierarchical document AST from normalized document content."""

        root = DocumentASTNode(
            id=f"{document.document_id}:root",
            node_type=ASTNodeType.DOCUMENT,
            title=document.title,
            raw_text=document.raw_text,
            normalized_text=normalize_text(document.normalized_text or document.raw_text),
        )
        nodes = [root]
        headings = detect_heading_candidates(document)
        heading_by_location = {_location_identity(heading): heading for heading in headings}
        section_stack: list[tuple[int, str]] = [(0, root.id)]

        paragraphs = sorted(document.paragraphs, key=lambda item: location_sort_key(item.location))
        paragraph_index = 0
        for paragraph in paragraphs:
            heading = heading_by_location.get(_location_identity(paragraph))
            if heading is not None:
                section_node = _section_node(document.document_id, heading, len(nodes))
                while section_stack and section_stack[-1][0] >= (heading.level or 1):
                    section_stack.pop()
                parent_id = section_stack[-1][1] if section_stack else root.id
                section_node.parent_id = parent_id
                nodes.append(section_node)
                _append_child(nodes, parent_id, section_node.id)
                section_stack.append((heading.level or 1, section_node.id))
                remainder = _paragraph_remainder_after_heading(paragraph, heading)
                if remainder is not None:
                    remainder.parent_id = section_node.id
                    nodes.append(remainder)
                    _append_child(nodes, section_node.id, remainder.id)
                    paragraph_index += 1
                continue

            parent_id = section_stack[-1][1]
            paragraph_node = _paragraph_node(document.document_id, paragraph, paragraph_index)
            paragraph_node.parent_id = parent_id
            nodes.append(paragraph_node)
            _append_child(nodes, parent_id, paragraph_node.id)
            paragraph_index += 1

        for table in sorted(document.tables, key=lambda item: item.order_index):
            parent_id = section_stack[-1][1]
            table_node = DocumentASTNode(
                id=f"{document.document_id}:table:{table.id}",
                node_type=ASTNodeType.TABLE,
                title=table.id,
                parent_id=parent_id,
                source_locations=[table.location],
                attributes={"table_id": table.id, "cell_count": len(table.cells)},
            )
            nodes.append(table_node)
            _append_child(nodes, parent_id, table_node.id)

        return DocumentAST(
            document_id=document.document_id,
            title=document.title,
            root_id=root.id,
            nodes=nodes,
            tables=[normalize_table(table) for table in document.tables],
        )


def _section_node(document_id: str, heading: HeadingCandidate, node_index: int) -> DocumentASTNode:
    return DocumentASTNode(
        id=f"{document_id}:section:{node_index}",
        node_type=ASTNodeType.SECTION,
        title=heading_path_title(heading.normalized_text),
        raw_text=heading.text,
        normalized_text=heading.normalized_text,
        source_locations=[heading.location],
        confidence=heading.confidence,
        detection_method=DetectionMethod.DETERMINISTIC,
        attributes={"level": heading.level or 1, "heading_id": heading.id},
    )


def _paragraph_node(
    document_id: str, paragraph: Paragraph, paragraph_index: int
) -> DocumentASTNode:
    return DocumentASTNode(
        id=f"{document_id}:paragraph:{paragraph_index + 1}",
        node_type=ASTNodeType.PARAGRAPH,
        raw_text=paragraph.raw_text,
        normalized_text=normalize_text(paragraph.normalized_text or paragraph.raw_text),
        source_locations=[paragraph.location],
        detection_method=DetectionMethod.DETERMINISTIC,
    )


def _paragraph_remainder_after_heading(
    paragraph: Paragraph,
    heading: HeadingCandidate,
) -> DocumentASTNode | None:
    raw_lines = paragraph.raw_text.splitlines()
    normalized_lines = paragraph.normalized_text.splitlines()
    if len(raw_lines) <= 1:
        return None
    raw_text = "\n".join(raw_lines[1:])
    normalized_text = normalize_text("\n".join(normalized_lines[1:]) or raw_text)
    if not normalized_text:
        return None
    location = paragraph.location.model_copy(
        update={
            "line_start": (
                (heading.location.line_start + 1)
                if heading.location.line_start is not None
                else paragraph.location.line_start
            ),
        }
    )
    return DocumentASTNode(
        id=f"{heading.location.document_id}:paragraph-after:{heading.id}",
        node_type=ASTNodeType.PARAGRAPH,
        raw_text=raw_text,
        normalized_text=normalized_text,
        source_locations=[location],
        detection_method=DetectionMethod.DETERMINISTIC,
    )


def _append_child(nodes: list[DocumentASTNode], parent_id: str, child_id: str) -> None:
    parent = next(node for node in nodes if node.id == parent_id)
    parent.child_ids.append(child_id)


def _location_identity(item: HeadingCandidate | Paragraph) -> tuple[int | None, int | None]:
    return (item.location.page_number, item.location.line_start)
