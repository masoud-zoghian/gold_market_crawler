# PHASE 5.3.3.2 - GMAIL DRAFT ADAPTER
# Draft Creation Only

import json
import re
import sys
import time

from pathlib import Path
from contextlib import asynccontextmanager
from email.utils import parseaddr

import httpx

from google.auth.transport.requests import Request
from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

# ============================================================
# PROJECT PATHS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PHASE5_DIR = PROJECT_ROOT / "phase-5"

CONFIG_DIR = PROJECT_ROOT / "config"

OAUTH_CLIENT_FILE = CONFIG_DIR / "gmail_oauth_client.json"
TOKEN_FILE = CONFIG_DIR / "gmail_draft_token.json"

GMAIL_MCP_URL = "https://gmailmcp.googleapis.com/mcp/v1self"

GMAIL_DRAFT_SCOPE = (
    "https://www.googleapis.com/auth/gmail.drafts.create"
)

SCOPES = [GMAIL_DRAFT_SCOPE]

# ============================================================
# PHASE 5 IMPORTS
# ============================================================

if str(PHASE5_DIR) not in sys.path:
    sys.path.insert(0, str(PHASE5_DIR))

from schemas.tool_response import (
    success_response,
    error_response,
    pending_confirmation_response,
    validate_tool_response,
)

from orchestrator.trace_logger import write_trace

# ============================================================
# TOOL CONFIGURATION
# ============================================================

TOOL_NAME = "gmail_create_draft"
ALLOWED_GMAIL_TOOLS = {"create_draft"}

ALLOWED_ARGUMENTS = {
    "to",
    "cc",
    "bcc",
    "subject",
    "body",
    "htmlBody",
    "includeSignature",
    "replyToMessageId",
    "attachments",
}

# ============================================================
# GOOGLE OAUTH
# ============================================================

def get_draft_credentials():

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    credentials = None
    if TOKEN_FILE.exists():

        credentials = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

        # Reject tokens without the exact required scope.
        if not credentials.has_scopes(SCOPES):
            credentials = None

    if credentials and credentials.expired and credentials.refresh_token:

        try:
            credentials.refresh(Request())

        except RefreshError:
            credentials = None

    if not credentials or not credentials.valid:
        if not OAUTH_CLIENT_FILE.exists():
            raise FileNotFoundError(f"OAuth client file not found: {OAUTH_CLIENT_FILE}")

        flow = InstalledAppFlow.from_client_secrets_file(
            str(OAUTH_CLIENT_FILE),
            scopes=SCOPES,
        )

        credentials = flow.run_local_server(
            port=0,
            access_type="offline",
            prompt="consent",
        )

    if not credentials.has_scopes(SCOPES):
        raise PermissionError("Required gmail.drafts.create scope is missing.")

    if not credentials.token:
        raise PermissionError("Google access token is unavailable.")

    TOKEN_FILE.write_text(credentials.to_json(), encoding="utf-8")

    return credentials

# ============================================================
# GMAIL MCP SESSION
# ============================================================

@asynccontextmanager
async def gmail_draft_mcp_session():

    credentials = get_draft_credentials()
    headers = {"Authorization": f"Bearer {credentials.token}"}

    async with httpx.AsyncClient(
        headers=headers,
        timeout=httpx.Timeout(30.0, read=300.0),
    ) as http_client:

        async with streamable_http_client(
            GMAIL_MCP_URL,
            http_client=http_client,
        ) as (read_stream, write_stream, get_session_id):

            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                yield session

# ============================================================
# INPUT VALIDATION
# ============================================================

def validate_email_address(value):

    if not isinstance(value, str):
        return False

    _, address = parseaddr(value)

    if address != value.strip():
        return False

    return bool(
        re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+",
            address,
        )
    )


def validate_draft_input(payload):
    if not isinstance(payload, dict):
        raise ValueError("Draft input must be a dictionary.")

    unknown_fields = set(payload) - ALLOWED_ARGUMENTS
    if unknown_fields:
        raise ValueError(f"Unsupported fields: {sorted(unknown_fields)}")

    recipients = []
    for field in ("to", "cc", "bcc"):

        values = payload.get(field, [])
        if not isinstance(values, list):
            raise ValueError(f"{field} must be a list.")

        for address in values:

            if not validate_email_address(address):
                raise ValueError(f"Invalid email address in {field}.")

            recipients.append(address)

    if not recipients:
        raise ValueError("At least one recipient is required.")

    subject = payload.get("subject")
    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("Subject cannot be empty.")

    body = payload.get("body")
    html_body = payload.get("htmlBody")

    if not (isinstance(body, str) and body.strip()) and not (
        isinstance(html_body, str) and html_body.strip()
    ):
        raise ValueError("Either body or htmlBody must contain content.")

    if "includeSignature" in payload:
        if not isinstance(payload["includeSignature"], bool):
            raise ValueError("includeSignature must be boolean.")

    attachments = payload.get("attachments", [])
    if not isinstance(attachments, list):
        raise ValueError("attachments must be a list.")

    for attachment in attachments:
        if not isinstance(attachment, dict):
            raise ValueError("Invalid attachment structure.")

        if not isinstance(attachment.get("content"), str):
            raise ValueError("Attachment must contain base64 content.")

    return {
        "recipient_count": len(recipients),
        "has_html_body": bool(html_body),
        "attachment_count": len(attachments),
    }

