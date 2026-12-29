# احراز هویت Google و اتصال اولیه MCP را پیاده‌سازی می‌کنیم.
# هنوز هیچ ایمیلی خوانده نمی‌شود و هیچ ابزار Gmail اجرا نخواهد شد؛ فقط اتصال برقرار می‌شود 
# و فهرست ابزارهای سرور را می‌گیریم.

# ============================================================
# GMAIL MCP CLIENT
# Google OAuth Authentication + MCP Connection
# ============================================================

import json
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
import httpx

from contextlib import asynccontextmanager
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_ROOT / "config"

OAUTH_CLIENT_FILE = CONFIG_DIR / "gmail_oauth_client.json"
TOKEN_FILE = CONFIG_DIR / "gmail_token.json"

GMAIL_MCP_URL = "https://gmailmcp.googleapis.com/mcp/v1self"
GMAIL_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
SCOPES = [GMAIL_SCOPE]

# ============================================================
# READ-ONLY TOOL ALLOWLIST
# ============================================================

ALLOWED_TOOLS = {
    "search_threads",
    "get_message",
    "get_thread",
}

# ============================================================
# GOOGLE OAUTH AUTHENTICATION
# ============================================================

def get_google_credentials():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    credentials = None

    # Load previously saved token
    if TOKEN_FILE.exists():
        credentials = Credentials.from_authorized_user_file(
            str(TOKEN_FILE),
            SCOPES
        )

    # Refresh expired token if possible
    if credentials and credentials.expired and credentials.refresh_token:
        print("Refreshing Google access token...")
        credentials.refresh(Request())

    # Start OAuth flow if no valid token exists
    if not credentials or not credentials.valid:
        if not OAUTH_CLIENT_FILE.exists():
            raise FileNotFoundError(f"OAuth client file not found: {OAUTH_CLIENT_FILE}")

        print("Starting Google OAuth authentication...")
        flow = InstalledAppFlow.from_client_secrets_file(
            str(OAUTH_CLIENT_FILE),
            scopes=SCOPES
        )

        credentials = flow.run_local_server(
            port=0,
            access_type="offline",
            prompt="consent"
        )

    # Verify required read-only scope
    if not credentials.has_scopes(SCOPES):
        raise RuntimeError(
            "The saved Google token does not contain "
            "the required gmail.readonly scope. "
            "Re-authentication is required."
        )

    # Save token locally
    TOKEN_FILE.write_text( credentials.to_json(), encoding="utf-8")
    print("Google OAuth authentication successful.")
    return credentials

# ============================================================
# CONNECT TO GMAIL MCP SERVER
# ============================================================

async def connect_gmail_mcp():

    credentials = get_google_credentials()
    headers = {"Authorization": f"Bearer {credentials.token}"}
    print("\nConnecting to Gmail MCP server...")

    # Create a custom HTTP client with OAuth headers
    async with httpx.AsyncClient(
        headers=headers,
        timeout=httpx.Timeout(30.0, read=300.0)
    ) as http_client:

        async with streamable_http_client(
            GMAIL_MCP_URL,
            http_client=http_client
        ) as (read_stream, write_stream, get_session_id):

            async with ClientSession(read_stream, write_stream) as session:

                # Initialize MCP session
                await session.initialize()
                print("MCP connection established.")

                # Discover server tools
                result = await session.list_tools()
                print("\nAvailable Gmail MCP tools:")
                print("=" * 60)

                for tool in result.tools:
                    status = ("ALLOWED" if tool.name in ALLOWED_TOOLS else "BLOCKED")
                    print(f"{tool.name} [{status}]")
                    print(f"Description: {tool.description or 'N/A'}")
                    print("-" * 60)

                # Verify required read-only tools
                available_names = {tool.name for tool in result.tools}

                allowed_available = (available_names & ALLOWED_TOOLS)

                missing_tools = (ALLOWED_TOOLS - available_names)

                print("\nREAD-ONLY TOOL SUMMARY")
                print("=" * 60)
                print(
                    f"Available allowed tools: "
                    f"{len(allowed_available)}"
                )

                print(
                    f"Missing allowed tools: "
                    f"{len(missing_tools)}"
                )

                if missing_tools:
                    print("Missing:", ", ".join(sorted(missing_tools)))
                
                # Prepare detailed tool information for JSON export
                tool_details = []
                for tool in result.tools:
                    tool_details.append({
                        "name": tool.name,
                        "access": ("ALLOWED" if tool.name in ALLOWED_TOOLS else "BLOCKED"),
                        "description": tool.description or ""
                    })

                return {
                    "available_tools": sorted(available_names),
                    "allowed_tools": sorted(allowed_available),
                    "missing_tools": sorted(missing_tools),
                    "tools": tool_details
                }

# END OF GMAIL MCP CLIENT
# ============================================================

# ============================================================
# GMAIL MCP - READ ONLY EXECUTION
# ============================================================

@asynccontextmanager
async def gmail_mcp_session():

    # GOOGLE AUTHENTICATION 
    credentials = get_google_credentials()

    if not credentials.has_scopes(SCOPES):
        raise PermissionError("Gmail read-only OAuth scope is missing.")

    if not credentials.token:
        raise PermissionError("Google access token is unavailable.")

    headers = {"Authorization": f"Bearer {credentials.token}"}

    # HTTP CONNECTION 
    async with httpx.AsyncClient(
        headers=headers,
        timeout=httpx.Timeout(30.0, read=300.0)
    ) as http_client:

        async with streamable_http_client(
            GMAIL_MCP_URL,
            http_client=http_client
        ) as (read_stream, write_stream, get_session_id):

            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                yield session

# ============================================================
# SAFE GMAIL TOOL CALL
# ============================================================

async def call_gmail_tool(tool_name, arguments):

    # ENFORCE READ-ONLY ALLOWLIST 
    if tool_name not in ALLOWED_TOOLS:
        raise PermissionError(
            f"Tool '{tool_name}' is blocked. Only approved read-only Gmail tools are allowed."
        )

    # EXECUTE APPROVED TOOL
    async with gmail_mcp_session() as session:
        result = await session.call_tool(tool_name, arguments)
        return result
