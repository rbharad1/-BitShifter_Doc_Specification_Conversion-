# Implementation Plan

## Phase 0: Design

Create architecture docs, assumptions, ontology, data model, evaluation plan, ADRs, and repository skeleton.

## Phase 1: Foundational Models

Implement Pydantic IR models, configuration, structured logging, run directory structure, model gateway interface, and mock gateway.

## Phase 2: Document Adapters

Implement PDF, DOCX, and TXT adapters returning a common normalized representation.

## Phase 3: Normalization and AST

Implement text normalization, header/footer removal, heading detection, table normalization, and AST hierarchy construction.

## Phase 4: Deterministic Hardware Extraction

Implement deterministic parsers for addresses, bit ranges, widths, frequencies, access types, registers, signals, clocks, resets, and requirements.

## Phase 5: Agentic Extraction

Implement typed specialist agents and state-machine orchestration with mock-based tests.

## Phase 6: Resolution and Verification

Implement candidate lifecycle, evidence validation, entity resolution, verification, and deterministic commit.

## Phase 7: IR and Validation

Implement IR builder and hardware validation rules for registers, signals, clocks/resets, requirements, and graphs.

## Phase 8: Output Generation

Implement deterministic Markdown and Mermaid generation plus optional Mermaid CLI rendering.

## Phase 9: CLI and API

Implement Typer CLI, FastAPI endpoints, run management, and artifact downloads.

## Phase 10: Web UI

Implement upload, progress, hierarchy, entities, relationships, evidence, JSON, Markdown, diagrams, validation, and download views.

## Phase 11: Evaluation

Implement gold annotations, metrics, regression comparison, and reports.

## Phase 12: Packaging

Implement Docker, compose, Makefile, README, examples, and demo script.
