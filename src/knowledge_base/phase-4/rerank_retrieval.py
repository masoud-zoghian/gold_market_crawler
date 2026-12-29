import json
import re
import time
import unicodedata
from pathlib import Path

import bm25s
import jsonlines
import numpy as np
import pandas as pd

from FlagEmbedding import BGEM3FlagModel, FlagReranker
from bm25s.tokenization import Tokenizer
from qdrant_client import QdrantClient
from ranx import Qrels, Run, evaluate

# ==================================================
# PATHS AND CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[3]
CHUNKS_PATH = BASE_DIR / "data" / "processed" / "chunks.jsonl"
DATASET_PATH = BASE_DIR / "data" / "benchmark" / "chunking_retrieval_dataset.json"

QDRANT_PATH = BASE_DIR / "data" / "qdrant_db"
COLLECTION_NAME = "gold_market_knowledge_v2"

REPORT_DIR = BASE_DIR / "reports" / "phase-4"
JSON_OUTPUT = REPORT_DIR / "reranking_v3.json"
CSV_OUTPUT = REPORT_DIR / "reranking_v3.csv"

BGE_MODEL_NAME = "BAAI/bge-m3"
RERANKER_MODEL_NAME = "BAAI/bge-reranker-v2-m3"

VECTOR_SIZE = 1024
MAX_LENGTH = 1024
EXPECTED_CHUNKS = 122
EXPECTED_QUERIES = 30

RERANK_TOP_K = 20
RERANK_BATCH_SIZE = 8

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
    text = text.replace("ي", "ی").replace("ى", "ی").replace("ك", "ک")
    text = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", text)
    text = text.replace("\u200c", " ")
    tokens = re.findall(r"[a-zA-Z0-9\u0600-\u06FF]+", text.lower())
    return " ".join(tokens)

# ==================================================
# DATA LOADING
# ==================================================

def load_chunks():
    with jsonlines.open(CHUNKS_PATH) as reader:
        raw_chunks = list(reader)

    chunks = []
    for item in raw_chunks:
        chunk_id = item.get("chunk_id") or item.get("id")
        doc_id = item.get("doc_id") or item.get("document_id") or item.get("source_id")
        content = item.get("content") or item.get("text") or item.get("chunk_text")

        if chunk_id is None or doc_id is None or content is None:
            raise ValueError("Invalid chunk record.")

        chunks.append({
            "chunk_id": str(chunk_id),
            "doc_id": str(doc_id),
            "content": str(content),
        })

    df = pd.DataFrame(chunks)

    if len(df) != EXPECTED_CHUNKS:
        raise ValueError(f"Expected {EXPECTED_CHUNKS} chunks, found {len(df)}")

    if df["chunk_id"].duplicated().any():
        raise ValueError("Duplicate chunk IDs detected.")

    if df["content"].str.strip().eq("").any():
        raise ValueError("Empty chunk content detected.")

    df["normalized_content"] = df["content"].map(normalize_text)
    return df


def load_queries():
    with DATASET_PATH.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    queries = dataset["queries"]

    if len(queries) != EXPECTED_QUERIES:
        raise ValueError(f"Expected {EXPECTED_QUERIES} queries, found {len(queries)}")

    query_ids = [str(item["query_id"]) for item in queries]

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
# BM25 CHUNK RETRIEVAL
# ==================================================

def retrieve_bm25_chunks(retriever, tokenizer, query, chunks_df):
    normalized_query = normalize_text(query)
    query_tokens = tokenizer.tokenize([normalized_query])

    if len(query_tokens[0]) == 0:
        return []

    indices, scores = retriever.retrieve(query_tokens, k=len(chunks_df))
    indices = np.asarray(indices[0])
    scores = np.asarray(scores[0])

    valid = indices >= 0
    indices = indices[valid]
    scores = scores[valid]
    results = []

    for index, score in zip(indices, scores):
        row = chunks_df.iloc[int(index)]
        results.append({
            "chunk_id": row["chunk_id"],
            "doc_id": row["doc_id"],
            "score": float(score),
        })

    return sorted(results, key=lambda x: (-x["score"], x["chunk_id"]))

