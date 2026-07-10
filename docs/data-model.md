# Canonical IR Data Model

The canonical Hardware Specification IR is the source of truth for generated outputs.

Top-level shape:

```json
{
  "schema_version": "1.0",
  "document": {},
  "sections": [],
  "entities": [],
  "relationships": [],
  "requirements": [],
  "constraints": [],
  "diagrams": [],
  "validation_issues": [],
  "processing_metadata": {}
}
```

Core records:

- `DocumentMetadata`: source identity and parser metadata.
- `SourceReference`: exact provenance and evidence text.
- `SectionNode`: document hierarchy.
- `HardwareEntity`: verified hardware concept.
- `HardwareRelationship`: verified typed edge.
- `HardwareRequirement`: normative statement.
- `HardwareConstraint`: parsed constraint expression/value/unit.
- `ValidationIssue`: deterministic or verification issue.
- `DiagramSpecification`: structured diagram graph, not Mermaid text.
- `ProcessingMetadata`: pipeline timing, warnings, model names, and failed stages.

All records are Pydantic v2 models and emit JSON Schema.
