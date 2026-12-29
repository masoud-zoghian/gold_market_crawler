import csv
import getpass
import json
import os
import time
from pathlib import Path
import numpy as np
import requests

from FlagEmbedding import BGEM3FlagModel
from qdrant_client import QdrantClient

# ==================================================
# PATHS AND CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[3]
DATASET_FILE = BASE_DIR / "data" / "benchmark" / "chunking_retrieval_dataset.json"

QDRANT_PATH = BASE_DIR / "data" / "qdrant_db"
OUTPUT_DIR = BASE_DIR / "reports" / "phase-4"

JSON_OUTPUT = OUTPUT_DIR / "embedding_comparison_v1.json"
CSV_OUTPUT = OUTPUT_DIR / "embedding_comparison_v1.csv"

BGE_MODEL_NAME = "BAAI/bge-m3"
OPENAI_MODEL_NAME = "text-embedding-3-large"

BGE_COLLECTION = "gold_market_knowledge_v2"
OPENAI_COLLECTION = "gold_market_knowledge_phase4_openai_large"

VECTOR_SIZE = 1024
MAX_LENGTH = 1024
BATCH_SIZE = 8

TOP_K_VALUES = [5, 10]
QDRANT_LIMIT = 122
GAPGPT_ENDPOINT = "https://api.gapgpt.app/v1/embeddings"

# Based on the user's GapGPT model listing
OPENAI_PRICE_PER_MILLION = 0.13

# ==================================================
# LOAD DATASET
# ==================================================

def load_dataset():
    with DATASET_FILE.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    queries = dataset["queries"]
    if len(queries) != 30:
        raise ValueError(f"Expected 30 queries, found {len(queries)}")

    query_ids = [item["query_id"] for item in queries]
    if len(query_ids) != len(set(query_ids)):
        raise ValueError("Duplicate query IDs found.")

    for item in queries:
        if not item.get("query"):
            raise ValueError(f"Empty query: {item.get('query_id')}")

        relevant_ids = item.get("relevant_doc_ids")
        if not relevant_ids:
            raise ValueError(f"Missing relevant_doc_ids: {item['query_id']}")

        if len(relevant_ids) != len(set(relevant_ids)):
            raise ValueError(f"Duplicate relevant document IDs: {item['query_id']}")

    return queries

# ==================================================
# OPENAI EMBEDDING THROUGH GAPGPT
# ==================================================

def generate_openai_embeddings(queries, api_key):
    texts = [item["query"] for item in queries]

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": OPENAI_MODEL_NAME,
        "input": texts,
        "dimensions": VECTOR_SIZE,
        "encoding_format": "float"
    }

    start_time = time.perf_counter()
    response = requests.post(
        GAPGPT_ENDPOINT,
        headers=headers,
        json=payload,
        timeout=180
    )

    response.raise_for_status()
    result = response.json()
    elapsed = time.perf_counter() - start_time

    embeddings = sorted(
        result["data"],
        key=lambda item: item["index"]
    )

    vectors = [item["embedding"] for item in embeddings]
    if len(vectors) != len(queries):
        raise ValueError("OpenAI embedding count mismatch.")

    for vector in vectors:
        if len(vector) != VECTOR_SIZE:
            raise ValueError(f"Invalid OpenAI vector dimension: {len(vector)}")

    token_usage = result.get("usage", {}).get("prompt_tokens")
    return vectors, {
        "embedding_time_seconds": round(elapsed, 4),
        "input_tokens": token_usage,
        "estimated_cost_usd": (
            round(
                token_usage / 1_000_000 * OPENAI_PRICE_PER_MILLION,
                8
            )
            if token_usage is not None
            else None
        )
    }

# ==================================================
# BGE-M3 EMBEDDINGS
# ==================================================

