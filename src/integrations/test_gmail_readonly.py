# تست امنیت و جست‌وجو (بررسی دو مورد قبل از خواندن ایمیل):
# 1) مسدود شدن ابزار غیرمجاز
# 2) ساختار ورودی ابزار search_threads را از خود سرور می‌گیریم تا پارامترهای جست‌وجو را حدس نزنیم.

import asyncio
import json
from pathlib import Path
from datetime import datetime

from zoneinfo import ZoneInfo
from gmail_client import call_gmail_tool, gmail_mcp_session

# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "gmail_test"
OUTPUT_FILE = OUTPUT_DIR / "gmail_readonly_test.json"

# ============================================================
# TEST 1 - BLOCKED TOOL
# ============================================================

async def test_blocked_tool():

    try:
        await call_gmail_tool("send_message", {})

    except PermissionError:
        return "PASS"

    return "FAIL"

# ============================================================
# TEST 2 - GET SEARCH THREADS SCHEMA
# ============================================================

async def get_search_schema():

    async with gmail_mcp_session() as session:
        result = await session.list_tools()
        for tool in result.tools:
            if tool.name == "search_threads":
                return tool.inputSchema

    raise RuntimeError("search_threads tool not found.")

# ============================================================
# SAVE JSON REPORT
# ============================================================

def save_report(blocked_test, search_schema):

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    report = {
        "metadata": {
            "source": "Google Gmail MCP",
            "test_type": "Read-only security test",
            "retrieved_at": datetime.now(
                ZoneInfo("Asia/Tehran")
            ).isoformat()
        },

        "test_results": {
            "blocked_tool_test": blocked_test,
            "search_schema_test": "PASS",
            "overall_status": (
                "success"
                if blocked_test == "PASS"
                else "failed"
            )
        },

        "read_only_permissions": {
            "allowed_tools": [
                "search_threads",
                "get_message",
                "get_thread"
            ],
            "blocked_operations": [
                "send_message",
                "create_draft",
                "update_draft",
                "delete_message",
                "modify_labels",
                "manage_filters"
            ]
        },

        "search_threads_schema": search_schema
    }

    OUTPUT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=4), encoding="utf-8")

    print("\nTEST REPORT SAVED")
    print(f"Output: {OUTPUT_FILE}")

# ============================================================
# MAIN
# ============================================================

async def main():
    print("=" * 60)
    print("GMAIL READ-ONLY SECURITY TEST")
    print("=" * 60)

    blocked_test = await test_blocked_tool()
    print(f"Blocked tool test: {blocked_test}")

    search_schema = await get_search_schema()
    print("Search schema test: PASS")

    save_report(blocked_test, search_schema)
    print("\nGMAIL READ-ONLY TEST COMPLETED")


if __name__ == "__main__":
    asyncio.run(main())
