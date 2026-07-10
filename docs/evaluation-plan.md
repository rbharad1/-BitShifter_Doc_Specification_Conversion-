# Evaluation Plan

## Goals

Measure structure preservation, hardware extraction accuracy, relationship correctness, provenance quality, output validity, and robustness across document styles.

## Gold Annotation Shape

Gold files contain expected section hierarchy, entities, attributes, relationships, registers, fields, source references, graph edges, and diagram expectations.

## Metrics

- Document structure: heading detection, parent-child accuracy, section classification.
- Entities: precision, recall, F1, type accuracy, attribute accuracy.
- Relationships: precision, recall, F1, direction accuracy, relationship-type accuracy.
- Registers: register exact match, field exact match, address, bit range, access type, reset value.
- Provenance: document, page/logical location, section, evidence-text match.
- Diagrams: node/edge precision and recall, direction, label accuracy, Mermaid syntax validity.
- Markdown: required section coverage, table correctness, hierarchy correctness, unsupported-claim rate.
- Robustness: heading variation, reordered columns, repeated headers/footers, alias variation, scanned pages, missing sections.

## Reports

Every evaluation run writes `evaluation_report.json` and `evaluation_report.md` with per-document and per-component results. Regression comparison is versioned by run ID.

## Implemented Evaluation Flow

Phase 11 provides typed gold annotation models and a deterministic evaluator under `hardware_spec_compiler.evaluation`. The evaluator compares a canonical `HardwareSpecIR` against gold annotations for structure, entities, relationships, requirements, provenance, and diagram edges, then writes JSON and Markdown reports. Regression comparison compares component F1 scores between a current report and a baseline report.

CLI usage:

```powershell
hwspec evaluate hardware_spec.json gold.json --output evaluation/run-1 --run-id run-1
hwspec evaluate hardware_spec.json gold.json --output evaluation/run-2 --run-id run-2 --baseline evaluation/run-1/evaluation_report.json
```