def generate_bge_embeddings(queries):
    print("\nLoading BGE-M3 model...")

    model = BGEM3FlagModel(BGE_MODEL_NAME, use_fp16=False)
    texts = [item["query"] for item in queries]
    start_time = time.perf_counter()

    result = model.encode(
        texts,
        batch_size=BATCH_SIZE,
        max_length=MAX_LENGTH
    )

    elapsed = time.perf_counter() - start_time
    vectors = result["dense_vecs"]

    if len(vectors) != len(queries):
        raise ValueError("BGE embedding count mismatch.")

    if any(len(vector) != VECTOR_SIZE for vector in vectors):
        raise ValueError("Invalid BGE vector dimension.")

    return vectors, {
        "embedding_time_seconds": round(elapsed, 4),
        "input_tokens": None,
        "estimated_cost_usd": None
    }

# ==================================================
# QDRANT RETRIEVAL
# ==================================================

def retrieve_documents(client, collection_name, vectors, queries):
    all_results = []
    total_search_time = 0.0

    for index, (vector, query_item) in enumerate(zip(vectors, queries), start=1):
        start_time = time.perf_counter()

        response = client.query_points(
            collection_name=collection_name,
            query=(
                vector.tolist()
                if hasattr(vector, "tolist")
                else vector
            ),
            limit=QDRANT_LIMIT,
            with_payload=True
        )

        search_time = time.perf_counter() - start_time
        total_search_time += search_time

        # ------------------------------------------
        # Best chunk score per document
        # ------------------------------------------

        document_scores = {}
        for point in response.points:
            payload = point.payload or {}

            doc_id = (
                payload.get("doc_id")
                or payload.get("document_id")
            )

            if not doc_id:
                continue

            score = float(point.score)

            if (
                doc_id not in document_scores
                or score > document_scores[doc_id]
            ):
                document_scores[doc_id] = score

        ranked_documents = sorted(
            document_scores.items(),
            key=lambda item: item[1],
            reverse=True
        )

        ranked_doc_ids = [item[0] for item in ranked_documents]

        all_results.append({
            "query_id": query_item["query_id"],
            "category": query_item["category"],
            "relevant_doc_ids": query_item["relevant_doc_ids"],
            "ranked_doc_ids": ranked_doc_ids,
            "search_time_seconds": round(search_time, 6)
        })

        print(
            f"Retrieved {index}/{len(queries)} "
            f"| {query_item['query_id']}"
        )
    return all_results, total_search_time

# ==================================================
# NDCG@10 - BINARY RELEVANCE
# ==================================================

def calculate_ndcg_at_k(ranked_doc_ids, relevant_doc_ids, k=10):
    """
    Binary relevance:
        Relevant document = 1
        Non-relevant document = 0

    DCG@k = sum(rel_i / log2(i + 1))
    IDCG@k = ideal DCG using the same number
             of relevant documents.
    """

    relevant = set(relevant_doc_ids)

    # ----------------------------------------------
    # Actual DCG
    # ----------------------------------------------

    dcg = 0.0
    for rank, doc_id in enumerate(ranked_doc_ids[:k], start=1):
        relevance = 1.0 if doc_id in relevant else 0.0
        dcg += relevance / np.log2(rank + 1)

    # ----------------------------------------------
    # Ideal DCG
    # ----------------------------------------------

    ideal_relevant_count = min(len(relevant), k)

    idcg = sum(
        1.0 / np.log2(rank + 1)
        for rank in range(1, ideal_relevant_count + 1)
    )

    if idcg == 0:
        return 0.0

    return float(dcg / idcg)

# ==================================================
# RETRIEVAL METRICS
# ==================================================

