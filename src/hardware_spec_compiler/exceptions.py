"""Domain-specific exceptions for compiler stages."""


class HardwareSpecCompilerError(Exception):
    """Base exception for all compiler failures."""


class UnsupportedDocumentError(HardwareSpecCompilerError):
    """Raised when a document format is unsupported."""


class DocumentParsingError(HardwareSpecCompilerError):
    """Raised when a document cannot be parsed into a normalized representation."""


class NormalizationError(HardwareSpecCompilerError):
    """Raised when deterministic normalization fails."""


class ASTConstructionError(HardwareSpecCompilerError):
    """Raised when the document AST cannot be constructed."""


class AgentOutputValidationError(HardwareSpecCompilerError):
    """Raised when an agent response fails its typed output contract."""


class EntityResolutionError(HardwareSpecCompilerError):
    """Raised when entity resolution cannot safely complete."""


class HardwareValidationError(HardwareSpecCompilerError):
    """Raised when deterministic hardware validation finds critical issues."""


class MermaidGenerationError(HardwareSpecCompilerError):
    """Raised when Mermaid generation or validation fails."""


class EvaluationError(HardwareSpecCompilerError):
    """Raised when local evaluation cannot complete."""
