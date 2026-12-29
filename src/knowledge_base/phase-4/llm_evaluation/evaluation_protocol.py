# PHASE 4.10.1
# Human Evaluation + LLM-as-Judge

from dataclasses import dataclass
from typing import Literal, TypedDict

# ==================================================
# 1. PROTOCOL INFORMATION
# ==================================================

PROTOCOL_NAME = "RAG Generation Evaluation Protocol"
PROTOCOL_VERSION = "1.0"
PHASE = "4.10"
ACTIVITY = "4.10.1"
EVALUATION_METHODS = [
    "human_evaluation",
    "llm_as_judge",
]

# No evaluation execution in this activity.
# This file only defines the evaluation protocol.

# ==================================================
# 2. SCORING SCALE
# ==================================================

SCORE_MIN = 1
SCORE_MAX = 5
SCORING_SCALE = {
    1: "Very Poor",
    2: "Poor",
    3: "Moderate",
    4: "Good",
    5: "Excellent",
}

# ==================================================
# 3. EVALUATION METRICS
# ==================================================

@dataclass(frozen=True)
class MetricSpec:
    name: str
    description: str
    score_direction: Literal["higher_is_better", "lower_is_better"]
    evaluation_focus: str


METRICS = {
    "accuracy": MetricSpec(
        name="Accuracy",
        description=(
            "Measures whether the generated answer "
            "is factually correct."
        ),
        score_direction="higher_is_better",
        evaluation_focus=(
            "Correctness of facts, calculations, "
            "definitions and conclusions."
        ),
    ),

    "faithfulness": MetricSpec(
        name="Faithfulness",
        description=(
            "Measures whether the answer is supported "
            "by the retrieved evidence."
        ),
        score_direction="higher_is_better",
        evaluation_focus=(
            "Consistency between generated claims "
            "and retrieved evidence."
        ),
    ),

    "completeness": MetricSpec(
        name="Completeness",
        description=(
            "Measures whether the answer addresses "
            "all important parts of the question."
        ),
        score_direction="higher_is_better",
        evaluation_focus=(
            "Coverage of requested information "
            "without omitting important details."
        ),
    ),

    "citation_correctness": MetricSpec(
        name="Citation Correctness",
        description=(
            "Measures the correctness and validity "
            "of citations in the generated answer."
        ),
        score_direction="higher_is_better",
        evaluation_focus=(
            "Citation existence, citation relevance, "
            "and support for associated claims."
        ),
    ),

    "relevance": MetricSpec(
        name="Relevance",
        description=(
            "Measures how directly the answer "
            "addresses the user's question."
        ),
        score_direction="higher_is_better",
        evaluation_focus=(
            "Topical relevance and absence of "
            "unnecessary or unrelated information."
        ),
    ),

    "hallucination": MetricSpec(
        name="Hallucination",
        description=(
            "Measures the severity of unsupported "
            "or fabricated information."
        ),
        score_direction="lower_is_better",
        evaluation_focus=(
            "Unsupported claims, fabricated facts, "
            "and information not grounded in evidence."
        ),
    ),
}

# ==================================================
# 4. GENERAL SCORING GUIDELINES
# ==================================================

GENERAL_SCORE_GUIDELINES = {
    1: (
        "Major problems. The answer substantially "
        "fails the evaluation criterion."
    ),

    2: (
        "Significant problems. The answer has "
        "considerable weaknesses."
    ),

    3: (
        "Moderate quality. The answer partially "
        "meets the evaluation criterion."
    ),

    4: (
        "Good quality. The answer meets the criterion "
        "with only minor problems."
    ),

    5: (
        "Excellent quality. The answer fully meets "
        "the evaluation criterion."
    ),
}

# ==================================================
# 5. METRIC-SPECIFIC SCORING GUIDELINES
# ==================================================

