# PHASE 5.4.2 - ORCHESTRATOR

import sys
import time
from pathlib import Path

# ------------------------------------------------------------
# PROJECT PATH
# ------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PHASE5_DIR = PROJECT_ROOT / "phase-5"

if str(PHASE5_DIR) not in sys.path:
    sys.path.insert(0, str(PHASE5_DIR))

# ------------------------------------------------------------
# ADAPTERS
# ------------------------------------------------------------

from integrations.arz_digital_adapter import (
    refresh_rates,
    get_cached_rates,
)

from integrations.divar_adapter import search_ads

from integrations.gmail_draft_adapter import (
    GmailDraftAdapter,
    gmail_draft_mcp_session,
)

# ------------------------------------------------------------
# FINANCIAL TOOLS
# ------------------------------------------------------------

from tools.financial_calculations import (
    calculate_gold_value,
    calculate_coin_intrinsic_value,
    calculate_coin_premium,
    calculate_percentage_change,
    calculate_profit_loss,
    convert_mass,
)

# ------------------------------------------------------------
# SHARED INFRASTRUCTURE
# ------------------------------------------------------------

from schemas.tool_response import (
    success_response,
    error_response,
    validate_tool_response,
)

from trace_logger import write_trace

# ============================================================
# ORCHESTRATOR
# ============================================================

