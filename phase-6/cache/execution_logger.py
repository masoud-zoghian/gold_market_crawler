import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4

from dataclasses import asdict, is_dataclass
from decimal import Decimal
from enum import Enum

# ==================================================
# PATH CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RESULTS_FILE = PROJECT_ROOT / "reports-phase-6" / "phase-6-execution-results.json"

# ==================================================
# EXECUTION LOGGER
# ==================================================

class ExecutionLogger:
    SENSITIVE_KEYS = {
        "api_key",
        "apikey",
        "token",
        "access_token",
        "refresh_token",
        "password",
        "secret",
        "authorization",
    }

    def __init__(self, file_path=RESULTS_FILE):
        self.file_path = Path(file_path)
        self._lock = RLock()
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

        if not self.file_path.exists():
            self._save({
                "phase": "phase-6",
                "version": 1,
                "runs": [],
            })

    # ==================================================
    # SENSITIVE DATA FILTER
    # ==================================================

    def _sanitize(self, value):
        if is_dataclass(value) and not isinstance(value, type):
            return self._sanitize(asdict(value))

        if hasattr(value, "model_dump"):
            return self._sanitize(value.model_dump())

        if isinstance(value, Enum):
            return self._sanitize(value.value)

        if isinstance(value, Decimal):
            return int(value) if value == value.to_integral_value() else float(value)

        if isinstance(value, dict):
            result = {}

            for key, item in value.items():
                normalized_key = str(key).lower()

                if any(
                    sensitive in normalized_key
                    for sensitive in self.SENSITIVE_KEYS
                ):
                    result[key] = "[REDACTED]"
                else:
                    result[key] = self._sanitize(item)

            return result

        if isinstance(value, (list, tuple)):
            return [self._sanitize(item) for item in value]

        if isinstance(value, (str, int, float, bool)) or value is None:
            return value

        return str(value)

    # ==================================================
    # READ RESULTS
    # ==================================================

    def _read(self):
        if not self.file_path.exists():
            return {
                "phase": "phase-6",
                "version": 1,
                "runs": [],
            }

        with self.file_path.open("r", encoding="utf-8") as file:
            return json.load(file)

    # ==================================================
    # ATOMIC SAVE
    # ==================================================

    def _save(self, data):
        temporary_path = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                suffix=".tmp",
                dir=self.file_path.parent,
                delete=False,
            ) as file:
                temporary_path = Path(file.name)

                json.dump(data, file, ensure_ascii=False, indent=2)

                file.flush()
                os.fsync(file.fileno())

            os.replace(temporary_path, self.file_path)

        finally:
            if (
                temporary_path is not None
                and temporary_path.exists()
            ):
                temporary_path.unlink()

    # ==================================================
    # RECORD EXECUTION
    # ==================================================

    def record(
        self,
        tool,
        status,
        duration_ms,
        result=None,
        endpoint=None,
        request_id=None,
        cache_hit=False,
    ):
        with self._lock:
            data = self._read()

            record = {
                "request_id": request_id or str(uuid4()),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "endpoint": endpoint,
                "tool": tool,
                "status": status,
                "duration_ms": duration_ms,
                "cache_hit": bool(cache_hit),
                "result": self._sanitize(result),
            }

            data["runs"].append(record)
            self._save(data)
            return record["request_id"]
