# BitShifter — Doc Specification Conversion

**Silicon Design Domain — Agent-Friendly Hardware Specification Conversion**

## Objective

Convert hardware specification documents into structured, machine-consumable
formats suitable for AI agents.

## Challenge Overview

Hardware specifications are commonly authored as PDFs, Word documents, or
unstructured text, making them difficult for AI systems to consume effectively.

The challenge is to build a system that **extracts, normalizes, and transforms**
hardware specifications into structured documentation and visual
representations.

## Input Formats

- PDF
- Microsoft Word
- Plain Text

## Expected Outputs

- Structured Markdown
- Mermaid Architecture Diagrams
- Data Flow Diagrams
- Dependency Graphs

## Expected Capabilities

- Information extraction
- Document normalization
- Relationship identification
- Diagram generation
- Hierarchical organization of specifications

## Dataset & Evaluation

- 2–3 sample specifications for development
- 2–3 unseen specifications for evaluation

## Success Criteria

- Accuracy and completeness of extracted data
- Readability and organization of Markdown output
- Correctness of generated visualizations
- Robustness across varying document styles

## Repository Structure

```
.
├── Problem Statement/     # Original challenge problem statement (PDF)
└── Parsing Document/      # Sample hardware specification(s) used for parsing
```
