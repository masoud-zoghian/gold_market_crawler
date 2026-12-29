# PHASE 4.10.4
# HUMAN EVALUATION

import csv
import json
from pathlib import Path
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from evaluation_protocol import (
    METRICS,
    SCORE_MIN,
    SCORE_MAX,
)

# ==================================================
# 1. CONFIGURATION
# ==================================================

PHASE = "4.10"
ACTIVITY = "4.10.4"
EVALUATION_METHOD = "human"
EVALUATION_VERSION = "1.0"

BASE_DIR = Path(__file__).resolve().parents[4]
OUTPUT_DIR = BASE_DIR / "data" / "benchmark" / "phase-4-llm-evaluation" / "human"

JSONL_FILE = OUTPUT_DIR / "human_evaluations.jsonl"
CSV_FILE = OUTPUT_DIR / "human_evaluations.csv"

# ==================================================
# 2. METRIC SCORE MODEL
# ==================================================

class HumanMetricScore(BaseModel):

    model_config = ConfigDict(extra="forbid")
    score: int = Field(ge=SCORE_MIN, le=SCORE_MAX)
    explanation: str = Field(min_length=1)

    @field_validator("explanation")
    @classmethod

    def validate_explanation(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Score explanation cannot be empty.")

        return value

# ==================================================
# 3. HUMAN EVALUATION RECORD
# ==================================================

class HumanEvaluationRecord(BaseModel):

    model_config = ConfigDict(extra="forbid")
    evaluation_id: str = Field(min_length=1)
    question_id: str = Field(min_length=1)

    model_name: str = Field(min_length=1)
    evaluator_id: str = Field(min_length=1)
    scores: dict[str, HumanMetricScore]

    overall_comment: str = ""
    evaluation_method: Literal["human"] = "human"
    evaluation_version: str = EVALUATION_VERSION

    @model_validator(mode="after")
    def validate_metrics(self):

        expected_metrics = set(METRICS.keys())
        provided_metrics = set(self.scores.keys())

        if provided_metrics != expected_metrics:
            missing = expected_metrics - provided_metrics
            unexpected = provided_metrics - expected_metrics

            raise ValueError(
                f"Invalid metric set. "
                f"Missing: {sorted(missing)}; "
                f"Unexpected: {sorted(unexpected)}"
            )

        return self

# ==================================================
# 4. EVALUATION FORM STRUCTURE
# ==================================================

def get_human_evaluation_form() -> dict:
    """
    Return the structure of the human evaluation form.
    This function does not create evaluation records
    or assign scores.
    """

    return {
        "phase": PHASE,
        "activity": ACTIVITY,
        "evaluation_method": EVALUATION_METHOD,

        "required_fields": [
            "evaluation_id",
            "question_id",
            "model_name",
            "evaluator_id",
            "scores",
        ],

        "metrics": {
            metric_name: {
                "description": metric.description,
                "score_direction": metric.score_direction,
                "minimum_score": SCORE_MIN,
                "maximum_score": SCORE_MAX,
                "explanation_required": True,
            }
            for metric_name, metric in METRICS.items()
        },

        "general_instructions": [
            "Evaluate only the provided generated answer.",
            "Use retrieved evidence when evaluating faithfulness.",
            "Evaluate each metric independently.",
            "Provide an explanation for every score.",
            "Do not invent missing information.",
        ],
    }

# ==================================================
# 5. RECORD VALIDATION
# ==================================================

def validate_human_evaluation(data: dict) -> HumanEvaluationRecord:
    """
    Validate one human evaluation record.
    No evaluation or score generation is performed.
    """
    return HumanEvaluationRecord.model_validate(data)

# ==================================================
# 6. BATCH VALIDATION
# ==================================================

def validate_evaluation_records(records: list[dict]) -> list[HumanEvaluationRecord]:

    validated_records = []
    for index, record in enumerate(records):
        try:
            validated_records.append(validate_human_evaluation(record))

        except Exception as exc:
            raise ValueError(
                f"Invalid evaluation record "
                f"at index {index}: {exc}"
            ) from exc

    return validated_records

# ==================================================
# 7. JSONL EXPORT
# ==================================================

def export_human_evaluations_jsonl(
    records: list[HumanEvaluationRecord],
    output_file: Path = JSONL_FILE,
) -> Path:

    validated_records = validate_evaluation_records(
        [
            record.model_dump(mode="json")
            for record in records
        ]
    )

    output_file.parent.mkdir(parents=True, exist_ok=True)
    with output_file.open("w", encoding="utf-8") as file:
        for record in validated_records:
            file.write(
                json.dumps(
                    record.model_dump(mode="json"),
                    ensure_ascii=False,
                )
                + "\n"
            )

    return output_file

# ==================================================
# 8. CSV EXPORT
# ==================================================

def export_human_evaluations_csv(
    records: list[HumanEvaluationRecord],
    output_file: Path = CSV_FILE,
) -> Path:

    validated_records = validate_evaluation_records(
        [
            record.model_dump(mode="json")
            for record in records
        ]
    )

    fieldnames = [
        "evaluation_id",
        "question_id",
        "model_name",
        "evaluator_id",
        *METRICS.keys(),
        "overall_comment",
        "evaluation_method",
        "evaluation_version",
    ]

    output_file.parent.mkdir(parents=True, exist_ok=True)
    with output_file.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

        for record in validated_records:
            row = {
                "evaluation_id": record.evaluation_id,
                "question_id": record.question_id,
                "model_name": record.model_name,
                "evaluator_id": record.evaluator_id,
                "overall_comment": record.overall_comment,
                "evaluation_method": record.evaluation_method,
                "evaluation_version": record.evaluation_version,
            }

            for metric_name, metric_score in record.scores.items():
                row[metric_name] = metric_score.score

            writer.writerow(row)

    return output_file

# ==================================================
# 9. EMPTY TEMPLATE HEADERS
# ==================================================

def export_empty_csv_template(output_file: Path = CSV_FILE) -> Path:
    """
    Create a header-only CSV template.
    No questions, answers or scores are inserted.
    """

    fieldnames = [
        "evaluation_id",
        "question_id",
        "model_name",
        "evaluator_id",
        *METRICS.keys(),
        "overall_comment",
        "evaluation_method",
        "evaluation_version",
    ]

    output_file.parent.mkdir(parents=True, exist_ok=True)
    with output_file.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

    return output_file

# ==================================================
# 10. MODULE INTERFACE
# ==================================================

__all__ = [
    "HumanMetricScore",
    "HumanEvaluationRecord",
    "get_human_evaluation_form",
    "validate_human_evaluation",
    "validate_evaluation_records",
    "export_human_evaluations_jsonl",
    "export_human_evaluations_csv",
    "export_empty_csv_template",
]
