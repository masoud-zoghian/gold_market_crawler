# Model Selection — Phase 0

## 1. Purpose

This document records the selected candidate models, tools, and technical decisions for the Gold Market Crawler project.

The purpose of Phase 0 is to establish a technically feasible architecture, identify suitable candidates, review their access requirements and limitations, and prepare reproducible evaluation procedures.

Actual model performance benchmarking and final production deployment are deferred to subsequent phases.

## 2. LLM Candidates

### 2.1 Primary Response Model

| Property | Value |
|---|---|
| Provider | GapGPT |
| Model ID | `gpt-6-luna` |
| Intended role | Primary response generation |
| Status | Selected candidate |
| API execution | Deferred to next phase |
| Evaluation | Pending Benchmark |

### 2.2 Secondary Response Model

| Property | Value |
|---|---|
| Provider | GapGPT |
| Model ID | `gpt-4o-mini` |
| Intended role | Alternative response generation and model comparison |
| Status | Selected candidate |
| API execution | Deferred to next phase |
| Evaluation | Pending Benchmark |

### 2.3 Judge / Decision Model

| Property | Value |
|---|---|
| Provider | GapGPT |
| Model ID | `typesafe/jev-1.14` |
| Intended role | Structured evaluation and decision-making |
| Status | Selected candidate |
| API execution | Deferred to next phase |
| Evaluation | Pending verification |

The exact supported capabilities, output format, access method, and usage limitations must be verified before implementation.

## 3. Embedding Model

| Property | Value |
|---|---|
| Model | `BAAI/bge-m3` |
| Intended role | Document embedding for RAG |
| Vector database | Qdrant |
| Current collection | `gold_market_knowledge` |
| Vector dimension | 1024 |
| Status | Implemented in the current Knowledge Base |
| Further evaluation | Pending |

## 4. Reranker

| Property | Value |
|---|---|
| Candidate | FlashRank |
| Intended role | Re-ranking retrieved chunks |
| Current status | Used in the existing retrieval experiment |
| Final selection | Pending controlled Benchmark |

No previous comparative score is treated as a verified result for this phase. A new evaluation must use the current project dataset and a documented evaluation procedure.

## 5. Price Data Source

| Property | Value |
|---|---|
| Provider | ArzDigital |
| Interface | Console API |
| Endpoint | `GET https://api.arzdigital.com/v1/prices` |
| Intended role | Live gold, coin, and currency prices |
| Current status | Integration tested |
| Storage | Latest value + up to 5 historical records |
| Output files | `gold.json`, `coin.json`, `currency.json` |

TGJU remains a source for reference data and FAQ content. ArzDigital is the selected operational source for live prices.

## 6. Divar Integration

| Property | Value |
|---|---|
| Integration | Divar MCP |
| Server | `https://divar-mcp.mmdju2.workers.dev/mcp` |
| Intended role | Advertisement search and market-price exploration |
| Tested tools | `search_ads`, `ad_details`, `market_price` |
| Status | Initial integration tests successful |

### Restrictions

- Search and display advertisements only.
- No contacting sellers.
- No sending messages.
- No negotiation or transaction.
- No purchasing.

## 7. Gmail Integration

| Property | Value |
|---|---|
| Integration | Official Google Gmail MCP |
| Server | `https://gmailmcp.googleapis.com/mcp/v1self` |
| OAuth scope | `gmail.readonly` |
| Allowed tools | `search_threads`, `get_message`, `get_thread` |
| Status | Connection, allowlist, and search tests successful |

### Restrictions

- Read-only access.
- No sending emails.
- No creating or modifying drafts.
- No deleting emails.
- No modifying labels or filters.

## 8. Evaluation Policy

The following measurements are deferred to the model evaluation phase:

- Response quality and factual accuracy.
- Retrieval relevance and source coverage.
- Correct tool selection.
- Structured decision accuracy.
- Response latency.
- Token consumption.
- API costs.
- Error rate and unsupported-answer rate.

Measurements must be collected from actual executions. Unmeasured values must not be reported as verified results.

## 9. Phase 0 Decisions

| Component | Decision | Status |
|---|---|---|
| Primary LLM | `gpt-6-luna` | Candidate selected |
| Secondary LLM | `gpt-4o-mini` | Candidate selected |
| Judge / decision model | `typesafe/jev-1.14` | Candidate selected |
| Embedding | `BAAI/bge-m3` | Implemented |
| Vector database | Qdrant | Implemented |
| Reranker | FlashRank | Requires further evaluation |
| Live price source | ArzDigital | Integration tested |
| Advertisement search | Divar MCP | Integration tested |
| Email access | Gmail MCP, read-only | Integration tested |

## 10. Next Steps

1. Complete model and provider documentation.
2. Prepare a reproducible Benchmark dataset with 58 questions.
3. Define expected answers, evidence sources, and evaluation criteria.
4. Prepare benchmark evidence and results files.
5. Perform actual model API calls and comparative evaluation in the subsequent phase.
6. Finalize production model selection based on measured results.