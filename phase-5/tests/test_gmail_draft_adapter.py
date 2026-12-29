
# PHASE 5.3.3.2 - GMAIL DRAFT ADAPTER MOCK TESTS

import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

# --------------------------------------------------
# PROJECT PATH
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PHASE_5_DIR = PROJECT_ROOT / "phase-5"

if str(PHASE_5_DIR) not in sys.path:
    sys.path.insert(0, str(PHASE_5_DIR))

# --------------------------------------------------
# IMPORT ADAPTER
# --------------------------------------------------

from integrations.gmail_draft_adapter import GmailDraftAdapter

# --------------------------------------------------
# MOCK SESSION
# --------------------------------------------------

class MockSession:
    def __init__(self):
        self.call_tool = AsyncMock()

# --------------------------------------------------
# TEST CASES
# --------------------------------------------------

class TestGmailDraftAdapter(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.session = MockSession()
        self.adapter = GmailDraftAdapter(self.session)

        self.valid_payload = {
            "to": ["test@example.com"],
            "subject": "Mock Draft Test",
            "body": "This is a mock draft. It must not be sent."
        }

    # --------------------------------------------------
    # TEST 1: CONFIRMATION REQUIRED
    # --------------------------------------------------

    async def test_confirmation_required(self):

        with patch("integrations.gmail_draft_adapter.write_trace"):
            response = await self.adapter.create_draft(
                payload=self.valid_payload,
                confirmed=False
            )

        self.session.call_tool.assert_not_awaited()
        self.assertEqual(
            getattr(response.status, "value", response.status),
            "pending_confirmation"
        )

        print("PASS: Confirmation required; no Gmail tool call.")

    # --------------------------------------------------
    # TEST 2: INVALID INPUT
    # --------------------------------------------------

    async def test_invalid_input(self):

        invalid_payload = {
            "to": ["invalid-email"],
            "subject": "Invalid Test",
            "body": "Test"
        }

        with patch("integrations.gmail_draft_adapter.write_trace"):
            response = await self.adapter.create_draft(
                payload=invalid_payload,
                confirmed=True
            )

        self.session.call_tool.assert_not_awaited()

        self.assertEqual(
            getattr(response.status, "value", response.status),
            "error"
        )

        print("PASS: Invalid input rejected.")

    # --------------------------------------------------
    # TEST 3: ONLY CREATE_DRAFT IS CALLED
    # --------------------------------------------------

    async def test_confirmed_create_draft(self):

        mock_result = {
            "id": "mock-draft-id",
            "threadId": "mock-thread-id",
            "viewUrl": "https://example.com/mock-draft"
        }

        with (
            patch(
                "integrations.gmail_draft_adapter.write_trace"
            ),
            patch(
                "integrations.gmail_draft_adapter.extract_mcp_result",
                return_value=mock_result
            )
        ):
            self.session.call_tool.return_value = object()

            response = await self.adapter.create_draft(
                payload=self.valid_payload,
                confirmed=True
            )

        self.session.call_tool.assert_awaited_once_with(
            "create_draft",
            self.valid_payload
        )

        print("PASS: Only create_draft was called.")

        response_dict = response.to_dict()

        self.assertIn(
            "Draft created; not sent.",
            str(response_dict)
        )

        print("PASS: Expected success message verified.")

# --------------------------------------------------
# RUN TESTS
# --------------------------------------------------

if __name__ == "__main__":
    unittest.main(verbosity=2)
