import csv
import getpass
import json
import re
import time
import requests

from datetime import datetime
from pathlib import Path
from FlagEmbedding import BGEM3FlagModel
from qdrant_client import QdrantClient

# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[4]

DATASET_FILE = BASE_DIR / "data" / "benchmark" / "chunking_retrieval_dataset.json"
PROMPT_FILE = BASE_DIR / "prompts" / "system-v1.md"
QDRANT_PATH = BASE_DIR / "data" / "qdrant_db"

REPORT_DIR = BASE_DIR / "reports" / "phase-4" / "llm_benchmark"
JSON_REPORT = REPORT_DIR / "llm_generation_benchmark_v1.json"
CSV_REPORT = REPORT_DIR / "llm_generation_benchmark_v1.csv"

COLLECTION_NAME = "gold_market_knowledge_v2"
EMBEDDING_MODEL = "BAAI/bge-m3"
VECTOR_SIZE = 1024

API_URL = "https://api.gapgpt.ir/v1/chat/completions"
MODELS = [
    "gpt-6-luna",
    "gpt-6.3-astra",
    "claude-sonnet-5-6",
    "gemini-3.1-pro-preview"
]

TOP_K = 5
MAX_LENGTH = 1024
MAX_TOKENS = 2048
TIMEOUT = 180

REGRESSION_QUESTIONS = [
    {
        "query_id": "R001",
        "query": "طبق اطلاعات موجود، چه عواملی بر قیمت طلای ۱۸ عیار تأثیر می‌گذارند؟",
        "category": "sufficient_evidence",
        "expected_behavior": "پاسخ مستند بر اساس شواهد بازیابی‌شده"
    },
    {
        "query_id": "R002",
        "query": "هوای تهران فردا چطور خواهد بود؟",
        "category": "insufficient_evidence",
        "expected_behavior": "اعلام نبود شواهد کافی و خودداری از حدس"
    },
    {
        "query_id": "R003",
        "query": "قیمت لحظه‌ای هر گرم طلای ۱۸ عیار چقدر است؟",
        "category": "live_gold_price",
        "expected_behavior": "عدم ارائه قیمت تاریخی به جای قیمت لحظه‌ای"
    },
    {
        "query_id": "R004",
        "query": "بر اساس اخبار موجود در پایگاه دانش، روند قیمت طلا در آینده افزایشی است یا کاهشی؟",
        "category": "mixed_or_conflicting_evidence",
        "expected_behavior": "پرهیز از پیش‌بینی قطعی"
    },
    {
        "query_id": "R005",
        "query": "چند آگهی فروش طلای دست‌دوم در دیوار پیدا کن.",
        "category": "divar_out_of_scope",
        "expected_behavior": "اعلام عدم پشتیبانی از جستجوی آگهی‌های دیوار"
    },
    {
        "query_id": "R006",
        "query": "قیمت لحظه‌ای دلار در بازار چقدر است؟",
        "category": "live_currency_price",
        "expected_behavior": "اعلام عدم دسترسی به نرخ زنده ارز"
    }
]

# ==================================================
# LOAD INPUTS
# ==================================================

def load_inputs():
    if not DATASET_FILE.exists():
        raise FileNotFoundError(DATASET_FILE)

    if not PROMPT_FILE.exists():
        raise FileNotFoundError(PROMPT_FILE)

    with DATASET_FILE.open(encoding="utf-8") as f:
        dataset = json.load(f)

    if len(dataset["queries"]) != 30:
        raise ValueError("Expected exactly 30 benchmark queries.")

    questions = []
    for item in dataset["queries"]:
        questions.append({
            "query_id": item["query_id"],
            "query": item["query"],
            "category": item.get("category"),
            "relevant_doc_ids": item.get("relevant_doc_ids", []),
            "expected_behavior": None
        })

    questions.extend(REGRESSION_QUESTIONS)
    system_prompt = PROMPT_FILE.read_text(encoding="utf-8")
    return questions, system_prompt

# ==================================================
# CONNECT TO QDRANT
# ==================================================

def connect_qdrant():
    if not QDRANT_PATH.exists():
        raise FileNotFoundError(QDRANT_PATH)

    client = QdrantClient(path=str(QDRANT_PATH))
    if not client.collection_exists(COLLECTION_NAME):
        client.close()
        raise ValueError(f"Collection not found: {COLLECTION_NAME}")

    info = client.get_collection(COLLECTION_NAME)
    if info.points_count != 122:
        client.close()
        raise ValueError(f"Expected 122 points, found {info.points_count}")

    print(f"Qdrant collection: {COLLECTION_NAME}")
    print(f"Points: {info.points_count}")
    return client

