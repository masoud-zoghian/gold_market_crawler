# Compare Fixed-size vs Structure-aware Semantic Chunking

import csv
import json
from pathlib import Path
from collections import defaultdict
import numpy as np
from FlagEmbedding import BGEM3FlagModel

# ==================================================
# PATHS
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = BASE_DIR / "data" / "processed"
EXPERIMENT_DIR = DATA_DIR / "chunking_experiments"

BENCHMARK_DIR = BASE_DIR / "data" / "benchmark"
RESULTS_DIR = BENCHMARK_DIR / "results"

FIXED_FILE = EXPERIMENT_DIR / "chunks_fixed_size.jsonl"
SEMANTIC_FILE = EXPERIMENT_DIR / "chunks_semantic.jsonl"
QUERY_FILE = BENCHMARK_DIR / "chunking_retrieval_dataset.json"

JSON_OUTPUT = RESULTS_DIR / "chunking_retrieval_metrics.json"
CSV_OUTPUT = RESULTS_DIR / "chunking_retrieval_metrics.csv"

# ==================================================
# MODEL CONFIGURATION
# ==================================================

MODEL_NAME = "BAAI/bge-m3"
BATCH_SIZE = 8
MAX_LENGTH = 1024
TOP_K_VALUES = [5, 10]
MRR_K = 10

# ==================================================
# FILE LOADING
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
                raise ValueError(
                    f"Invalid JSON in {file_path}, "
                    f"line {line_number}: {exc}"
                )

    return records

def load_json(file_path):
    with file_path.open("r", encoding="utf-8") as file:
        return json.load(file)

# ==================================================
# DATA VALIDATION
# ==================================================

def validate_inputs(fixed_chunks, semantic_chunks, dataset):
    if not fixed_chunks or not semantic_chunks:
        raise ValueError("Chunk files must not be empty.")

    queries = dataset.get("queries", [])
    if not queries:
        raise ValueError("No queries found in retrieval dataset.")

    fixed_docs = {item["doc_id"] for item in fixed_chunks}
    semantic_docs = {item["doc_id"] for item in semantic_chunks}

    if fixed_docs != semantic_docs:
        raise ValueError(
            "Fixed-size and semantic methods do not contain "
            "the same document IDs."
        )

    query_ids = [item["query_id"] for item in queries]
    if len(query_ids) != len(set(query_ids)):
        raise ValueError("Duplicate query IDs detected.")

    available_docs = fixed_docs
    for chunk in fixed_chunks + semantic_chunks:
        if not chunk.get("content", "").strip():
            raise ValueError(f"Empty chunk content: {chunk.get('chunk_id')}")

    for query in queries:
        if not query.get("query", "").strip():
            raise ValueError(f"Empty query: {query.get('query_id')}")

        relevant_ids = query.get("relevant_doc_ids", [])
        if not relevant_ids:
            raise ValueError(f"No relevant documents for {query['query_id']}")

        missing = set(relevant_ids) - available_docs
        if missing:
            raise ValueError(
                f"Relevant documents not found for "
                f"{query['query_id']}: {missing}"
            )

    print("Input validation: PASSED")
    print(f"Queries: {len(queries)}")
    print(f"Documents: {len(fixed_docs)}")
    print(f"Fixed-size chunks: {len(fixed_chunks)}")
    print(f"Semantic chunks: {len(semantic_chunks)}")

    return queries

# ==================================================
# EMBEDDING
# ==================================================