def calculate_metrics(results):
    summary = {}

    # ----------------------------------------------
    # Recall@5 and Recall@10
    # ----------------------------------------------

    for k in TOP_K_VALUES:
        recalls = []

        for item in results:
            relevant = set(item["relevant_doc_ids"])
            retrieved = set(item["ranked_doc_ids"][:k])
            recall = (
                len(relevant.intersection(retrieved))
                / len(relevant)
            )

            recalls.append(recall)

        summary[f"recall_at_{k}"] = round(float(np.mean(recalls)), 6)

    # ----------------------------------------------
    # MRR@10
    # ----------------------------------------------

    reciprocal_ranks = []

    for item in results:
        relevant = set(item["relevant_doc_ids"])
        reciprocal_rank = 0.0

        for rank, doc_id in enumerate(item["ranked_doc_ids"][:10], start=1):
            if doc_id in relevant:
                reciprocal_rank = 1.0 / rank
                break

        reciprocal_ranks.append(reciprocal_rank)

    summary["mrr_at_10"] = round(float(np.mean(reciprocal_ranks)), 6)

    # ----------------------------------------------
    # nDCG@10 - Binary Relevance
    # ----------------------------------------------

    ndcg_scores = []
    for item in results:
        score = calculate_ndcg_at_k(
            ranked_doc_ids=item["ranked_doc_ids"],
            relevant_doc_ids=item["relevant_doc_ids"],
            k=10
        )

        ndcg_scores.append(score)

    summary["ndcg_at_10"] = round(float(np.mean(ndcg_scores)), 6)
    return summary

# ==================================================
# CATEGORY METRICS
# ==================================================

def calculate_category_metrics(results):

    categories = sorted({item["category"] for item in results})
    output = {}

    for category in categories:
        category_results = [
            item for item in results
            if item["category"] == category
        ]

        output[category] = {
            "query_count": len(category_results),
            **calculate_metrics(category_results)
        }

    return output

# ==================================================
# EVALUATE ONE MODEL
# ==================================================

def evaluate_model(
    model_name,
    collection_name,
    vectors,
    embedding_info,
    queries,
    client
):
    print("\n" + "=" * 65)
    print(f"RETRIEVAL: {model_name}")
    print(f"COLLECTION: {collection_name}")
    print("=" * 65)

    results, total_search_time = retrieve_documents(
        client,
        collection_name,
        vectors,
        queries
    )

    metrics = calculate_metrics(results)
    category_metrics = calculate_category_metrics(results)

    total_time = (
        embedding_info["embedding_time_seconds"]
        + total_search_time
    )

    return {
        "model": model_name,
        "collection": collection_name,
        "query_count": len(queries),
        "metrics": metrics,
        "category_metrics": category_metrics,
        "timing": {
            "embedding_time_seconds": embedding_info[
                "embedding_time_seconds"
            ],
            "total_search_time_seconds": round(
                total_search_time, 4
            ),
            "average_search_time_seconds": round(
                total_search_time / len(queries), 6
            ),
            "total_time_seconds": round(total_time, 4)
        },
        "usage": {
            "input_tokens": embedding_info["input_tokens"],
            "estimated_cost_usd": embedding_info[
                "estimated_cost_usd"
            ]
        },
        "query_results": results
    }

# ==================================================
# EXPORT CSV
# ==================================================

def export_csv(bge_result, openai_result):
    rows = []

    for model_result in [bge_result, openai_result]:
        model_name = model_result["model"]

        for item in model_result["query_results"]:
            relevant = set(item["relevant_doc_ids"])
            ranked = item["ranked_doc_ids"]

            first_relevant_rank = None
            for rank, doc_id in enumerate(ranked[:10], start=1):
                if doc_id in relevant:
                    first_relevant_rank = rank
                    break

            recall_5 = (
                len(relevant.intersection(set(ranked[:5])))
                / len(relevant)
            )

            recall_10 = (
                len(relevant.intersection(set(ranked[:10])))
                / len(relevant)
            )

            ndcg_10 = calculate_ndcg_at_k(
                ranked_doc_ids=ranked,
                relevant_doc_ids=item["relevant_doc_ids"],
                k=10
            )

            rows.append({
                "model": model_name,
                "query_id": item["query_id"],
                "category": item["category"],
                "relevant_doc_ids": "|".join(
                    item["relevant_doc_ids"]
                ),
                "first_relevant_rank": first_relevant_rank,
                "recall_at_5": round(recall_5, 6),
                "recall_at_10": round(recall_10, 6),
                "ndcg_at_10": round(ndcg_10, 6),
                "search_time_seconds": item[
                    "search_time_seconds"
                ]
            })

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with CSV_OUTPUT.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

