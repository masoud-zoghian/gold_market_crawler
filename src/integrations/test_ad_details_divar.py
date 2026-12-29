import asyncio
import json
from pathlib import Path
from datetime import datetime

from zoneinfo import ZoneInfo
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

# ==================================================
#  CONFIGURATION
# ==================================================

DIVAR_MCP_URL = "https://divar-mcp.mmdju2.workers.dev/mcp"
AD_TOKEN = "Qa4f00Ci"
DETAIL_LEVEL = "full"
TEHRAN_TIMEZONE = ZoneInfo("Asia/Tehran")

# ==================================================
# OUTPUT PATHS
# ==================================================

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "divar_test"
OUTPUT_FILE = OUTPUT_DIR / f"ad_details_{AD_TOKEN}.json"

# ==================================================
# EXTRACT RESPONSE
# ==================================================

def extract_response(result):
    structured_content = getattr(result, "structuredContent", None)
    if structured_content:
        return structured_content

    text_parts = [
        item.text
        for item in result.content
        if hasattr(item, "text")
    ]

    if not text_parts:
        raise ValueError("No response data received.")

    raw_text = "\n".join(text_parts)

    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        return {"raw_response": raw_text}

# ==================================================
# SAVE JSON
# ==================================================

def save_json_report(data):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)

    print("\nJSON report saved successfully.")
    print(f"File: {OUTPUT_FILE}")

# ==================================================
# TEST AD_DETAILS 
# ==================================================

async def test_ad_details():
    print("=" * 60)
    print("DIVAR MCP - AD DETAILS TEST")
    print("=" * 60)

    try:
        async with streamable_http_client(DIVAR_MCP_URL) as (
            read_stream,
            write_stream,
            get_session_id
        ):

            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                print("\nConnection established.")
                print(f"Ad token: {AD_TOKEN}")

                # CALL AD_DETAILS 
                result = await session.call_tool(
                    "ad_details",
                    {
                        "token": AD_TOKEN,
                        "detail": DETAIL_LEVEL
                    }
                )

                if result.isError:
                    raise RuntimeError("Divar ad_details returned an error.")

                response_data = extract_response(result)

                # BUILD REPORT
                report = {
                    "metadata": {
                        "source": "Divar",
                        "tool": "ad_details",
                        "token": AD_TOKEN,
                        "detail_level": DETAIL_LEVEL,
                        "retrieved_at": datetime.now(
                            TEHRAN_TIMEZONE
                        ).isoformat(),
                        "test_status": "success"
                    },
                    "data": response_data
                }

                # SAVE REPORT
                save_json_report(report)
                print("\nTEST COMPLETED SUCCESSFULLY.")

    except Exception as error:
        print("\nTEST FAILED:")
        print(type(error).__name__, error)

# ==================================================
#  MAIN
# ==================================================

if __name__ == "__main__":
    asyncio.run(test_ad_details())
