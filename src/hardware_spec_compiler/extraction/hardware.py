"""Deterministic hardware extraction over a Document AST."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.ast.models import ASTNodeType, DocumentAST
from hardware_spec_compiler.extraction.clocks import (
    ClockCandidate,
    parse_clock_candidates,
    parse_reset_candidates,
)
from hardware_spec_compiler.extraction.deterministic import (
    Frequency,
    ParsedAddress,
    ResetSignal,
    SignalWidth,
    parse_addresses,
    parse_frequencies,
    parse_signal_widths,
)
from hardware_spec_compiler.extraction.registers import RegisterCandidate, parse_register_table
from hardware_spec_compiler.extraction.requirements import (
    RequirementCandidate,
    parse_requirement_candidates,
)
from hardware_spec_compiler.extraction.signals import SignalCandidate, parse_signal_candidates


class DeterministicExtractionResult(BaseModel):
    """Deterministic candidate facts extracted before AI-assisted interpretation."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    addresses: list[ParsedAddress] = Field(default_factory=list)
    signal_widths: list[SignalWidth] = Field(default_factory=list)
    frequencies: list[Frequency] = Field(default_factory=list)
    resets: list[ResetSignal] = Field(default_factory=list)
    clocks: list[ClockCandidate] = Field(default_factory=list)
    signals: list[SignalCandidate] = Field(default_factory=list)
    registers: list[RegisterCandidate] = Field(default_factory=list)
    requirements: list[RequirementCandidate] = Field(default_factory=list)


class DeterministicHardwareExtractor:
    """Extract deterministic hardware facts from AST text and tables."""

    def extract(self, document_ast: DocumentAST) -> DeterministicExtractionResult:
        """Run all deterministic parsers over AST paragraphs/sections and tables."""

        text = "\n".join(
            node.normalized_text
            for node in document_ast.nodes
            if node.node_type in {ASTNodeType.SECTION, ASTNodeType.PARAGRAPH}
            and node.normalized_text
        )
        registers: list[RegisterCandidate] = []
        for table in document_ast.tables:
            registers.extend(parse_register_table(table))
        return DeterministicExtractionResult(
            addresses=parse_addresses(text),
            signal_widths=parse_signal_widths(text),
            frequencies=parse_frequencies(text),
            resets=parse_reset_candidates(text),
            clocks=parse_clock_candidates(text),
            signals=parse_signal_candidates(text),
            registers=registers,
            requirements=parse_requirement_candidates(text),
        )
