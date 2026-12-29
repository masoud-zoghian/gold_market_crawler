# PHASE 4.10.6 - HUMAN vs LLM JUDGE COMPARATOR

from pathlib import Path
import json
import csv

from evaluation_protocol import METRICS


PHASE = "4.10"
ACTIVITY = "4.10.6"

BASE_DIR = Path(__file__).resolve().parents[4]
OUTPUT_DIR = BASE_DIR / "data/benchmark/phase-4-llm-evaluation/comparison"
JSON_FILE = OUTPUT_DIR / "human_vs_llm_comparison.json"
CSV_FILE = OUTPUT_DIR / "human_vs_llm_comparison.csv"

# ==================================================
# 1. INPUT VALIDATION
# ==================================================

def validate_records(human_records: list[dict], judge_records: list[dict]):
    metrics = set(METRICS)
    errors = []

    for evaluator, records in (("human", human_records), ("judge", judge_records)):
        for index, record in enumerate(records):
            if not record.get("question_id") or not record.get("model_name"):
                errors.append(f"{evaluator}[{index}]: missing question_id/model_name")
            if set(record.get("scores", {})) != metrics:
                errors.append(f"{evaluator}[{index}]: invalid metric set")

    if errors:
        raise ValueError("\n".join(errors))


# ==================================================
# 2. INDEX RECORDS
# ==================================================

def index_records(records: list[dict]):
    indexed = {}

    for record in records:
        key = (record["question_id"], record["model_name"])

        if key in indexed:
            raise ValueError(f"Duplicate evaluation record: {key}")

        indexed[key] = record

    return indexed

# ==================================================
# 3. COMPARE SCORES
# ==================================================

def compare_evaluations(human_records: list[dict], judge_records: list[dict]):
    validate_records(human_records, judge_records)

    human = index_records(human_records)
    judge = index_records(judge_records)
    results = []

    for key in sorted(set(human) & set(judge)):
        h_record, j_record = human[key], judge[key]
        scores = {}

        for metric in METRICS:
            h_score = h_record["scores"][metric]["score"]
            j_score = j_record["scores"][metric]["score"]

            scores[metric] = {
                "human_score": h_score,
                "judge_score": j_score,
                "absolute_difference": abs(h_score - j_score),
                "exact_agreement": h_score == j_score,
            }

        results.append({
            "question_id": key[0],
            "model_name": key[1],
            "scores": scores,
        })

    return {
        "phase": PHASE,
        "activity": ACTIVITY,
        "status": "comparison_completed" if results else "no_matching_records",
        "matched_records": len(results),
        "human_only_records": len(set(human) - set(judge)),
        "judge_only_records": len(set(judge) - set(human)),
        "results": results,
    }

# ==================================================
# 4. EXPORT JSON
# ==================================================

def export_json(result: dict, output_file: Path = JSON_FILE):
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_file

# ==================================================
# 5. EXPORT CSV
# ==================================================

def export_csv(result: dict, output_file: Path = CSV_FILE):
    output_file.parent.mkdir(parents=True, exist_ok=True)

    fields = [
        "question_id", "model_name", "metric",
        "human_score", "judge_score",
        "absolute_difference", "exact_agreement",
    ]

    with output_file.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()

        for record in result["results"]:
            for metric, scores in record["scores"].items():
                writer.writerow({
                    "question_id": record["question_id"],
                    "model_name": record["model_name"],
                    "metric": metric,
                    **scores,
                })

    return output_file

# ==================================================
# 6. MODULE INTERFACE
# ==================================================

__all__ = [
    "validate_records",
    "index_records",
    "compare_evaluations",
    "export_json",
    "export_csv",
]
