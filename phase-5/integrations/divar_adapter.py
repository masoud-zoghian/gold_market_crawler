# PHASE 5.3.2 - DIVAR MCP ADAPTER

from __future__ import annotations

import asyncio
import json
import re
import sys
import time

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# ==================================================
# PROJECT PATHS
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PHASE5_DIR = PROJECT_ROOT / "phase-5"

if str(PHASE5_DIR) not in sys.path:
    sys.path.insert(0, str(PHASE5_DIR))

# ==================================================
# STANDARD RESPONSE AND TRACE IMPORTS
# ==================================================

from schemas.tool_response import (
    success_response,
    error_response,
    unavailable_response,
    build_metadata,
    validate_tool_response,
)

from orchestrator.trace_logger import (
    build_trace_record,
    write_trace,
)

# ==================================================
# MCP CONFIGURATION
# ==================================================

DIVAR_MCP_URL = "https://divar-mcp.mmdju2.workers.dev/mcp"
TOOL_NAME = "divar_search"

# ==================================================
# PII REDACTION
# ==================================================

SENSITIVE_KEYS = {
    "phone",
    "mobile",
    "email",
    "contact",
    "address",
    "username",
    "user_id",
    "national_code",
}

def is_sensitive_key(key: str) -> bool:
    normalized = key.lower().replace("-", "_")

    return (
        normalized in SENSITIVE_KEYS
        or any(
            item in normalized
            for item in (
                "phone",
                "mobile",
                "email",
                "contact",
                "national_code",
            )
        )
    )


def redact_text(value: str) -> str:
    # Email addresses
    value = re.sub(
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        "[REDACTED_EMAIL]",
        value,
    )

    # Phone-like sequences
    value = re.sub(
        r"(?<!\d)(?:\+?98|0)?9\d{9}(?!\d)",
        "[REDACTED_PHONE]",
        value,
    )

    return value


def sanitize_data(data: Any) -> Any:
    if isinstance(data, dict):
        result = {}

        for key, value in data.items():
            if is_sensitive_key(str(key)):
                result[key] = "[REDACTED]"
            else:
                result[key] = sanitize_data(value)

        return result

    if isinstance(data, list):
        return [sanitize_data(item) for item in data]

    if isinstance(data, tuple):
        return [sanitize_data(item) for item in data]

    if isinstance(data, str):
        return redact_text(data)

    return data

# ==================================================
# MCP RESPONSE EXTRACTION
# ==================================================

def extract_response(result: Any) -> dict:
    if getattr(result, "isError", False):
        raise RuntimeError("Divar MCP returned an error.")

    structured = getattr(result, "structuredContent", None)
    if isinstance(structured, dict):
        return structured

    text_parts = []
    for item in getattr(result, "content", []):
        item_text = getattr(item, "text", None)

        if item_text:
            text_parts.append(item_text)

    if not text_parts:
        raise ValueError("Empty response received from Divar MCP.")

    raw_text = "\n".join(text_parts)

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError("Divar MCP returned invalid JSON.") from exc

    if not isinstance(parsed, dict):
        raise ValueError("Unexpected Divar response structure.")

    return parsed

# ==================================================
# AD VALIDATION AND NORMALIZATION
# ==================================================

def validate_ad(ad: dict) -> bool:
    if not isinstance(ad, dict):
        return False

    # A title is required for a usable search result.
    if not isinstance(ad.get("title"), str):
        return False

    if not ad.get("title", "").strip():
        return False

    return True


def normalize_ad(ad: dict) -> dict:
    if not validate_ad(ad):
        raise ValueError("Invalid Divar advertisement.")

    allowed_fields = {
        "token",
        "title",
        "price_toman",
        "price_display",
        "city",
        "district",
        "time_since_posted",
        "image_count",
        "thumbnail",
        "has_video",
        "has_chat",
        "url",
    }

    normalized = {
        key: ad.get(key)
        for key in allowed_fields
        if key in ad
    }

    return sanitize_data(normalized)


