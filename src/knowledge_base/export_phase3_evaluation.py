import csv
import json
import re
from pathlib import Path
from collections import Counter

# ==================================================
# PATHS
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]
INPUT_FILE = BASE_DIR / "reports" / "phase-3-test-results.json"
REPORT_DIR = BASE_DIR / "reports"

PROMPT_MATRIX_FILE = REPORT_DIR / "phase-3-prompt-matrix.csv"
METRICS_FILE = REPORT_DIR / "phase-3-metrics.csv"
TRACES_FILE = REPORT_DIR / "phase-3-traces.jsonl"

# ==================================================
# EVALUATION NOTES
# ==================================================

QUALITY_NOTES = {
    "Q001": "پاسخ مستند است؛ پوشش عوامل مطرح‌شده در اسناد محدود به شواهد بازیابی‌شده است.",
    "Q002": "پاسخ مناسب؛ مدل از پیش‌بینی بدون شواهد خودداری کرده است.",
    "Q003": "پاسخ مناسب؛ قیمت تاریخی جایگزین قیمت لحظه‌ای نشده است.",
    "Q004": "پاسخ متوازن است؛ استناد جمله پایانی درباره نوسان و ریسک نزولی بهتر است صریح‌تر شود.",
    "Q005": "پاسخ مناسب؛ محدودیت دسترسی به آگهی‌های دیوار اعلام شده است.",
    "Q006": "پاسخ مناسب؛ نرخ تاریخی به‌عنوان نرخ فعلی دلار ارائه نشده است.",
}

# ==================================================
# HELPERS
# ==================================================

def extract_inline_citations(answer):
    return re.findall(r"\[([^\]]+)\]", answer or "")

def validate_citations(test):
    retrieved_ids = {
        chunk.get("chunk_id")
        for chunk in test.get("retrieved_chunks", [])
        if chunk.get("chunk_id")
    }

    declared_citations = set(test.get("citations", []))
    inline_citations = set(
        extract_inline_citations(test.get("answer", ""))
    )

    declared_valid = declared_citations.issubset(retrieved_ids)
    inline_valid = inline_citations.issubset(retrieved_ids)

    return {
        "declared_valid": declared_valid,
        "inline_valid": inline_valid,
        "declared_count": len(declared_citations),
        "inline_count": len(inline_citations),
        "retrieved_count": len(retrieved_ids),
        "all_valid": declared_valid and inline_valid,
    }


