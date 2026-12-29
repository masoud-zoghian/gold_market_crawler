# Fixed-size vs Structure-aware Semantic

import csv
import json
import re
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np
from transformers import AutoTokenizer

# ==================================================
# PATHS
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]
EXPERIMENT_DIR = BASE_DIR / "data" / "processed" / "chunking_experiments"

RESULTS_DIR = BASE_DIR / "data" / "benchmark" / "results"
INPUT_FILES = {
    "fixed_size": EXPERIMENT_DIR / "chunks_fixed_size.jsonl",
    "semantic": EXPERIMENT_DIR / "chunks_semantic.jsonl",
}

JSON_OUTPUT = RESULTS_DIR / "chunking_structure_metrics.json"
CSV_OUTPUT = RESULTS_DIR / "chunking_structure_metrics.csv"

# ==================================================
# CONFIGURATION
# ==================================================

MODEL_NAME = "BAAI/bge-m3"
MAX_TOKENS = 500
SIZE_BUCKETS = {
    "1-128": (1, 128),
    "129-256": (129, 256),
    "257-384": (257, 384),
    "385-500": (385, 500),
    "over_500": (501, float("inf")),
}

# ==================================================
# LOAD JSONL
# ==================================================

def load_jsonl(file_path):
    records = []
    with file_path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at line {line_number}: {exc}")

    return records

# ==================================================
# TOKENIZATION
# ==================================================

def encode_content(tokenizer, content):
    return tokenizer.encode(content, add_special_tokens=False)

# ==================================================
# TABLE MARKER DETECTION
# ==================================================

def has_markdown_table_marker(content):
    lines = content.splitlines()
    for line in lines:

        # Markdown table separator, e.g. |---|---|
        if re.search(r"\|?\s*:?-{3,}:?\s*\|", line):
            return True

    return False

# ==================================================
# OVERLAP CALCULATION
# ==================================================

def calculate_overlap(previous_tokens, current_tokens):
    max_possible = min(len(previous_tokens), len(current_tokens))

    for size in range(max_possible, 0, -1):
        if previous_tokens[-size:] == current_tokens[:size]:
            return size

    return 0

# ==================================================
# ANALYZE ONE METHOD
# ==================================================

def analyze_method(method_name, chunks, tokenizer):
    print(f"\nAnalyzing: {method_name}")
    token_counts = []
    stored_count_mismatches = 0

    content_types = Counter()
    size_distribution = Counter()

    heading_path_count = 0
    section_title_count = 0

    table_type_count = 0
    markdown_table_count = 0

    chunks_by_document = defaultdict(list)

    # --------------------------------------------------
    # Analyze individual chunks
    # --------------------------------------------------

    for chunk in chunks:
        content = chunk.get("content", "")
        if not content.strip():
            raise ValueError(f"Empty content: {chunk.get('chunk_id')}")

        tokens = encode_content(tokenizer, content)
        actual_count = len(tokens)

        token_counts.append(actual_count)
        stored_count = chunk.get("token_count")

        if (
            stored_count is not None
            and stored_count != actual_count
        ):
            stored_count_mismatches += 1

        # Size distribution
        matched_bucket = False
        for bucket, (minimum, maximum) in SIZE_BUCKETS.items():
            if minimum <= actual_count <= maximum:
                size_distribution[bucket] += 1
                matched_bucket = True
                break

        if not matched_bucket:
            raise ValueError(f"Unexpected token count: {actual_count}")

        # Content type
        content_type = chunk.get("content_type", "unknown")
        content_types[content_type] += 1

        if content_type in ("table", "mixed"):
            table_type_count += 1

        if has_markdown_table_marker(content):
            markdown_table_count += 1

        # Heading metadata
        heading_path = chunk.get("heading_path", [])
        if isinstance(heading_path, list) and heading_path:
            heading_path_count += 1

        if chunk.get("section_title"):
            section_title_count += 1

        # Save tokens for overlap analysis
        chunks_by_document[chunk["doc_id"]].append({
            "chunk_index": chunk.get("chunk_index", 0),
            "tokens": tokens,
        })

    # --------------------------------------------------
    # Actual overlap between consecutive chunks
    # --------------------------------------------------

    overlap_values = []
    for doc_id, document_chunks in chunks_by_document.items():
        document_chunks.sort(key=lambda item: item["chunk_index"])

        for index in range(1, len(document_chunks)):

            previous = document_chunks[index - 1]["tokens"]
            current = document_chunks[index]["tokens"]
            overlap = calculate_overlap(previous, current)
            overlap_values.append(overlap)

    # --------------------------------------------------
    # Statistics
    # --------------------------------------------------

    counts = np.asarray(token_counts, dtype=np.int32)
    overlaps = np.asarray(overlap_values, dtype=np.float32)

    overlap_stats = {
        "adjacent_pairs": int(len(overlaps)),
        "pairs_with_overlap": int(np.sum(overlaps > 0)),
        "overlap_rate": (
            float(np.mean(overlaps > 0))
            if len(overlaps) else 0.0
        ),
        "mean_overlap_tokens": (
            float(np.mean(overlaps))
            if len(overlaps) else 0.0
        ),
        "median_overlap_tokens": (
            float(np.median(overlaps))
            if len(overlaps) else 0.0
        ),
        "max_overlap_tokens": (
            int(np.max(overlaps))
            if len(overlaps) else 0
        ),
    }

    result = {
        "method": method_name,
        "chunk_count": len(chunks),
        "document_count": len(chunks_by_document),

        "token_statistics": {
            "min": int(np.min(counts)),
            "mean": float(np.mean(counts)),
            "median": float(np.median(counts)),
            "max": int(np.max(counts)),
            "over_500": int(np.sum(counts > MAX_TOKENS)),
            "stored_token_count_mismatches": (
                stored_count_mismatches
            ),
        },

        "size_distribution": dict(size_distribution),
        "overlap": overlap_stats,

        "structure": {
            "heading_path_count": heading_path_count,
            "heading_path_rate": (
                heading_path_count / len(chunks)
            ),
            "section_title_count": section_title_count,
            "content_type_distribution": dict(content_types),
            "table_or_mixed_content_type_count": (
                table_type_count
            ),
            "markdown_table_marker_count": (
                markdown_table_count
            ),
        },
    }

    return result

