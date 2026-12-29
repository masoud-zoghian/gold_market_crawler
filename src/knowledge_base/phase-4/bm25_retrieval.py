import json
import re
import time
import unicodedata
from pathlib import Path
import numpy as np
import pandas as pd

import bm25s
import jsonlines
from bm25s.tokenization import Tokenizer
from ranx import Qrels, Run, evaluate

# ==================================================
# PATHS AND CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[3]

CHUNKS_PATH = BASE_DIR / "data" / "processed" / "chunks.jsonl"
DATASET_PATH = BASE_DIR / "data" / "benchmark" / "chunking_retrieval_dataset.json"

REPORT_DIR = BASE_DIR / "reports" / "phase-4"

JSON_OUTPUT = REPORT_DIR / "bm25_retrieval_v1.json"
CSV_OUTPUT = REPORT_DIR / "bm25_retrieval_v1.csv"

TOP_K = 10
BM25_K1 = 1.5
BM25_B = 0.75

METRICS = [
    "recall@5",
    "recall@10",
    "mrr@10",
    "ndcg@10",
]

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

    # Unicode normalization
    text = unicodedata.normalize("NFKC", text)

    # Arabic characters -> Persian equivalents
    text = text.replace("ي", "ی")
    text = text.replace("ى", "ی")
    text = text.replace("ك", "ک")

    # Remove Arabic diacritics and tatweel
    text = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", text,)

    # Normalize zero-width non-joiner
    text = text.replace("\u200c", " ")

    # Extract Persian, Arabic, English words and numbers
    tokens = re.findall(
        r"[a-zA-Z0-9\u0600-\u06FF]+",
        text.lower(),
    )

    return " ".join(tokens)

# ==================================================
# FILE LOADING
# ==================================================

def load_jsonl(path):

    try:
        with jsonlines.open(path) as reader:
            return list(reader)

    except jsonlines.InvalidLineError as exc:
        raise ValueError(f"Invalid JSONL at line {exc.lineno}: {exc}") from exc


def load_dataset(path):

    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        for key in ("queries", "questions", "records", "data"):
            if isinstance(data.get(key), list):
                return data[key]

    raise ValueError("Could not find the query list in the retrieval dataset.")

# ==================================================
# FIELD EXTRACTION
# ==================================================

def get_first(record, keys):
    for key in keys:
        value = record.get(key)
        if value is not None:
            return value
    return None


def extract_chunk_fields(chunk):

    chunk_id = get_first(chunk, ("chunk_id", "id"))
    doc_id = get_first(chunk, ("doc_id", "document_id", "source_id"))
    content = get_first(chunk, ("content", "text", "chunk_text"))

    if chunk_id is None or doc_id is None or content is None:
        raise ValueError(
            "A chunk is missing required fields. "
            f"Available fields: {list(chunk.keys())}"
        )

    return {
        "chunk_id": str(chunk_id),
        "doc_id": str(doc_id),
        "content": str(content),
    }


def extract_query_fields(record):

    query_id = get_first(record, ("query_id", "id", "question_id"))
    query_text = get_first(record, ("query", "question", "query_text", "question_text"))
    category = get_first(record, ("category", "query_category"))
    relevant = get_first(record, ("relevant_doc_ids", "relevant_doc_id"))

    if query_id is None or query_text is None or relevant is None:
        raise ValueError(
            "A query record is missing required fields. "
            f"Available fields: {list(record.keys())}"
        )

    if isinstance(relevant, str):
        relevant_ids = [relevant]

    elif isinstance(relevant, list):
        relevant_ids = [str(item) for item in relevant]

    else:
        raise ValueError(f"Unsupported relevant document field in query {query_id}")

    return {
        "query_id": str(query_id),
        "query": str(query_text),
        "category": str(category or "uncategorized"),
        "relevant_doc_ids": relevant_ids,
    }

# ==================================================
# TOKENIZER
# ==================================================

