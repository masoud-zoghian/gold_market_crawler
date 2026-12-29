# PHASE 5 - TOOL TRACE LOGGER

from __future__ import annotations
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# ==================================================
# PATH CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TRACE_FILE = PROJECT_ROOT/ "reports" / "phase-5" / "phase-5-tool-traces.jsonl"

# ==================================================
# SENSITIVE DATA PROTECTION
# ==================================================

SENSITIVE_KEY_PATTERNS = (
    "password",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "credential",
    "email",
    "phone",
    "mobile",
    "contact",
    "address",
)


def is_sensitive_key(key: str) -> bool:
    normalized = re.sub(r"[^a-z0-9]", "", key.lower())

    return any(
        pattern.replace("_", "") in normalized
        for pattern in SENSITIVE_KEY_PATTERNS
    )


def sanitize_data(value: Any) -> Any:
    """
    Recursively redact sensitive dictionary fields.
    """

    if isinstance(value, dict):
        sanitized = {}

        for key, item in value.items():
            if is_sensitive_key(str(key)):
                sanitized[key] = "[REDACTED]"
            else:
                sanitized[key] = sanitize_data(item)

        return sanitized

    if isinstance(value, (list, tuple)):
        return [
            sanitize_data(item)
            for item in value
        ]

    if isinstance(value, Path):
        return str(value)

    if isinstance(value, (str, int, float, bool)) or value is None:
        return value

    return str(value)

# ==================================================
# TRACE RECORD CREATION
# ==================================================

def build_trace_record(
    tool: str,
    status: str,
    duration_ms: float | None = None,
    request_id: str | None = None,
    route: str | None = None,
    input_data: Any = None,
    output_data: Any = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:

    if not tool or not tool.strip():
        raise ValueError("Tool name cannot be empty.")

    if not status or not status.strip():
        raise ValueError("Status cannot be empty.")

    if duration_ms is not None and duration_ms < 0:
        raise ValueError("Duration cannot be negative.")

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request_id": request_id or str(uuid.uuid4()),
        "tool": tool,
        "status": status,
        "duration_ms": duration_ms,
        "route": route,
        "input": sanitize_data(input_data),
        "output": sanitize_data(output_data),
        "metadata": sanitize_data(metadata or {}),
    }

# ==================================================
# JSONL TRACE WRITER
# ==================================================

def write_trace(
    tool: str,
    status: str,
    duration_ms: float | None = None,
    request_id: str | None = None,
    route: str | None = None,
    input_data: Any = None,
    output_data: Any = None,
    metadata: dict[str, Any] | None = None,
    trace_file: Path | str | None = None,
) -> dict[str, Any]:

    record = build_trace_record(
        tool=tool,
        status=status,
        duration_ms=duration_ms,
        request_id=request_id,
        route=route,
        input_data=input_data,
        output_data=output_data,
        metadata=metadata,
    )

    destination = Path(trace_file) if trace_file else TRACE_FILE

    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record,ensure_ascii=False, default=str) + "\n")

    return record

# ==================================================
# TRACE READER
# ==================================================

def read_traces(trace_file: Path | str | None = None) -> list[dict[str, Any]]:

    source = Path(trace_file) if trace_file else TRACE_FILE
    if not source.exists():
        return []

    records = []
    with source.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL record at line {line_number}") from exc

    return records
