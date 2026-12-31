# Phase 6 — Technical Documentation

## 1. Overview

Phase 6 implements an API layer for the Gold Market Crawler project. It exposes selected application capabilities through HTTP endpoints and connects them to the existing Phase 5 Orchestrator.

The implementation introduces three main technical components:

- FastAPI application for HTTP access and request handling.
- In-memory cache management for reducing repeated execution time.
- Persistent execution logging for recording API activity and outcomes.

The main objectives are:

1. Expose existing application tools through a structured HTTP API.
2. Integrate API requests with the existing Orchestrator.
3. Reduce repeated execution time through caching.
4. Record execution metadata and outcomes.
5. Provide internal health monitoring.
6. Handle invalid requests and unexpected internal errors safely.

Phase 6 was implemented in a separate root-level directory to keep its code independent of previous project phases.

---

## 2. Project Structure

The Phase 6 implementation follows this structure:

```text
gold_market_crawler/
│
├── phase-6/
│   ├── api/
│   │   └── main.py
│   │
│   └── cache/
│       ├── cache_manager.py
│       └── execution_logger.py
│
├── docs-phase-6/
│   ├── phase-6-technical-documentation.md
│   ├── phase-6-test-results.md
│   ├── phase-6-final-report.md
│   ├── CACHE_POLICY.md
│   ├── API_EXAMPLES.md
│   └── openapi.json
│
└── reports-phase-6/
    ├── phase-6-execution-results.json
    ├── phase-6.md
    └── phase-6-metrics.csv
```

### 2.1 Main Components

| Component | File | Responsibility |
|---|---|---|
| API application | `phase-6/api/main.py` | HTTP endpoints, request validation, API execution flow |
| Cache manager | `phase-6/cache/cache_manager.py` | Cache storage, expiration, key generation, eviction |
| Execution logger | `phase-6/cache/execution_logger.py` | Persistent execution history and sensitive-data sanitization |
| Orchestrator | Existing Phase 5 component | Dispatching requests to supported tools |

The Phase 6 API reuses the existing Orchestrator rather than independently implementing the underlying business tools.

---

## 3. System Architecture

### 3.1 Architecture Overview

The API acts as an access and execution layer between external clients and the existing application components.

The main components are:

1. **Client:** Sends an HTTP request to the API.
2. **FastAPI:** Receives the request and validates its input.
3. **Endpoint handler:** Prepares the corresponding tool execution request.
4. **Cache Manager:** Checks whether a valid cached response exists when caching is applicable.
5. **Orchestrator:** Executes the requested tool when a cached response is unavailable.
6. **Execution Logger:** Records the execution outcome.
7. **Client:** Receives the API response.

### 3.2 General Execution Flow

The general tool execution flow is:

1. Receive an HTTP request.
2. Validate the request using the relevant request model.
3. Identify the requested tool and effective parameters.
4. Generate a cache key when the tool has an applicable cache policy.
5. Check for an existing valid cache entry.
6. Return the cached response when available.
7. Otherwise, dispatch the request through the Orchestrator.
8. Cache eligible successful responses.
9. Record execution information.
10. Return the response to the client.

The specialized endpoints use the same general execution infrastructure while preparing tool-specific parameters.

### 3.3 Orchestrator Integration

The API is connected to the existing Phase 5 Orchestrator.

The Orchestrator remains responsible for dispatching supported tool requests to their corresponding integrations.

The Phase 6 API does not independently replace the existing tool implementations.

The general execution endpoint provides a common interface, while specialized endpoints provide more convenient request structures for selected operations.

---

## 4. API Endpoints

The Phase 6 application exposes the following endpoints.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Returns basic service information. |
| GET | `/health` | Checks the availability of core internal components. |
| GET | `/api/v1/cache/stats` | Returns cache statistics and configured policies. |
| DELETE | `/api/v1/cache` | Clears the in-memory cache. |
| POST | `/api/v1/tools/execute` | Executes a supported tool through the Orchestrator. |
| POST | `/api/v1/quote` | Retrieves available rate information through the ArzDigital integration. |
| POST | `/api/v1/calculate` | Executes a supported financial calculation. |
| POST | `/api/v1/divar/search` | Searches Divar advertisements. |
| POST | `/api/v1/email-draft` | Creates a Gmail draft subject to explicit confirmation. |

### 4.1 Root Endpoint

**Method:** `GET`

**Path:** `/`

Purpose:

- Provides basic service information.
- Acts as a simple entry point for checking API accessibility.

### 4.2 Health Endpoint

**Method:** `GET`

