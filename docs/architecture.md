# Hardware Specification Compiler Architecture

## Purpose

The Hardware Specification Compiler converts PDF, DOCX, and TXT silicon design specifications into a verified, machine-consumable Hardware Specification IR. All human-readable Markdown, Mermaid diagrams, validation reports, and source maps are generated from the verified IR.

This is a compiler pipeline, not a chatbot, summarizer, or standalone RAG system.

## High-Level Components

1. Document adapters parse source files into a common `NormalizedDocument`.
2. Normalization preserves raw content while producing deterministic normalized text, tables, and source locations.
3. The AST builder constructs a hierarchical document tree before hardware extraction.
4. Section classification routes AST sections to deterministic extractors and typed specialist agents.
5. Candidate stores hold proposed entities, relationships, requirements, and constraints with lifecycle state.
6. Validation gates check schema, ontology, source references, evidence text, graph references, and hardware rules.
7. Verification reviews candidate facts before deterministic commit into the canonical IR.
8. Output generators render Markdown, Mermaid, validation reports, and source maps from the verified IR only.

## Pipeline

```mermaid
flowchart TD
    A[PDF / DOCX / TXT] --> B[Document Adapter]
    B --> C[Normalized Document]
    C --> D[Document AST]
    D --> E[Section Classification]
    E --> F[Candidate Extraction]
    F --> G[Candidate Gate]
    G --> H[Entity Resolution]
    H --> I[Verification]
    I --> J[Hardware Validation]
    J --> K[Verified Hardware Specification IR]
    K --> L[Markdown]
    K --> M[Architecture Mermaid]
    K --> N[Data-Flow Mermaid]
    K --> O[Dependency Mermaid]
    K --> P[Reports and Source Map]
```

## Trust Boundary

Agents may propose facts. They do not write final artifacts, mutate the final IR, or invent ontology types. Deterministic services validate and commit facts.

## Failure States

The compiler preserves explicit failure states: `VERIFIED`, `INSUFFICIENT_EVIDENCE`, `CONFLICTING_EVIDENCE`, `UNRESOLVED_REFERENCE`, and `VALIDATION_FAILED`.
