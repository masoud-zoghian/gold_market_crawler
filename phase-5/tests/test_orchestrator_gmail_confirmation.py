import sys
import unittest
from pathlib import Path
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, Mock, patch

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PHASE5_DIR = PROJECT_ROOT / "phase-5"
ORCHESTRATOR_DIR = PHASE5_DIR / "orchestrator"

sys.path.insert(0, str(PHASE5_DIR))
sys.path.insert(0, str(ORCHESTRATOR_DIR))

from ORCHESTRATOR import Orchestrator


class TestOrchestratorGmailConfirmation(unittest.IsolatedAsyncioTestCase):

    async def test_confirmed_request_calls_only_create_draft(self):

        fake_session = object()
        expected_response = Mock(name="expected_response")

        @asynccontextmanager
        async def fake_gmail_session():
            yield fake_session

        mock_adapter = Mock()
        mock_adapter.create_draft = AsyncMock(
            return_value=expected_response
        )

        with (
            patch(
                "ORCHESTRATOR.gmail_draft_mcp_session",
                new=fake_gmail_session,
            ),
            patch(
                "ORCHESTRATOR.GmailDraftAdapter",
                return_value=mock_adapter,
            ),
        ):

            orchestrator = Orchestrator()

            with patch.object(
                orchestrator,
                "_finish",
                return_value=expected_response,
            ) as mock_finish:

                response = await orchestrator.create_gmail_draft(
                    payload={
                        "to": ["test@example.com"],
                        "subject": "Mock Test",
                        "body": "Confirmation test",
                    },
                    confirmed=True,
                    request_id="mock-confirmation-test",
                )

        mock_adapter.create_draft.assert_awaited_once()

        call_kwargs = mock_adapter.create_draft.await_args.kwargs

        self.assertIs(call_kwargs["payload"]["to"][0], "test@example.com")
        self.assertIs(call_kwargs["confirmed"], True)
        self.assertEqual(
            call_kwargs["request_id"],
            "mock-confirmation-test",
        )

        mock_finish.assert_called_once()
        self.assertIs(response, expected_response)

        print("\nCONFIRMED GMAIL MOCK TEST: PASS")


if __name__ == "__main__":
    unittest.main(verbosity=2)
