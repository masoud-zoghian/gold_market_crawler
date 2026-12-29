# PHASE 5.3.3.1 - GMAIL DRAFT TOOL DISCOVERY

import asyncio
import json
import sys
from pathlib import Path

# ==================================================
# PROJECT PATHS
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GMAIL_CLIENT_DIR = PROJECT_ROOT / "src" / "integrations" / "gmail_test"

if str(GMAIL_CLIENT_DIR) not in sys.path:
    sys.path.insert(0, str(GMAIL_CLIENT_DIR))

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# ==================================================
# EXISTING READ-ONLY CLIENT
# ==================================================

from src.integrations.gmail_client import gmail_mcp_session

# ==================================================
# DISCOVER DRAFT TOOLS
# ==================================================

async def discover_draft_tools():

    async with gmail_mcp_session() as session:

        result = await session.list_tools()
        print("\n" + "=" * 60)
        print("GMAIL MCP - DRAFT TOOL DISCOVERY")
        print("=" * 60)
        print(f"\nTotal server tools: {len(result.tools)}")

        draft_tools = []
        for tool in result.tools:
            name = tool.name.lower()

            if "draft" in name:
                draft_tools.append({
                    "name": tool.name,
                    "description": tool.description,
                    "inputSchema": tool.inputSchema,
                })

        print("\nDRAFT-RELATED TOOLS")
        print("=" * 60)

        if not draft_tools:
            print("No draft-related tools found.")

        for tool in draft_tools:
            print(f"\nTool: {tool['name']}")
            print(f"Description: {tool['description']}")
            print("\nInput Schema:")
            print(json.dumps(tool["inputSchema"], ensure_ascii=False, indent=4))

        print("\n" + "=" * 60)
        print("DISCOVERY COMPLETED")
        print("=" * 60)

        return draft_tools

# ==================================================
# MAIN
# ==================================================

if __name__ == "__main__":

    try:
        tools = asyncio.run(discover_draft_tools())
        print(f"\nDraft-related tools discovered: {len(tools)}")

    except Exception as exc:
        print("\nDISCOVERY FAILED")
        print(type(exc).__name__)
        print(str(exc))
