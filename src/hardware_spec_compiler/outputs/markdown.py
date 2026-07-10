"""Deterministic structured Markdown rendering."""

from __future__ import annotations

from hardware_spec_compiler.ir.models import HardwareSpecIR, SourceReference


def render_structured_markdown(ir: HardwareSpecIR, mermaid_diagrams: dict[str, str]) -> str:
    """Render a structured Markdown document from the canonical IR."""

    lines = [
        f"# {ir.document.title}",
        "",
        "## Document",
        "",
        f"- ID: `{ir.document.id}`",
        f"- Format: `{ir.document.source_format}`",
        f"- Source hash: `{ir.document.source_hash}`",
        f"- Schema version: `{ir.schema_version}`",
        "",
    ]
    _append_sections(lines, ir)
    _append_entities(lines, ir)
    _append_relationships(lines, ir)
    _append_requirements(lines, ir)
    _append_constraints(lines, ir)
    _append_validation(lines, ir)
    _append_diagrams(lines, mermaid_diagrams)
    return "\n".join(lines).rstrip() + "\n"


def _append_sections(lines: list[str], ir: HardwareSpecIR) -> None:
    lines.extend(["## Sections", ""])
    if not ir.sections:
        lines.extend(["No sections were committed to the IR.", ""])
        return
    for section in ir.sections:
        indent = "  " * max(0, section.level - 1)
        lines.append(f"{indent}- {section.title} (`{section.id}`)")
    lines.append("")


def _append_entities(lines: list[str], ir: HardwareSpecIR) -> None:
    lines.extend(["## Entities", ""])
    if not ir.entities:
        lines.extend(["No verified hardware entities were committed.", ""])
        return
    for entity in ir.entities:
        lines.append(f"- `{entity.id}` {entity.name} [{entity.type.value}]")
        if entity.aliases:
            lines.append(f"  - Aliases: {', '.join(entity.aliases)}")
        lines.append(f"  - Provenance: {_source_refs(entity.source_refs)}")
    lines.append("")


def _append_relationships(lines: list[str], ir: HardwareSpecIR) -> None:
    lines.extend(["## Relationships", ""])
    if not ir.relationships:
        lines.extend(["No verified hardware relationships were committed.", ""])
        return
    for relationship in ir.relationships:
        lines.append(
            f"- `{relationship.id}` `{relationship.source_id}` "
            f"{relationship.relation_type.value} `{relationship.target_id}`"
        )
        lines.append(f"  - Provenance: {_source_refs(relationship.source_refs)}")
    lines.append("")


def _append_requirements(lines: list[str], ir: HardwareSpecIR) -> None:
    lines.extend(["## Requirements", ""])
    if not ir.requirements:
        lines.extend(["No verified requirements were committed.", ""])
        return
    for requirement in ir.requirements:
        identifier = requirement.requirement_identifier or requirement.id
        lines.append(f"- `{identifier}` {requirement.text}")
        lines.append(f"  - Strength: `{requirement.normative_strength.value}`")
        lines.append(f"  - Provenance: {_source_refs(requirement.source_refs)}")
    lines.append("")


def _append_constraints(lines: list[str], ir: HardwareSpecIR) -> None:
    lines.extend(["## Constraints", ""])
    if not ir.constraints:
        lines.extend(["No verified constraints were committed.", ""])
        return
    for constraint in ir.constraints:
        lines.append(f"- `{constraint.id}` {constraint.constraint_type}: `{constraint.expression}`")
        lines.append(f"  - Provenance: {_source_refs(constraint.source_refs)}")
    lines.append("")


def _append_validation(lines: list[str], ir: HardwareSpecIR) -> None:
    lines.extend(["## Validation", ""])
    if not ir.validation_issues:
        lines.extend(["No validation issues were attached to the IR.", ""])
        return
    for issue in ir.validation_issues:
        lines.append(f"- `{issue.severity.value}` `{issue.code}` {issue.message}")
    lines.append("")


def _append_diagrams(lines: list[str], mermaid_diagrams: dict[str, str]) -> None:
    lines.extend(["## Diagrams", ""])
    if not mermaid_diagrams:
        lines.extend(["No diagrams were generated.", ""])
        return
    for diagram_id, mermaid in mermaid_diagrams.items():
        lines.extend([f"### {diagram_id.replace('_', ' ').title()}", "", "```mermaid"])
        lines.extend(mermaid.rstrip().splitlines())
        lines.extend(["```", ""])


def _source_refs(source_refs: list[SourceReference]) -> str:
    return "; ".join(_source_ref(source_ref) for source_ref in source_refs)


def _source_ref(source_ref: SourceReference) -> str:
    parts = [source_ref.document_id]
    if source_ref.page_number is not None:
        parts.append(f"page {source_ref.page_number}")
    if source_ref.line_start is not None:
        line = f"line {source_ref.line_start}"
        if source_ref.line_end is not None and source_ref.line_end != source_ref.line_start:
            line = f"lines {source_ref.line_start}-{source_ref.line_end}"
        parts.append(line)
    if source_ref.table_id is not None:
        parts.append(f"table {source_ref.table_id}")
    return ", ".join(parts)