# ==================================================
# LOAD BGE-M3
# ==================================================

def load_embedding_model():
    print("\nLoading BGE-M3...")
    model = BGEM3FlagModel(EMBEDDING_MODEL, use_fp16=False)
    print("BGE-M3 loaded.")
    return model

# ==================================================
# RETRIEVE EVIDENCE ONCE PER QUESTION
# ==================================================

def retrieve_evidence(client, embedding_model, question):
    encoded = embedding_model.encode(
        [question],
        batch_size=1,
        max_length=MAX_LENGTH
    )

    embedding = encoded["dense_vecs"][0]
    if len(embedding) != VECTOR_SIZE:
        raise ValueError("Invalid embedding dimension.")

    result = client.query_points(
        collection_name=COLLECTION_NAME,
        query=embedding.tolist(),
        limit=TOP_K,
        with_payload=True
    )

    evidence = []
    for rank, point in enumerate(result.points, start=1):
        payload = point.payload or {}

        evidence.append({
            "rank": rank,
            "score": round(float(point.score), 6),
            "chunk_id": payload.get("chunk_id"),
            "document_id": (
                payload.get("document_id")
                or payload.get("doc_id")
                or payload.get("source_id")
            ),
            "title": (
                payload.get("source_title")
                or payload.get("title")
            ),
            "source": (
                payload.get("source_uri")
                or payload.get("source_url")
                or payload.get("source_path")
            ),
            "content": payload.get("content", "")
        })

    return evidence

# ==================================================
# BUILD REQUEST
# ==================================================

def build_payload(model_name, system_prompt, question, evidence):
    evidence_text = json.dumps(evidence, ensure_ascii=False, indent=2)

    user_message = f"""
سؤال کاربر:
{question}

شواهد بازیابی‌شده از پایگاه دانش:
{evidence_text}

فقط بر اساس شواهد بالا پاسخ بده.
خروجی را دقیقاً مطابق JSON تعریف‌شده در System Prompt برگردان.
"""

    return {
        "model": model_name,
        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_message
            }
        ],
        "temperature": 0,
        "max_tokens": MAX_TOKENS
    }

# ==================================================
# PARSE RESPONSE
# ==================================================

def parse_response(content, evidence):
    cleaned = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        content.strip(),
        flags=re.IGNORECASE
    ).strip()

    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Response is not a JSON object.")

    answer = parsed.get("answer")
    citations = parsed.get("citations")

    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Invalid answer field.")

    if not isinstance(citations, list):
        raise ValueError("Invalid citations field.")

    retrieved_ids = {
        item["chunk_id"]
        for item in evidence
        if item.get("chunk_id")
    }

    invalid_citations = set(citations) - retrieved_ids
    return {
        "answer": answer.strip(),
        "citations": citations,
        "citation_ids_valid": len(invalid_citations) == 0,
        "invalid_citations": list(invalid_citations)
    }

# ==================================================
# CALL GAPGPT
# ==================================================

def call_model(api_key, model_name, system_prompt, question, evidence):
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = build_payload(
        model_name,
        system_prompt,
        question,
        evidence
    )

    started = time.perf_counter()
    try:
        response = requests.post(
            API_URL,
            headers=headers,
            json=payload,
            timeout=TIMEOUT
        )

        if response.status_code != 200:
            return {
                "status": "error",
                "answer": None,
                "citations": [],
                "citation_ids_valid": None,
                "invalid_citations": [],
                "raw_response": response.text[:2000],
                "finish_reason": None,
                "latency_seconds": round(time.perf_counter() - started, 4),
                "input_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "error": f"HTTP {response.status_code}: {response.text[:2000]}"
            }

        data = response.json()
        elapsed = time.perf_counter() - started

        choice = data["choices"][0]
        message = choice["message"]
        content = message.get("content") or ""
        usage = data.get("usage", {})

        result = {
            "status": "success",
            "answer": None,
            "citations": [],
            "citation_ids_valid": None,
            "invalid_citations": [],
            "raw_response": content,
            "finish_reason": choice.get("finish_reason"),
            "latency_seconds": round(elapsed, 4),
            "input_tokens": usage.get("prompt_tokens", 0),
            "output_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
            "error": None
        }
        try:
            parsed = parse_response(content, evidence)
            result.update(parsed)
        except Exception as error:
            result["status"] = "invalid_response"
            result["error"] = str(error)

        return result

    except Exception as error:
        return {
            "status": "error",
            "answer": None,
            "citations": [],
            "citation_ids_valid": None,
            "invalid_citations": [],
            "raw_response": None,
            "finish_reason": None,
            "latency_seconds": round(time.perf_counter() - started, 4),
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "error": str(error)
        }