# ==================================================
# BGE-M3 CHUNK RETRIEVAL
# ==================================================

def retrieve_bge_chunks(client, model, query, chunks_df):
    encoded = model.encode([query], batch_size=1, max_length=MAX_LENGTH)
    vector = encoded["dense_vecs"][0]

    if len(vector) != VECTOR_SIZE:
        raise ValueError("Invalid BGE vector dimension.")

    response = client.query_points(
        collection_name=COLLECTION_NAME,
        query=vector.tolist(),
        limit=EXPECTED_CHUNKS,
        with_payload=True,
    )

    chunk_lookup = chunks_df.set_index("chunk_id")[["doc_id"]].to_dict("index")
    results = []

    for point in response.points:
        payload = point.payload or {}
        chunk_id = payload.get("chunk_id") or payload.get("id")

        if chunk_id is None:
            raise ValueError("Qdrant payload does not contain chunk_id.")

        chunk_id = str(chunk_id)
        if chunk_id not in chunk_lookup:
            raise ValueError(f"Unknown Qdrant chunk ID: {chunk_id}")

        results.append({
            "chunk_id": chunk_id,
            "doc_id": str(chunk_lookup[chunk_id]["doc_id"]),
            "score": float(point.score),
        })

    if len(results) != EXPECTED_CHUNKS:
        raise ValueError(f"Expected {EXPECTED_CHUNKS} Qdrant results, received {len(results)}")

    return sorted(results, key=lambda x: (-x["score"], x["chunk_id"]))

# ==================================================
# WEIGHTED RRF AT CHUNK LEVEL
# ==================================================

def weighted_rrf_chunks(bge_ranked, bm25_ranked):
    bge_ranks = {
        item["chunk_id"]: rank
        for rank, item in enumerate(bge_ranked, start=1)
    }

    bm25_ranks = {
        item["chunk_id"]: rank
        for rank, item in enumerate(bm25_ranked, start=1)
    }

    metadata = {
        item["chunk_id"]: item["doc_id"]
        for item in bge_ranked + bm25_ranked
    }

    all_chunk_ids = set(bge_ranks) | set(bm25_ranks)
    fused = []

    for chunk_id in all_chunk_ids:
        score = 0.0

        if chunk_id in bge_ranks:
            score += BGE_WEIGHT / (RRF_K + bge_ranks[chunk_id])

        if chunk_id in bm25_ranks:
            score += BM25_WEIGHT / (RRF_K + bm25_ranks[chunk_id])

        fused.append({
            "chunk_id": chunk_id,
            "doc_id": metadata[chunk_id],
            "score": float(score),
        })

    return sorted(fused, key=lambda x: (-x["score"], x["chunk_id"]))

# ==================================================
# CANDIDATE SELECTION
# ==================================================

def select_candidates(ranked_chunks):
    return ranked_chunks[:RERANK_TOP_K]


def build_unique_chunk_union(bge_candidates, hybrid_candidates):
    unique = {}
    for item in bge_candidates + hybrid_candidates:
        unique[item["chunk_id"]] = item

    return list(unique.values())

# ==================================================
# CROSS-ENCODER BATCH RERANKING
# ==================================================

def rerank_unique_chunks(reranker, query, unique_chunks, chunks_df):
    if not unique_chunks:
        return {}, 0.0

    content_lookup = chunks_df.set_index("chunk_id")["content"].to_dict()
    pairs = [
        [query, content_lookup[item["chunk_id"]]]
        for item in unique_chunks
    ]

    start = time.perf_counter()
    scores = reranker.compute_score(pairs, batch_size=RERANK_BATCH_SIZE)
    elapsed = time.perf_counter() - start
    scores = np.atleast_1d(np.asarray(scores, dtype=float))

    if len(scores) != len(unique_chunks):
        raise ValueError("Reranker output count does not match input count.")

    score_lookup = {
        item["chunk_id"]: float(score)
        for item, score in zip(unique_chunks, scores)
    }

    return score_lookup, elapsed

