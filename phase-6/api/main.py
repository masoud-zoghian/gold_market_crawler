import sys
import time
import uuid
from pathlib import Path
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field

# ==================================================
# PATH CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PHASE6_DIR = PROJECT_ROOT / "phase-6"
PHASE5_ORCHESTRATOR_DIR = PROJECT_ROOT / "phase-5" / "orchestrator"

for directory in (PHASE6_DIR, PHASE5_ORCHESTRATOR_DIR):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

# ==================================================
# PROJECT IMPORTS
# ==================================================

from cache.cache_manager import CacheManager
from ORCHESTRATOR import Orchestrator
from cache.execution_logger import ExecutionLogger

# ==================================================
# INITIALIZATION
# ==================================================

cache_manager = CacheManager(max_entries=1000)
orchestrator = Orchestrator()
execution_logger = ExecutionLogger()

# ==================================================
# APPLICATION
# ==================================================

app = FastAPI(
    title="Gold Market Crawler API",
    description="Phase 6 API service",
    version="1.0.0",
)

# ==================================================
# REQUEST SCHEMA
# ==================================================

class ToolRequest(BaseModel):
    tool: str = Field(min_length=1)
    params: dict = Field(default_factory=dict)
    confirmed: bool = False
    request_id: str | None = None

# ==================================================
# SPECIALIZED API REQUEST SCHEMAS
# ==================================================

class QuoteRequest(BaseModel):
    group: str | None = None
    request_id: str | None = None


class CalculateRequest(BaseModel):
    operation: str = Field(min_length=1)
    arguments: dict = Field(default_factory=dict)
    request_id: str | None = None


class DivarSearchRequest(BaseModel):
    query: str = Field(min_length=1)
    max_results: int | None = Field(default=None, ge=1)
    request_id: str | None = None


class EmailDraftRequest(BaseModel):
    payload: dict
    confirmed: bool = False
    request_id: str | None = None

# ==================================================
# ROOT ENDPOINT
# ==================================================

@app.get("/")
def root():
    return {
        "service": "Gold Market Crawler API",
        "phase": "phase-6",
        "status": "running",
    }

# ==================================================
# HEALTH CHECK
# ==================================================

@app.get("/health")
def health_check():
    checks = {
        "orchestrator": callable(getattr(orchestrator, "dispatch", None)),
        "cache": callable(getattr(cache_manager, "get", None)),
        "execution_logger": callable(getattr(execution_logger, "record", None)),
    }

    is_healthy = all(checks.values())

    return {
        "status": "healthy" if is_healthy else "unhealthy",
        "phase": "phase-6",
        "checks": checks,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

# ==================================================
# CACHE ENDPOINTS
# ==================================================

@app.get("/api/v1/cache/stats")
def get_cache_stats():
    return {
        "status": "success",
        "cache": cache_manager.stats(),
    }


@app.delete("/api/v1/cache")
def clear_cache():
    cache_manager.clear()

    return {
        "status": "success",
        "message": "Cache cleared successfully.",
        "cache": cache_manager.stats(),
    }

# ==================================================
# TOOL EXECUTION
# ==================================================

async def _execute_tool(request: ToolRequest, endpoint: str):
    request_id = request.request_id or str(uuid.uuid4())
    started_at = time.perf_counter()

    cache_ttl = cache_manager.get_ttl(request.tool)
    cache_key = None
    cache_hit = False

    try:
        # ==================================================
        # CHECK CACHE
        # ==================================================

        if cache_ttl is not None:
            cache_key = cache_manager.make_key(request.tool, request.params)

            cache_hit, cached_response = cache_manager.get(cache_key)

            if cache_hit:
                response_data = cached_response
                duration_ms = round((time.perf_counter() - started_at) * 1000, 2)

                execution_logger.record(
                    tool=request.tool,
                    status=response_data.get("status", "success"),
                    duration_ms=duration_ms,
                    result=response_data,
                    endpoint=endpoint,
                    request_id=request_id,
                    cache_hit=True,
                )

                return {
                    "request_id": request_id,
                    "duration_ms": duration_ms,
                    "cache_hit": True,
                    "response": response_data,
                }

        # ==================================================
        # EXECUTE ORCHESTRATOR
        # ==================================================

        response = await orchestrator.dispatch(
            tool=request.tool,
            params=request.params,
            confirmed=request.confirmed,
            request_id=request_id,
        )

        response_data = jsonable_encoder(response)

        execution_status = (
            response_data.get("status", "error")
            if isinstance(response_data, dict)
            else "error"
        )

        # ==================================================
        # SAVE SUCCESSFUL RESULT
        # ==================================================

        if (
            cache_ttl is not None
            and cache_key is not None
            and execution_status == "success"
            and isinstance(response_data, dict)
        ):
            cache_manager.set(
                cache_key,
                response_data,
                cache_ttl,
            )

        duration_ms = round((time.perf_counter() - started_at) * 1000, 2)

        # ==================================================
        # LOG EXECUTION
        # ==================================================

        execution_logger.record(
            tool=request.tool,
            status=execution_status,
            duration_ms=duration_ms,
            result=response_data,
            endpoint=endpoint,
            request_id=request_id,
            cache_hit=False,
        )

        return {
            "request_id": request_id,
            "duration_ms": duration_ms,
            "cache_hit": False,
            "response": response_data,
        }

    except Exception as exc:
        duration_ms = round((time.perf_counter() - started_at) * 1000, 2)

        execution_logger.record(
            tool=request.tool,
            status="error",
            duration_ms=duration_ms,
            result={"error_type": type(exc).__name__},
            endpoint=endpoint,
            request_id=request_id,
            cache_hit=False,
        )

        raise HTTPException(
            status_code=500,
            detail={
                "request_id": request_id,
                "error": "Internal server error.",
            },
        )

# ==================================================
# GENERAL TOOL ENDPOINT
# ==================================================

@app.post("/api/v1/tools/execute")
async def execute_tool(request: ToolRequest):
    return await _execute_tool(
        request=request,
        endpoint="/api/v1/tools/execute",
    )

# ==================================================
# SPECIALIZED API ENDPOINTS
# ==================================================

@app.post("/api/v1/quote")
async def get_quote(request: QuoteRequest):
    return await _execute_tool(
        request=ToolRequest(
            tool="arzdigital.get_cached_rates",
            params={"group": request.group},
            request_id=request.request_id,
        ),
        endpoint="/api/v1/quote",
    )


@app.post("/api/v1/calculate")
async def calculate(request: CalculateRequest):
    return await _execute_tool(
        request=ToolRequest(
            tool="financial.calculate",
            params={
                "operation": request.operation,
                "arguments": request.arguments,
            },
            request_id=request.request_id,
        ),
        endpoint="/api/v1/calculate",
    )


@app.post("/api/v1/divar/search")
async def search_divar(request: DivarSearchRequest):
    return await _execute_tool(
        request=ToolRequest(
            tool="divar.search_ads",
            params={
                "query": request.query,
                "max_results": request.max_results,
            },
            request_id=request.request_id,
        ),
        endpoint="/api/v1/divar/search",
    )


@app.post("/api/v1/email-draft")
async def create_email_draft(request: EmailDraftRequest):
    return await _execute_tool(
        request=ToolRequest(
            tool="gmail.create_draft",
            params={"payload": request.payload},
            confirmed=request.confirmed,
            request_id=request.request_id,
        ),
        endpoint="/api/v1/email-draft",
    )
