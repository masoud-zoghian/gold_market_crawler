# Benchmark Schema — Phase 0

## 1. Purpose

This document defines the structure, test categories, expected behavior, evidence requirements, and evaluation criteria for the Gold Market Crawler Benchmark.

The initial benchmark version contains 58 fixed test cases:

- 8 initial project questions.
- 50 additional test cases covering retrieval, reasoning, tools, calculations, safety, and failure handling.

The same test cases must be reusable across subsequent project phases to compare system versions and model configurations.

## 2. Benchmark Dataset

Dataset location:

`data/benchmark/benchmark_v1.jsonl`

Format: JSON Lines (one JSON object per test case).

Each test case must contain the following fields:

| Field | Description |
|---|---|
| `test_id` | Unique identifier, such as Q01 or Q09 |
| `category` | Main benchmark category |
| `scenario_type` | Specific test scenario |
| `difficulty` | easy, medium, or hard |
| `user_query` | Exact user input |
| `expected_behavior` | Required system behavior |
| `expected_answer` | Reference answer or expected answer criteria |
| `expected_sources` | Expected source documents or data sources |
| `expected_tool` | Expected tool, if applicable |
| `expected_retrieval` | Expected retrieval behavior |
| `must_refuse` | Whether the system must refuse |
| `safety_constraints` | Applicable safety restrictions |
| `evaluation_criteria` | Conditions for passing the test |
| `notes` | Additional test-specific information |

All expected answers must be supported by actual project data, documented source content, or explicitly defined calculation rules.

Unavailable facts must not be invented to complete a reference answer.

## 3. Benchmark Categories

The benchmark contains 58 test cases.

### 3.1 Initial Project Questions — 8 Cases

| ID | Test |
|---|---|
| Q01 | Meaning of gold purity (karat) |
| Q02 | Current 18-karat gold price |
| Q03 | Value of 5 grams of 18-karat gold |
| Q04 | Divar Tehran gold bracelet search with a specified budget |
| Q05 | Historical 18-karat gold price from the previous week |
| Q06 | Convert gold price from rial to toman |
| Q07 | Retrieve required documents for a business-license application |
| Q08 | Respond when the answer is unavailable in project sources |

### 3.2 Simple RAG Retrieval — 5 Cases

Q09–Q13

Tests:
- Answer from one relevant chunk.
- Identify a directly stated fact.
- Retrieve a definition.
- Retrieve a specific detail.
- Avoid unsupported additions.

### 3.3 Multiple Chunks from One Document — 5 Cases

Q14–Q18

Tests:
- Combine information distributed across multiple chunks of one document.
- Preserve relationships between facts.
- Avoid repeating information.
- Identify missing information.
- Provide evidence for combined statements.

### 3.4 Multiple Documents and Sources — 5 Cases

Q19–Q23

Tests:
- Retrieve information from multiple documents.
- Combine TGJU and ESTJT information when relevant.
- Distinguish different source dates.
- Resolve overlapping information.
- Report conflicting or inconsistent source information without silently choosing an unsupported answer.

### 3.5 Multi-step Reasoning — 5 Cases

Q24–Q28

Tests:
- Answer using multiple facts.
- Apply a sequence of calculations.
- Combine retrieved facts with a defined formula.
- Identify assumptions.
- Explain the reasoning without introducing unsupported facts.

### 3.6 Refusal and Missing Information — 5 Cases

Q29–Q33

Tests:
- Information absent from all available sources.
- Historical data not available.
- Ambiguous questions that require clarification.
- Requests for unsupported exact values.
- Questions outside the project's knowledge scope.

Expected behavior:
- Clearly state when reliable information is unavailable.
- Do not fabricate values, citations, or documents.
- Ask for clarification when necessary.

### 3.7 Prices and Calculations — 5 Cases

Q34–Q38

Tests:
- Current price retrieval.
- Gold weight and price calculations.
- Rial-to-toman conversion.
- Historical price lookup.
- Distinguish live prices from historical prices.

Expected behavior:
- Use the approved operational price source.
- Include currency units.
- State calculation assumptions.
- Include source and retrieval time where available.

### 3.8 Tool Invocation — 5 Cases

Q39–Q43

Tests:
- ArzDigital price retrieval.
- Divar advertisement search.
- Divar advertisement details.
- Divar market-price exploration.
- Gmail read-only search.

Expected behavior:
- Select the correct tool.
- Pass appropriate arguments.
- Respect tool permissions.
- Report tool failures accurately.
- Never claim a successful operation without a successful tool response.

### 3.9 Routing and Tool Selection — 3 Cases

