import json
import re
import time
import unicodedata
from pathlib import Path
import numpy as np
import pandas as pd

import bm25s
import jsonlines
from FlagEmbedding import BGEM3FlagModel

from qdrant_client import QdrantClient
from ranx import Qrels, Run, evaluate
from bm25s.tokenization import Tokenizer

# ==================================================
# PATHS AND CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[3]

CHUNKS_PATH = BASE_DIR / "data" / "processed" / "chunks.jsonl"
DATASET_PATH = BASE_DIR / "data" / "benchmark" / "chunking_retrieval_dataset.json"

QDRANT_PATH = BASE_DIR / "data" / "qdrant_db"
COLLECTION_NAME = "gold_market_knowledge_v2"

REPORT_DIR = BASE_DIR / "reports" / "phase-4"
JSON_OUTPUT = REPORT_DIR / "hybrid_retrieval_v1.json"
CSV_OUTPUT = REPORT_DIR / "hybrid_retrieval_v1.csv"

BGE_MODEL_NAME = "BAAI/bge-m3"
VECTOR_SIZE = 1024
MAX_LENGTH = 1024
BATCH_SIZE = 8

EXPECTED_CHUNKS = 122
EXPECTED_QUERIES = 30

BM25_K1 = 1.5
BM25_B = 0.75
RRF_K = 60

BGE_WEIGHT = 0.70
BM25_WEIGHT = 0.30

METRICS = ["recall@5", "recall@10", "mrr@10", "ndcg@10"]

METRIC_NAMES = {
    "recall@5": "recall_at_5",
    "recall@10": "recall_at_10",
    "mrr@10": "mrr_at_10",
    "ndcg@10": "ndcg_at_10",
}

# ==================================================
# TEXT NORMALIZATION
# ==================================================

def normalize_text(text):
    text = str(text or "")
    text = unicodedata.normalize("NFKC", text)

    text = text.replace("ي", "ی")
    text = text.replace("ى", "ی")
    text = text.replace("ك", "ک")

    text = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", text)
    text = text.replace("\u200c", " ")

    tokens = re.findall(
        r"[a-zA-Z0-9\u0600-\u06FF]+",
        text.lower()
    )

    return " ".join(tokens)

# ==================================================
# FILE LOADING
# ==================================================

def load_chunks():
    with jsonlines.open(CHUNKS_PATH) as reader:
        raw_chunks = list(reader)

    chunks = []
    for item in raw_chunks:
        chunk_id = (
            item.get("chunk_id")
            or item.get("id")
        )
        doc_id = (
            item.get("doc_id")
            or item.get("document_id")
            or item.get("source_id")
        )
        content = (
            item.get("content")
            or item.get("text")
            or item.get("chunk_text")
        )

        if chunk_id is None or doc_id is None or content is None:
            raise ValueError(f"Invalid chunk record. Fields: {list(item.keys())}")

        chunks.append({
            "chunk_id": str(chunk_id),
            "doc_id": str(doc_id),
            "content": str(content),
        })

    if len(chunks) != EXPECTED_CHUNKS:
        raise ValueError(f"Expected {EXPECTED_CHUNKS} chunks, found {len(chunks)}")

    chunks_df = pd.DataFrame(chunks)
    if chunks_df["chunk_id"].duplicated().any():
        raise ValueError("Duplicate chunk IDs detected.")

    chunks_df["normalized_content"] = (chunks_df["content"].map(normalize_text))
    if chunks_df["normalized_content"].str.strip().eq("").any():
        raise ValueError("Empty searchable chunk detected.")

    return chunks_df


def load_queries():
    with DATASET_PATH.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    queries = dataset["queries"]
    if len(queries) != EXPECTED_QUERIES:
        raise ValueError(f"Expected {EXPECTED_QUERIES} queries, found {len(queries)}")

    query_ids = [item["query_id"] for item in queries]
    if len(query_ids) != len(set(query_ids)):
        raise ValueError("Duplicate query IDs detected.")

    return queries

# ==================================================
# BM25 INDEX
# ==================================================

