"""Document AST models used before hardware semantic extraction."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from hardware_spec_compiler.ingestion.models import SourceLocation, Table


class ASTNodeType(StrEnum):
    """Supported document AST node types."""

    DOCUMENT = "Document"
    METADATA = "Metadata"
    SECTION = "Section"
    PARAGRAPH = "Paragraph"
    LIST = "List"
    TABLE = "Table"
    FIGURE = "Figure"
    REQUIREMENT = "Requirement"
    CODE_BLOCK = "CodeBlock"
    REFERENCE = "Reference"


class DetectionMethod(StrEnum):
    """How an AST node or hierarchy decision was detected."""

    DETERMINISTIC = "deterministic"
    AI_ASSISTED = "AI-assisted"
    HYBRID = "hybrid"


class DocumentASTNode(BaseModel):
    """A node in the hierarchical document AST."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    id: str = Field(min_length=1)
    node_type: ASTNodeType
    title: str | None = None
    raw_text: str = ""
    normalized_text: str = ""
    parent_id: str | None = None
    child_ids: list[str] = Field(default_factory=list)
    source_locations: list[SourceLocation] = Field(default_factory=list)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    detection_method: DetectionMethod = DetectionMethod.DETERMINISTIC
    attributes: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class DocumentAST(BaseModel):
    """Hierarchical AST plus ordered node storage."""

    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    document_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    root_id: str = Field(min_length=1)
    nodes: list[DocumentASTNode] = Field(default_factory=list)
    tables: list[Table] = Field(default_factory=list)

    def node_by_id(self, node_id: str) -> DocumentASTNode:
        """Return an AST node by stable ID."""

        for node in self.nodes:
            if node.id == node_id:
                return node
        raise KeyError(node_id)
