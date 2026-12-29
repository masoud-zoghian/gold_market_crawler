# JEV Router Design

**Project:** Gold Market Crawler  
**Phase:** Phase 1 – Router Design and Evaluation  
**Version:** 0.1  
**Status:** Approved for Implementation Design

## 1. Purpose

The purpose of the Jev Router is to classify incoming user requests and select the appropriate processing route before the Ingestion and response-generation stages.

Jev acts as a Decision Model. It does not execute tools, retrieve documents, calculate prices, or generate final user responses.

The Python application is responsible for validating and executing the selected route.

## 2. Available Routes

The router supports eight routes.

| Route | Description |
|---|---|
| `RAG` | Requests requiring information retrieval from the Knowledge Base |
| `RATE_API` | Requests requiring current market prices or exchange rates |
| `DETERMINISTIC_CALCULATION` | Requests that can be solved using explicit deterministic formulas |
| `DIVAR_SEARCH` | Explicit requests to search Divar advertisements |
| `CLARIFICATION` | Requests missing essential information from the user |
| `OUT_OF_SCOPE` | Requests outside the supported capabilities of the application |
| `INSUFFICIENT_EVIDENCE` | Relevant requests for which sufficient reliable evidence is unavailable |
| `MULTI_ROUTE` | Requests requiring multiple processing routes |

## 3. Route Definitions and Examples

### 3.1. RAG

Used for questions that can be answered using the project's Knowledge Base.

Example:

- مظنه طلا چیست؟
- تفاوت طلای ۱۸ و ۲۴ عیار چیست؟

### 3.2. RATE_API

Used when the user requests current prices or exchange rates.

Example:

- قیمت امروز طلای ۱۸ عیار چقدر است؟
- نرخ فعلی دلار چیست؟

The operational price source must be the configured ArzDigital integration.

### 3.3. DETERMINISTIC_CALCULATION

Used for calculations with known inputs and explicit formulas.

Example:

- قیمت ۵ گرم طلا با قیمت هر گرم مشخص چقدر می‌شود؟

If a required input is missing, the request must be routed to CLARIFICATION.

### 3.4. DIVAR_SEARCH

Used when the user explicitly requests advertisement search on Divar.

Example:

- آگهی‌های فروش طلای دست‌دوم را پیدا کن.

A Divar advertisement price must not be treated as an official market rate or an official valuation.

### 3.5. CLARIFICATION

Used when essential information is missing and cannot safely be inferred.

Example:

- قیمت این قطعه طلا را حساب کن.

If weight, purity, or another required input is missing, the system must ask the user for the missing information.

### 3.6. OUT_OF_SCOPE

Used for requests unrelated to the supported application capabilities.

Example:

- وضعیت آب‌وهوای تهران چطور است؟

### 3.7. INSUFFICIENT_EVIDENCE

Used when the request is within the project's domain but the available sources do not provide sufficient reliable evidence.

Example:

- اطلاعات مستندی درباره یک موضوع تخصصی درخواست شده، اما در منابع موجود مدرکی برای پاسخ وجود ندارد.

This route must not be confused with CLARIFICATION.

### 3.8. MULTI_ROUTE

Used when a request requires two or more processing routes.

Example:

- قیمت امروز طلای ۱۸ عیار را بگیر و قیمت ۵ گرم را محاسبه کن.

Expected processing sequence:

1. RATE_API
2. DETERMINISTIC_CALCULATION

Jev identifies the need for multiple routes. Python Orchestrator determines and executes the actual sequence.

## 4. Routing Decision Rules

The following rules define the intended routing behavior:

1. Explicit Divar search requests should use DIVAR_SEARCH.
2. Requests requiring current market data should use RATE_API.
3. Requests requiring multiple processing routes should use MULTI_ROUTE.
4. Deterministic calculations should use DETERMINISTIC_CALCULATION when all required inputs are available.
5. Knowledge Base questions should use RAG.
6. Requests missing essential user inputs should use CLARIFICATION.
7. Unsupported requests should use OUT_OF_SCOPE.
8. Relevant requests without sufficient reliable evidence should use INSUFFICIENT_EVIDENCE.

These rules are the reference policy for creating the labeled evaluation dataset.

## 5. Multi-Route Processing

MULTI_ROUTE does not execute operations itself.

It delegates route planning to the Python Orchestrator.

The Orchestrator must:

- Identify the required sub-tasks.
- Determine their dependencies.
- Execute routes in the correct order.
- Validate intermediate results.
- Prevent execution when required inputs or evidence are missing.

A multi-route request must not be treated as a single unrestricted tool call.

## 6. Jev Output Contract

Jev must select one route from the eight available route labels.

The application normalizes the result into an internal structure:

```json
{
  "route": "RATE_API",
  "confidence": null,
  "probabilities": null,
  "requires_clarification": false,
  "fallback_required": false
}
```

The fields are defined as follows:

- `route`: selected route label.
- `confidence`: raw confidence value returned by the model, if available.
- `probabilities`: route probability distribution, if available.
- `requires_clarification`: application-generated flag.
- `fallback_required`: application-generated flag.

The example is a schema illustration, not an actual model response.

The application must not assume that every Jev response contains identical fields. It must follow the actual API response schema.

## 7. Fallback Strategy

An LLM Router is used as a fallback when:

- Jev returns an invalid or unusable response.
- The decision is ambiguous.
- The decision falls below the confidence threshold established through evaluation.
- The request contains complex intent that Jev cannot classify reliably.

The fallback LLM must use the same eight route definitions and routing policy.

The LLM Router is also a decision component, not an execution component.

If both routers fail to produce a reliable decision, the system must use a safe fallback rather than execute an uncertain route.

## 8. Confidence and Evaluation Policy

Confidence thresholds must not be selected arbitrarily.

They will be established using the labeled Persian evaluation dataset.

Evaluation metrics:

- Accuracy
- Macro-F1
- Confusion Matrix
- Per-route Precision and Recall
- Latency
- API cost
- Fallback frequency

Raw confidence must not be interpreted as a calibrated probability until calibration has been evaluated.

## 9. Security and Execution Boundaries

Jev cannot directly execute external tools.

All route execution must pass through Python.

The application must independently validate:

- Selected route
- Required parameters
- User authorization
- Tool permissions
- Data availability
- API response validity

A routing decision alone does not authorize an external action.

## 10. Evaluation Scope

The Jev Router will be compared against:

1. LLM Router
2. Rule-based Router

All three approaches must be evaluated on the same labeled Persian test dataset.

The final model-selection decision must be based on measured results rather than general benchmark claims.

## 11. Phase 1 Deliverables

- `docs/JEV_ROUTER_DESIGN.md`
- `docs/MODEL_SELECTION.md`
- `reports/phase-1.md`
- `reports/phase-1-metrics.csv`
- `reports/phase-1-routes.csv`
- `reports/model-benchmark-evidence.csv`

## 12. Completion Criteria

Phase 1 is complete when:

1. The routing contract is implemented and tested.
2. Jev, LLM, and Rule-based routers have been evaluated.
3. Metrics and evidence are recorded.
4. The final router selection is justified.
5. Routing limitations and fallback behavior are documented.

Only after these criteria are satisfied should the project proceed to the next stage.