# ==================================================
# DOCUMENT-LEVEL AGGREGATION
# ==================================================

def aggregate_documents(candidate_chunks, score_key):
    document_scores = {}

    for item in candidate_chunks:
        doc_id = item["doc_id"]
        score = float(item[score_key])

        if doc_id not in document_scores or score > document_scores[doc_id]:
            document_scores[doc_id] = score

    ranked = sorted(document_scores.items(), key=lambda x: (-x[1], x[0]))

    return [
        {"doc_id": doc_id, "score": score}
        for doc_id, score in ranked
    ]

# ==================================================
# CANDIDATE DETAILS AND RANKS
# ==================================================

def build_candidate_details(candidates, reranker_scores):
    reranked_order = sorted(
        candidates,
        key=lambda x: (-reranker_scores[x["chunk_id"]], x["chunk_id"])
    )

    reranker_ranks = {
        item["chunk_id"]: rank
        for rank, item in enumerate(reranked_order, start=1)
    }

    details = []
    for original_rank, item in enumerate(candidates, start=1):
        chunk_id = item["chunk_id"]

        details.append({
            "chunk_id": chunk_id,
            "doc_id": item["doc_id"],
            "original_score": float(item["score"]),
            "original_rank": original_rank,
            "reranker_score": float(reranker_scores[chunk_id]),
            "reranker_rank": reranker_ranks[chunk_id],
        })

    return details

# ==================================================
# METRICS
# ==================================================

def calculate_metrics(query_id, ranked_documents, relevant_doc_ids):
    if not ranked_documents or not relevant_doc_ids:
        return {name: 0.0 for name in METRIC_NAMES.values()}

    qrels = Qrels({query_id: {doc_id: 1 for doc_id in relevant_doc_ids}})

    run_scores = {
        item["doc_id"]: float(item["score"])
        for item in ranked_documents
    }

    run = Run({query_id: run_scores})
    scores = evaluate(qrels, run, METRICS)

    return {
        METRIC_NAMES[metric]: float(scores[metric])
        for metric in METRICS
    }


def calculate_candidate_recall(candidate_chunks, relevant_doc_ids):
    candidate_doc_ids = {item["doc_id"] for item in candidate_chunks}
    return float(bool(candidate_doc_ids & set(relevant_doc_ids)))

# ==================================================
# EVALUATION SUMMARY
# ==================================================

