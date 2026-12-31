# Cache Policy — Phase 6

## 1. Purpose

This document defines the caching behavior implemented in Phase 6 of the Gold Market Crawler project.

The cache is designed to reduce repeated tool execution, improve response time, and prevent unnecessary processing.

## 2. Cache Key

Each cache key is generated using:

- Tool identifier
- Request parameters

Parameters are serialized in a deterministic order and hashed using SHA-256.

Different tool names or parameter values produce different cache keys.

## 3. TTL Policies

| Tool | TTL | Duration |
|---|---:|---|
| `arzdigital.get_cached_rates` | 900 seconds | 15 minutes |
| `divar.search_ads` | 21600 seconds | 6 hours |
| `financial.calculate` | 21600 seconds | 6 hours |
| `rag.query` | 86400 seconds | 24 hours |

The RAG policy is configured but the RAG tool is not currently connected to the Orchestrator dispatch flow.

## 4. Cache Eligibility

Only successful responses from tools with an applicable TTL policy are cached.

The following operations bypass caching:

- `gmail.create_draft`
- `arzdigital.refresh_rates`
- Operations without an applicable TTL policy.

Error responses are not cached.

## 5. Expiration Behavior

Cache entries are checked against their expiration time when retrieved.

Expired entries are removed and treated as cache misses.

The implementation does not serve expired entries as fallback responses.

## 6. Eviction Policy

The cache uses Least Recently Used (LRU) eviction.

When the maximum capacity is reached, the least recently accessed entry is removed to make room for a new entry.

The configured maximum capacity is 1000 entries.

## 7. Cache Safety

The implementation uses:

- `RLock` for thread-safe operations.
- Deep copies to protect stored values from unintended external modifications.
- Deterministic cache-key generation.
- TTL validation before storing entries.

## 8. Cache Persistence

Cache data is held in memory.

Cache entries do not survive application process restarts.

Execution history is stored separately by ExecutionLogger and is not dependent on cache persistence.

## 9. Monitoring

The cache statistics endpoint is:

`GET /api/v1/cache/stats`

The cache can be cleared through:

`DELETE /api/v1/cache`

## 10. Known Limitations

- Divar search results use a configured six-hour TTL; this is not a real-time availability guarantee.
- Cache keys currently use the tool identifier and request parameters. Separate corpus, model, or dataset version identifiers are not independently incorporated unless supplied as request parameters.
- The RAG TTL policy is configured but not active through the current Orchestrator dispatch flow.
- The cache is local to the running application process.
