# Hardware Specification Compiler

A compiler-style system for converting PDF, DOCX, and TXT hardware specifications into a verified Hardware Specification IR, structured Markdown, Mermaid diagrams, validation reports, and source provenance maps.

The central rule is simple: agents propose candidate facts, deterministic gates verify and validate them, and every final artifact is generated from the canonical verified IR.

## Current Implementation Status

- Phase 0 design documents are present under `docs/`.
- Phase 1 foundational contracts are implemented: configuration, ontology enums, IR models, candidate lifecycle models, model gateway protocol, mock gateway, structured logging, and run artifact directories.
- Phase 2 document ingestion is implemented: PDF, DOCX, and TXT adapters return a shared `NormalizedDocument` representation and the compiler persists `intermediate/normalized_document.json` for supported inputs.
- Phase 3 normalization and AST construction is implemented: deterministic text/table/header normalization, heading detection, hierarchical `DocumentAST` construction, and `intermediate/document_ast.json` persistence.
- Phase 4 deterministic hardware extraction is implemented: address, bit range, signal width, frequency, access type, reset, clock, requirement, signal, and register table parsers with `intermediate/deterministic_extraction.json` persistence.
- Phase 5 agentic extraction foundation is implemented: typed specialist agent contracts, mock-gateway structure classification, explicit state-machine orchestration, and `intermediate/section_classifications.json` plus `intermediate/agent_runs.json` persistence.
- Phase 6 resolution and verification gates are implemented: evidence/source-reference validation, deterministic alias/acronym entity resolution, candidate lifecycle verification, and `intermediate/resolved_entities.json` plus `intermediate/verification_results.json` persistence.
- Phase 7 IR building and deterministic hardware validation are implemented: verified candidates are committed into the canonical `HardwareSpecIR`, deterministic register/signal/clock/reset/requirement/graph validators emit `ValidationIssue` records, and the compiler persists `intermediate/candidate_ir.json`, `hardware_spec.json`, and `validation_report.json`.
- Phase 8 deterministic output generation is implemented: architecture, data-flow, and dependency diagram plans are generated from the IR, Mermaid `.mmd` files are rendered under `diagrams/`, structured Markdown is persisted as `structured_markdown.md`, and the final `hardware_spec.json` includes diagram specifications and validation issues.
- Phase 9 CLI and API run management is implemented: compiler runs are indexed in `run_index.json`, the Typer CLI can compile/list/show/resolve artifacts, and the FastAPI app accepts uploads, returns run metadata, lists runs, and serves generated artifacts by safe run-relative path.
- Phase 10 web UI is implemented: the FastAPI root serves a zero-build console with upload/progress/run selection, hierarchy, entities, relationships, evidence, JSON, Markdown, diagrams, validation, and download views backed by the Phase 9 API endpoints.
- Phase 11 evaluation is implemented: typed gold annotation contracts, deterministic IR-vs-gold metrics, JSON/Markdown evaluation reports, regression comparison, and the `hwspec evaluate` CLI command.
- Phase 12 packaging is implemented: Dockerfile, Compose service, `.dockerignore`, Make targets, example input/gold template, schema export, and a local demo script are present and covered by packaging smoke tests.

All planned implementation phases are now represented in the repository.

## Development

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .[dev]
pytest
ruff check .
black --check .
mypy src
```

Run an evaluation:

```powershell
hwspec evaluate output/<run-id>/hardware_spec.json gold/example.gold.json --output evaluation/<run-id> --run-id <run-id>
```

Run the packaged demo:

```powershell
python scripts/demo.py
```

Start the API/web console locally:

```powershell
uvicorn hardware_spec_compiler.api:app --host 127.0.0.1 --port 8000
```

Build and run with Docker Compose:

```powershell
docker compose up --build
```

## Design Docs

- [docs/architecture.md](docs/architecture.md)
- [docs/data-model.md](docs/data-model.md)
- [docs/ontology.md](docs/ontology.md)
- [docs/evaluation-plan.md](docs/evaluation-plan.md)
- [docs/implementation-plan.md](docs/implementation-plan.md)