# ============================================================
# MCP RESULT PARSER
# ============================================================

def extract_mcp_result(result):
    if getattr(result, "isError", False):
        messages = [
            item.text
            for item in getattr(result, "content", [])
            if hasattr(item, "text")
        ]

        raise RuntimeError("Gmail MCP error: " + " ".join(messages))

    structured = getattr(result, "structuredContent", None)
    if isinstance(structured, dict):
        return structured

    messages = [
        item.text
        for item in getattr(result, "content", [])
        if hasattr(item, "text")
    ]

    if not messages:
        return {}

    if len(messages) == 1:

        try:
            return json.loads(messages[0])
        except json.JSONDecodeError:
            return {"message": messages[0]}

    return {"content": messages}

# ============================================================
# GMAIL DRAFT ADAPTER
# ============================================================

class GmailDraftAdapter:
    def __init__(self, session):
        self.session = session

    async def create_draft(
        self,
        payload,
        confirmed=False,
        request_id=None,
    ):

        started_at = time.perf_counter()

        # ----------------------------------------------------
        # VALIDATE INPUT
        # ----------------------------------------------------

        try:
            input_metadata = validate_draft_input(payload)

        except (ValueError, TypeError) as exc:
            response = error_response(
                tool=TOOL_NAME,
                code="INVALID_DRAFT_INPUT",
                message=str(exc),
            )

            validate_tool_response(response)
            return response

        # ----------------------------------------------------
        # REQUIRE EXPLICIT CONFIRMATION
        # ----------------------------------------------------

        if confirmed is not True:
            write_trace(
                tool=TOOL_NAME,
                status="pending_confirmation",
                request_id=request_id,
                route="GMAIL_DRAFT",
                input_data=input_metadata,
                output_data={
                    "tool_called": False,
                },
                metadata={
                    "reason": "explicit_confirmation_required",
                },
            )

            response = pending_confirmation_response(
                tool=TOOL_NAME,
                message=(
                    "Explicit user confirmation is required "
                    "before creating the Gmail draft."
                ),
            )

            validate_tool_response(response)

            return response

        # ----------------------------------------------------
        # EXECUTE ONLY ALLOWED TOOL
        # ----------------------------------------------------

        try:
            if "create_draft" not in ALLOWED_GMAIL_TOOLS:
                raise PermissionError("Gmail tool is not allowed.")

            result = await self.session.call_tool("create_draft", payload)
            draft_data = extract_mcp_result(result)
            duration_ms = (time.perf_counter() - started_at) * 1000

            write_trace(
                tool=TOOL_NAME,
                status="success",
                duration_ms=duration_ms,
                request_id=request_id,
                route="GMAIL_DRAFT",
                input_data=input_metadata,
                output_data={
                    "draft_created": True,
                    "draft_id": draft_data.get("id"),
                    "thread_id": draft_data.get("threadId"),
                },
                metadata={
                    "sent": False,
                },
            )

            response = success_response(
                tool=TOOL_NAME,
                data={
                    "message": "Draft created; not sent.",
                    "draft_id": draft_data.get("id"),
                    "thread_id": draft_data.get("threadId"),
                    "view_url": draft_data.get("viewUrl"),
                },
                metadata={
                    "source": "gmail_mcp",
                    "route": "GMAIL_DRAFT",
                    "sent": False,
                },
            )

            validate_tool_response(response)
            return response

        except Exception as exc:
            duration_ms = (time.perf_counter() - started_at) * 1000

            write_trace(
                tool=TOOL_NAME,
                status="error",
                duration_ms=duration_ms,
                request_id=request_id,
                route="GMAIL_DRAFT",
                input_data=input_metadata,
                output_data={
                    "draft_created": False,
                },
                metadata={
                    "error_type": type(exc).__name__,
                },
            )

            response = error_response(
                tool=TOOL_NAME,
                code="GMAIL_DRAFT_CREATION_FAILED",
                message=str(exc),
                retryable=True,
            )

            validate_tool_response(response)

            return response

# ============================================================
# END OF GMAIL DRAFT ADAPTER
# ============================================================
