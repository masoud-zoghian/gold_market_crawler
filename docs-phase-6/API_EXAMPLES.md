# Phase 6 — API Examples

This document provides practical examples for calling the Phase 6 HTTP API.

## 1. Base URL

When the API is running locally:

```text
http://127.0.0.1:8000
```

The interactive API documentation is available at:

```text
http://127.0.0.1:8000/docs
```

All POST examples use JSON request bodies.

---

## 2. Health Check

**Endpoint**

```http
GET /health
```

**PowerShell**

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -Method Get
```

**Example response**

```json
{
  "status": "healthy",
  "phase": "phase-6",
  "checks": {
    "orchestrator": true,
    "cache": true,
    "execution_logger": true
  }
}
```

The health endpoint checks the availability of internal components. It does not establish that external providers are reachable.

---

## 3. General Tool Execution

**Endpoint**

```http
POST /api/v1/tools/execute
```

This endpoint sends a tool name and its parameters to the existing Orchestrator.

**Example request**

```json
{
  "tool": "financial.convert_mass",
  "params": {
    "value": 1,
    "from_unit": "kg",
    "to_unit": "g"
  }
}
```

**PowerShell**

```powershell
$body = @{
    tool = "financial.convert_mass"
    params = @{
        value = 1
        from_unit = "kg"
        to_unit = "g"
    }
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/api/v1/tools/execute" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body
```

**Expected successful result**

The financial operation converts one kilogram to 1000 grams.

```json
{
  "response": {
    "tool": "financial.convert_mass",
    "status": "success",
    "data": {
      "result": 1000
    },
    "error": null
  }
}
```

The response above is an abbreviated illustration of the result. Actual responses may include additional metadata, such as request ID, duration, and cache status.

---

## 4. Quote API

**Endpoint**

```http
POST /api/v1/quote
```

This endpoint retrieves the available rate data through the ArzDigital integration.

**Example request**

```json
{
  "group": null,
  "request_id": "phase6-test-quote-001"
}
```

**PowerShell**

```powershell
$body = @{
    group = $null
    request_id = "phase6-test-quote-001"
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/api/v1/quote" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body
```

**Observed test result**

| Field | Result |
|---|---|
| Status | success |
| Tool | `arz_digital` |
| Returned assets | 14 |
| First request cache status | Miss |
| First request duration | 74.99 ms |

A repeated request returned a cache hit with a recorded duration of 0.55 ms.

**Important:** A successful response does not necessarily mean that every underlying rate record was freshly updated. Check the individual rate update timestamps before treating a value as current.

---

## 5. Calculate API

**Endpoint**

```http
POST /api/v1/calculate
```

This endpoint executes a supported financial calculation.

**Example request**

```json
{
  "operation": "convert_mass",
  "arguments": {
    "value": 1,
    "from_unit": "kg",
    "to_unit": "g"
  },
  "request_id": "phase6-test-calculate-001"
}
```

**PowerShell**

```powershell
$body = @{
    operation = "convert_mass"
    arguments = @{
        value = 1
        from_unit = "kg"
        to_unit = "g"
    }
    request_id = "phase6-test-calculate-001"
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/api/v1/calculate" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body
```

**Observed test result**

| Field | Result |
|---|---|
| Status | success |
| Tool | `financial.convert_mass` |
| Result | 1000 g |
| First request duration | 5.59 ms |
| First request cache status | Miss |
| Repeated request duration | 0.15 ms |
| Repeated request cache status | Hit |

---

## 6. Divar Search API

**Endpoint**

```http
POST /api/v1/divar/search
```

This endpoint searches advertisements through the Divar integration.

**Example request**

```json
{
  "query": "طلای آبشده",
  "max_results": 3,
  "request_id": "phase6-test-divar-001"
}
```

**PowerShell**

```powershell
$body = @{
    query = "طلای آبشده"
    max_results = 3
    request_id = "phase6-test-divar-001"
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/api/v1/divar/search" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body
```

**Observed test result**

| Field | Result |
|---|---|
| Status | success |
| Tool | `divar_search` |
| Source | `divar_mcp` |
| Returned items | 3 |
| Invalid items count | 0 |
| `has_next_page` | true |
| First request duration | 3184.98 ms |
| Repeated request duration | 0.17 ms |

The repeated request was served from cache.

Advertisement prices are source-provided listing values. They should not automatically be treated as verified market prices.

---

## 7. Gmail Draft API

**Endpoint**

```http
POST /api/v1/email-draft
```

This endpoint creates a Gmail draft. Explicit confirmation is required before draft creation. The endpoint does not send the email.

### 7.1 Request Without Confirmation

```json
{
  "payload": {
    "to": ["test@example.com"],
    "subject": "Phase 6 API Test",
    "body": "Testing Gmail draft confirmation through Phase 6 API."
  },
  "confirmed": false,
  "request_id": "phase6-test-email-001"
}
```

**Observed result**

```json
{
  "status": "pending_confirmation"
}
```

No draft is created at this stage.

### 7.2 Request With Confirmation

After explicit confirmation, submit the request with `confirmed` set to `true`.

```json
{
  "payload": {
    "to": ["test@example.com"],
    "subject": "Phase 6 API Test",
    "body": "Testing Gmail draft confirmation through Phase 6 API."
  },
  "confirmed": true,
  "request_id": "phase6-test-email-002"
}
```

**PowerShell**

```powershell
$body = @{
    payload = @{
        to = @("test@example.com")
        subject = "Phase 6 API Test"
        body = "Testing Gmail draft confirmation through Phase 6 API."
    }
    confirmed = $true
    request_id = "phase6-test-email-002"
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/api/v1/email-draft" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body
```

**Observed successful result**

```json
{
  "response": {
    "tool": "gmail_create_draft",
    "status": "success",
    "data": {
      "message": "Draft created; not sent."
    },
    "error": null,
    "metadata": {
      "source": "gmail_mcp",
      "route": "GMAIL_DRAFT",
      "sent": false
    }
  }
}
```

The response is abbreviated. The actual response also returned draft-related identifiers.

**Important requirements:**

- The `to` field must be a list, even when there is only one recipient.
- `confirmed` must be `true` to proceed with draft creation.
- Draft creation does not mean that the email was sent.
- The Gmail draft operation is not cached.

---

## 8. Cache Endpoints

### 8.1 Cache Statistics

```http
GET /api/v1/cache/stats
```

**PowerShell**

```powershell
Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/api/v1/cache/stats" `
    -Method Get
```

This endpoint is implemented to expose cache statistics.

### 8.2 Clear Cache

```http
DELETE /api/v1/cache
```

**PowerShell**

```powershell
Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/api/v1/cache" `
    -Method Delete
```

This endpoint is implemented to clear the in-memory cache.

Separate practical response captures for these endpoints were not recorded in the Phase 6 test evidence.

---

## 9. Validation and Error Examples

### 9.1 Unknown Tool

A request containing an unsupported tool name returns a controlled error.

Example request:

```json
{
  "tool": "unknown.tool",
  "params": {}
}
```

Observed error code:

```text
UNKNOWN_TOOL
```

Unknown-tool errors are not cached.

### 9.2 Invalid Empty Tool Identifier

A request with an empty tool identifier fails request validation.

Observed HTTP status:

```text
422 Unprocessable Entity
```

### 9.3 Invalid Gmail Recipient Format

The Gmail adapter requires `to` to be a list.

Invalid example:

```json
{
  "payload": {
    "to": "test@example.com",
    "subject": "Test",
    "body": "Test message"
  },
  "confirmed": true
}
```

Observed error:

```text
INVALID_DRAFT_INPUT
```

The recipient should instead be supplied as:

```json
"to": ["test@example.com"]
```

---

## 10. OpenAPI Documentation

The API's OpenAPI specification is available from the running service at:

```text
http://127.0.0.1:8000/openapi.json
```

Interactive endpoint documentation is available at:

```text
http://127.0.0.1:8000/docs
```

The generated OpenAPI specification is maintained separately in:

`docs-phase-6/openapi.json`

---

## 11. Related Files

| File | Purpose |
|---|---|
| `phase-6-technical-documentation.md` | Architecture and implementation details |
| `phase-6-test-results.md` | Recorded test requests and outcomes |
| `phase-6-final-report.md` | Final Phase 6 summary and assessment |
| `CACHE_POLICY.md` | Cache policy configuration |
| `openapi.json` | OpenAPI specification |
| `../reports-phase-6/phase-6-execution-results.json` | Persistent execution history |

