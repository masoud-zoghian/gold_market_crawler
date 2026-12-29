# Phase 1 - Router Design and Evaluation

**Generated:** 2026-12-22T21:23:12.655888+00:00

## 1. Objective

Design and evaluate a routing layer for classifying Persian user requests before ingestion and execution.

## 2. Dataset

- Total records: 100
- Dataset: `routing_dataset_v1.json`
- Evaluation uses the same dataset for all four methods.

## 3. Evaluated Methods

| Router | Method | Accuracy | Macro-F1 |
|---|---|---:|---:|
| Jev Router | LLM | 0.8 | 0.7746 |
| GPT-6-Luna Router | LLM | 0.76 | 0.6953 |
| Rule-based Router | Rule-based | 0.66 | 0.6984 |
| Hybrid Router | Hybrid | 0.91 | 0.9132 |

## 4. Selected Router

**Hybrid Router** is selected as the current preferred approach based on the benchmark results.

It combines Jev, GPT-6-Luna and Rule-based signals using a three-signal decision policy with guardrails.

## 5. Hybrid Performance

| Metric | Value |
|---|---:|
| Accuracy | 0.91 |
| Macro Precision | 0.9027 |
| Macro Recall | 0.9323 |
| Macro-F1 | 0.9132 |
| Correct predictions | 91 |
| Incorrect predictions | 9 |
| Ambiguity Precision | 0.7778 |
| Ambiguity Recall | 0.9333 |
| Ambiguity F1 | 0.8485 |
| Average Latency (seconds) | 2.7321 |
| Median Latency (seconds) | 2.4766 |
| P95 Latency (seconds) | 4.1801 |
| Total Tokens | 94439 |
| ECE | 0.1063 |
| Total Errors | 9 |

## 6. Error Distribution

| Error Type | Count |
|---|---:|
| ROUTE_CONFUSION | 3 |
| MULTI_ROUTE_FAILURE | 5 |
| CLARIFICATION_FAILURE | 1 |

## 7. Evaluation Limitations

- The dataset contains 100 Persian routing examples.
- Hybrid uses offline recombination of previously collected Jev and GPT-6-Luna results with Rule-based signals.
- Hybrid latency is estimated from previous runs and is not a direct measurement of actual parallel execution.
- Hybrid token usage is the combined usage of both LLMs.
- Confidence values from different models are not necessarily statistically equivalent; ECE is indicative.
- Hybrid decision rules were developed with reference to patterns in this dataset. Independent evaluation is needed to establish generalization.

## 8. Scope Boundary

This phase covers router design, benchmarking, comparison, error analysis and documentation.

Connecting the selected Router to the Python Orchestrator is not included in this phase and is deferred to the appropriate integration phase.

## 9. Final Decision

**Phase 1 evaluation is complete.**

Hybrid is selected as the current preferred Router based on the available benchmark evidence.

No claim is made that the router has already been integrated into the runtime execution pipeline.
