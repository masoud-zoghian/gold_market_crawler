import csv
import json
from pathlib import Path
from collections import Counter

# ==================================================
# PATHS
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BENCHMARK_FILE = PROJECT_ROOT / "data" / "benchmark" / "benchmark_v1.json"

DOCUMENTS_FILE = PROJECT_ROOT / "data" / "processed" / "knowledge_documents.jsonl"
CHUNKS_FILE = PROJECT_ROOT / "data" / "processed" / "knowledge_chunks.jsonl"

REPORT_DIR = PROJECT_ROOT / "reports"
CSV_REPORT = REPORT_DIR / "phase-0-benchmark-validation.csv"

# ==================================================
# EXPECTED SOURCE LABELS THAT ARE NOT DOCUMENT IDS
# ==================================================

KNOWN_INTEGRATION_LABELS = {
    "ArzDigital",
    "Divar MCP",
    "Gmail MCP",
    "Retrieved documents",
    "Local credentials",
    "Knowledge Base",
    "ArzDigital history",
}

# ==================================================
# FILE READERS
# ==================================================

def load_json_array(path: Path):
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    with path.open("r", encoding="utf-8-sig") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError(f"Expected a JSON array in: {path}")

    return data


def load_jsonl(path: Path):
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    records = []
    with path.open("r", encoding="utf-8-sig") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at {path}, line {line_number}: {exc}") from exc

    return records


def as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        return [value]
    return []


def get_expected_retrieval(test_case):
    value = test_case.get("expected_retrieval", {})
    return value if isinstance(value, dict) else {}


def unique_strings(values):
    result = []
    seen = set()
    for value in values:
        if value is None:
            continue
        value = str(value).strip()
        if value and value not in seen:
            result.append(value)
            seen.add(value)
    return result

# ==================================================
# LOAD SOURCE DATA
# ==================================================

