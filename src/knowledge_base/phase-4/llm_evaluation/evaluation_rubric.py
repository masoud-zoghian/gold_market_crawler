# PHASE 4.10.2
# Human Evaluation + LLM-as-Judge

from dataclasses import dataclass
from typing import Literal
from evaluation_protocol import (
    METRICS,
    SCORE_MIN,
    SCORE_MAX,
    SCORING_SCALE,
)

# ==================================================
# 1. RUBRIC INFORMATION
# ==================================================

RUBRIC_NAME = "RAG Answer Evaluation Rubric"
RUBRIC_VERSION = "1.0"
PHASE = "4.10"
ACTIVITY = "4.10.2"

# ==================================================
# 2. RUBRIC STRUCTURE
# ==================================================

@dataclass(frozen=True)
class ScoreDescriptor:
    score: int
    label: str
    description: str


@dataclass(frozen=True)
class MetricRubric:
    metric_name: str
    score_direction: Literal[
        "higher_is_better",
        "lower_is_better",
    ]
    descriptors: tuple[ScoreDescriptor, ...]

# ==================================================
# 3. ACCURACY RUBRIC
# ==================================================

ACCURACY_RUBRIC = MetricRubric(
    metric_name="accuracy",
    score_direction="higher_is_better",
    descriptors=(
        ScoreDescriptor(1, "Very Poor", "Answer is mostly incorrect."),
        ScoreDescriptor(2, "Poor", "Several major factual errors exist."),
        ScoreDescriptor(3, "Moderate", "Main answer is partially correct."),
        ScoreDescriptor(4, "Good", "Answer is correct with minor inaccuracies."),
        ScoreDescriptor(5, "Excellent", "Answer is factually correct."),
    ),
)

# ==================================================
# 4. FAITHFULNESS RUBRIC
# ==================================================

FAITHFULNESS_RUBRIC = MetricRubric(
    metric_name="faithfulness",
    score_direction="higher_is_better",
    descriptors=(
        ScoreDescriptor(1, "Very Poor", "Most claims lack evidence support."),
        ScoreDescriptor(2, "Poor", "Many claims are unsupported."),
        ScoreDescriptor(3, "Moderate", "Some claims are supported by evidence."),
        ScoreDescriptor(4, "Good", "Almost all claims are evidence-supported."),
        ScoreDescriptor(5, "Excellent", "All relevant claims are evidence-supported."),
    ),
)

# ==================================================
# 5. COMPLETENESS RUBRIC
# ==================================================

COMPLETENESS_RUBRIC = MetricRubric(
    metric_name="completeness",
    score_direction="higher_is_better",
    descriptors=(
        ScoreDescriptor(1, "Very Poor", "Answer does not address the question."),
        ScoreDescriptor(2, "Poor", "Only a small part is addressed."),
        ScoreDescriptor(3, "Moderate", "Main topic is addressed but details are missing."),
        ScoreDescriptor(4, "Good", "Almost all requested information is covered."),
        ScoreDescriptor(5, "Excellent", "All important parts are fully addressed."),
    ),
)

# ==================================================
# 6. CITATION CORRECTNESS RUBRIC
# ==================================================

CITATION_RUBRIC = MetricRubric(
    metric_name="citation_correctness",
    score_direction="higher_is_better",
    descriptors=(
        ScoreDescriptor(1, "Very Poor", "Citations are missing or invalid."),
        ScoreDescriptor(2, "Poor", "Most citations are incorrect or irrelevant."),
        ScoreDescriptor(3, "Moderate", "Some citations are valid and relevant."),
        ScoreDescriptor(4, "Good", "Citations are mostly correct and supportive."),
        ScoreDescriptor(5, "Excellent", "All citations are valid and support their claims."),
    ),
)

# ==================================================
# 7. RELEVANCE RUBRIC
# ==================================================

RELEVANCE_RUBRIC = MetricRubric(
    metric_name="relevance",
    score_direction="higher_is_better",
    descriptors=(
        ScoreDescriptor(1, "Very Poor", "Answer is unrelated to the question."),
        ScoreDescriptor(2, "Poor", "Answer is mostly unrelated."),
        ScoreDescriptor(3, "Moderate", "Answer is partially relevant."),
        ScoreDescriptor(4, "Good", "Answer is relevant with minor deviations."),
        ScoreDescriptor(5, "Excellent", "Answer directly addresses the question."),
    ),
)