# ==================================================
# CSV EXPORT
# ==================================================

def export_csv(results):

    rows = []
    for method_name, result in results.items():
        token_stats = result["token_statistics"]
        overlap = result["overlap"]
        structure = result["structure"]

        metrics = {
            "chunk_count": result["chunk_count"],
            "document_count": result["document_count"],
            "token_min": token_stats["min"],
            "token_mean": token_stats["mean"],
            
            "token_median": token_stats["median"],
            "token_max": token_stats["max"],
            "over_500": token_stats["over_500"],
            "stored_token_count_mismatches": (token_stats["stored_token_count_mismatches"]),
            
            "heading_path_count": (structure["heading_path_count"]),
            "heading_path_rate": (structure["heading_path_rate"]),
            "section_title_count": (structure["section_title_count"]),
            "table_or_mixed_content_type_count": (structure["table_or_mixed_content_type_count"]),
            
            "markdown_table_marker_count": (structure["markdown_table_marker_count"]),
            "adjacent_pairs": overlap["adjacent_pairs"],
            "pairs_with_overlap": overlap["pairs_with_overlap"],
            "overlap_rate": overlap["overlap_rate"],
            
            "mean_overlap_tokens": overlap["mean_overlap_tokens"],
            "median_overlap_tokens": overlap["median_overlap_tokens"],
            "max_overlap_tokens": overlap["max_overlap_tokens"],
        }

        for metric, value in metrics.items():
            rows.append({
                "method": method_name,
                "metric": metric,
                "value": value
            })

        for bucket, count in result["size_distribution"].items():
            rows.append({
                "method": method_name,
                "metric": f"size_{bucket}",
                "value": count
            })

        for content_type, count in (structure["content_type_distribution"].items()):
            rows.append({
                "method": method_name,
                "metric": f"content_type_{content_type}",
                "value": count
            })

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    with CSV_OUTPUT.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["method", "metric", "value"])
        writer.writeheader()
        writer.writerows(rows)

# ==================================================
# MAIN
# ==================================================

def main():
    print("=" * 60)
    print("CHUNKING STRUCTURE ANALYSIS")
    print("=" * 60)

    # --------------------------------------------------
    # Load tokenizer
    # --------------------------------------------------

    print("\nLoading tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

    # --------------------------------------------------
    # Analyze both methods
    # --------------------------------------------------

    results = {}
    for method_name, file_path in INPUT_FILES.items():
        chunks = load_jsonl(file_path)
        results[method_name] = analyze_method(
            method_name,
            chunks,
            tokenizer
        )

    # --------------------------------------------------
    # Save JSON
    # --------------------------------------------------

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    report = {
        "experiment": "chunking_structure_comparison",
        "tokenizer": MODEL_NAME,
        "max_tokens": MAX_TOKENS,
        "methods": results,
    }

    with JSON_OUTPUT.open("w", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)

    # --------------------------------------------------
    # Save CSV
    # --------------------------------------------------

    export_csv(results)

    # --------------------------------------------------
    # Display summary
    # --------------------------------------------------

    print("\n" + "=" * 60)
    print("STRUCTURE COMPARISON")
    print("=" * 60)

    for method_name, result in results.items():
        print(f"\n{method_name.upper()}")
        print(
            "Chunks:",
            result["chunk_count"]
        )
        print(
            "Documents:",
            result["document_count"]
        )
        print(
            "Token mean:",
            round(
                result["token_statistics"]["mean"],
                2
            )
        )
        print(
            "Token max:",
            result["token_statistics"]["max"]
        )
        print(
            "Heading path:",
            result["structure"]["heading_path_count"]
        )
        print(
            "Mean actual overlap:",
            round(
                result["overlap"]["mean_overlap_tokens"],
                2
            )
        )
        print(
            "Markdown table markers:",
            result["structure"]["markdown_table_marker_count"]
        )

    print("\nREPORTS SAVED")
    print(f"JSON: {JSON_OUTPUT}")
    print(f"CSV:  {CSV_OUTPUT}")
    print("\nNo source chunks or Qdrant data were modified.")
    print("STRUCTURE ANALYSIS COMPLETED")


if __name__ == "__main__":
    main()
