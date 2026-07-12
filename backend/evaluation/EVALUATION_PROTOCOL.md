# HSIE Evaluation Protocol (v2)

This protocol defines how the project is evaluated against the challenge success criteria:

- Accuracy and completeness of extracted data
- Readability and organization of Markdown output
- Correctness of generated visualizations
- Robustness across varying document styles

## Inputs and Splits

The evaluation file `golden_set.json` supports split-aware evaluation:

- `split: "dev"` for development calibration samples
- `split: "unseen"` for blind-style evaluation samples

Each document can define:

- Count-based minimums (`min_register_entries`, `min_signal_entries`, `min_entities`, `min_relationships`)
- Optional ground truth labels for precision/recall/F1:
  - `register_names`
  - `signal_names`
  - `entity_canonical_names`
  - `relationships` (`source`, `target`, `relation_type`)

## Dataset Governance

The evaluator enforces split/format governance checks:

- `require_split_balance` (default true)
- `min_docs_per_split`
- `min_formats_per_split`

Governance status is returned as `dataset_coverage` in the evaluation report and
is part of the overall pass/fail decision.

## Scoring Dimensions

Per document, the evaluator computes four normalized scores in [0, 1]:

1. `accuracy`
- Uses extraction F1 when ground truth labels are provided.
- Falls back to count-based completeness when ground truth is not provided.
- Ground-truth mode reports both `macro_f1` and `micro` precision/recall/F1.

2. `readability`
- Quantitative Markdown quality based on:
  - section coverage for expected report headings
  - heading order consistency
  - average line length and long-line penalty
  - bullet/list density

3. `visualization`
- Semantic Mermaid validation across:
  - knowledge graph node/edge consistency vs extracted entities/relationships
  - dependency graph consistency vs extracted register/signal entries
  - architecture coverage vs extracted structure hierarchy
  - data-flow canonical edge correctness

4. `robustness`
- Operational reliability indicators:
  - validation report pass/fail
  - non-empty required artifacts
  - schema contract presence
  - parser warning penalties

Overall per-document score is the arithmetic mean:

`overall = (accuracy + readability + visualization + robustness) / 4`

## Thresholds and Pass/Fail

Thresholds are configured in `golden_set.json` under `protocol.thresholds`:

- `accuracy_min`
- `readability_min`
- `visualization_min`
- `robustness_min`
- `overall_min`

A document passes only if all criterion thresholds and overall threshold are met.

## Reporting

The evaluator returns:

- Per-document scorecards (`scorecards`)
- Split summaries (`split_summary`) for `dev`, `unseen`, and `unassigned`
- Overall summary (`overall_summary`)
- Legacy-compatible fields (`overall_score`, `documents`, `evaluated_documents`)

This enables side-by-side monitoring of development calibration quality versus unseen generalization quality.