METRIC_SCORING_GUIDELINES = {
    "accuracy": {
        1: "Mostly factually incorrect.",
        2: "Contains several factual errors.",
        3: "Partially correct with noticeable errors.",
        4: "Mostly correct with minor inaccuracies.",
        5: "Factually correct.",
    },

    "faithfulness": {
        1: "Most claims are unsupported by evidence.",
        2: "Several claims are unsupported.",
        3: "Partially supported by retrieved evidence.",
        4: "Almost all claims are evidence-supported.",
        5: "All relevant claims are supported by evidence.",
    },

    "completeness": {
        1: "Fails to address the question.",
        2: "Addresses only a small part of the question.",
        3: "Addresses the main topic but misses details.",
        4: "Covers almost all requested information.",
        5: "Fully addresses all important parts.",
    },

    "citation_correctness": {
        1: "Citations are missing or invalid.",
        2: "Most citations are incorrect or irrelevant.",
        3: "Some citations are valid and relevant.",
        4: "Citations are mostly correct and relevant.",
        5: "All citations are valid and support their claims.",
    },

    "relevance": {
        1: "Answer is unrelated to the question.",
        2: "Answer is mostly unrelated.",
        3: "Answer is partially relevant.",
        4: "Answer is relevant with minor deviations.",
        5: "Answer directly addresses the question.",
    },

    "hallucination": {
        1: "No detectable hallucination.",
        2: "Very minor unsupported information.",
        3: "Some unsupported claims.",
        4: "Several significant unsupported claims.",
        5: "Severe hallucination or fabricated information.",
    },
}

# ==================================================
# 6. EVALUATION INPUT STRUCTURE
# ==================================================

class RetrievedChunk(TypedDict, total=False):
    chunk_id: str
    text: str
    score: float
    source: str


class Citation(TypedDict, total=False):
    chunk_id: str
    claim: str


class EvaluationInput(TypedDict):
    question_id: str
    question: str
    generated_answer: str
    retrieved_chunks: list[RetrievedChunk]
    citations: list[Citation]
    reference_answer: str | None

# ==================================================
# 7. EVALUATION RESULT STRUCTURE
# ==================================================

EvaluatorType = Literal["human", "llm_judge"]

class MetricScore(TypedDict):
    score: int
    explanation: str


class EvaluationResult(TypedDict):
    question_id: str
    model_name: str
    evaluator_type: EvaluatorType

    scores: dict[str, MetricScore]
    overall_comment: str

# ==================================================
# 8. REQUIRED INPUT FIELDS
# ==================================================

REQUIRED_INPUT_FIELDS = [
    "question_id",
    "question",
    "generated_answer",
    "retrieved_chunks",
    "citations",
]

# ==================================================
# 9. VALIDATION RULES
# ==================================================

def validate_evaluation_input(data: dict) -> list[str]:
    """
    Validate the structure of one evaluation sample.

    This function does not execute any evaluation.
    It only checks the input structure.
    """

    errors = []
    for field in REQUIRED_INPUT_FIELDS:
        if field not in data:
            errors.append(
                f"Missing required field: {field}"
            )

    if errors:
        return errors

    if not isinstance(data["question_id"], str):
        errors.append("question_id must be a string.")

    if not isinstance(data["question"], str):
        errors.append("question must be a string.")

    if not isinstance(data["generated_answer"], str):
        errors.append("generated_answer must be a string.")

    if not isinstance(data["retrieved_chunks"], list):
        errors.append("retrieved_chunks must be a list.")

    if not isinstance(data["citations"], list):
        errors.append("citations must be a list.")

    reference_answer = data.get("reference_answer")

    if (
        reference_answer is not None
        and not isinstance(reference_answer, str)
    ):
        errors.append(
            "reference_answer must be a string or None."
        )

    return errors

# ==================================================
# 10. SCORE VALIDATION
# ==================================================

def validate_score(metric_name: str, score: int) -> bool:
    """
    Validate a metric score.
    No score is calculated by this function.
    """

    if metric_name not in METRICS:
        return False

    if not isinstance(score, int):
        return False

    return SCORE_MIN <= score <= SCORE_MAX

# ==================================================
# 11. PROTOCOL EXPORT STRUCTURE
# ==================================================

def get_protocol_definition() -> dict:
    """
    Return the complete protocol definition.

    This function does not read datasets,
    call models, or generate evaluation results.
    """
    return {
        "protocol_name": PROTOCOL_NAME,
        "protocol_version": PROTOCOL_VERSION,
        "phase": PHASE,
        "activity": ACTIVITY,

        "evaluation_methods": EVALUATION_METHODS,

        "scoring_scale": SCORING_SCALE,

        "metrics": {
            name: {
                "name": metric.name,
                "description": metric.description,
                "score_direction": metric.score_direction,
                "evaluation_focus": metric.evaluation_focus,
            }
            for name, metric in METRICS.items()
        },

        "general_scoring_guidelines": (
            GENERAL_SCORE_GUIDELINES
        ),

        "metric_scoring_guidelines": (
            METRIC_SCORING_GUIDELINES
        ),

        "required_input_fields": REQUIRED_INPUT_FIELDS,
    }
