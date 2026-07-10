# ADR 0001: Use a Canonical Hardware Specification IR

## Status

Accepted

## Context

Markdown, diagrams, reports, and JSON can drift if each is generated independently from source documents or separate LLM calls.

## Decision

All outputs are generated from one verified Hardware Specification IR. AI agents may propose candidate facts, but deterministic validation and verification gates control what enters the IR.

## Consequences

- Outputs remain consistent.
- Provenance is attached once and reused everywhere.
- Invalid or unsupported facts are visible as validation issues rather than silently rendered.
- Schema migrations are required for breaking IR changes.