def normalize_search_response(response_data: dict, max_results: int | None = None) -> dict:
    items = response_data.get("items", [])

    if not isinstance(items, list):
        raise ValueError("Divar response 'items' must be a list.")

    normalized_items = []
    invalid_count = 0

    for ad in items:
        try:
            normalized_items.append(normalize_ad(ad))
        except (ValueError, TypeError):
            invalid_count += 1

    if max_results is not None:
        if max_results < 1:
            raise ValueError("max_results must be positive.")

        normalized_items = normalized_items[:max_results]

    return {
        "items": normalized_items,
        "page": response_data.get("page"),
        "has_next_page": response_data.get("has_next_page"),
        "invalid_items_count": invalid_count,
    }

# ==================================================
# TRACE LOGGER
# ==================================================

def log_adapter_trace(
    status: str,
    duration_ms: float,
    query: str,
    output_data: Any = None,
    error: str | None = None,
) -> None:

    try:
        trace_output = output_data

        if error:
            trace_output = {"error": error}

        write_trace(
            tool=TOOL_NAME,
            status=status,
            duration_ms=duration_ms,
            route="DIVAR_SEARCH",
            input_data={
                "query": query
            },
            output_data=sanitize_data(trace_output),
            metadata={
                "source": "divar_mcp",
                "error": error,
            },
        )

    except Exception as exc:
        print(f"[TRACE WARNING] Could not write trace: {exc}")

# ==================================================
# ERROR CLASSIFICATION
# ==================================================

def classify_error(exc: Exception) -> tuple[str, bool]:
    message = str(exc).lower()

    retryable_terms = (
        "429",
        "rate limit",
        "too many requests",
        "timeout",
        "timed out",
        "connection",
        "temporarily unavailable",
        "503",
        "502",
    )

    retryable = any(
        term in message
        for term in retryable_terms
    )

    if "429" in message or "rate limit" in message:
        return "RATE_LIMITED", True

    if "timeout" in message or "timed out" in message:
        return "TIMEOUT", True

    if "connection" in message:
        return "CONNECTION_ERROR", True

    return "DIVAR_SEARCH_ERROR", retryable

# ==================================================
# DIVAR SEARCH
# ==================================================

async def search_ads(query: str, max_results: int | None = None):
    started_at = time.perf_counter()

    if not isinstance(query, str) or not query.strip():
        return error_response(
            tool=TOOL_NAME,
            code="INVALID_QUERY",
            message="Search query cannot be empty.",
            retryable=False,
        )

    try:
        from mcp import ClientSession
        from mcp.client.streamable_http import (
            streamable_http_client,
        )

    except ImportError:
        return unavailable_response(
            tool=TOOL_NAME,
            reason="MCP package is not installed.",
        )

    try:
        async with streamable_http_client(DIVAR_MCP_URL) as (
            read_stream,
            write_stream,
            get_session_id,
        ):

            async with ClientSession(read_stream, write_stream) as session:

                await session.initialize()
                result = await session.call_tool(
                    "search_ads",
                    {
                        "query": query.strip(),
                    },
                )

                response_data = extract_response(result)
                normalized_data = normalize_search_response(response_data, max_results=max_results)

        duration_ms = (time.perf_counter() - started_at) * 1000

        metadata = build_metadata(
            source="divar_mcp",
            fetched_at=datetime.now(timezone.utc),
            query=query,
            returned_count=len(normalized_data["items"]),
            duration_ms=round(duration_ms, 2),
        )

        response = success_response(
            tool=TOOL_NAME,
            data=normalized_data,
            metadata=metadata,
        )

        validate_tool_response(response)
        log_adapter_trace(
            status="success",
            duration_ms=duration_ms,
            query=query,
            output_data=normalized_data,
        )

        return response

    except Exception as exc:

        duration_ms = (time.perf_counter() - started_at) * 1000
        error_code, retryable = classify_error(exc)
        safe_message = redact_text(str(exc))

        log_adapter_trace(
            status="error",
            duration_ms=duration_ms,
            query=query,
            error=safe_message,
        )

        return error_response(
            tool=TOOL_NAME,
            code=error_code,
            message=safe_message,
            retryable=retryable,
            metadata=build_metadata(
                source="divar_mcp",
                query=query,
                duration_ms=round(duration_ms, 2),
            ),
        )

# ==================================================
# SYNCHRONOUS ENTRY POINT
# ==================================================

def search_ads_sync(query: str, max_results: int | None = None):
    return asyncio.run(
        search_ads(
            query=query,
            max_results=max_results,
        )
    )