# ==================================================
# MAIN
# ==================================================

def main():
    print("=" * 65)
    print("PHASE 4.3 - EMBEDDING RETRIEVAL COMPARISON")
    print("=" * 65)

    queries = load_dataset()
    print("Dataset queries:", len(queries))
    api_key = os.getenv("GAPGPT_API_KEY")

    if not api_key:
        api_key = getpass.getpass("Enter GapGPT API Key: ")

    client = QdrantClient(path=str(QDRANT_PATH))

    try:
        # ------------------------------------------
        # Validate collections
        # ------------------------------------------

        required_collections = [BGE_COLLECTION, OPENAI_COLLECTION]

        for collection_name in required_collections:
            if not client.collection_exists(collection_name):
                raise RuntimeError(f"Collection not found: {collection_name}")

            info = client.get_collection(collection_name)
            dimensions = info.config.params.vectors.size
            if dimensions != VECTOR_SIZE:
                raise ValueError(
                    f"Invalid dimensions in {collection_name}: "
                    f"{dimensions}"
                )

            count = client.count(collection_name=collection_name, exact=True).count
            if count != 122:
                raise ValueError(
                    f"Expected 122 points in {collection_name}, "
                    f"found {count}"
                )

        # ------------------------------------------
        # BGE-M3
        # ------------------------------------------

        bge_vectors, bge_info = generate_bge_embeddings(queries)
        bge_result = evaluate_model(
            BGE_MODEL_NAME,
            BGE_COLLECTION,
            bge_vectors,
            bge_info,
            queries,
            client
        )

        # ------------------------------------------
        # OpenAI text-embedding-3-large
        # ------------------------------------------

        print("\nGenerating GapGPT embeddings...")
        openai_vectors, openai_info = (generate_openai_embeddings(queries, api_key))

        openai_result = evaluate_model(
            OPENAI_MODEL_NAME,
            OPENAI_COLLECTION,
            openai_vectors,
            openai_info,
            queries,
            client
        )

        # ------------------------------------------
        # EXPORT JSON
        # ------------------------------------------

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        final_result = {
            "phase": "4.3",
            "experiment": "embedding_retrieval_comparison",
            "dataset": str(DATASET_FILE.relative_to(BASE_DIR)),
            "query_count": len(queries),
            "retrieval_unit": "doc_id",
            "relevance_type": "binary",
            "top_k_values": TOP_K_VALUES,
            "models": {
                "bge_m3": bge_result,
                "text_embedding_3_large": openai_result
            }
        }

        with JSON_OUTPUT.open("w", encoding="utf-8") as file:
            json.dump(final_result, file, ensure_ascii=False, indent=2)

        # ------------------------------------------
        # EXPORT CSV
        # ------------------------------------------

        export_csv(bge_result, openai_result)

        # ------------------------------------------
        # SUMMARY
        # ------------------------------------------

        print("\n" + "=" * 65)
        print("EMBEDDING COMPARISON SUMMARY")
        print("=" * 65)

        for result in [bge_result, openai_result]:
            print(f"\nModel: {result['model']}")
            print("Collection:", result["collection"])

            for metric, value in result["metrics"].items():
                print(f"{metric}: {value}")

            print("Embedding time:", result["timing"]["embedding_time_seconds"])
            print("Average search time:", result["timing"]["average_search_time_seconds"])

            print("Total time:", result["timing"]["total_time_seconds"])
            print("Input tokens:", result["usage"]["input_tokens"])

            print("Estimated cost:", result["usage"]["estimated_cost_usd"])

        print("\nReports created:")
        print(JSON_OUTPUT)
        print(CSV_OUTPUT)

        print("\nCOMPARISON COMPLETED")

    finally:
        client.close()

if __name__ == "__main__":
    main()