**Path:** `/health`

Purpose:

- Checks the availability of core internal application components.
- Returns an overall service status.
- Includes individual component check results and a timestamp.

The endpoint checks the availability of the following methods:

| Component | Method |
|---|---|
| Orchestrator | `dispatch` |
| CacheManager | `get` |
| ExecutionLogger | `record` |

These checks do not establish connectivity with external providers.

### 4.3 General Tool Execution Endpoint

**Method:** `POST`

**Path:** `/api/v1/tools/execute`

Purpose:

Executes a supported tool through the existing Orchestrator.

#### ToolRequest Schema

| Field | Type | Required | Description |
|---|---|---|---|
| `tool` | string | Yes | Tool identifier; minimum length is one character. |
| `params` | object | No | Tool-specific parameters; defaults to an empty object. |
| `confirmed` | boolean | No | Explicit confirmation flag; defaults to false. |
| `request_id` | string or null | No | Optional request identifier. |

Example:

```json
{
  "tool": "financial.calculate",
  "params": {
    "operation": "convert_mass",
    "arguments": {
      "value": 1,
      "from_unit": "kg",
      "to_unit": "g"
    }
  },
  "confirmed": false,
  "request_id": "example-001"
}
```

The actual tool identifier and parameters must correspond to a supported Orchestrator operation.

### 4.4 Quote Endpoint

**Method:** `POST`

**Path:** `/api/v1/quote`

Purpose:

Retrieves available rate records through the ArzDigital integration.

#### QuoteRequest Schema

| Field | Type | Required | Description |
|---|---|---|---|
| `group` | string or null | No | Optional rate group filter. |
| `request_id` | string or null | No | Optional request identifier. |

Example:

```json
{
  "group": null,
  "request_id": "quote-example-001"
}
```

The endpoint uses the `arzdigital.get_cached_rates` operation.

The returned records may contain underlying update timestamps older than the API request time. The response timestamp should not be interpreted as proof that every individual rate was freshly updated.

### 4.5 Calculate Endpoint

**Method:** `POST`

**Path:** `/api/v1/calculate`

Purpose:

Provides a dedicated API interface for supported financial calculations.

#### CalculateRequest Schema

| Field | Type | Required | Description |
|---|---|---|---|
| `operation` | string | Yes | Financial operation identifier; minimum length is one character. |
| `arguments` | object | No | Operation-specific arguments; defaults to an empty object. |
| `request_id` | string or null | No | Optional request identifier. |

Example:

```json
{
  "operation": "convert_mass",
  "arguments": {
    "value": 1,
    "from_unit": "kg",
    "to_unit": "g"
  },
  "request_id": "calculate-example-001"
}
```

The endpoint forwards the requested operation through the financial tool execution flow.

### 4.6 Divar Search Endpoint

**Method:** `POST`

**Path:** `/api/v1/divar/search`

Purpose:

Provides a dedicated HTTP interface for searching Divar advertisements.

#### DivarSearchRequest Schema

| Field | Type | Required | Description |
|---|---|---|---|
| `query` | string | Yes | Search query; minimum length is one character. |
| `max_results` | integer or null | No | Maximum number of results; if provided, must be at least one. |
| `request_id` | string or null | No | Optional request identifier. |

Example:

```json
{
  "query": "طلای آبشده",
  "max_results": 3,
  "request_id": "divar-example-001"
}
```

The endpoint uses the existing Divar search integration through the Orchestrator.

Returned advertisement information represents source-provided listing data and is not automatically verified as a market price.

### 4.7 Gmail Draft Endpoint

**Method:** `POST`

**Path:** `/api/v1/email-draft`

Purpose:

Creates a Gmail draft through the existing Gmail integration.

#### EmailDraftRequest Schema

| Field | Type | Required | Description |
|---|---|---|---|
| `payload` | object | Yes | Draft content and recipient information. |
| `confirmed` | boolean | No | Explicit confirmation flag; defaults to false. |
| `request_id` | string or null | No | Optional request identifier. |

Example:

```json
{
  "payload": {
    "to": ["test@example.com"],
    "subject": "Phase 6 API Test",
    "body": "Testing Gmail draft creation."
  },
  "confirmed": true,
  "request_id": "email-example-001"
}
```

Important behavior:

- A request without confirmation does not create a draft.
- The recipient field must follow the Gmail adapter's expected format.
- A valid confirmed request can create a Gmail draft.
- Draft creation does not send the email.

The endpoint uses the `gmail.create_draft` operation.

---

## 5. Cache Management