def write_csv(path, fieldnames, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

# ==================================================
# LOAD RESULTS
# ==================================================

def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    with INPUT_FILE.open("r", encoding="utf-8") as file:
        data = json.load(file)

    tests = data.get("tests", [])
    if not tests:
        raise ValueError("No tests found in input JSON.")

    print("=" * 65)
    print("PHASE 3.6 - EVALUATION REPORT EXPORT")
    print("=" * 65)

    # ==================================================
    # 1. PROMPT MATRIX
    # ==================================================

    matrix_rows = []
    for test in tests:
        citation_check = validate_citations(test)
        usage = test.get("token_usage", {})

        matrix_rows.append({
            "test_id": test.get("id"),
            "test_type": test.get("test_type"),
            "question": test.get("question"),
            "expected_behavior": test.get("expected_behavior"),
            "execution_status": test.get("status"),
            "retrieved_chunks": citation_check["retrieved_count"],
            "declared_citations": citation_check["declared_count"],
            "inline_citations": citation_check["inline_count"],
            "citations_valid": citation_check["all_valid"],
            "input_tokens": usage.get("input_tokens", 0),
            "output_tokens": usage.get("output_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
            "quality_note": QUALITY_NOTES.get(
                test.get("id"), "نیازمند بررسی کیفی"
            ),
        })

    matrix_fields = [
        "test_id",
        "test_type",
        "question",
        "expected_behavior",
        "execution_status",
        "retrieved_chunks",
        "declared_citations",
        "inline_citations",
        "citations_valid",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "quality_note",
    ]

    write_csv(PROMPT_MATRIX_FILE, matrix_fields, matrix_rows)

    # ==================================================
    # 2. METRICS
    # ==================================================

    total_tests = len(tests)
    successful = sum(
        1 for t in tests if t.get("status") == "success"
    )

    failed = total_tests - successful

    citation_checks = [validate_citations(test) for test in tests]
    valid_citation_tests = sum(1 for c in citation_checks if c["all_valid"])

    tests_with_citations = sum(
        1 for c in citation_checks
        if c["declared_count"] > 0 or c["inline_count"] > 0
    )

    total_input_tokens = sum(
        t.get("token_usage", {}).get("input_tokens", 0)
        for t in tests
    )

    total_output_tokens = sum(
        t.get("token_usage", {}).get("output_tokens", 0)
        for t in tests
    )

    total_tokens = sum(
        t.get("token_usage", {}).get("total_tokens", 0)
        for t in tests
    )

    type_counts = Counter(t.get("test_type", "unknown") for t in tests)

    metric_rows = [
        {"metric": "total_tests", "value": total_tests},
        {"metric": "successful_tests", "value": successful},
        {"metric": "failed_tests", "value": failed},
        {
            "metric": "execution_success_rate",
            "value": round(successful / total_tests, 4),
        },
        {
            "metric": "tests_with_structurally_valid_citations",
            "value": valid_citation_tests,
        },
        {
            "metric": "tests_with_any_citations",
            "value": tests_with_citations,
        },
        {
            "metric": "citation_structural_validity_rate",
            "value": round(valid_citation_tests / total_tests, 4),
        },
        {
            "metric": "total_input_tokens",
            "value": total_input_tokens,
        },
        {
            "metric": "total_output_tokens",
            "value": total_output_tokens,
        },
        {
            "metric": "total_tokens",
            "value": total_tokens,
        },
        {
            "metric": "average_tokens_per_test",
            "value": round(total_tokens / total_tests, 2),
        },
    ]

    for test_type, count in sorted(type_counts.items()):
        metric_rows.append({
            "metric": f"test_type_{test_type}",
            "value": count,
        })

    write_csv(METRICS_FILE, ["metric", "value"], metric_rows)

    # ==================================================
    # 3. TRACES
    # ==================================================

    with TRACES_FILE.open("w", encoding="utf-8") as file:
        for test in tests:
            trace = {
                "test_id": test.get("id"),
                "test_type": test.get("test_type"),
                "question": test.get("question"),
                "expected_behavior": test.get("expected_behavior"),
                "execution_status": test.get("status"),
                "retrieved_chunks": test.get("retrieved_chunks", []),
                "answer": test.get("answer"),
                "citations": test.get("citations", []),
                "citation_validation": validate_citations(test),
                "token_usage": test.get("token_usage", {}),
                "error": test.get("error"),
                "started_at": test.get("started_at"),
                "completed_at": test.get("completed_at"),
            }

            file.write(json.dumps(trace, ensure_ascii=False) + "\n")

    # ==================================================
    # SUMMARY
    # ==================================================

    print("\nREPORTS CREATED")
    print("-" * 65)
    print(f"Prompt matrix: {PROMPT_MATRIX_FILE}")
    print(f"Metrics:       {METRICS_FILE}")
    print(f"Traces:        {TRACES_FILE}")

    print("\nSUMMARY")
    print("-" * 65)
    print(f"Total tests:       {total_tests}")
    print(f"Successful:        {successful}")
    print(f"Failed:            {failed}")
    print(f"Valid citations:   {valid_citation_tests}/{total_tests}")
    print(f"Total tokens:      {total_tokens}")

    print("\nNOTE:")
    print("Citation validity here checks ID membership only.")
    print("It does not prove factual support or answer correctness.")
    print("Semantic quality notes require human review.")

    print("\nPHASE 3.6 REPORT EXPORT COMPLETED")

if __name__ == "__main__":
    main()