def build_tokenizer():
    # Use the BM25S Tokenizer with a whitespace splitter.
    # Persian normalization is performed before tokenization.
    return Tokenizer(splitter=lambda text: text.split())

# ==================================================
# BM25 INDEX
# ==================================================

def build_index(tokenizer, chunks_df):
    corpus_texts = chunks_df["normalized_content"].tolist()

    # Build vocabulary and tokenize corpus
    corpus_tokens = tokenizer.tokenize(corpus_texts)

    retriever = bm25s.BM25(
        k1=BM25_K1,
        b=BM25_B,
        method="atire",
        idf_method="lucene",
        dtype="float64",
    )
    retriever.index(corpus_tokens, show_progress=False)
    return retriever

# ==================================================
# DOCUMENT-LEVEL RANKING
# ==================================================

def rank_documents(retriever, tokenizer, query, chunks_df):
    normalized_query = normalize_text(query)

    # Tokenize query using the SAME tokenizer and vocabulary
    query_tokens = tokenizer.tokenize([normalized_query])
    token_count = len(query_tokens[0])
    if token_count == 0:
        empty_results = pd.DataFrame(columns=["doc_id", "score", "best_chunk_id"])
        return [], token_count, True

    # Retrieve scores for all chunks.
    # This is necessary because document scores are aggregated
    # using the maximum score among their chunks.

    chunk_indices, chunk_scores = retriever.retrieve(query_tokens, k=len(chunks_df))
    chunk_indices = np.asarray(chunk_indices[0])
    chunk_scores = np.asarray(chunk_scores[0])

    scored_chunks = pd.DataFrame({
        "chunk_index": chunk_indices,
        "score": chunk_scores,
    })

    # Remove invalid indices if returned by the retriever
    scored_chunks = scored_chunks[scored_chunks["chunk_index"] >= 0].copy()

    # Attach chunk metadata
    scored_chunks = scored_chunks.merge(
        chunks_df.reset_index(names="chunk_index")[
            ["chunk_index", "doc_id", "chunk_id"]
        ],
        on="chunk_index",
        how="left",
        validate="one_to_one",
    )

    # Best chunk per document
    ranked_documents = (
        scored_chunks
        .sort_values(
            ["score", "doc_id", "chunk_id"],
            ascending=[False, True, True],
            kind="stable",
        )
        .drop_duplicates(
            subset="doc_id",
            keep="first",
        )
        .sort_values(
            ["score", "doc_id"],
            ascending=[False, True],
            kind="stable",
        )
        .head(TOP_K)
        .rename(
            columns={"chunk_id": "best_chunk_id"}
        )
    )

    ranked_documents = ranked_documents[["doc_id", "score", "best_chunk_id"]]
    return (
        ranked_documents.to_dict("records"),
        token_count,
        False,
    )

# ==================================================
# RANX EVALUATION
# ==================================================

def calculate_metrics(query_id, ranked_results, relevant_doc_ids):
    if not relevant_doc_ids:
        return {name: 0.0 for name in METRIC_NAMES.values()}

    if not ranked_results:
        return {name: 0.0 for name in METRIC_NAMES.values()}

    # Ground-truth relevance judgments
    qrels = Qrels({query_id: {doc_id: 1 for doc_id in relevant_doc_ids}})

    # Preserve our ranking order.
    # Position-based scores avoid changes caused by equal BM25 scores.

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

def aggregate_metrics(results):
    if not results:
        raise ValueError("No evaluation results were generated.")

    results_df = pd.DataFrame(results)
    metric_columns = list(METRIC_NAMES.values())
    means = results_df[metric_columns].mean()

    return {
        name: float(value)
        for name, value in means.items()
    }

# ==================================================
# MAIN
# ==================================================