def main():
    print("=" * 64)
    print("PHASE 0 - BENCHMARK VALIDATION")
    print("=" * 64)

    benchmark = load_json_array(BENCHMARK_FILE)
    documents = load_jsonl(DOCUMENTS_FILE)
    chunks = load_jsonl(CHUNKS_FILE)

    document_by_id = {
        str(item.get("doc_id")): item
        for item in documents
        if item.get("doc_id") is not None
    }

    chunk_by_id = {
        str(item.get("chunk_id")): item
        for item in chunks
        if item.get("chunk_id") is not None
    }

    source_type_counts = Counter(
        str(item.get("source_type", "unknown"))
        for item in documents
    )
    available_source_types = set(source_type_counts)

    # GLOBAL STRUCTURE CHECKS 
    test_ids = [str(item.get("test_id", "")) for item in benchmark]
    duplicate_test_ids = sorted(
        test_id for test_id, count in Counter(test_ids).items()
        if test_id and count > 1
    )

    expected_test_ids = [f"Q{i:02d}" for i in range(1, len(benchmark) + 1)]
    missing_sequence_ids = [
        test_id for test_id in expected_test_ids if test_id not in set(test_ids)
    ]

    required_fields = [
        "test_id",
        "category",
        "scenario_type",
        "user_query",
        "expected_behavior",
    ]

    # VALIDATE EACH TEST CASE
    rows = []
    for test_case in benchmark:
        test_id = str(test_case.get("test_id", ""))
        retrieval = get_expected_retrieval(test_case)

        expected_sources = unique_strings(as_list(test_case.get("expected_sources")))
        
        expected_doc_ids = unique_strings(as_list(retrieval.get("expected_document_ids")))
        
        expected_chunk_ids = unique_strings(as_list(retrieval.get("expected_chunk_ids")))
        
        expected_source_ids = unique_strings(as_list(retrieval.get("expected_source_ids")))

        # Some benchmark cases may place concrete document IDs or
        # source_type labels in expected_sources.
        source_labels = []
        concrete_doc_ids = list(expected_doc_ids)
        integration_labels = []

        for label in expected_sources + expected_source_ids:
            if label in document_by_id:
                concrete_doc_ids.append(label)
            elif label in available_source_types:
                source_labels.append(label)
            elif label in KNOWN_INTEGRATION_LABELS:
                integration_labels.append(label)
            elif label not in source_labels:
                # Unknown labels are retained for review, not treated
                # automatically as missing document IDs.
                integration_labels.append(label)

        concrete_doc_ids = unique_strings(concrete_doc_ids)
        source_labels = unique_strings(source_labels)
        integration_labels = unique_strings(integration_labels)

        missing_doc_ids = [
            doc_id for doc_id in concrete_doc_ids
            if doc_id not in document_by_id
        ]
        found_doc_ids = [
            doc_id for doc_id in concrete_doc_ids
            if doc_id in document_by_id
        ]

        missing_chunk_ids = [
            chunk_id for chunk_id in expected_chunk_ids
            if chunk_id not in chunk_by_id
        ]
        found_chunk_ids = [
            chunk_id for chunk_id in expected_chunk_ids
            if chunk_id in chunk_by_id
        ]

        missing_source_types = [
            source_type for source_type in source_labels
            if source_type not in available_source_types
        ]

        # Infer whether retrieval is expected.
        
        expects_retrieval = bool(concrete_doc_ids or expected_chunk_ids or source_labels)
        
        scenario = str(test_case.get("scenario_type", "")).lower()
        
        category = str(test_case.get("category", "")).lower()

        # Tool-only / API-only / security cases may intentionally have
        # no KB retrieval expectations.
        if not expects_retrieval:
            status = "N/A"
            notes = "No explicit Knowledge Base document/chunk expectation."
        else:
            issues = []

            if missing_doc_ids:
                issues.append("Missing expected document ID(s)")
            if missing_chunk_ids:
                issues.append("Missing expected chunk ID(s)")
            if missing_source_types:
                issues.append("Missing expected source_type")

            if issues:
                status = "REVIEW"
                notes = "; ".join(issues)
            elif source_labels and not concrete_doc_ids and not expected_chunk_ids:
                status = "REVIEW"
                notes = (
                    "Source type exists, but no exact document/chunk IDs "
                    "are specified; retrieval target is broad."
                )
            else:
                status = "PASS"
                notes = "All explicitly specified document/chunk/source targets exist."

        # Check minimum distinct chunks if specified.
        minimum_chunks = retrieval.get("minimum_distinct_chunks")
        if minimum_chunks is not None:
            try:
                minimum_chunks = int(minimum_chunks)
                if len(found_chunk_ids) < minimum_chunks:
                    status = "REVIEW"
                    notes = (
                        notes + "; "
                        f"Expected at least {minimum_chunks} existing chunk(s), "
                        f"found {len(found_chunk_ids)}."
                    )
            except (TypeError, ValueError):
                status = "REVIEW"
                notes += "; Invalid minimum_distinct_chunks value."

        # Confirm that expected chunks belong to a single document
        # when the test describes a same-document multi-chunk scenario.
        if "same_document" in scenario or "multiple_chunks_one_document" in category:
            found_chunk_doc_ids = {
                str(chunk_by_id[chunk_id].get("doc_id"))
                for chunk_id in found_chunk_ids
                if chunk_id in chunk_by_id
            }
            if len(found_chunk_doc_ids) > 1:
                status = "REVIEW"
                notes += "; Expected same-document chunks span multiple documents."
            elif len(found_chunk_ids) > 1 and len(found_chunk_doc_ids) == 1:
                notes += " Same-document chunk grouping verified."

        missing_required = [
            field for field in required_fields
            if field not in test_case or test_case.get(field) in (None, "")
        ]
        if missing_required:
            status = "REVIEW"
            notes += "; Missing required field(s): " + ", ".join(missing_required)

        if test_id in duplicate_test_ids:
            status = "REVIEW"
            notes += "; Duplicate test_id."

        rows.append({
            "test_id": test_id,
            "category": test_case.get("category", ""),
            "scenario_type": test_case.get("scenario_type", ""),
            "user_query": test_case.get("user_query", ""),
            "expected_sources": " | ".join(expected_sources),
            "expected_document_ids": " | ".join(concrete_doc_ids),
            "expected_chunk_ids": " | ".join(expected_chunk_ids),
            "missing_document_ids": " | ".join(missing_doc_ids),
            "missing_chunk_ids": " | ".join(missing_chunk_ids),
            "source_types_found": " | ".join(
                source for source in source_labels
                if source in available_source_types
            ),
            "integration_or_unresolved_labels": " | ".join(integration_labels),
            "validation_status": status,
            "validation_notes": notes,
        })

    # WRITE CSV REPORT
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "test_id",
        "category",
        "scenario_type",
        "user_query",
        "expected_sources",
        "expected_document_ids",
        "expected_chunk_ids",
        "missing_document_ids",
        "missing_chunk_ids",
        "source_types_found",
        "integration_or_unresolved_labels",
        "validation_status",
        "validation_notes",
    ]

    with CSV_REPORT.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    # SUMMARY 
    status_counts = Counter(row["validation_status"] for row in rows)
    print(f"Benchmark cases: {len(benchmark)}")
    print(f"Knowledge documents: {len(documents)}")
    print(f"Unique document IDs: {len(document_by_id)}")
    print(f"Knowledge chunks: {len(chunks)}")
    print(f"Unique chunk IDs: {len(chunk_by_id)}")

    print("\nDocuments by source_type:")
    for source_type, count in sorted(source_type_counts.items()):
        print(f"  {source_type}: {count}")

    print("\nValidation results:")
    for status in ("PASS", "REVIEW", "N/A"):
        print(f"  {status}: {status_counts.get(status, 0)}")

    if duplicate_test_ids:
        print("\nDuplicate test IDs:", ", ".join(duplicate_test_ids))

    if missing_sequence_ids:
        print("\nMissing sequence IDs:", ", ".join(missing_sequence_ids))

    print(f"\nCSV report saved:\n{CSV_REPORT}")
    print("\nVALIDATION SCRIPT COMPLETED")
    print("=" * 64)


if __name__ == "__main__":
    main()