class Orchestrator:

    def __init__(self):
        self.financial_operations = {
            "calculate_gold_value": calculate_gold_value,
            "calculate_coin_intrinsic_value": calculate_coin_intrinsic_value,
            "calculate_coin_premium": calculate_coin_premium,
            "calculate_percentage_change": calculate_percentage_change,
            "calculate_profit_loss": calculate_profit_loss,
            "convert_mass": convert_mass,
        }

    # --------------------------------------------------------
    # TRACE
    # --------------------------------------------------------

    def _write_trace(
        self,
        tool,
        status,
        started_at,
        request_id=None,
        input_data=None,
        output_data=None,
        metadata=None,
    ):
        duration_ms = (time.perf_counter() - started_at) * 1000

        try:
            write_trace(
                tool=tool,
                status=status,
                duration_ms=duration_ms,
                request_id=request_id,
                route="ORCHESTRATOR",
                input_data=input_data or {},
                output_data=output_data or {},
                metadata=metadata or {},
            )
        except Exception:
            # Trace failure must not hide the actual tool result.
            pass

    # --------------------------------------------------------
    # RESPONSE HELPERS
    # --------------------------------------------------------

    @staticmethod
    def _get_status(response):
        status = getattr(response, "status", "success")

        if hasattr(status, "value"):
            status = status.value

        return str(status)

    def _finish(
        self,
        response,
        tool,
        started_at,
        request_id=None,
        input_data=None,
        metadata=None,
    ):
        validate_tool_response(response)

        self._write_trace(
            tool=tool,
            status=self._get_status(response),
            started_at=started_at,
            request_id=request_id,
            input_data=input_data,
            output_data={
                "response_valid": True,
            },
            metadata=metadata,
        )

        return response

    # --------------------------------------------------------
    # ARZDIGITAL
    # --------------------------------------------------------

    def refresh_rates(
        self,
        api_key,
        group=None,
        request_id=None,
    ):
        started_at = time.perf_counter()

        try:
            response = refresh_rates(
                api_key=api_key,
                group=group,
            )

            return self._finish(
                response=response,
                tool="orchestrator.arzdigital.refresh_rates",
                started_at=started_at,
                request_id=request_id,
                input_data={
                    "operation": "refresh_rates",
                    "group": group,
                },
            )

        except Exception:
            response = error_response(
                tool="orchestrator",
                code="ARZDIGITAL_EXECUTION_FAILED",
                message="ArzDigital rate refresh failed.",
                retryable=True,
            )

            return self._finish(
                response,
                "orchestrator.arzdigital.refresh_rates",
                started_at,
                request_id,
            )

    def get_cached_rates(
        self,
        group=None,
        request_id=None,
    ):
        started_at = time.perf_counter()

        try:
            response = get_cached_rates(group=group)

            return self._finish(
                response=response,
                tool="orchestrator.arzdigital.get_cached_rates",
                started_at=started_at,
                request_id=request_id,
                input_data={
                    "operation": "get_cached_rates",
                    "group": group,
                },
            )

        except Exception:
            response = error_response(
                tool="orchestrator",
                code="ARZDIGITAL_CACHE_READ_FAILED",
                message="Could not read cached rates.",
                retryable=True,
            )

            return self._finish(
                response,
                "orchestrator.arzdigital.get_cached_rates",
                started_at,
                request_id,
            )

    # --------------------------------------------------------
    # DIVAR
    # --------------------------------------------------------

    async def search_divar(
        self,
        query,
        max_results=None,
        request_id=None,
    ):
        started_at = time.perf_counter()

        try:
            response = await search_ads(
                query=query,
                max_results=max_results,
            )

            return self._finish(
                response=response,
                tool="orchestrator.divar.search_ads",
                started_at=started_at,
                request_id=request_id,
                input_data={
                    "operation": "search_ads",
                    "max_results": max_results,
                    "query_provided": bool(query),
                },
            )

        except Exception:
            response = error_response(
                tool="orchestrator",
                code="DIVAR_EXECUTION_FAILED",
                message="Divar search failed.",
                retryable=True,
            )

            return self._finish(
                response,
                "orchestrator.divar.search_ads",
                started_at,
                request_id,
            )

    # --------------------------------------------------------
    # GMAIL DRAFT
    # --------------------------------------------------------

    async def create_gmail_draft(
        self,
        payload,
        confirmed=False,
        request_id=None,
    ):
        started_at = time.perf_counter()

        # ----------------------------------------------------
        # CONFIRMATION CHECK
        # ----------------------------------------------------

        if confirmed is not True:
            from schemas.tool_response import pending_confirmation_response

            response = pending_confirmation_response(
                tool="gmail_create_draft",
                message=(
                    "Explicit user confirmation is required "
                    "before creating the Gmail draft."
                ),
            )

            return self._finish(
                response=response,
                tool="orchestrator.gmail.create_draft",
                started_at=started_at,
                request_id=request_id,
                input_data={
                    "operation": "create_draft",
                    "confirmation_received": False,
                    "payload_provided": isinstance(payload, dict),
                },
                metadata={
                    "send_allowed": False,
                    "mcp_connection_opened": False,
                },
            )

        # ----------------------------------------------------
        # CONFIRMED DRAFT CREATION
        # ----------------------------------------------------

        try:
            async with gmail_draft_mcp_session() as session:
                adapter = GmailDraftAdapter(session)

                response = await adapter.create_draft(
                    payload=payload,
                    confirmed=True,
                    request_id=request_id,
                )

            return self._finish(
                response=response,
                tool="orchestrator.gmail.create_draft",
                started_at=started_at,
                request_id=request_id,
                input_data={
                    "operation": "create_draft",
                    "confirmation_received": True,
                    "payload_provided": isinstance(payload, dict),
                },
                metadata={
                    "send_allowed": False,
                    "mcp_connection_opened": True,
                },
            )

        except Exception:
            response = error_response(
                tool="orchestrator",
                code="GMAIL_DRAFT_EXECUTION_FAILED",
                message="Gmail Draft operation failed.",
                retryable=True,
            )

            return self._finish(
                response,
                "orchestrator.gmail.create_draft",
                started_at,
                request_id,
                metadata={
                    "send_allowed": False,
                },
            )

    # --------------------------------------------------------
    # FINANCIAL CALCULATIONS
    # --------------------------------------------------------

    def calculate(
        self,
        operation,
        request_id=None,
        **kwargs,
    ):
        started_at = time.perf_counter()

        function = self.financial_operations.get(operation)

        if function is None:
            response = error_response(
                tool="orchestrator",
                code="UNKNOWN_FINANCIAL_OPERATION",
                message=f"Unknown financial operation: {operation}",
                retryable=False,
            )

            return self._finish(
                response,
                "orchestrator.financial.calculate",
                started_at,
                request_id,
                input_data={
                    "operation": operation,
                },
            )

        try:
            result = function(**kwargs)

            response = success_response(
                tool=f"financial.{operation}",
                data={
                    "operation": operation,
                    "result": result,
                },
                metadata={
                    "calculation_type": "deterministic",
                },
            )

            return self._finish(
                response=response,
                tool="orchestrator.financial.calculate",
                started_at=started_at,
                request_id=request_id,
                input_data={
                    "operation": operation,
                    "parameters": list(kwargs.keys()),
                },
            )

        except (ValueError, TypeError, ArithmeticError) as exc:
            response = error_response(
                tool="orchestrator",
                code="FINANCIAL_VALIDATION_FAILED",
                message=str(exc),
                retryable=False,
            )

            return self._finish(
                response,
                "orchestrator.financial.calculate",
                started_at,
                request_id,
                input_data={
                    "operation": operation,
                },
            )

        except Exception:
            response = error_response(
                tool="orchestrator",
                code="FINANCIAL_CALCULATION_FAILED",
                message="Financial calculation failed.",
                retryable=False,
            )

            return self._finish(
                response,
                "orchestrator.financial.calculate",
                started_at,
                request_id,
            )

    # --------------------------------------------------------
    # CENTRAL DISPATCH
    # --------------------------------------------------------

    async def dispatch(
        self,
        tool,
        params=None,
        confirmed=False,
        request_id=None,
    ):
        params = params or {}

        if not isinstance(params, dict):
            return error_response(
                tool="orchestrator",
                code="INVALID_PARAMETERS",
                message="Parameters must be a dictionary.",
                retryable=False,
            )

        if tool == "arzdigital.refresh_rates":
            return self.refresh_rates(
                api_key=params.get("api_key"),
                group=params.get("group"),
                request_id=request_id,
            )

        if tool == "arzdigital.get_cached_rates":
            return self.get_cached_rates(
                group=params.get("group"),
                request_id=request_id,
            )

        if tool == "divar.search_ads":
            return await self.search_divar(
                query=params.get("query"),
                max_results=params.get("max_results"),
                request_id=request_id,
            )

        if tool == "gmail.create_draft":
            return await self.create_gmail_draft(
                payload=params.get("payload"),
                confirmed=confirmed,
                request_id=request_id,
            )

        if tool == "financial.calculate":
            operation = params.get("operation")
            arguments = params.get("arguments", {})

            if not isinstance(arguments, dict):
                return error_response(
                    tool="orchestrator",
                    code="INVALID_FINANCIAL_PARAMETERS",
                    message="Financial arguments must be a dictionary.",
                    retryable=False,
                )

            return self.calculate(
                operation=operation,
                request_id=request_id,
                **arguments,
            )

        return error_response(
            tool="orchestrator",
            code="UNKNOWN_TOOL",
            message=f"Unknown tool: {tool}",
            retryable=False,
        )
