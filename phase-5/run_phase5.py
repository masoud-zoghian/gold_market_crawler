# PHASE 5 - EXECUTION ENTRY POINT

import sys
import json
import asyncio
import argparse
from pathlib import Path

# ============================================================
# PROJECT PATHS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PHASE5_DIR = PROJECT_ROOT / "phase-5"
ORCHESTRATOR_DIR = PHASE5_DIR / "orchestrator"

for directory in (PHASE5_DIR, ORCHESTRATOR_DIR):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

# ============================================================
# ORCHESTRATOR
# ============================================================

from ORCHESTRATOR import Orchestrator


# ============================================================
# EXECUTION
# ============================================================

async def run_tool(
    tool,
    params=None,
    confirmed=False,
    request_id=None,
):
    orchestrator = Orchestrator()

    response = await orchestrator.dispatch(
        tool=tool,
        params=params or {},
        confirmed=confirmed,
        request_id=request_id,
    )

    return response


# ============================================================
# RESPONSE SERIALIZATION
# ============================================================

def serialize_response(response):

    if hasattr(response, "to_dict"):
        result = response.to_dict()

    elif isinstance(response, dict):
        result = response

    else:
        result = {
            "status": "success",
            "data": response,
        }

    return json.dumps(
        result,
        ensure_ascii=False,
        indent=2,
        default=str,
    )


# ============================================================
# CLI
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description="Phase 5 - MCP Integration & Tool Orchestration"
    )

    parser.add_argument(
        "tool",
        help="Tool name to execute",
    )

    parser.add_argument(
        "--confirm-gmail-draft",
        action="store_true",
        help="Explicitly confirm Gmail draft creation",
    )

    parser.add_argument(
        "--request-id",
        default=None,
    )

    args = parser.parse_args()

    try:
        raw_input = sys.stdin.read().strip()

        params = json.loads(raw_input) if raw_input else {}

        if not isinstance(params, dict):
            raise ValueError("Input parameters must be a JSON object.")

        response = asyncio.run(
            run_tool(
                tool=args.tool,
                params=params,
                confirmed=args.confirm_gmail_draft,
                request_id=args.request_id,
            )
        )

        print(serialize_response(response))

    except (ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({
            "status": "error",
            "message": str(exc),
        }, ensure_ascii=False, indent=2))

    except Exception:
        print(json.dumps({
            "status": "error",
            "message": "Phase 5 execution failed.",
        }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
