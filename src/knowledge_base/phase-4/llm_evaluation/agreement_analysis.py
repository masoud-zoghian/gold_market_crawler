# PHASE 4.10.7 - EVALUATOR AGREEMENT ANALYSIS

from pathlib import Path
import json
from sklearn.metrics import cohen_kappa_score, confusion_matrix
from evaluation_protocol import METRICS, SCORE_MIN, SCORE_MAX


PHASE = "4.10"
ACTIVITY = "4.10.7"

BASE_DIR = Path(__file__).resolve().parents[4]
OUTPUT_DIR = BASE_DIR / "reports/phase-4/llm_evaluation"
OUTPUT_FILE = OUTPUT_DIR / "evaluator_agreement_v1.json"

# ==================================================
# 1. INPUT VALIDATION
# ==================================================

def validate_scores(human_scores: list[int], judge_scores: list[int]):
    if not human_scores or not judge_scores:
        raise ValueError("Evaluation data cannot be empty.")

    if len(human_scores) != len(judge_scores):
        raise ValueError("Both evaluators must have matching sample counts.")

    for scores in (human_scores, judge_scores):
        if any(
            not isinstance(score, int) or not SCORE_MIN <= score <= SCORE_MAX
            for score in scores
        ):
            raise ValueError("Scores must be integers between 1 and 5.")

# ==================================================
# 2. AGREEMENT METRICS
# ==================================================

def calculate_metric_agreement(human_scores: list[int], judge_scores: list[int]):
    validate_scores(human_scores, judge_scores)

    kappa = cohen_kappa_score(
        human_scores,
        judge_scores,
        labels=list(range(SCORE_MIN, SCORE_MAX + 1)),
        weights="quadratic",
    )

    matrix = confusion_matrix(
        human_scores,
        judge_scores,
        labels=list(range(SCORE_MIN, SCORE_MAX + 1)),
    )

    exact_agreement = sum(
        h == j for h, j in zip(human_scores, judge_scores)
    ) / len(human_scores)

    return {
        "sample_count": len(human_scores),
        "exact_agreement": exact_agreement,
        "quadratic_weighted_cohen_kappa": (
            float(kappa) if kappa == kappa else None
        ),
        "confusion_matrix": matrix.tolist(),
    }

# ==================================================
# 3. ANALYZE ALL METRICS
# ==================================================

def analyze_agreement(records: list[dict]):
    if not records:
        raise ValueError("No matched evaluation records available.")

    results = {}
    for metric in METRICS:
        human_scores = [
            record["scores"][metric]["human_score"]
            for record in records
        ]
        judge_scores = [
            record["scores"][metric]["judge_score"]
            for record in records
        ]

        results[metric] = calculate_metric_agreement(
            human_scores,
            judge_scores,
        )

    return {
        "phase": PHASE,
        "activity": ACTIVITY,
        "sample_count": len(records),
        "metrics": results,
    }

# ==================================================
# 4. REPORT EXPORT
# ==================================================

def export_report(report: dict, output_file: Path = OUTPUT_FILE):
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return output_file

# ==================================================
# 5. MODULE INTERFACE
# ==================================================

__all__ = [
    "validate_scores",
    "calculate_metric_agreement",
    "analyze_agreement",
    "export_report",
]
