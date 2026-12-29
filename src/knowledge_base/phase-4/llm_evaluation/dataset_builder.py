# PHASE 4.10.3
# EVALUATION DATASET BUILDER

import json
from pathlib import Path
from typing import Any
from pydantic import BaseModel, ConfigDict, Field

# ==================================================
# 1. PATH CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[4]
OUTPUT_DIR = BASE_DIR / "data" / "benchmark" / "phase-4-llm-evaluation"
OUTPUT_FILE = OUTPUT_DIR / "evaluation_dataset.jsonl"

# ==================================================
# 2. DATASET CONFIGURATION
# ==================================================

DATASET_NAME = "RAG Evaluation Dataset"
DATASET_VERSION = "1.0"
PHASE = "4.10"
ACTIVITY = "4.10.3"

# No successful model answers are currently available.
# Therefore, this builder does not create evaluation samples.

# ==================================================
# 3. DATA MODELS
# ==================================================

class RetrievedChunk(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chunk_id: str
    text: str
    score: float | None = None
    source: str | None = None


class Citation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chunk_id: str
    claim: str | None = None


class EvaluationSample(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question_id: str
    question: str

    model_name: str
    generated_answer: str
    retrieved_chunks: list[RetrievedChunk]

    citations: list[Citation] = Field(default_factory=list)
    reference_answer: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

# ==================================================
# 4. DATASET METADATA
# ==================================================

def get_dataset_metadata() -> dict:
    return {
        "dataset_name": DATASET_NAME,
        "dataset_version": DATASET_VERSION,
        "phase": PHASE,
        "activity": ACTIVITY,

        "status": "empty_template",
        "evaluation_ready": False,
        "sample_count": 0,

        "reason": (
            "No successful generated answers are available "
            "from Phase 4.9."
        ),
    }

# ==================================================
# 5. SAMPLE VALIDATION
# ==================================================

def validate_sample(sample: dict) -> EvaluationSample:
    return EvaluationSample.model_validate(sample)

# ==================================================
# 6. DATASET VALIDATION
# ==================================================

def validate_dataset(samples: list[dict]) -> list[EvaluationSample]:
    validated_samples = []
    for index, sample in enumerate(samples):
        try:
            validated = validate_sample(sample)
            validated_samples.append(validated)

        except Exception as exc:
            raise ValueError(f"Invalid sample at index {index}: {exc}") from exc

    return validated_samples

# ==================================================
# 7. JSONL EXPORT
# ==================================================

def export_dataset(
    samples: list[EvaluationSample],
    output_file: Path = OUTPUT_FILE,
) -> Path:

    validated_samples = validate_dataset(
        [
            sample.model_dump(mode="json")
            for sample in samples
        ]
    )

    output_file.parent.mkdir(parents=True, exist_ok=True)
    with output_file.open("w", encoding="utf-8") as file:
        for sample in validated_samples:
            file.write(
                json.dumps(sample.model_dump(mode="json"), ensure_ascii=False)
                + "\n")

    return output_file

# ==================================================
# 8. EMPTY DATASET TEMPLATE
# ==================================================

def create_empty_dataset(output_file: Path = OUTPUT_FILE) -> Path:
    output_file.parent.mkdir(parents=True, exist_ok=True)

    # An empty JSONL file represents zero evaluation samples.
    output_file.write_text("", encoding="utf-8")
    return output_file

# ==================================================
# 9. DATASET STATUS
# ==================================================

def get_dataset_status(samples: list[EvaluationSample]) -> dict:
    return {
        **get_dataset_metadata(),
        "sample_count": len(samples),
        "evaluation_ready": len(samples) > 0,
        "status": ("ready" if samples else "empty_template"),
    }

# ==================================================
# 10. MODULE INTERFACE
# ==================================================

__all__ = [
    "RetrievedChunk",
    "Citation",
    "EvaluationSample",
    "get_dataset_metadata",
    "validate_sample",
    "validate_dataset",
    "export_dataset",
    "create_empty_dataset",
    "get_dataset_status",
]
