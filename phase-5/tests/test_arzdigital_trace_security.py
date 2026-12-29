import json
import sys
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

# ==================================================
# PROJECT PATH CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PHASE5_DIR = PROJECT_ROOT / "phase-5"

if str(PHASE5_DIR) not in sys.path:
    sys.path.insert(0, str(PHASE5_DIR))

# ==================================================
# IMPORTS
# ==================================================

from schemas.tool_response import success_response
from integrations.arz_digital_adapter import log_adapter_trace


class TestArzDigitalTraceSecurity(unittest.TestCase):

    def test_trace_does_not_store_price_data(self):

        fake_response = success_response(
            tool="arz_digital",
            data={
                "rates": [
                    {
                        "slug": "gold-gerami-18",
                        "price_toman": 24805516,
                        "symbol": "GOLD18",
                    }
                ],
                "total_assets": 1,
                "unit": "Toman",
            },
            metadata={"source": "ArzDigital"},
        )

        with tempfile.TemporaryDirectory() as temp_dir:

            trace_path = Path(temp_dir) / "security-test.jsonl"

            with patch(
                "integrations.arz_digital_adapter.write_trace"
            ) as mocked_write:

                def capture_trace(**kwargs):
                    from orchestrator.trace_logger import write_trace as real_write
                    return real_write(**kwargs, trace_file=trace_path)

                mocked_write.side_effect = capture_trace

                log_adapter_trace(
                    response=fake_response,
                    duration_ms=12.5,
                    group="gold",
                    requested_assets=["gold-gerami-18"],
                )

            records = [
                json.loads(line)
                for line in trace_path.read_text(encoding="utf-8").splitlines()
            ]

            self.assertEqual(len(records), 1)
            output = records[0]["output"]

            self.assertTrue(output["response_valid"])
            self.assertFalse(output["data_logged"])

            trace_text = trace_path.read_text(encoding="utf-8")

            self.assertNotIn("24805516", trace_text)
            self.assertNotIn("GOLD18", trace_text)
            self.assertNotIn("price_toman", trace_text)

        print("ARZDIGITAL TRACE SECURITY TEST: PASS")


if __name__ == "__main__":
    unittest.main()
