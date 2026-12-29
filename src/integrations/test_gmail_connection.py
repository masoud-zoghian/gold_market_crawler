# GMAIL MCP TEST
# Connection Test + Save Tools Report

import asyncio
import json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from gmail_client import connect_gmail_mcp

# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "gmail_test"
OUTPUT_FILE = OUTPUT_DIR / "gmail_tools.json"

# ============================================================
# SAVE TEST RESULT
# ============================================================

def save_test_result(result):

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    report = {
        "metadata": {
            "source": "Google Gmail MCP",
            "server": "https://gmailmcp.googleapis.com/mcp/v1self",
            "test_status": "success",
            "retrieved_at": datetime.now(ZoneInfo("Asia/Tehran")).isoformat()
        },

        "summary": {
            "total_tools": len(result["available_tools"]),
            "allowed_read_only_tools": len(
                result["allowed_tools"]
            ),
            "blocked_tools": (
                len(result["available_tools"])
                - len(result["allowed_tools"])
            ),
            "missing_read_only_tools": len(
                result["missing_tools"]
            )
        },

        "allowed_tools": result["allowed_tools"],

        "missing_tools": result["missing_tools"],

        "tools": result["tools"]
    }

    OUTPUT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=4), encoding="utf-8")

    print("\nTEST REPORT SAVED")
    print("=" * 60)
    print(f"Output: {OUTPUT_FILE}")

# ============================================================
# MAIN
# ============================================================

async def main():
    print("=" * 60)
    print("GMAIL MCP TEST")
    print("=" * 60)

    try:
        result = await connect_gmail_mcp()
        save_test_result(result)
        print("\nFINAL TEST SUMMARY")
        print("=" * 60)
        print(
            f"Total tools: "
            f"{len(result['available_tools'])}"
        )
        print(
            f"Allowed read-only tools: "
            f"{len(result['allowed_tools'])}"
        )
        print(
            f"Missing tools: "
            f"{len(result['missing_tools'])}"
        )
        print("\nGMAIL MCP TEST COMPLETED SUCCESSFULLY")

    except Exception as error:
        print("\nGMAIL MCP TEST FAILED")
        print("=" * 60)
        print(type(error).__name__)
        print(str(error))

# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":
    asyncio.run(main())