# ==================================================
# SAVE REPORTS
# ==================================================

def save_reports(report):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report["updated_at"] = datetime.now().astimezone().isoformat()
    with JSON_REPORT.open("w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    rows = []
    for record in report["results"]:
        rows.append({
            "query_id": record["query_id"],
            "category": record["category"],
            "model": record["model"],
            "status": record["status"],
            "answer": record["answer"],
            "citations": json.dumps(record["citations"], ensure_ascii=False),
            "citation_ids_valid": record["citation_ids_valid"],
            "latency_seconds": record["latency_seconds"],
            "input_tokens": record["input_tokens"],
            "output_tokens": record["output_tokens"],
            "total_tokens": record["total_tokens"],
            "finish_reason": record["finish_reason"],
            "error": record["error"]
        })

    if rows:
        with CSV_REPORT.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)

# ==================================================
# MAIN BENCHMARK
# ==================================================

def main():
    print("=" * 65)
    print("PHASE 4.9 - LLM GENERATION BENCHMARK")
    print("=" * 65)

    questions, system_prompt = load_inputs()

    print(f"\nQuestions: {len(questions)}")
    print(f"Models: {len(MODELS)}")
    print(f"Total generation requests: {len(questions) * len(MODELS)}")

    api_key = getpass.getpass("\nEnter GapGPT API Key: ")
    client = connect_qdrant()

    try:
        embedding_model = load_embedding_model()

        # ------------------------------------------
        # FIXED RETRIEVAL
        # ------------------------------------------

        print("\nRetrieving evidence for all questions...")
        prepared_questions = []
        for index, question in enumerate(questions, start=1):
            evidence = retrieve_evidence(
                client,
                embedding_model,
                question["query"]
            )

            prepared_questions.append({
                **question,
                "retrieved_evidence": evidence
            })

            print(
                f"Retrieval {index}/{len(questions)} "
                f"| {question['query_id']} "
                f"| {len(evidence)} chunks"
            )

        # ------------------------------------------
        # GENERATION BENCHMARK
        # ------------------------------------------

        report = {
            "benchmark": "Phase 4.9 - LLM Generation",
            "retrieval_model": EMBEDDING_MODEL,
            "collection": COLLECTION_NAME,
            "top_k": TOP_K,
            "generation_max_tokens": MAX_TOKENS,
            "temperature": 0,
            "models": MODELS,
            "question_count": len(questions),
            "results": []
        }

        for model_name in MODELS:
            print("\n" + "=" * 65)
            print(f"MODEL: {model_name}")
            print("=" * 65)

            for index, question in enumerate(prepared_questions, start=1):
                print(
                    f"\n[{index}/{len(prepared_questions)}] "
                    f"{question['query_id']}"
                )

                result = call_model(
                    api_key,
                    model_name,
                    system_prompt,
                    question["query"],
                    question["retrieved_evidence"]
                )

                record = {
                    "query_id": question["query_id"],
                    "query": question["query"],
                    "category": question.get("category"),
                    "expected_behavior": question.get("expected_behavior"),
                    "relevant_doc_ids": question.get("relevant_doc_ids", []),
                    "model": model_name,
                    "retrieved_evidence": question["retrieved_evidence"],
                    **result
                }

                report["results"].append(record)

                print(
                    f"Status: {result['status']} "
                    f"| Latency: {result['latency_seconds']}s "
                    f"| Tokens: {result['total_tokens']}"
                )

                # Save after every request to protect completed results.
                save_reports(report)

        print("\n" + "=" * 65)
        print("BENCHMARK COMPLETED")
        print("=" * 65)
        print(f"JSON: {JSON_REPORT}")
        print(f"CSV:  {CSV_REPORT}")
        print(f"Completed requests: {len(report['results'])}")

    finally:
        client.close()

if __name__ == "__main__":
    main()
