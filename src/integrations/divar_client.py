# DIVAR MCP CLIENT
# CONNECTION TEST + MARKDOWN REPORT

import asyncio
from datetime import datetime
from pathlib import Path
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

# ==================================================
# CONFIGURATION
# ==================================================

DIVAR_MCP_URL = "https://divar-mcp.mmdju2.workers.dev/mcp"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = PROJECT_ROOT / "reports"
REPORT_FILE = REPORT_DIR / "divar_mcp_tools.md"

# ==================================================
# MARKDOWN HELPERS
# ==================================================

def escape_markdown(value):
    """Escape characters that can break Markdown tables."""
    return (
        str(value)
        .replace("|", "\\|")
        .replace("\n", " ")
        .replace("\r", " ")
    )


def get_parameter_type(parameter_schema):
    """Convert JSON Schema type into readable text."""

    param_type = parameter_schema.get("type", "unknown")
    if param_type == "array":
        item_type = parameter_schema.get("items", {}).get("type", "any")
        param_type = f"array[{item_type}]"

    elif param_type == "object":
        param_type = "object"

    enum_values = parameter_schema.get("enum")
    if enum_values:
        enum_text = ", ".join(str(value) for value in enum_values)
        param_type += f" (values: {enum_text})"

    return param_type

# ==================================================
# BUILD MARKDOWN REPORT
# ==================================================

def create_markdown_report(tools):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = []

    # --------------------------------------------------
    # REPORT HEADER
    # --------------------------------------------------

    lines.extend([
        "# Divar MCP - Available Tools Report",
        "",
        "## 1. Connection Information",
        "",
        "| Item | Value |",
        "|---|---|",
        f"| Server URL | `{DIVAR_MCP_URL}` |",
        "| Connection status | SUCCESS |",
        f"| Available tools | {len(tools)} |",
        f"| Generated at | {generated_at} |",
        "",
        "---",
        "",
        "## 2. Tools Overview",
        "",
        "| No. | Tool Name | Description |",
        "|---:|---|---|",
    ])

    for index, tool in enumerate(tools, start=1):
        description = escape_markdown(tool.description or "No description")
        lines.append(f"| {index} | `{tool.name}` | {description} |")

    lines.extend([
        "",
        "---",
        "",
        "## 3. Detailed Tool Documentation",
        "",
    ])

    # --------------------------------------------------
    # TOOL DETAILS
    # --------------------------------------------------

    for index, tool in enumerate(tools, start=1):

        schema = tool.inputSchema or {}
        properties = schema.get("properties", {})
        required_fields = schema.get("required", [])
        lines.extend([
            f"### {index}. `{tool.name}`",
            "",
            "**Description:**",
            "",
            tool.description or "No description available.",
            "",
        ])

        if not properties:
            lines.extend(["This tool does not require input parameters.","",])

        else:
            lines.extend([
                "#### Input Parameters",
                "",
                "| Parameter | Type | Required | Description |",
                "|---|---|---|---|",
            ])

            for param_name, param_schema in properties.items():
                param_type = get_parameter_type(param_schema)
                required = (
                    "Yes"
                    if param_name in required_fields
                    else "No"
                )

                description = escape_markdown(param_schema.get("description", "-"))
                lines.append(
                    f"| `{param_name}` | {param_type} | "
                    f"{required} | {description} |"
                )

            lines.append("")

        lines.extend(["**Required fields:**", ""])

        if required_fields:
            for field in required_fields:
                lines.append(f"- `{field}`")
        else:
            lines.append("- None")

        lines.extend([
            "",
            "---",
            "",
        ])

    # --------------------------------------------------
    # GENERAL NOTES
    # --------------------------------------------------

    lines.extend([
        "## 4. General Notes",
        "",
        "- This report documents the tools discovered from the MCP server.",
        "- Tool descriptions and parameter schemas are taken from the server response.",
        "- Required parameters are distinguished from optional parameters.",
        "- This test only initialized the connection and listed available tools.",
        "- No advertisement search or modification was performed.",
        "",
        "## 5. Test Result",
        "",
        "**Status: SUCCESS**",
        "",
        f"Successfully discovered {len(tools)} tools from Divar MCP.",
        "",
    ])

    # --------------------------------------------------
    # WRITE REPORT
    # --------------------------------------------------

    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")
    return REPORT_FILE

# ==================================================
# CONNECT TO DIVAR MCP
# ==================================================

async def test_divar_connection():

    print("=" * 55)
    print("CONNECTING TO DIVAR MCP")
    print("=" * 55)

    try:
        async with streamable_http_client(
            DIVAR_MCP_URL
        ) as (read_stream, write_stream, get_session_id):

            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                print("\nConnection established successfully.")

                # Get available tools
                tools_result = await session.list_tools()
                tools = tools_result.tools
                print(f"\nAvailable tools: {len(tools)}")

                # Create Markdown report
                report_path = create_markdown_report(tools)
                print("\n" + "=" * 55)
                print("DIVAR MCP REPORT CREATED")
                print("=" * 55)
                print(f"Tools documented: {len(tools)}")
                print(f"Report path: {report_path}")
                print("\nDIVAR MCP TEST COMPLETED SUCCESSFULLY")

    except Exception as error:
        print("\n" + "=" * 55)
        print("DIVAR MCP CONNECTION FAILED")
        print("=" * 55)
        print(f"Error type: {type(error).__name__}")
        print(f"Error message: {error}")

# ==================================================
# MAIN
# ==================================================

if __name__ == "__main__":
    asyncio.run(test_divar_connection())