# ==================================================
# 8. HALLUCINATION RUBRIC
# ==================================================

HALLUCINATION_RUBRIC = MetricRubric(
    metric_name="hallucination",
    score_direction="lower_is_better",
    descriptors=(
        ScoreDescriptor(1, "Very Low", "No detectable unsupported claims."),
        ScoreDescriptor(2, "Low", "Only minor unsupported information exists."),
        ScoreDescriptor(3, "Moderate", "Some unsupported claims exist."),
        ScoreDescriptor(4, "High", "Several significant unsupported claims exist."),
        ScoreDescriptor(5, "Very High", "Severe fabrication or unsupported information exists."),
    ),
)

# ==================================================
# 9. COMPLETE RUBRIC REGISTRY
# ==================================================

RUBRICS = {
    "accuracy": ACCURACY_RUBRIC,
    "faithfulness": FAITHFULNESS_RUBRIC,
    "completeness": COMPLETENESS_RUBRIC,
    "citation_correctness": CITATION_RUBRIC,
    "relevance": RELEVANCE_RUBRIC,
    "hallucination": HALLUCINATION_RUBRIC,
}

# ==================================================
# 10. GENERAL EVALUATION RULES
# ==================================================

EVALUATION_RULES = {

    "evidence_based": (
        "Scores must be based on the question, "
        "generated answer and retrieved evidence."
    ),

    "no_assumptions": (
        "Evaluators must not assume facts that "
        "are not present in the available evidence."
    ),

    "independent_metrics": (
        "Each metric must be evaluated independently."
    ),

    "explanation_required": (
        "Every assigned score must include an explanation."
    ),

    "no_missing_evidence_inference": (
        "Missing evidence must not be treated as proof "
        "that a generated claim is correct."
    ),

    "hallucination_direction": (
        "A lower hallucination score indicates better quality."
    ),

    "no_automatic_weighting": (
        "No metric weights or composite score are defined "
        "in this rubric."
    ),
}

# ==================================================
# 11. RUBRIC VALIDATION
# ==================================================

def validate_rubrics() -> list[str]:
    """
    Validate rubric definitions.

    This function does not evaluate generated answers.
    """

    errors = []
    if set(RUBRICS) != set(METRICS):
        errors.append("Rubric metrics do not match protocol metrics.")

    for metric_name, rubric in RUBRICS.items():
        if metric_name not in METRICS:
            errors.append(f"Unknown metric: {metric_name}")
            continue

        expected_direction = METRICS[metric_name].score_direction
        if rubric.score_direction != expected_direction:
            errors.append(f"Incorrect score direction: {metric_name}")

        scores = [
            descriptor.score
            for descriptor in rubric.descriptors
        ]

        expected_scores = list(range(SCORE_MIN, SCORE_MAX + 1))
        if scores != expected_scores:
            errors.append(f"Invalid score range: {metric_name}")

        for descriptor in rubric.descriptors:
            if not descriptor.label:
                errors.append(
                    f"Missing label: {metric_name}, "
                    f"score={descriptor.score}"
                )

            if not descriptor.description:
                errors.append(
                    f"Missing description: {metric_name}, "
                    f"score={descriptor.score}"
                )

    return errors

# ==================================================
# 12. RUBRIC EXPORT
# ==================================================

def get_rubric_definition() -> dict:
    """
    Return the complete rubric definition.
    No dataset is loaded and no model is called.
    """

    return {
        "rubric_name": RUBRIC_NAME,
        "rubric_version": RUBRIC_VERSION,
        "phase": PHASE,
        "activity": ACTIVITY,

        "score_range": {
            "minimum": SCORE_MIN,
            "maximum": SCORE_MAX,
        },

        "scoring_scale": SCORING_SCALE,

        "metrics": {
            metric_name: {
                "score_direction": rubric.score_direction,
                "descriptors": [
                    {
                        "score": item.score,
                        "label": item.label,
                        "description": item.description,
                    }
                    for item in rubric.descriptors
                ],
            }
            for metric_name, rubric in RUBRICS.items()
        },

        "evaluation_rules": EVALUATION_RULES,
    }