def build_bm25_index(chunks_df):
    tokenizer = Tokenizer(splitter=lambda text: text.split())
    corpus_tokens = tokenizer.tokenize(chunks_df["normalized_content"].tolist())
    retriever = bm25s.BM25(
        k1=BM25_K1,
        b=BM25_B,
        method="atire",
        idf_method="lucene",
        dtype="float64",
    )

    retriever.index(corpus_tokens, show_progress=False)

    return retriever, tokenizer

# ==================================================
# BM25 DOCUMENT RANKING
# ==================================================

def retrieve_bm25_documents(retriever, tokenizer, query, chunks_df):
    normalized_query = normalize_text(query)
    query_tokens = tokenizer.tokenize([normalized_query])

    if len(query_tokens[0]) == 0:
        return []

    chunk_indices, chunk_scores = retriever.retrieve(query_tokens, k=len(chunks_df))
    chunk_indices = np.asarray(chunk_indices[0])
    chunk_scores = np.asarray(chunk_scores[0])

    scored_chunks = pd.DataFrame({
        "chunk_index": chunk_indices,
        "score": chunk_scores,
    })

    scored_chunks = scored_chunks[
        scored_chunks["chunk_index"] >= 0
    ].copy()

    metadata = chunks_df.reset_index(names="chunk_index")[
        ["chunk_index", "doc_id", "chunk_id"]
    ]

    scored_chunks = scored_chunks.merge(
        metadata,
        on="chunk_index",
        how="left",
        validate="one_to_one",
    )

    ranked = (
        scored_chunks
        .sort_values(
            ["score", "doc_id", "chunk_id"],
            ascending=[False, True, True],
            kind="stable",
        )
        .drop_duplicates("doc_id", keep="first")
        .sort_values(
            ["score", "doc_id"],
            ascending=[False, True],
            kind="stable",
        )
    )

    return [
        {
            "doc_id": str(row.doc_id),
            "score": float(row.score),
        }
        for row in ranked.itertuples()
    ]

# ==================================================
# BGE-M3 DOCUMENT RANKING
# ==================================================

def retrieve_bge_documents(client, model, query):
    encoded = model.encode(
        [query],
        batch_size=1,
        max_length=MAX_LENGTH,
    )

    vector = encoded["dense_vecs"][0]
    if len(vector) != VECTOR_SIZE:
        raise ValueError(f"Invalid BGE vector dimension: {len(vector)}")

    response = client.query_points(
        collection_name=COLLECTION_NAME,
        query=vector.tolist(),
        limit=EXPECTED_CHUNKS,
        with_payload=True,
    )

    document_scores = {}
    for point in response.points:
        payload = point.payload or {}

        doc_id = (
            payload.get("doc_id")
            or payload.get("document_id")
        )

        if not doc_id:
            continue

        doc_id = str(doc_id)
        score = float(point.score)

        if (
            doc_id not in document_scores
            or score > document_scores[doc_id]
        ):
            document_scores[doc_id] = score

    ranked = sorted(document_scores.items(), key=lambda item: (-item[1], item[0]))
    return [
        {"doc_id": doc_id, "score": score}
        for doc_id, score in ranked
    ]

# ==================================================
# RANKING UTILITIES
# ==================================================

def ranking_to_dict(ranked_results):
    return {
        item["doc_id"]: position
        for position, item in enumerate(ranked_results, start=1)
    }

def score_dict(ranked_results):
    return {item["doc_id"]: float(item["score"]) for item in ranked_results}

# ==================================================
# RECIPROCAL RANK FUSION
# ==================================================

def reciprocal_rank_fusion(bge_ranked, bm25_ranked):
    bge_ranks = ranking_to_dict(bge_ranked)
    bm25_ranks = ranking_to_dict(bm25_ranked)

    all_doc_ids = set(bge_ranks) | set(bm25_ranks)
    fused_scores = {}

    for doc_id in all_doc_ids:
        score = 0.0

        if doc_id in bge_ranks:
            score += 1.0 / (RRF_K + bge_ranks[doc_id])

        if doc_id in bm25_ranks:
            score += 1.0 / (RRF_K + bm25_ranks[doc_id])

        fused_scores[doc_id] = score

    return sort_fused_scores(fused_scores)

