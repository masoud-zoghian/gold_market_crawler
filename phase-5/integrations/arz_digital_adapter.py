# PHASE 5 - ARZDIGITAL ADAPTER

from __future__ import annotations

import importlib.util
import sys
import time

from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any

# ==================================================
# PROJECT PATHS
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRAPER_PATH = PROJECT_ROOT / "scrapers" / "tgju" / "price_scraper.py"
EXTRACTOR_PATH = PROJECT_ROOT / "src" / "tools" / "rate_extractor.py"
PHASE5_ROOT = PROJECT_ROOT / "phase-5"

if str(PHASE5_ROOT) not in sys.path:
    sys.path.insert(0, str(PHASE5_ROOT))

from schemas.tool_response import (
    ToolResponse,
    success_response,
    error_response,
    build_metadata,
)

from orchestrator.trace_logger import write_trace

# ==================================================
# MODULE LOADER
# ==================================================

def load_module(module_name: str, file_path: Path) -> ModuleType:

    if not file_path.exists():
        raise FileNotFoundError(f"Required project module not found: {file_path}")

    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load module: {module_name}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module

# ==================================================
# MODULE INITIALIZATION
# ==================================================

def load_arzdigital_modules():
    scraper = load_module("phase5_arzdigital_price_scraper", SCRAPER_PATH)
    extractor = load_module("phase5_arzdigital_rate_extractor", EXTRACTOR_PATH)
    return scraper, extractor

# ==================================================
# PRICE VALIDATION
# ==================================================

def validate_price_record(record: dict[str, Any]) -> None:

    if not isinstance(record, dict):
        raise ValueError("Invalid price record.")

    price = record.get("price_toman")
    if price is None or isinstance(price, bool):
        raise ValueError("Missing or invalid price_toman.")

    try:
        numeric_price = float(price)
    except (TypeError, ValueError):
        raise ValueError("price_toman must be numeric.")

    if numeric_price <= 0:
        raise ValueError("price_toman must be greater than zero.")

    if not record.get("updated_at"):
        raise ValueError("Missing updated_at.")

    if not record.get("fetched_at"):
        raise ValueError("Missing fetched_at.")

# ==================================================
# TRACE HELPER
# ==================================================

def log_adapter_trace(
    response: ToolResponse,
    duration_ms: float,
    group: str | None,
    requested_assets: list[str],
) -> None:

    try:
        write_trace(
            tool="arz_digital",
            status=response.status.value,
            duration_ms=duration_ms,
            route="RATE_API",
            input_data={
                "group": group,
                "requested_assets": requested_assets,
            },
            output_data={
                "response_valid": True,
                "data_logged": False,
            },
            metadata={
                "source": "ArzDigital",
            },
        )
    except Exception:
        # Trace failure must not hide the tool result.
        pass

# ==================================================
# FETCH AND STORE LATEST PRICES
# ==================================================

def refresh_rates(api_key: str, group: str | None = None) -> ToolResponse:

    started_at = time.perf_counter()
    requested_assets: list[str] = []

    try:
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("A valid ArzDigital API key is required.")

        scraper, extractor = load_arzdigital_modules()
        if group is not None and group not in scraper.ASSETS:
            raise ValueError(f"Unknown asset group: {group}")

        selected_groups = ([group] if group else list(scraper.ASSETS.keys()))

        requested_assets = [
            slug
            for current_group in selected_groups
            for slug in scraper.ASSETS[current_group]
        ]

        # --------------------------------------------------
        # 1. FETCH FROM ARZDIGITAL API
        # --------------------------------------------------

        api_data = scraper.fetch_prices(api_key)
        if not isinstance(api_data, dict):
            raise ValueError("Invalid API response data.")

        missing_assets = [
            slug
            for slug in requested_assets
            if slug not in api_data
        ]

        if missing_assets:
            raise ValueError(
                "API response is missing assets: "
                + ", ".join(missing_assets)
            )

        # --------------------------------------------------
        # 2. VALIDATE RAW API DATA
        # --------------------------------------------------

        for slug in requested_assets:

            asset_data = api_data[slug]
            if not isinstance(asset_data, dict):
                raise ValueError(f"Invalid API record for: {slug}")

            if asset_data.get("price_irt") is None:
                raise ValueError(f"Missing price_irt for: {slug}")

            if not asset_data.get("updated_at"):
                raise ValueError(f"Missing updated_at for: {slug}")

        # --------------------------------------------------
        # 3. UPDATE EXISTING PRICE HISTORY
        # --------------------------------------------------

        scraper.DATA_DIR.mkdir(parents=True, exist_ok=True)

        for current_group in selected_groups:

            file_path = (scraper.DATA_DIR / f"{current_group}.json")
            history = scraper.load_history(file_path)

            for slug in scraper.ASSETS[current_group]:
                scraper.update_history(history, slug, api_data[slug])

            scraper.save_history(file_path, history)

        # --------------------------------------------------
        # 4. EXTRACT LATEST RATES
        # --------------------------------------------------

        rates = extractor.get_all_latest_rates(group=group)

        returned_slugs = {
            rate["slug"]
            for rate in rates
        }

        if returned_slugs != set(requested_assets):
            raise ValueError("Extracted assets do not match requested assets.")

        # --------------------------------------------------
        # 5. VALIDATE EXTRACTED RATES
        # --------------------------------------------------

        for rate in rates:
            validate_price_record(rate)

        # --------------------------------------------------
        # 6. BUILD STANDARD RESPONSE
        # --------------------------------------------------

        fetched_at = datetime.now(timezone.utc)

        response = success_response(
            tool="arz_digital",
            data={
                "rates": rates,
                "total_assets": len(rates),
                "unit": "Toman",
            },
            metadata=build_metadata(
                source="ArzDigital",
                fetched_at=fetched_at,
                group=group,
            ),
        )

    except Exception as exc:
        response = error_response(
            tool="arz_digital",
            code=type(exc).__name__.upper(),
            message=str(exc),
            retryable=isinstance(exc, (TimeoutError, ConnectionError)),
            metadata=build_metadata(
                source="ArzDigital",
                group=group,
            ),
        )

    # --------------------------------------------------
    # 7. TRACE EXECUTION
    # --------------------------------------------------

    duration_ms = (time.perf_counter() - started_at) * 1000

    log_adapter_trace(
        response=response,
        duration_ms=duration_ms,
        group=group,
        requested_assets=requested_assets,
    )

    return response

# ==================================================
# READ CACHED RATES - NO API REQUEST
# ==================================================

def get_cached_rates(group: str | None = None) -> ToolResponse:

    started_at = time.perf_counter()

    try:
        _, extractor = load_arzdigital_modules()
        rates = extractor.get_all_latest_rates(group=group)

        for rate in rates:
            validate_price_record(rate)

        response = success_response(
            tool="arz_digital",
            data={
                "rates": rates,
                "total_assets": len(rates),
                "unit": "Toman",
            },
            metadata=build_metadata(
                source="ArzDigital",
                group=group,
            ),
        )

    except Exception as exc:
        response = error_response(
            tool="arz_digital",
            code=type(exc).__name__.upper(),
            message=str(exc),
            metadata=build_metadata(
                source="ArzDigital",
                group=group,
            ),
        )

    duration_ms = (time.perf_counter() - started_at) * 1000

    log_adapter_trace(
        response=response,
        duration_ms=duration_ms,
        group=group,
        requested_assets=[],
    )

    return response