def main():
    print("=" * 65)
    print("PHASE 4.4 - BM25 RETRIEVAL EVALUATION")
    print("=" * 65)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    # --------------------------------------------------
    # Load chunks
    # --------------------------------------------------

    print("\nLoading chunks...")
    raw_chunks = load_jsonl(CHUNKS_PATH)
    chunks = [
        extract_chunk_fields(chunk)
        for chunk in raw_chunks
    ]

    if not chunks:
        raise ValueError("No chunks were loaded.")

    chunks_df = pd.DataFrame(chunks)
    if chunks_df["chunk_id"].duplicated().any():
        raise ValueError("Duplicate chunk IDs detected.")

    if chunks_df["doc_id"].isna().any():
        raise ValueError("Missing document IDs detected.")

    chunks_df["normalized_content"] = (
        chunks_df["content"].map(normalize_text)
    )

    if chunks_df["normalized_content"].str.strip().eq("").any():
        raise ValueError("Some chunks contain no searchable tokens.")

    document_count = int(chunks_df["doc_id"].nunique())
    print(f"Chunks loaded: {len(chunks_df)}")
    print(f"Unique documents: {document_count}")

    # --------------------------------------------------
    # Load retrieval dataset
    # --------------------------------------------------

    print("\nLoading retrieval dataset...")
    raw_queries = load_dataset(DATASET_PATH)
    queries = [extract_query_fields(record) for record in raw_queries]

    if not queries:
        raise ValueError("No queries were loaded.")

    query_ids = [query["query_id"] for query in queries]
    if len(query_ids) != len(set(query_ids)):
        raise ValueError("Duplicate query IDs detected.")

    print(f"Queries loaded: {len(queries)}")
    known_doc_ids = set(chunks_df["doc_id"])

    for query in queries:
        missing_ids = (set(query["relevant_doc_ids"]) - known_doc_ids)
        if missing_ids:
            raise ValueError(
                f"Relevant document IDs not found for "
                f"{query['query_id']}: {sorted(missing_ids)}"
            )

    # --------------------------------------------------
    # Build tokenizer and BM25 index
    # --------------------------------------------------

    print("\nBuilding BM25 tokenizer and index...")
    index_start = time.perf_counter()
    tokenizer = build_tokenizer()
    retriever = build_index(tokenizer, chunks_df)

    index_build_time = time.perf_counter() - index_start
    vocabulary_size = len(tokenizer.get_vocab_dict())
    token_lengths = chunks_df["normalized_content"].str.split().str.len()
    average_chunk_length = float(token_lengths.mean())

    print(f"Index build time: {index_build_time:.4f}s")
    print(f"Vocabulary size: {vocabulary_size}")
    print(f"Average chunk length: {average_chunk_length:.2f}")

    # --------------------------------------------------
    # Run retrieval evaluation
    # --------------------------------------------------

    print("\nRunning queries...")
    results = []
    empty_query_count = 0

    for position, query in enumerate(queries, start=1):
        start_time = time.perf_counter()
        ranked, token_count, is_empty = rank_documents(
            retriever,
            tokenizer,
            query["query"],
            chunks_df,
        )

        query_time = time.perf_counter() - start_time
        if is_empty:
            empty_query_count += 1

        metrics = calculate_metrics(
            query["query_id"],
            ranked,
            query["relevant_doc_ids"],
        )

        result = {
            "query_id": query["query_id"],
            "query": query["query"],
            "category": query["category"],
            "relevant_doc_ids": query["relevant_doc_ids"],
            "query_token_count": token_count,
            "empty_query": is_empty,
            "query_time_seconds": query_time,
            **metrics,
            "ranked_results": ranked,
        }

        results.append(result)

        print(
            f"[{position:02d}/{len(queries)}] "
            f"{query['query_id']} | "
            f"MRR@10={metrics['mrr_at_10']:.4f} | "
            f"Recall@5={metrics['recall_at_5']:.4f}"
        )

    # --------------------------------------------------
    # Overall metrics
    # --------------------------------------------------

    overall_metrics = aggregate_metrics(results)

    # --------------------------------------------------
    # Category metrics
    # --------------------------------------------------

    results_df = pd.DataFrame(results)
    category_metrics = {}

    for category, group in results_df.groupby("category", sort=False):
        category_metrics[category] = {
            "query_count": int(len(group)),
            **aggregate_metrics(
                group.to_dict("records")
            ),
        }

    # --------------------------------------------------
    # Timing summary
    # --------------------------------------------------

    query_times = results_df["query_time_seconds"]
    timing = {
        "index_build_time_seconds": index_build_time,
        "average_query_time_seconds": float(query_times.mean()),
        "total_query_time_seconds": float(query_times.sum()),
    }

    # --------------------------------------------------
    # Final JSON report
    # --------------------------------------------------

    report = {
        "experiment": "BM25 Retrieval",
        "version": "v1",

        "configuration": {
            "library": "bm25s",
            "evaluation_library": "ranx",
            "k1": BM25_K1,
            "b": BM25_B,
            "method": "atire",
            "idf_method": "lucene",
            "top_k": TOP_K,

            "tokenizer": (
                "BM25S Tokenizer with whitespace splitter; "
                "Unicode normalization and Persian character "
                "normalization before tokenization"
            ),

            "stemming": False,
            "stopword_removal": False,

            "document_aggregation": (
                "maximum chunk score per document"
            ),

            "ranking_tie_break": (
                "score descending, document ID ascending, "
                "chunk ID ascending"
            ),
        },

        "corpus": {
            "chunk_count": int(len(chunks_df)),
            "document_count": document_count,
            "vocabulary_size": vocabulary_size,
            "average_chunk_length": average_chunk_length,
        },

        "evaluation": {
            "query_count": len(queries),
            "overall_metrics": overall_metrics,
            "category_metrics": category_metrics,
            "timing": timing,
            "empty_query_count": empty_query_count,
        },

        "limitations": [
            "The retrieval benchmark contains only 30 queries.",
            "Each query currently has one relevant document ID.",
            "Persian stemming and stopword removal are not applied.",
            "BM25 scores are lexical relevance scores, not probabilities.",
            "The reported query timing excludes index construction.",
            "The reported query timing excludes file loading.",
        ],

        "query_results": results,
    }

    with open(JSON_OUTPUT, "w", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)

    # --------------------------------------------------
    # CSV export
    # --------------------------------------------------

    csv_df = results_df.assign(relevant_doc_ids=results_df["relevant_doc_ids"].str.join("|"),

        top_10_doc_ids=results_df[
            "ranked_results"].map(lambda ranked: "|".join(item["doc_id"] for item in ranked)),
    )

    csv_df.to_csv(
        CSV_OUTPUT,
        index=False,
        encoding="utf-8-sig",
        lineterminator="\r\n",
        columns=[
            "query_id",
            "category",
            "query",
            "relevant_doc_ids",
            "query_token_count",
            "empty_query",
            *METRIC_NAMES.values(),
            "query_time_seconds",
            "top_10_doc_ids",
        ],
    )

    # --------------------------------------------------
    # Console summary
    # --------------------------------------------------

    print("\n" + "=" * 65)
    print("BM25 EVALUATION SUMMARY")
    print("=" * 65)

    print(f"Queries: {len(queries)}")
    print(f"Chunks: {len(chunks_df)}")
    print(f"Documents: {document_count}")
    print(f"Empty queries: {empty_query_count}")

    print("\nOverall Metrics:")
    for metric, value in overall_metrics.items():
        print(f"{metric}: {value:.6f}")

    print("\nTiming:")
    for metric, value in timing.items():
        print(f"{metric}: {value:.6f}s")

    print("\nCategory Metrics:")
    for category, values in category_metrics.items():
        print(
            f"\n{category} "
            f"({values['query_count']} queries)"
        )

        for metric in METRIC_NAMES.values():
            print(f"  {metric}: {values[metric]:.6f}")

    print("\nOutput files:")
    print(JSON_OUTPUT)
    print(CSV_OUTPUT)
    print("\nPHASE 4.4 - BM25 EVALUATION COMPLETED")

# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