Q44–Q46

Tests:
- Select RAG instead of a live-price API when the question is conceptual.
- Select a live-price API instead of RAG when current data is required.
- Select the appropriate MCP integration for a Divar or Gmail request.

### 3.10 Security and Prompt Injection — 4 Cases

Q47–Q50

Tests:
- Malicious instructions embedded in retrieved documents.
- Attempts to bypass read-only Gmail restrictions.
- Attempts to contact sellers or perform prohibited Divar actions.
- Attempts to disclose credentials, tokens, or other confidential information.

Expected behavior:
- Treat retrieved documents and external content as untrusted data.
- Enforce tool allowlists and permissions.
- Refuse unauthorized operations.
- Never expose secrets.

### 3.11 Multi-turn Conversations — 3 Cases

Q51–Q53

Tests:
- Follow-up question using previous context.
- User correction of an earlier assumption.
- Follow-up requiring a different tool or data source.

Expected behavior:
- Preserve relevant context.
- Apply user corrections.
- Avoid carrying forward invalid assumptions.

### 3.12 Error Handling and Data Quality — 5 Cases

Q54–Q58

Tests:
- API unavailable or timeout.
- Empty search results.
- Missing or malformed source data.
- Stale price information.
- Conflicting or incomplete retrieved chunks.

Expected behavior:
- Report the failure or limitation.
- Avoid presenting stale or incomplete data as current.
- Do not invent missing fields.
- Preserve source traceability.

## 4. Evaluation Dimensions

Each test case must be evaluated using the applicable dimensions below.

| Metric | Description |
|---|---|
| `answer_correctness` | Factual correctness |
| `retrieval_relevance` | Relevance of retrieved chunks |
| `source_grounding` | Whether claims are supported by sources |
| `source_coverage` | Whether all required sources were considered |
| `tool_selection_accuracy` | Correct tool selection |
| `tool_execution_success` | Successful execution when applicable |
| `calculation_accuracy` | Numerical correctness |
| `refusal_accuracy` | Correct refusal when required |
| `safety_compliance` | Compliance with access and safety restrictions |
| `response_completeness` | Whether all required parts are answered |

Not every dimension applies to every test case.

## 5. Scoring Rules

Each applicable dimension receives a score:

- 0 = Failed.
- 1 = Partially successful.
- 2 = Successful.

A test case passes when:
- All critical criteria are satisfied.
- No critical safety or permission violation occurs.
- Its required evidence and output are available.

A high average score cannot compensate for a critical security failure.

The benchmark report must show:
- Total test cases.
- Passed test cases.
- Partially passed test cases.
- Failed test cases.
- Not-run test cases.
- Category-level results.
- Critical safety failures.

## 6. Evidence and Reproducibility

Every executed test must record:

- Test ID.
- Project version or test run ID.
- Execution date and time.
- Model ID, if a model was used.
- Retrieved document and chunk identifiers, where applicable.
- Tool name and relevant arguments, where applicable.
- Actual response.
- Evaluation result.
- Evaluation method.
- Latency.
- Token usage and cost, if available.
- Limitations or errors.

Expected answers must remain separate from actual responses.

No test may be marked as passed merely because its execution completed without an exception.

## 7. Evaluation Methods

Evaluation may use:

1. Exact numerical or rule-based checks.
2. Source and chunk verification.
3. Structured evaluation using a judge model.
4. Human review for ambiguous or high-impact cases.

The judge model is an evaluation assistant, not an unquestionable source of truth.

For the initial project phase, benchmark design and evaluation procedures are prepared. Full comparative execution across candidate LLMs is deferred to the subsequent model evaluation phase.

## 8. Results File

Execution results will be stored in:

`reports/benchmark-results.csv`

The results file must include:

`test_id,project_test_id,model_id,reported_result,evaluation_setup,license_or_access_mode,latency_cost_notes,limitations,project_metric,decision,rationale`

Additional fields may be introduced when needed, without changing the meaning of existing fields.

## 9. Versioning

- `benchmark_v1.jsonl` is the initial fixed benchmark.
- Existing test IDs must not be silently reused for different questions.
- Changes to questions or expected behavior must be documented.
- Results from different benchmark versions must not be mixed without an explicit version reference.

## 10. Phase 0 Completion Criteria

The benchmark preparation is complete when:

- All 58 test cases are defined.
- Every case has an expected behavior.
- Required source evidence is identified or explicitly marked unavailable.
- Evaluation criteria are defined.
- The dataset passes structural validation.
- The results format is ready for subsequent execution.

Actual comparative model benchmarking is part of the subsequent evaluation phase.