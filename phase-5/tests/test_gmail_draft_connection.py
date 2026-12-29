# PHASE 5.3.3.3 - GMAIL DRAFT CONNECTION TEST

import sys
import asyncio
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PHASE_5_DIR = PROJECT_ROOT / "phase-5"

sys.path.insert(0, str(PHASE_5_DIR))
from integrations.gmail_draft_adapter import gmail_draft_mcp_session


async def main():

    print("=" * 55)
    print("GMAIL DRAFT MCP CONNECTION TEST")
    print("=" * 55)

    async with gmail_draft_mcp_session() as session:

        result = await session.list_tools()
        tools = getattr(result, "tools", [])
        tool_names = [tool.name for tool in tools]

        print(f"Total tools: {len(tool_names)}")
        print(f"create_draft available: {'create_draft' in tool_names}")

        if "create_draft" not in tool_names:
            raise RuntimeError("create_draft tool not found")

        print("CONNECTION TEST: PASS")
        print("No draft was created.")
        print("No email was sent.")


if __name__ == "__main__":
    asyncio.run(main())
