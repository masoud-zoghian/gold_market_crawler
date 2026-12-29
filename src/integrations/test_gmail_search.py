import asyncio
import json
from pathlib import Path
from datetime import datetime

from zoneinfo import ZoneInfo
from gmail_client import call_gmail_tool

# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "gmail_test"
OUTPUT_FILE = OUTPUT_DIR / "gmail_search_test.json"

# ============================================================
# GMAIL SEARCH CONFIG
# ============================================================

SEARCH_ARGUMENTS = {
    "query": "newer_than:30d",
    "pageSize": 5,
    "view": "THREAD_VIEW_METADATA_ONLY",
    "includeTrash": False
}

# ============================================================
# CONVERT MCP RESPONSE TO JSON
# ============================================================

def extract_response(result):

    # STRUCTURED CONTENT
    structured_content = getattr(result, "structuredContent", None)

    if structured_content is not None:
        return structured_content

    # TEXT CONTENT BLOCKS 
    extracted_blocks = []
    for block in result.content:
        block_text = getattr(block, "text", None)

        if block_text:
            try:
                extracted_blocks.append(json.loads(block_text))

            except json.JSONDecodeError:
                extracted_blocks.append({"text": block_text})

        else:
            extracted_blocks.append(
                block.model_dump(mode="json")
                if hasattr(block, "model_dump")
                else str(block)
            )

    if len(extracted_blocks) == 1:
        return extracted_blocks[0]

    return extracted_blocks

# ============================================================
# FIND THREADS IN RESPONSE
# ============================================================

def find_threads(data):

    if isinstance(data, dict):
        for key in ("threads", "results"):
            value = data.get(key)
            if isinstance(value, list):
                return value

        for value in data.values():
            found = find_threads(value)
            if found is not None:
                return found

    elif isinstance(data, list):
        for item in data:
            found = find_threads(item)
            if found is not None:
                return found

    return None

# ============================================================
# GMAIL SEARCH
# ============================================================

async def run_search_test():
    print("Searching Gmail...")
    print("Query:", SEARCH_ARGUMENTS["query"])
    print("Maximum threads:", SEARCH_ARGUMENTS["pageSize"])

    result = await call_gmail_tool("search_threads", SEARCH_ARGUMENTS)

    if result.isError:
        raise RuntimeError("Gmail search returned an error.")

    response = extract_response(result)

    if response is None:
        raise RuntimeError("Gmail returned an empty response.")

    threads = find_threads(response)

    if threads is None:
        raise RuntimeError("Could not identify the threads array. The response will be inspected separately.")

    return response, threads

# ============================================================
# SAVE JSON REPORT
# ============================================================

def save_report(response, threads):

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    report = {
        "metadata": {
            "source": "Google Gmail MCP",
            "test_type": "Read-only Gmail search",
            "retrieved_at": datetime.now(ZoneInfo("Asia/Tehran")).isoformat()
        },

        "search": {
            "query": SEARCH_ARGUMENTS["query"],
            "maximum_threads": SEARCH_ARGUMENTS["pageSize"],
            "view": SEARCH_ARGUMENTS["view"],
            "include_trash": SEARCH_ARGUMENTS["includeTrash"]
        },

        "summary": {
            "status": "success",
            "total_threads_returned": len(threads),
            "maximum_threads_requested": SEARCH_ARGUMENTS["pageSize"]
        },

        "threads": threads,
        "server_response": response,
        "data_policy": {
            "full_email_bodies_requested": False,
            "view": "THREAD_VIEW_METADATA_ONLY"
        }
    }

    OUTPUT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=4, default=str), encoding="utf-8")

    print("\nTEST REPORT SAVED")
    print("Output:", OUTPUT_FILE)

# ============================================================
# MAIN
# ============================================================

async def main():
    print("=" * 60)
    print("GMAIL SEARCH TEST")
    print("=" * 60)

    try:
        response, threads = await run_search_test()
        save_report(response, threads)
        print("\nSEARCH RESULTS")
        print("=" * 60)
        print("Threads returned:", len(threads))

        for index, thread in enumerate(threads, start=1):
            print(f"\nThread {index}")
            if isinstance(thread, dict):
                print("ID:", thread.get("id", "N/A"))
                print("Subject:", thread.get("subject", "N/A"))
                print("Sender:", thread.get("sender", "N/A"))
                print("Date:", thread.get("date", "N/A"))

        print("\nGMAIL SEARCH TEST COMPLETED SUCCESSFULLY")

    except Exception as error:
        print("\nGMAIL SEARCH TEST FAILED")
        print(type(error).__name__)
        print(str(error))


if __name__ == "__main__":
    asyncio.run(main())
