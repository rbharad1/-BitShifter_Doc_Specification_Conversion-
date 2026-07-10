# Assumptions

1. Python 3.11 or newer is available.
2. Native text extraction is preferred for PDFs. OCR is optional and disabled by default unless configured.
3. Paid model APIs are not required for tests; the mock model gateway is the CI default.
4. Hardware concepts outside the controlled ontology are represented as `Unknown` with human review status rather than new model-invented types.
5. Mermaid SVG/PNG rendering is optional in local runs unless Mermaid CLI is configured.
6. Source documents may be proprietary; no data leaves the process unless an LLM provider is explicitly configured.
7. The canonical IR schema uses additive versioning. Breaking changes require a new schema version and migration path.