The cache is implemented in:

`phase-6/cache/cache_manager.py`

The implementation uses an OrderedDict-based structure.

### 5.1 Main Characteristics

| Feature | Implementation |
|---|---|
| Storage | In-memory |
| Expiration | Time-to-live (TTL) |
| Eviction | Least Recently Used (LRU) |
| Thread safety | `RLock` |
| Value protection | Deep copy |
| Cache key | SHA-256 |
| Maximum capacity | 1,000 entries |
| Successful response handling | Eligible successful responses are cached |

### 5.2 TTL Policies

The configured policies are:

| Tool | TTL |
|---|---:|
| `arzdigital.get_cached_rates` | 900 seconds (15 minutes) |
| `divar.search_ads` | 21,600 seconds (6 hours) |
| `financial.calculate` | 21,600 seconds (6 hours) |
| `rag.query` | 86,400 seconds (24 hours) |
| `gmail.create_draft` | No cache |
| `arzdigital.refresh_rates` | No cache |

The `rag.query` TTL is a configured policy only. An active RAG dispatch route is not integrated into the Phase 6 runtime.

Gmail draft creation and ArzDigital rate refresh operations bypass caching.

### 5.3 Cache Key Generation

The cache key is generated from the tool identifier and its effective parameters.

The parameters are serialized in a deterministic form before hashing.

This means that requests with different effective parameters use different cache keys.

The request identifier is not used as a cache-key parameter.

### 5.4 Cache Expiration

Each cache entry is associated with its expiration time.

Expired entries are removed during cache access and cleanup operations.

The cache uses a monotonic time source for expiration calculations.

### 5.5 LRU Eviction

The cache has a maximum capacity of 1,000 entries.

When the configured capacity is exceeded, the least recently used entry is evicted to make room for a new entry.

### 5.6 Cache Persistence

The cache is held in application memory.

Cache entries are not persisted to disk and are lost when the API process restarts.

The persistent execution history is maintained separately by the execution logger.

### 5.7 Cache Management Endpoints

The API provides two cache-management endpoints:

- `GET /api/v1/cache/stats`: Returns cache statistics and configured policies.
- `DELETE /api/v1/cache`: Clears the in-memory cache.

These endpoints provide operational access to the cache manager.

---

## 6. Execution Logging

The execution logger is implemented in:

`phase-6/cache/execution_logger.py`

Execution history is stored in:

`reports-phase-6/phase-6-execution-results.json`

### 6.1 Recorded Information

The logger records execution information such as:

- Request identifier.
- Timestamp.
- API endpoint.
- Tool identifier.
- Execution status.
- Execution duration.
- Cache hit or miss.
- Result or error information.

### 6.2 Data Sanitization

Sensitive fields are sanitized before being written to the execution history.

The logger includes handling for structured values such as dictionaries, lists, enums, decimals, and model objects.

### 6.3 Persistence

Execution records are stored in JSON format.

The execution history is persistent and independent of the in-memory cache.

The historical log may contain records from development, debugging, and testing stages. Its aggregate counts should not automatically be interpreted as final-version test metrics.

---

## 7. Request Validation and Error Handling

The API uses Pydantic request models for input validation.

### 7.1 Input Validation

Invalid request data is rejected before the relevant tool execution is performed.

Examples include:

- Empty tool identifiers.
- Empty operation identifiers.
- Empty search queries.
- Invalid maximum result values.
- Invalid request field types.

### 7.2 HTTP 422 Validation Errors

When request data does not satisfy the defined schema, FastAPI returns an HTTP 422 validation response.

The response identifies the relevant validation error and its location.

### 7.3 Unknown Tool Handling

When an unsupported tool identifier is submitted, the execution flow returns a controlled tool error.

The error code observed during testing was:

`UNKNOWN_TOOL`

Error responses are not stored as successful cached responses.

### 7.4 Internal Server Errors

A generic HTTP 500 handler is implemented for unexpected internal exceptions.

Internal exception details are not exposed through the generic response.

The handler is intended to prevent internal implementation details from being disclosed to API clients.

A forced internal exception was not separately generated during the recorded Phase 6 tests.

---

## 8. API Execution and Response Metadata

The API execution flow returns structured tool responses through the existing application response structure.

Depending on the operation, response information can include:

| Field | Description |
|---|---|
| `request_id` | Request identifier. |
| `duration_ms` | Execution duration in milliseconds. |
| `cache_hit` | Indicates whether a cached response was used. |
| `response.tool` | Tool identifier. |
| `response.status` | Tool execution status. |
| `response.data` | Successful result data, when available. |
| `response.error` | Error information, when available. |
| `response.metadata` | Additional execution metadata, when available. |