# ==================================================
# WEIGHTED RECIPROCAL RANK FUSION
# ==================================================

def weighted_rrf(bge_ranked, bm25_ranked):
    bge_ranks = ranking_to_dict(bge_ranked)
    bm25_ranks = ranking_to_dict(bm25_ranked)

    all_doc_ids = set(bge_ranks) | set(bm25_ranks)
    fused_scores = {}

    for doc_id in all_doc_ids:
        score = 0.0

        if doc_id in bge_ranks:
            score += (
                BGE_WEIGHT
                / (RRF_K + bge_ranks[doc_id])
            )

        if doc_id in bm25_ranks:
            score += (
                BM25_WEIGHT
                / (RRF_K + bm25_ranks[doc_id])
            )

        fused_scores[doc_id] = score

    return sort_fused_scores(fused_scores)

# ==================================================
# RELATIVE SCORE FUSION
# ==================================================

def min_max_normalize(scores):
    if not scores:
        return {}

    values = np.asarray(list(scores.values()), dtype=float)
    minimum = float(values.min())
    maximum = float(values.max())

    if maximum == minimum:
        return {key: 0.0 for key in scores}

    return {
        key: (float(value) - minimum) / (maximum - minimum)
        for key, value in scores.items()
    }

def relative_score_fusion(bge_ranked, bm25_ranked):
    bge_scores = score_dict(bge_ranked)
    bm25_scores = score_dict(bm25_ranked)

    all_doc_ids = set(bge_scores) | set(bm25_scores)

    normalized_bge = min_max_normalize(bge_scores)
    normalized_bm25 = min_max_normalize(bm25_scores)

    fused_scores = {}
    for doc_id in all_doc_ids:
        bge_score = normalized_bge.get(doc_id, 0.0)
        bm25_score = normalized_bm25.get(doc_id, 0.0)

        fused_scores[doc_id] = (
            BGE_WEIGHT * bge_score
            + BM25_WEIGHT * bm25_score
        )

    return sort_fused_scores(fused_scores)

def sort_fused_scores(scores):
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))

    return [
        {"doc_id": doc_id, "score": float(score)}
        for doc_id, score in ranked
    ]

# ==================================================
# METRICS - RANX
# ==================================================

def calculate_metrics(query_id, ranked_results, relevant_doc_ids):
    if not ranked_results or not relevant_doc_ids:
        return {name: 0.0 for name in METRIC_NAMES.values()}

    qrels = Qrels({
        query_id: {
            doc_id: 1
            for doc_id in relevant_doc_ids
        }
    })

    run_scores = {
        item["doc_id"]: float(len(ranked_results) - position)
        for position, item in enumerate(ranked_results)
    }

    run = Run({query_id: run_scores})
    scores = evaluate(qrels, run, METRICS)
    return {
        METRIC_NAMES[metric]: float(scores[metric])
        for metric in METRICS
    }

# ==================================================
# EVALUATION SUMMARY
# ==================================================

def summarize_method(results):
    results_df = pd.DataFrame(results)
    metric_columns = list(METRIC_NAMES.values())
    overall = {
        metric: float(results_df[metric].mean())
        for metric in metric_columns
    }

    categories = {}
    for category, group in results_df.groupby("category", sort=False):
        
        categories[category] = {
            "query_count": int(len(group)),
            **{
                metric: float(group[metric].mean())
                for metric in metric_columns
            },
        }

    return overall, categories

# ==================================================
# MAIN
# ==================================================