def summarize_results(results):
    df = pd.DataFrame(results)

    metric_columns = [
        *METRIC_NAMES.values(),
        "candidate_recall_at_20_chunks",
    ]

    overall = {
        metric: float(df[metric].mean())
        for metric in metric_columns
    }

    categories = {}

    for category, group in df.groupby("category", sort=False):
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
    print("PHASE 4.6 - CROSS-ENCODER RERANKING V3")
    print("=" * 65)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    # --------------------------------------------------
    # Load data
    # --------------------------------------------------

    print("\nLoading chunks and queries...")
    chunks_df = load_chunks()
    queries = load_queries()
    known_doc_ids = set(chunks_df["doc_id"].astype(str))

    for item in queries:
        relevant_ids = set(str(x) for x in item["relevant_doc_ids"])

        if not relevant_ids.issubset(known_doc_ids):
            raise ValueError(f"Unknown relevant document ID: {item['query_id']}")

    print("Chunks:", len(chunks_df))
    print("Documents:", chunks_df["doc_id"].nunique())
    print("Queries:", len(queries))

    # --------------------------------------------------
    # Build BM25
    # --------------------------------------------------

    print("\nBuilding BM25 index...")

    bm25_start = time.perf_counter()
    bm25_retriever, tokenizer = build_bm25_index(chunks_df)
    bm25_index_seconds = time.perf_counter() - bm25_start

    print(f"BM25 index time: {bm25_index_seconds:.4f}s")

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

        point_count = client.count(
            collection_name=COLLECTION_NAME,
            exact=True
        ).count

        if point_count != EXPECTED_CHUNKS:
            raise ValueError(f"Expected {EXPECTED_CHUNKS} points, found {point_count}")

        # --------------------------------------------------
        # Load models
        # --------------------------------------------------

        print("\nLoading BGE-M3...")
        bge_model = BGEM3FlagModel(BGE_MODEL_NAME, use_fp16=False)

        print("\nLoading Cross-Encoder...")
        reranker = FlagReranker(
            RERANKER_MODEL_NAME,
            query_max_length=256,
            passage_max_length=512,
            use_fp16=False,
        )

        # --------------------------------------------------
        # Result containers
        # --------------------------------------------------

        methods = {
            "bge_baseline": [],
            "bge_reranked": [],
            "weighted_rrf_baseline": [],
            "weighted_rrf_reranked": [],
        }

        timing = {
            "bge_retrieval_seconds": 0.0,
            "bm25_retrieval_seconds": 0.0,
            "fusion_seconds": 0.0,
            "reranking_seconds": 0.0,
            "reranking_pairs": 0,
            "total_unique_candidate_chunks": 0,
            "max_unique_candidate_chunks_per_query": 0,
        }

        # --------------------------------------------------
        # Evaluation loop
        # --------------------------------------------------

        print("\nRunning reranking v3...")

        for index, query_item in enumerate(queries, start=1):
            query_id = str(query_item["query_id"])
            query_text = str(query_item["query"])
            relevant_ids = [
                str(x) for x in query_item["relevant_doc_ids"]
            ]
            category = query_item.get("category", "uncategorized")

            # ----------------------------------------------
            # BGE retrieval
            # ----------------------------------------------

            start = time.perf_counter()
            bge_ranked = retrieve_bge_chunks(client, bge_model, query_text, chunks_df)
            timing["bge_retrieval_seconds"] += time.perf_counter() - start

            # ----------------------------------------------
            # BM25 retrieval
            # ----------------------------------------------

            start = time.perf_counter()
            bm25_ranked = retrieve_bm25_chunks(bm25_retriever, tokenizer, query_text, chunks_df)
            timing["bm25_retrieval_seconds"] += time.perf_counter() - start

            # ----------------------------------------------
            # Weighted RRF
            # ----------------------------------------------

            start = time.perf_counter()
            hybrid_ranked = weighted_rrf_chunks(bge_ranked, bm25_ranked)
            timing["fusion_seconds"] += time.perf_counter() - start

            # ----------------------------------------------
            # Select candidates
            # ----------------------------------------------

            bge_candidates = select_candidates(bge_ranked)
            hybrid_candidates = select_candidates(hybrid_ranked)

            if len(bge_candidates) != RERANK_TOP_K:
                raise ValueError("Invalid BGE candidate count.")

            if len(hybrid_candidates) != RERANK_TOP_K:
                raise ValueError("Invalid Weighted RRF candidate count.")

            # ----------------------------------------------
            # Deduplicate candidates
            # ----------------------------------------------

            unique_candidates = build_unique_chunk_union(bge_candidates, hybrid_candidates)
            unique_count = len(unique_candidates)

            if unique_count > 2 * RERANK_TOP_K:
                raise ValueError("Unique candidate count exceeds 40.")

            timing["total_unique_candidate_chunks"] += unique_count
            timing["max_unique_candidate_chunks_per_query"] = max(
                timing["max_unique_candidate_chunks_per_query"],
                unique_count,
            )

            # ----------------------------------------------
            # Rerank unique chunks once
            # ----------------------------------------------

            reranker_scores, rerank_seconds = rerank_unique_chunks(
                reranker, query_text, unique_candidates, chunks_df
            )

            timing["reranking_seconds"] += rerank_seconds
            timing["reranking_pairs"] += unique_count

            # ----------------------------------------------
            # Attach reranker scores to candidate records
            # ----------------------------------------------

            bge_scored = [
                {
                    **item,
                    "reranker_score": reranker_scores[item["chunk_id"]],
                }
                for item in bge_candidates
            ]

            hybrid_scored = [
                {
                    **item,
                    "reranker_score": reranker_scores[item["chunk_id"]],
                }
                for item in hybrid_candidates
            ]

            # ----------------------------------------------
            # Fair baseline and reranked rankings
            # Same candidate pool for each pair
            # ----------------------------------------------

            bge_baseline = aggregate_documents(bge_scored, "score")
            bge_reranked = aggregate_documents(bge_scored, "reranker_score")

            hybrid_baseline = aggregate_documents(hybrid_scored, "score")
            hybrid_reranked = aggregate_documents(hybrid_scored, "reranker_score")

            # ----------------------------------------------
            # Candidate recall
            # ----------------------------------------------

            bge_candidate_recall = calculate_candidate_recall(bge_candidates, relevant_ids)
            hybrid_candidate_recall = calculate_candidate_recall(hybrid_candidates, relevant_ids)

            # ----------------------------------------------
            # Candidate-level details
            # ----------------------------------------------

            bge_details = build_candidate_details(bge_candidates, reranker_scores)
            hybrid_details = build_candidate_details(hybrid_candidates, reranker_scores)

            # ----------------------------------------------
            # Method outputs
            # ----------------------------------------------

            outputs = {
                "bge_baseline": (
                    bge_baseline,
                    bge_candidate_recall,
                    bge_details,
                ),
                "bge_reranked": (
                    bge_reranked,
                    bge_candidate_recall,
                    bge_details,
                ),
                "weighted_rrf_baseline": (
                    hybrid_baseline,
                    hybrid_candidate_recall,
                    hybrid_details,
                ),
                "weighted_rrf_reranked": (
                    hybrid_reranked,
                    hybrid_candidate_recall,
                    hybrid_details,
                ),
            }

            for method_name, (ranked, candidate_recall, details) in outputs.items():
                metrics = calculate_metrics(
                    query_id, ranked, relevant_ids
                )

                methods[method_name].append({
                    "query_id": query_id,
                    "query": query_text,
                    "category": category,
                    "relevant_doc_ids": relevant_ids,
                    "candidate_recall_at_20_chunks": candidate_recall,
                    "candidate_chunk_count": len(details),
                    "unique_candidate_chunk_count": unique_count,
                    **metrics,
                    "candidate_chunks": details,
                    "candidate_chunk_ids": [
                        item["chunk_id"] for item in details
                    ],
                    "ranked_results": ranked,
                })

            print(
                f"[{index:02d}/{len(queries)}] {query_id} completed | "
                f"Unique chunks: {unique_count}"
            )

        # --------------------------------------------------
        # Aggregate metrics
        # --------------------------------------------------

        summaries = {}
        for method_name, results in methods.items():
            overall, categories = summarize_results(results)

            summaries[method_name] = {
                "overall_metrics": overall,
                "category_metrics": categories,
                "query_results": results,
            }

        # --------------------------------------------------
        # Timing
        # --------------------------------------------------

        timing["average_reranking_seconds_per_query"] = (
            timing["reranking_seconds"] / len(queries)
        )

        timing["average_unique_chunks_per_query"] = (
            timing["total_unique_candidate_chunks"] / len(queries)
        )

        timing["bm25_index_build_seconds"] = bm25_index_seconds
        timing["model_loading_included"] = False

        # --------------------------------------------------
        # JSON report
        # --------------------------------------------------

        report = {
            "phase": "4.6",
            "experiment": "optimized_cross_encoder_reranking",
            "version": "v3",

            "corpus": {
                "chunk_count": len(chunks_df),
                "document_count": int(chunks_df["doc_id"].nunique()),
                "query_count": len(queries),
            },

            "configuration": {
                "vector_model": BGE_MODEL_NAME,
                "vector_collection": COLLECTION_NAME,
                "reranker_model": RERANKER_MODEL_NAME,
                "candidate_unit": "chunk",
                "evaluation_unit": "document",
                "rerank_top_k_per_method": RERANK_TOP_K,
                "maximum_unique_chunks_per_query": 2 * RERANK_TOP_K,
                "reranker_batch_size": RERANK_BATCH_SIZE,
                "duplicate_chunks_scored_once": True,
                "fusion_method": "weighted_rrf",
                "rrf_k": RRF_K,
                "bge_weight": BGE_WEIGHT,
                "bm25_weight": BM25_WEIGHT,
                "document_aggregation": "maximum chunk score per document",
                "baseline_candidate_pool": "same top-20 chunks used by reranker",
                "metrics": [
                    *METRICS,
                    "candidate_recall_at_20_chunks",
                ],
            },

            "timing": timing,
            "methods": summaries,

            "limitations": [
                "The benchmark contains only 30 queries.",
                "Each query currently has one relevant document ID.",
                "Relevance labels have not been independently audited.",
                "Each retrieval method contributes exactly 20 chunks.",
                "Duplicate chunks across methods are reranked only once.",
                "Document scores use maximum chunk score aggregation.",
                "Baseline and reranked results use identical candidate pools.",
                "Model loading time is excluded from timing.",
                "Candidate recall is measured before reranking.",
            ],
        }

        with JSON_OUTPUT.open("w", encoding="utf-8") as file:
            json.dump(report, file, ensure_ascii=False, indent=2)

        # --------------------------------------------------
        # CSV report
        # --------------------------------------------------

        csv_rows = []
        for method_name, results in methods.items():
            for item in results:
                ranked = item["ranked_results"]
                relevant_set = set(item["relevant_doc_ids"])
                first_relevant_rank = None

                for rank, result in enumerate(ranked, start=1):
                    if result["doc_id"] in relevant_set:
                        first_relevant_rank = rank
                        break

                csv_rows.append({
                    "method": method_name,
                    "query_id": item["query_id"],
                    "category": item["category"],
                    "query": item["query"],
                    "candidate_recall_at_20_chunks": (
                        item["candidate_recall_at_20_chunks"]
                    ),
                    "candidate_chunk_count": item["candidate_chunk_count"],
                    "unique_candidate_chunk_count": (
                        item["unique_candidate_chunk_count"]
                    ),
                    "first_relevant_rank": first_relevant_rank,
                    **{
                        metric: item[metric]
                        for metric in METRIC_NAMES.values()
                    },
                    "candidate_chunk_ids": "|".join(
                        item["candidate_chunk_ids"]
                    ),
                    "candidate_chunks": json.dumps(
                        item["candidate_chunks"],
                        ensure_ascii=False,
                    ),
                    "top_10_doc_ids": "|".join(
                        result["doc_id"] for result in ranked[:10]
                    ),
                })

        pd.DataFrame(csv_rows).to_csv(CSV_OUTPUT, index=False, encoding="utf-8-sig")

        # --------------------------------------------------
        # Console summary
        # --------------------------------------------------

        print("\n" + "=" * 65)
        print("RERANKING V3 SUMMARY")
        print("=" * 65)

        for method_name, result in summaries.items():
            print(f"\nMethod: {method_name}")

            for metric, value in result["overall_metrics"].items():
                print(f"{metric}: {value:.6f}")

        print("\nTiming:")
        for name, value in timing.items():
            print(f"{name}: {value}")

        print("\nReports created:")
        print(JSON_OUTPUT)
        print(CSV_OUTPUT)
        print("\nPHASE 4.6.1 - EVALUATION CORRECTION COMPLETED")

    finally:
        client.close()

# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