The exact fields inside `data` and `metadata` depend on the executed tool.

The `duration_ms` field represents the duration recorded by the API execution flow; it should not be confused with the underlying provider's data-update timestamp.

---

## 9. Running the API

### 9.1 Start the Application

From the project root, execute:

```powershell
python -m uvicorn main:app --app-dir "phase-6\api" --host 127.0.0.1 --port 8000
```

The API listens on:

`http://127.0.0.1:8000`

### 9.2 Interactive API Documentation

Swagger UI:

`http://127.0.0.1:8000/docs`

OpenAPI JSON:

`http://127.0.0.1:8000/openapi.json`

### 9.3 Health Check

Health endpoint:

`http://127.0.0.1:8000/health`

### 9.4 API Availability

The API process must be running for the endpoints to be accessible.

The local host configuration above makes the service available through the local machine rather than exposing it to external network interfaces.

---

## 10. Implementation Status

### 10.1 Implemented Components

The following components have been implemented:

- FastAPI application.
- General tool execution endpoint.
- Specialized quote endpoint.
- Specialized financial calculation endpoint.
- Divar search endpoint.
- Gmail draft endpoint with explicit confirmation.
- Orchestrator integration.
- In-memory cache manager.
- TTL expiration policies.
- LRU capacity management.
- Parameter-sensitive cache keys.
- Persistent execution logger.
- Sensitive-field sanitization.
- Health endpoint.
- Cache statistics endpoint.
- Cache clearing endpoint.
- Request validation.
- Generic internal error handling.

### 10.2 Tested Functionality

The main execution paths were tested, including:

- API startup and root endpoint access.
- Internal health checks.
- General financial tool execution.
- Cache hit and miss behavior.
- Different-input cache separation.
- LRU eviction.
- Cache performance.
- Unknown tool handling.
- Request validation.
- Quote retrieval.
- Financial calculation.
- Divar search.
- Gmail confirmation and draft creation.
- Execution logging.

Detailed test requests, observed responses, and performance measurements are documented separately in:

`docs-phase-6/phase-6-test-results.md`

### 10.3 Implemented but Not Separately Tested

The following functionality exists in the implementation, but a separate practical test result was not recorded:

- Cache statistics endpoint.
- Cache clearing endpoint.
- Generic HTTP 500 handler under a deliberately forced internal exception.

### 10.4 Not Implemented

The following functionality is outside the implemented Phase 6 API scope:

- `/api/v1/chat`
- Active RAG query execution integrated into the Phase 6 Orchestrator dispatch flow.

The existence of knowledge-base or RAG-related assets elsewhere in the project does not mean that a runtime RAG API is available in Phase 6.

---

## 11. Technical Limitations

1. The cache is in-memory and is cleared when the API process restarts.
2. Health checks verify internal method availability, not external provider connectivity.
3. Some ArzDigital records may contain older underlying update timestamps.
4. Divar advertisement prices are source-provided listing values and are not automatically verified market prices.
5. The generic HTTP 500 handler was implemented but not separately tested using a forced internal exception.
6. Separate practical response captures for cache statistics and cache clearing were not recorded.
7. RAG cache policy configuration does not establish active RAG execution support.
8. The Chat API endpoint was not implemented.

---

## 12. Related Documentation and Artifacts

The following files provide complementary information.

| File | Purpose |
|---|---|
| `phase-6-test-results.md` | Detailed test requests, observed responses, and test outcomes. |
| `phase-6-final-report.md` | Final summary, achievements, limitations, and overall Phase 6 assessment. |
| `CACHE_POLICY.md` | Cache policy details. |
| `API_EXAMPLES.md` | Practical API request and response examples. |
| `openapi.json` | OpenAPI specification generated from the running API. |
| `phase-6-execution-results.json` | Persistent execution history. |
| `phase-6.md` | Phase 6 implementation and completion report. |
| `phase-6-metrics.csv` | Recorded performance and execution metrics. |

---

## 13. Conclusion

Phase 6 provides an HTTP API layer for selected Gold Market Crawler capabilities and integrates that layer with the existing Phase 5 Orchestrator.

The implementation combines structured API requests, tool execution, cache management, and persistent execution logging.

The main execution paths have been exercised through practical tests. Detailed evidence is maintained separately in the Phase 6 test-results document.

The remaining limitations and untested implementation areas are explicitly identified in this documentation.

**Technical documentation status: Updated.**