def normalize_vectors(vectors):
    vectors = np.asarray(vectors, dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms = np.maximum(norms, 1e-12)
    return vectors / norms


def encode_texts(model, texts):
    result = model.encode(
        texts,
        batch_size=BATCH_SIZE,
        max_length=MAX_LENGTH
    )
    vectors = result["dense_vecs"]
    return normalize_vectors(vectors)

# ==================================================
# DOCUMENT-LEVEL RETRIEVAL
# ==================================================

def retrieve_documents(chunk_records, chunk_vectors, query_vectors, queries):
    # Cosine similarity because vectors are normalized.
    similarity_matrix = np.matmul(
        query_vectors,
        chunk_vectors.T
    )
    results = []
    for query_index, query in enumerate(queries):

        # Keep the maximum chunk score for each document.
        document_scores = {}
        for chunk_index, chunk in enumerate(chunk_records):
            doc_id = chunk["doc_id"]
            score = float(similarity_matrix[query_index, chunk_index])

            if (
                doc_id not in document_scores
                or score > document_scores[doc_id]
            ):
                document_scores[doc_id] = score

        ranked_documents = sorted(document_scores.items(), key=lambda item: item[1], reverse=True)
        results.append({
            "query_id": query["query_id"],
            "query": query["query"],
            "category": query["category"],
            "relevant_doc_ids": query["relevant_doc_ids"],
            "ranked_documents": [
                {
                    "doc_id": doc_id,
                    "score": score
                }
                for doc_id, score in ranked_documents
            ]
        })

    return results

# ==================================================
# METRICS
# ==================================================

def calculate_query_metrics(result):

    relevant_ids = set(result["relevant_doc_ids"])
    ranked_ids = [
        item["doc_id"]
        for item in result["ranked_documents"]
    ]

    metrics = {}
    for k in TOP_K_VALUES:
        retrieved = set(ranked_ids[:k])
        recall = (
            len(relevant_ids.intersection(retrieved))
            / len(relevant_ids)
        )

        metrics[f"recall_at_{k}"] = recall

    reciprocal_rank = 0.0
    for rank, doc_id in enumerate(ranked_ids, start=1):
        if doc_id in relevant_ids:
            if rank <= MRR_K:
                reciprocal_rank = 1.0 / rank
            break

    metrics[f"mrr_at_{MRR_K}"] = reciprocal_rank
    return metrics

def calculate_summary(retrieval_results):
    per_query = []
    for result in retrieval_results:
        metrics = calculate_query_metrics(result)
        per_query.append({
            "query_id": result["query_id"],
            "category": result["category"],
            **metrics
        })

    metric_names = [
        "recall_at_5",
        "recall_at_10",
        f"mrr_at_{MRR_K}"
    ]

    overall = {}
    for metric in metric_names:
        overall[metric] = float(
            np.mean([item[metric] for item in per_query])
        )

    categories = sorted({
        item["category"]
        for item in per_query
    })

    by_category = {}
    for category in categories:
        category_items = [
            item for item in per_query
            if item["category"] == category
        ]

        by_category[category] = {
            "query_count": len(category_items),
            **{
                metric: float(
                    np.mean([
                        item[metric]
                        for item in category_items
                    ])
                )
                for metric in metric_names
            }
        }

    return {
        "query_count": len(per_query),
        "overall": overall,
        "by_category": by_category,
        "per_query": per_query
    }

# ==================================================
# CSV REPORT
# ==================================================

def export_csv(fixed_summary, semantic_summary):
    rows = []
    methods = {
        "fixed_size": fixed_summary,
        "semantic": semantic_summary
    }

    metric_names = [
        "recall_at_5",
        "recall_at_10",
        f"mrr_at_{MRR_K}"
    ]

    for method_name, summary in methods.items():
        for metric in metric_names:
            rows.append({
                "method": method_name,
                "metric_group": "overall",
                "category": "",
                "query_count": summary["query_count"],
                "metric": metric,
                "value": summary["overall"][metric]
            })

        for category, values in summary["by_category"].items():
            for metric in metric_names:
                rows.append({
                    "method": method_name,
                    "metric_group": "per_category",
                    "category": category,
                    "query_count": values["query_count"],
                    "metric": metric,
                    "value": values[metric]
                })

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    with CSV_OUTPUT.open("w", encoding="utf-8-sig", newline="") as file:
        fieldnames = [
            "method",
            "metric_group",
            "category",
            "query_count",
            "metric",
            "value"
        ]

        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

# ==================================================
# MAIN
# ==================================================

def main():
    print("=" * 60)
    print("CHUNKING RETRIEVAL EVALUATION")
    print("=" * 60)

    # --------------------------------------------------
    # Load inputs
    # --------------------------------------------------

    fixed_chunks = load_jsonl(FIXED_FILE)
    semantic_chunks = load_jsonl(SEMANTIC_FILE)
    dataset = load_json(QUERY_FILE)

    queries = validate_inputs(
        fixed_chunks,
        semantic_chunks,
        dataset
    )

    # --------------------------------------------------
    # Load embedding model
    # --------------------------------------------------

    print("\nLoading embedding model...")
    print(f"Model: {MODEL_NAME}")
    model = BGEM3FlagModel(MODEL_NAME, use_fp16=False)

    # --------------------------------------------------
    # Encode queries once
    # --------------------------------------------------

    query_texts = [item["query"] for item in queries]
    print("\nEncoding queries...")
    query_vectors = encode_texts(model, query_texts)

    # --------------------------------------------------
    # Fixed-size evaluation
    # --------------------------------------------------

    print("\nEvaluating fixed-size chunks...")
    fixed_texts = [
        item["content"]
        for item in fixed_chunks
    ]

    fixed_vectors = encode_texts(model, fixed_texts)
    fixed_results = retrieve_documents(
        fixed_chunks,
        fixed_vectors,
        query_vectors,
        queries
    )

    fixed_summary = calculate_summary(fixed_results)

    # --------------------------------------------------
    # Semantic evaluation
    # --------------------------------------------------

    print("\nEvaluating semantic chunks...")
    semantic_texts = [
        item["content"]
        for item in semantic_chunks
    ]

    semantic_vectors = encode_texts(model, semantic_texts)
    semantic_results = retrieve_documents(
        semantic_chunks,
        semantic_vectors,
        query_vectors,
        queries
    )

    semantic_summary = calculate_summary(semantic_results)

    # --------------------------------------------------
    # Save JSON report
    # --------------------------------------------------

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    report = {
        "experiment": "chunking_retrieval_comparison",
        "dataset": "chunking_retrieval_dataset.json",
        "model": MODEL_NAME,
        "retrieval_unit": "doc_id",
        "metrics": [
            "Recall@5",
            "Recall@10",
            f"MRR@{MRR_K}"
        ],
        "methods": {
            "fixed_size": fixed_summary,
            "semantic": semantic_summary
        }
    }

    with JSON_OUTPUT.open("w", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)

    # --------------------------------------------------
    # Save CSV report
    # --------------------------------------------------

    export_csv( fixed_summary, semantic_summary)

    # --------------------------------------------------
    # Display results
    # --------------------------------------------------

    print("\n" + "=" * 60)
    print("OVERALL RESULTS")
    print("=" * 60)

    metric_names = [
        "recall_at_5",
        "recall_at_10",
        f"mrr_at_{MRR_K}"
    ]

    print(
        f"{'Metric':<20}"
        f"{'Fixed-size':<18}"
        f"{'Semantic':<18}"
    )

    print("-" * 56)
    for metric in metric_names:
        fixed_value = fixed_summary["overall"][metric]
        semantic_value = semantic_summary["overall"][metric]
        print(
            f"{metric:<20}"
            f"{fixed_value:<18.4f}"
            f"{semantic_value:<18.4f}"
        )

    print("\nREPORTS SAVED")
    print(f"JSON: {JSON_OUTPUT}")
    print(f"CSV:  {CSV_OUTPUT}")
    print("\nQdrant was not accessed or modified.")
    print("Production embeddings were not modified.")
    print("\nEVALUATION COMPLETED")

if __name__ == "__main__":
    main()