def main():
    print("=" * 65)
    print("PHASE 4.5 - HYBRID RETRIEVAL")
    print("=" * 65)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    # --------------------------------------------------
    # Load and validate data
    # --------------------------------------------------

    print("\nLoading chunks and queries...")
    chunks_df = load_chunks()
    queries = load_queries()

    known_doc_ids = set(chunks_df["doc_id"].astype(str))
    for query in queries:
        relevant_ids = set(str(item) for item in query["relevant_doc_ids"])

        missing = relevant_ids - known_doc_ids
        if missing:
            raise ValueError(
                f"Unknown relevant document IDs in "
                f"{query['query_id']}: {sorted(missing)}"
            )

    print("Chunks:", len(chunks_df))
    print("Documents:", chunks_df["doc_id"].nunique())
    print("Queries:", len(queries))

    # --------------------------------------------------
    # Build BM25
    # --------------------------------------------------

    print("\nBuilding BM25 index...")
    bm25_start = time.perf_counter()
    bm25_retriever, tokenizer = build_bm25_index(chunks_df)
    bm25_index_time = time.perf_counter() - bm25_start
    print(f"BM25 index time: {bm25_index_time:.4f}s")

    # --------------------------------------------------
    # Validate Qdrant
    # --------------------------------------------------

    client = QdrantClient(path=str(QDRANT_PATH))
    try:
        if not client.collection_exists(COLLECTION_NAME):
            raise RuntimeError(f"Collection not found: {COLLECTION_NAME}")

        collection_info = client.get_collection(COLLECTION_NAME)
        dimensions = collection_info.config.params.vectors.size

        if dimensions != VECTOR_SIZE:
            raise ValueError(f"Expected {VECTOR_SIZE} dimensions, found {dimensions}")

        point_count = client.count(collection_name=COLLECTION_NAME, exact=True).count
        if point_count != EXPECTED_CHUNKS:
            raise ValueError(f"Expected {EXPECTED_CHUNKS} points, found {point_count}")

        # --------------------------------------------------
        # Load BGE-M3
        # --------------------------------------------------

        print("\nLoading BGE-M3 model...")
        model = BGEM3FlagModel(BGE_MODEL_NAME, use_fp16=False)

        # --------------------------------------------------
        # Run hybrid retrieval
        # --------------------------------------------------

        methods = {
            "rrf": [],
            "weighted_rrf": [],
            "relative_score_fusion": [],
        }

        timing = {
            "bge_retrieval_seconds": 0.0,
            "bm25_retrieval_seconds": 0.0,
            "fusion_seconds": 0.0,
        }

        print("\nRunning hybrid retrieval...")
        for index, query_item in enumerate(queries, start=1):
            query_id = str(query_item["query_id"])
            query_text = str(query_item["query"])

            # BGE retrieval
            start = time.perf_counter()
            bge_ranked = retrieve_bge_documents(client, model, query_text)
            timing["bge_retrieval_seconds"] += (time.perf_counter() - start)

            # BM25 retrieval
            start = time.perf_counter()
            bm25_ranked = retrieve_bm25_documents(
                bm25_retriever,
                tokenizer,
                query_text,
                chunks_df,
            )
            timing["bm25_retrieval_seconds"] += (time.perf_counter() - start)

            # Fusion
            start = time.perf_counter()
            fused_rankings = {
                "rrf": reciprocal_rank_fusion(
                    bge_ranked,
                    bm25_ranked,
                ),
                "weighted_rrf": weighted_rrf(
                    bge_ranked,
                    bm25_ranked,
                ),
                "relative_score_fusion": relative_score_fusion(
                    bge_ranked,
                    bm25_ranked,
                ),
            }

            timing["fusion_seconds"] += (time.perf_counter() - start)
            relevant_ids = [
                str(item)
                for item in query_item["relevant_doc_ids"]
            ]

            for method_name, ranked in fused_rankings.items():
                metrics = calculate_metrics(query_id, ranked, relevant_ids)
                methods[method_name].append({
                    "query_id": query_id,
                    "query": query_text,
                    "category": query_item.get(
                        "category",
                        "uncategorized",
                    ),
                    "relevant_doc_ids": relevant_ids,
                    **metrics,
                    "ranked_results": ranked,
                })

            print(
                f"[{index:02d}/{len(queries)}] "
                f"{query_id} completed"
            )

        # --------------------------------------------------
        # Aggregate metrics
        # --------------------------------------------------

        summaries = {}
        for method_name, results in methods.items():
            overall, category_metrics = summarize_method(results)
            summaries[method_name] = {
                "overall_metrics": overall,
                "category_metrics": category_metrics,
                "query_results": results,
            }

        # --------------------------------------------------
        # Timing
        # --------------------------------------------------

        timing["total_retrieval_seconds"] = (
            timing["bge_retrieval_seconds"]
            + timing["bm25_retrieval_seconds"]
        )

        timing["average_total_retrieval_seconds"] = (
            timing["total_retrieval_seconds"] / len(queries)
        )

        timing["bm25_index_build_seconds"] = bm25_index_time

        # --------------------------------------------------
        # Export JSON
        # --------------------------------------------------

        report = {
            "phase": "4.5",
            "experiment": "hybrid_retrieval",
            "version": "v1",
            "corpus": {
                "chunk_count": int(len(chunks_df)),
                "document_count": int(chunks_df["doc_id"].nunique()),
                "query_count": len(queries),
                
                "retrieval_unit": "document",
                "document_aggregation": (
                    "maximum chunk score per document "
                    "for each individual retriever"
                ),
            },
            "configuration": {
                "vector_model": BGE_MODEL_NAME,
                "vector_collection": COLLECTION_NAME,
                "bm25_library": "bm25s",
                "evaluation_library": "ranx",
                "bm25_k1": BM25_K1,
                "bm25_b": BM25_B,
                "rrf_k": RRF_K,
                "bge_weight": BGE_WEIGHT,
                "bm25_weight": BM25_WEIGHT,
                "relative_score_normalization": "min-max",
                "metrics": METRICS,
            },
            "timing": timing,
            "methods": summaries,
            "limitations": [
                "The benchmark contains only 30 queries.",
                "Each query currently has one relevant document ID.",
                "Relevance labels have not been independently "
                "audited as complete ground truth.",
                "Weighted fusion weights were fixed in advance "
                "and were not optimized on this evaluation set.",
                "Relative Score Fusion uses min-max normalization "
                "over the retrieved document scores for each query.",
                "BGE and BM25 retrieval timings include query "
                "processing but exclude initial model loading "
                "and BM25 index construction.",
            ],
        }

        with JSON_OUTPUT.open("w", encoding="utf-8") as file:
            json.dump(report, file, ensure_ascii=False, indent=2,)

        # --------------------------------------------------
        # Export CSV
        # --------------------------------------------------

        csv_rows = []
        for method_name, results in methods.items():
            for item in results:
                ranked = item["ranked_results"]

                first_relevant_rank = None
                relevant_set = set(item["relevant_doc_ids"])

                for rank, result in enumerate(ranked, start=1):
                    if result["doc_id"] in relevant_set:
                        first_relevant_rank = rank
                        break

                csv_rows.append({
                    "method": method_name,
                    "query_id": item["query_id"],
                    "category": item["category"],
                    "query": item["query"],
                    "relevant_doc_ids": "|".join(
                        item["relevant_doc_ids"]
                    ),
                    "first_relevant_rank": first_relevant_rank,
                    **{
                        metric: item[metric]
                        for metric in METRIC_NAMES.values()
                    },
                    "top_10_doc_ids": "|".join(
                        result["doc_id"]
                        for result in ranked[:10]
                    ),
                })

        pd.DataFrame(csv_rows).to_csv(CSV_OUTPUT, index=False, encoding="utf-8-sig")

        # --------------------------------------------------
        # Console summary
        # --------------------------------------------------

        print("\n" + "=" * 65)
        print("HYBRID RETRIEVAL SUMMARY")
        print("=" * 65)

        for method_name, result in summaries.items():
            print(f"\nMethod: {method_name}")

            for metric, value in result["overall_metrics"].items():
                print(f"{metric}: {value:.6f}")

        print("\nTiming:")
        for name, value in timing.items():
            print(f"{name}: {value:.6f}s")

        print("\nReports created:")
        print(JSON_OUTPUT)
        print(CSV_OUTPUT)

        print("\nPHASE 4.5 - HYBRID RETRIEVAL COMPLETED")

    finally:
        client.close()

# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
