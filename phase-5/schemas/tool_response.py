# PHASE 5 - STANDARD TOOL RESPONSE CONTRACT

from __future__ import annotations
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

# ==================================================
# RESPONSE STATUS
# ==================================================

class ToolStatus(str, Enum):
    SUCCESS = "success"
    ERROR = "error"
    UNAVAILABLE = "unavailable"
    PENDING_CONFIRMATION = "pending_confirmation"

# ==================================================
# ERROR INFORMATION
# ==================================================

@dataclass
class ToolError:
    code: str
    message: str
    retryable: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

# ==================================================
# STANDARD TOOL RESPONSE
# ==================================================

@dataclass
class ToolResponse:
    tool: str
    status: ToolStatus
    data: Any = None
    error: ToolError | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    # --------------------------------------------------
    # RESPONSE SERIALIZATION
    # --------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool": self.tool,
            "status": self.status.value,
            "data": self.data,
            "error": (
                self.error.to_dict()
                if self.error is not None
                else None
            ),
            "metadata": self.metadata,
        }

# ==================================================
# RESPONSE FACTORY
# ==================================================

def success_response(
    tool: str,
    data: Any,
    metadata: dict[str, Any] | None = None,
) -> ToolResponse:
    return ToolResponse(
        tool=tool,
        status=ToolStatus.SUCCESS,
        data=data,
        metadata=metadata or {},
    )


def error_response(
    tool: str,
    code: str,
    message: str,
    retryable: bool = False,
    metadata: dict[str, Any] | None = None,
) -> ToolResponse:
    return ToolResponse(
        tool=tool,
        status=ToolStatus.ERROR,
        error=ToolError(
            code=code,
            message=message,
            retryable=retryable,
        ),
        metadata=metadata or {},
    )


def unavailable_response(
    tool: str,
    reason: str,
    metadata: dict[str, Any] | None = None,
) -> ToolResponse:
    return ToolResponse(
        tool=tool,
        status=ToolStatus.UNAVAILABLE,
        error=ToolError(
            code="TOOL_UNAVAILABLE",
            message=reason,
            retryable=True,
        ),
        metadata=metadata or {},
    )


def pending_confirmation_response(
    tool: str,
    message: str,
    metadata: dict[str, Any] | None = None,
) -> ToolResponse:
    return ToolResponse(
        tool=tool,
        status=ToolStatus.PENDING_CONFIRMATION,
        data=None,
        metadata={
            **(metadata or {}),
            "message": message,
        },
    )

# ==================================================
# RESPONSE VALIDATION
# ==================================================

def validate_tool_response(response: ToolResponse) -> None:
    if not isinstance(response, ToolResponse):
        raise TypeError("Response must be a ToolResponse instance.")

    if not response.tool or not response.tool.strip():
        raise ValueError("Tool name cannot be empty.")

    if not isinstance(response.status, ToolStatus):
        raise ValueError("Invalid tool response status.")

    if response.status == ToolStatus.SUCCESS and response.error is not None:
        raise ValueError("Successful response cannot contain an error.")

    if response.status == ToolStatus.ERROR and response.error is None:
        raise ValueError("Error response must contain error information.")

    if not isinstance(response.metadata, dict):
        raise TypeError("Response metadata must be a dictionary.")

# ==================================================
# STANDARD METADATA
# ==================================================

def build_metadata(
    source: str | None = None,
    fetched_at: datetime | None = None,
    **extra: Any,
) -> dict[str, Any]:
    timestamp = fetched_at or datetime.now(timezone.utc)

    metadata = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": source,
        "fetched_at": timestamp.isoformat(),
    }

    metadata.update(extra)
    return metadata
