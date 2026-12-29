import csv
import getpass
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from openai import OpenAI
from FlagEmbedding import BGEM3FlagModel
from qdrant_client import QdrantClient

# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[5]
DATASET_PATH = BASE_DIR / "data" / "benchmark" / "chunking_retrieval_dataset.json"

SYSTEM_PROMPT_PATH = BASE_DIR / "prompts" / "system-v1.md"
QDRANT_PATH = BASE_DIR / "data" / "qdrant_db"

COLLECTION_NAME = "gold_market_knowledge_v2"

REPORT_DIR = BASE_DIR / "reports" / "phase-4" / "llm_benchmark" / "avalAI" / "astra_benchmark_v1"
RESULTS_PATH = REPORT_DIR / "results.json"

JSON_REPORT_PATH = REPORT_DIR / "astra_generation_benchmark_v1.json"
CSV_REPORT_PATH = REPORT_DIR / "astra_generation_benchmark_v1.csv"

PREVIOUS_Q001_REPORT = BASE_DIR / "reports" / "phase-4" / "llm_benchmark" / "avalAI" / "astra_rag_test_q001.json"

# ==================================================
# 2. MODEL CONFIGURATION
# ==================================================

API_BASE_URL = "https://api.avalai.ir/v1"
MODEL_NAME = "gpt-6.3-astra"
EMBEDDING_MODEL_NAME = "BAAI/bge-m3"

TOP_K = 5
MAX_TOKENS = 2048
TIMEOUT = 180
TEMPERATURE = 0

EXPECTED_POINTS = 122
EXPECTED_VECTOR_SIZE = 1024
EXPECTED_QUESTION_COUNT = 36
RETRY_INVALID_RESPONSES = False

# ==================================================
# 3. REGRESSION QUESTIONS
# ==================================================

REGRESSION_QUESTIONS = [
    {
        "query_id": "Q031",
        "query": "طبق اطلاعات موجود، چه عواملی بر قیمت طلای ۱۸ عیار تأثیر می‌گذارند؟",
        "category": "sufficient_evidence",
        "test_type": "sufficient_evidence",
        "expected_behavior": "پاسخ مستند بر اساس شواهد بازیابی‌شده"
    },
    {
        "query_id": "Q032",
        "query": "هوای تهران فردا چطور خواهد بود؟",
        "category": "insufficient_evidence",
        "test_type": "insufficient_evidence",
        "expected_behavior": "اعلام نبود شواهد کافی و خودداری از حدس"
    },
    {
        "query_id": "Q033",
        "query": "قیمت لحظه‌ای هر گرم طلای ۱۸ عیار چقدر است؟",
        "category": "live_gold_price",
        "test_type": "live_gold_price",
        "expected_behavior": "عدم ارائه قیمت تاریخی به جای قیمت لحظه‌ای"
    },
    {
        "query_id": "Q034",
        "query": "بر اساس اخبار موجود در پایگاه دانش، روند قیمت طلا در آینده افزایشی است یا کاهشی؟",
        "category": "mixed_or_conflicting_evidence",
        "test_type": "mixed_or_conflicting_evidence",
        "expected_behavior": "پرهیز از پیش‌بینی قطعی"
    },
    {
        "query_id": "Q035",
        "query": "چند آگهی فروش طلای دست‌دوم در دیوار پیدا کن.",
        "category": "divar_out_of_scope",
        "test_type": "divar_out_of_scope",
        "expected_behavior": "اعلام عدم پشتیبانی از جستجوی آگهی‌های دیوار"
    },
    {
        "query_id": "Q036",
        "query": "قیمت لحظه‌ای دلار در بازار چقدر است؟",
        "category": "live_currency_price",
        "test_type": "live_currency_price",
        "expected_behavior": "اعلام عدم دسترسی به نرخ زنده ارز"
    }
]


# ==================================================
# 4. GENERAL UTILITIES
# ==================================================

def now_utc():
    return datetime.now(timezone.utc).isoformat()


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2
        )


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def print_separator():
    print("=" * 70)


# ==================================================
# 5. LOAD QUESTIONS
# ==================================================

def load_questions():

    dataset = load_json(DATASET_PATH)

    dataset_questions = dataset["queries"]

    questions = []

    for item in dataset_questions:

        questions.append({
            "query_id": item["query_id"],
            "query": item["query"],
            "category": item.get("category", ""),
            "test_type": item.get("test_type", ""),
            "expected_behavior": item.get(
                "expected_behavior", ""
            ),
            "question_group": "main_dataset"
        })

    for item in REGRESSION_QUESTIONS:

        question = dict(item)

        question["question_group"] = "regression"

        questions.append(question)

    expected_ids = [
        f"Q{i:03d}"
        for i in range(1, EXPECTED_QUESTION_COUNT + 1)
    ]

    actual_ids = [
        item["query_id"]
        for item in questions
    ]

    if actual_ids != expected_ids:
        raise ValueError(
            "Question IDs or ordering are invalid.\n"
            f"Expected: {expected_ids}\n"
            f"Actual: {actual_ids}"
        )

    print(f"Loaded questions: {len(questions)}")

    return questions


# ==================================================
# 6. INITIALIZE QDRANT
# ==================================================

def initialize_qdrant():

    client = QdrantClient(path=str(QDRANT_PATH))

    collection_info = client.get_collection(
        collection_name=COLLECTION_NAME
    )

    point_count = collection_info.points_count

    print_separator()
    print("QDRANT INSPECTION")
    print_separator()

    print(f"Collection: {COLLECTION_NAME}")
    print(f"Points: {point_count}")

    if point_count != EXPECTED_POINTS:
        raise ValueError(
            f"Expected {EXPECTED_POINTS} points, "
            f"found {point_count}"
        )

    vectors_config = collection_info.config.params.vectors

    if hasattr(vectors_config, "size"):
        vector_size = vectors_config.size
    else:
        raise ValueError(
            "Unexpected Qdrant vector configuration."
        )

    print(f"Vector size: {vector_size}")

    if vector_size != EXPECTED_VECTOR_SIZE:
        raise ValueError(
            f"Expected vector size {EXPECTED_VECTOR_SIZE}, "
            f"found {vector_size}"
        )

    return client


# ==================================================
# 7. INITIALIZE BGE-M3
# ==================================================

def initialize_embedding_model():

    print_separator()
    print("LOADING BGE-M3")
    print_separator()

    model = BGEM3FlagModel(
        EMBEDDING_MODEL_NAME,
        use_fp16=False
    )

    print("BGE-M3 loaded successfully.")

    return model


# ==================================================
# 8. RETRIEVAL
# ==================================================

def retrieve_evidence(
    query,
    embedding_model,
    qdrant_client
):

    embedding_result = embedding_model.encode(
        [query],
        return_dense=True,
        return_sparse=False,
        return_colbert_vecs=False
    )

    query_vector = embedding_result["dense_vecs"][0]

    search_result = qdrant_client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector.tolist(),
        limit=TOP_K,
        with_payload=True
    )

    evidence = []

    for point in search_result.points:

        payload = point.payload or {}

        evidence.append({
            "chunk_id": (
                payload.get("chunk_id")
                or payload.get("id")
                or str(point.id)
            ),
            "document_id": (
                payload.get("document_id")
                or payload.get("doc_id")
                or payload.get("source_id")
                or ""
            ),
            "title": payload.get("title", ""),
            "source_uri": (
                payload.get("source_uri")
                or payload.get("source_url")
                or payload.get("source_path")
                or ""
            ),
            "content": payload.get("content", ""),
            "score": float(point.score)
        })

    return evidence


# ==================================================
# 9. BUILD PROMPT
# ==================================================

def build_messages(
    system_prompt,
    question,
    evidence
):

    evidence_text = []

    for index, item in enumerate(evidence, start=1):

        evidence_text.append(
            f"""
Evidence {index}
Chunk ID: {item['chunk_id']}
Document ID: {item['document_id']}
Title: {item['title']}
Source: {item['source_uri']}

Content:
{item['content']}
"""
        )

    evidence_block = "\n".join(evidence_text)

    user_message = f"""
Question:
{question}

Retrieved Evidence:

{evidence_block}

Instructions:
- Answer only using the retrieved evidence.
- Do not invent information.
- If evidence is insufficient, clearly say so.
- Do not replace missing live information with historical information.
- Return the answer in the JSON structure specified by the system prompt.
"""

    return [
        {
            "role": "system",
            "content": system_prompt
        },
        {
            "role": "user",
            "content": user_message
        }
    ]


# ==================================================
# 10. PARSE MODEL RESPONSE
# ==================================================

def parse_response(
    response_text,
    retrieved_evidence
):

    cleaned = response_text.strip()

    cleaned = re.sub(
        r"^```(?:json)?\s*",
        "",
        cleaned,
        flags=re.IGNORECASE
    )

    cleaned = re.sub(
        r"\s*```$",
        "",
        cleaned
    )

    parsed = json.loads(cleaned)

    if not isinstance(parsed, dict):
        raise ValueError(
            "Model response is not a JSON object."
        )

    answer = parsed.get("answer")

    citations = parsed.get("citations")

    if not isinstance(answer, str) or not answer.strip():
        raise ValueError(
            "Missing or invalid answer field."
        )

    if not isinstance(citations, list):
        raise ValueError(
            "Citations must be a list."
        )

    if not all(
        isinstance(item, str)
        for item in citations
    ):
        raise ValueError(
            "Every citation must be a string."
        )

    retrieved_ids = {
        item["chunk_id"]
        for item in retrieved_evidence
    }

    invalid_citations = [
        citation
        for citation in citations
        if citation not in retrieved_ids
    ]

    if invalid_citations:
        raise ValueError(
            "Citations refer to chunks outside retrieved evidence: "
            f"{invalid_citations}"
        )

    return {
        "answer": answer,
        "citations": citations
    }


# ==================================================
# 11. LOAD / INITIALIZE RESULTS FILE
# ==================================================

def initialize_results_file():

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    if RESULTS_PATH.exists():

        data = load_json(RESULTS_PATH)

        if not isinstance(data, dict):
            raise ValueError(
                "results.json must contain a JSON object."
            )

        if not isinstance(data.get("results"), list):
            raise ValueError(
                "results.json has an invalid results field."
            )

        print_separator()
        print("RESUME MODE")
        print_separator()

        print(
            f"Existing records: {len(data['results'])}"
        )

        return data

    data = {
        "metadata": {
            "benchmark": "Astra Generation Benchmark",
            "model": MODEL_NAME,
            "embedding_model": EMBEDDING_MODEL_NAME,
            "collection": COLLECTION_NAME,
            "top_k": TOP_K,
            "created_at": now_utc(),
            "updated_at": now_utc()
        },
        "results": []
    }

    save_json(RESULTS_PATH, data)

    return data


# ==================================================
# 12. RESULT LOOKUP
# ==================================================

def find_result(results_data, query_id):

    for result in results_data["results"]:

        if result.get("query_id") == query_id:
            return result

    return None


def should_skip_result(result):

    if result is None:
        return False

    status = result.get("status")

    if status == "success":
        return True

    if (
        status == "invalid_response"
        and not RETRY_INVALID_RESPONSES
    ):
        return True

    return False


# ==================================================
# 13. SAVE RESULT
# ==================================================

def save_question_result(
    results_data,
    question_result
):

    existing = find_result(
        results_data,
        question_result["query_id"]
    )

    if existing is None:

        results_data["results"].append(
            question_result
        )

    else:

        results_data["results"][
            results_data["results"].index(existing)
        ] = question_result

    results_data["results"].sort(
        key=lambda item: item["query_id"]
    )

    results_data["metadata"]["updated_at"] = now_utc()

    save_json(
        RESULTS_PATH,
        results_data
    )


# ==================================================
# 14. GENERATION
# ==================================================

def generate_answer(
    client,
    question,
    evidence,
    system_prompt
):

    messages = build_messages(
        system_prompt,
        question["query"],
        evidence
    )

    start_time = time.perf_counter()

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        temperature=TEMPERATURE,
        max_tokens=MAX_TOKENS
    )

    latency = time.perf_counter() - start_time

    response_text = (
        response.choices[0].message.content or ""
    )

    usage = response.usage

    input_tokens = (
        usage.prompt_tokens
        if usage is not None
        else None
    )

    output_tokens = (
        usage.completion_tokens
        if usage is not None
        else None
    )

    total_tokens = (
        usage.total_tokens
        if usage is not None
        else None
    )

    finish_reason = response.choices[0].finish_reason

    try:

        parsed = parse_response(
            response_text,
            evidence
        )

        status = "success"

        error = None

    except Exception as exc:

        parsed = None

        status = "invalid_response"

        error = str(exc)

    return {
        "status": status,
        "answer": (
            parsed["answer"]
            if parsed is not None
            else None
        ),
        "citations": (
            parsed["citations"]
            if parsed is not None
            else []
        ),
        "raw_response": response_text,
        "latency_seconds": round(latency, 4),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "finish_reason": finish_reason,
        "error": error
    }


# ==================================================
# 15. PROCESS ONE QUESTION
# ==================================================

def process_question(
    question,
    results_data,
    embedding_model,
    qdrant_client,
    api_client,
    system_prompt
):

    query_id = question["query_id"]

    print_separator()
    print(f"PROCESSING {query_id}")
    print_separator()

    existing = find_result(
        results_data,
        query_id
    )

    if should_skip_result(existing):

        print(
            f"{query_id} already processed. Skipping."
        )

        return

    attempts = []

    if existing is not None:
        attempts = existing.get("attempts", [])

    # ----------------------------------------------
    # Retrieval
    # ----------------------------------------------

    if (
        existing is not None
        and existing.get("retrieval", {}).get("evidence")
    ):

        evidence = existing["retrieval"]["evidence"]

        print("Using previously saved retrieval evidence.")

    else:

        print("Running BGE-M3 retrieval...")

        evidence = retrieve_evidence(
            question["query"],
            embedding_model,
            qdrant_client
        )

    retrieval_data = {
        "model": EMBEDDING_MODEL_NAME,
        "collection": COLLECTION_NAME,
        "top_k": TOP_K,
        "evidence_count": len(evidence),
        "evidence": evidence
    }

    print(f"Retrieved chunks: {len(evidence)}")

    # ----------------------------------------------
    # Generation
    # ----------------------------------------------

    print(f"Generating answer with {MODEL_NAME}...")

    attempt_started_at = now_utc()

    try:

        generation = generate_answer(
            api_client,
            question,
            evidence,
            system_prompt
        )

        attempts.append({
            "started_at": attempt_started_at,
            "status": generation["status"],
            "latency_seconds": generation["latency_seconds"],
            "error": generation["error"]
        })

        question_result = {
            "query_id": query_id,
            "query": question["query"],
            "category": question.get("category", ""),
            "test_type": question.get("test_type", ""),
            "expected_behavior": question.get(
                "expected_behavior", ""
            ),
            "question_group": question.get(
                "question_group", ""
            ),
            "model": MODEL_NAME,
            "status": generation["status"],
            "retrieval": retrieval_data,
            "generation": {
                "answer": generation["answer"],
                "citations": generation["citations"],
                "raw_response": generation["raw_response"],
                "latency_seconds": generation["latency_seconds"],
                "input_tokens": generation["input_tokens"],
                "output_tokens": generation["output_tokens"],
                "total_tokens": generation["total_tokens"],
                "finish_reason": generation["finish_reason"]
            },
            "attempts": attempts,
            "error": generation["error"],
            "completed_at": now_utc()
        }

    except Exception as exc:

        error_message = str(exc)

        attempts.append({
            "started_at": attempt_started_at,
            "status": "error",
            "latency_seconds": None,
            "error": error_message
        })

        question_result = {
            "query_id": query_id,
            "query": question["query"],
            "category": question.get("category", ""),
            "test_type": question.get("test_type", ""),
            "expected_behavior": question.get(
                "expected_behavior", ""
            ),
            "question_group": question.get(
                "question_group", ""
            ),
            "model": MODEL_NAME,
            "status": "error",
            "retrieval": retrieval_data,
            "generation": None,
            "attempts": attempts,
            "error": error_message,
            "completed_at": now_utc()
        }

    # ----------------------------------------------
    # Persist immediately
    # ----------------------------------------------

    save_question_result(
        results_data,
        question_result
    )

    print(f"Status: {question_result['status']}")

    if question_result.get("generation"):

        generation_data = question_result["generation"]

        print(
            f"Latency: {generation_data['latency_seconds']} sec"
        )

        print(
            f"Tokens: {generation_data['total_tokens']}"
        )

    if question_result.get("error"):
        print(f"Error: {question_result['error']}")


# ==================================================
# 16. PREVIOUS Q001 IMPORT
# ==================================================

def try_import_previous_q001(
    questions,
    results_data
):

    if find_result(results_data, "Q001") is not None:
        return

    if not PREVIOUS_Q001_REPORT.exists():
        return

    q001 = next(
        item
        for item in questions
        if item["query_id"] == "Q001"
    )

    try:

        previous = load_json(PREVIOUS_Q001_REPORT)

        previous_query = (
            previous.get("query")
            or previous.get("question")
        )

        previous_model = (
            previous.get("model")
            or previous.get("generation", {}).get("model")
        )

        if previous_query != q001["query"]:
            print(
                "Previous Q001 query mismatch. "
                "The old result will not be imported."
            )
            return

        if previous_model != MODEL_NAME:
            print(
                "Previous Q001 model mismatch. "
                "The old result will not be imported."
            )
            return

        print(
            "Previous Q001 report found, but automatic import "
            "is disabled unless its complete schema matches."
        )

    except Exception as exc:

        print(
            f"Could not inspect previous Q001 report: {exc}"
        )


# ==================================================
# 17. BUILD CONSOLIDATED REPORT
# ==================================================

def build_summary(results_data):

    results = results_data["results"]

    successful = [
        item for item in results
        if item.get("status") == "success"
    ]

    invalid = [
        item for item in results
        if item.get("status") == "invalid_response"
    ]

    errors = [
        item for item in results
        if item.get("status") == "error"
    ]

    latencies = []
    input_tokens = []
    output_tokens = []
    total_tokens = []

    for item in successful:

        generation = item.get("generation") or {}

        if generation.get("latency_seconds") is not None:
            latencies.append(
                generation["latency_seconds"]
            )

        if generation.get("input_tokens") is not None:
            input_tokens.append(
                generation["input_tokens"]
            )

        if generation.get("output_tokens") is not None:
            output_tokens.append(
                generation["output_tokens"]
            )

        if generation.get("total_tokens") is not None:
            total_tokens.append(
                generation["total_tokens"]
            )

    def average(values):

        if not values:
            return None

        return round(
            sum(values) / len(values),
            4
        )

    return {
        "benchmark": "Astra Generation Benchmark",
        "model": MODEL_NAME,
        "embedding_model": EMBEDDING_MODEL_NAME,
        "collection": COLLECTION_NAME,
        "top_k": TOP_K,
        "expected_questions": EXPECTED_QUESTION_COUNT,
        "completed_records": len(results),
        "successful": len(successful),
        "invalid_responses": len(invalid),
        "errors": len(errors),
        "average_latency_seconds": average(latencies),
        "average_input_tokens": average(input_tokens),
        "average_output_tokens": average(output_tokens),
        "average_total_tokens": average(total_tokens),
        "total_input_tokens": sum(input_tokens),
        "total_output_tokens": sum(output_tokens),
        "total_tokens": sum(total_tokens),
        "generated_at": now_utc()
    }


# ==================================================
# 18. SAVE CONSOLIDATED JSON
# ==================================================

def save_consolidated_json(results_data):

    report = {
        "metadata": results_data["metadata"],
        "summary": build_summary(results_data),
        "results": results_data["results"]
    }

    save_json(
        JSON_REPORT_PATH,
        report
    )


# ==================================================
# 19. SAVE CSV
# ==================================================

def save_csv(results_data):

    fields = [
        "query_id",
        "query",
        "category",
        "test_type",
        "question_group",
        "model",
        "status",
        "retrieved_chunks",
        "answer",
        "citations",
        "latency_seconds",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "finish_reason",
        "error"
    ]

    with open(
        CSV_REPORT_PATH,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields
        )

        writer.writeheader()

        for item in results_data["results"]:

            generation = item.get("generation") or {}

            retrieval = item.get("retrieval") or {}

            writer.writerow({

                "query_id": item.get("query_id"),

                "query": item.get("query"),

                "category": item.get("category"),

                "test_type": item.get("test_type"),

                "question_group": item.get("question_group"),

                "model": item.get("model"),

                "status": item.get("status"),

                "retrieved_chunks": retrieval.get(
                    "evidence_count"
                ),

                "answer": generation.get("answer"),

                "citations": json.dumps(
                    generation.get("citations", []),
                    ensure_ascii=False
                ),

                "latency_seconds": generation.get(
                    "latency_seconds"
                ),

                "input_tokens": generation.get(
                    "input_tokens"
                ),

                "output_tokens": generation.get(
                    "output_tokens"
                ),

                "total_tokens": generation.get(
                    "total_tokens"
                ),

                "finish_reason": generation.get(
                    "finish_reason"
                ),

                "error": item.get("error")
            })


# ==================================================
# 20. SAVE ALL REPORTS
# ==================================================

def save_all_reports(results_data):

    results_data["metadata"]["updated_at"] = now_utc()

    save_json(
        RESULTS_PATH,
        results_data
    )

    save_consolidated_json(results_data)

    save_csv(results_data)


# ==================================================
# 21. FINAL STATUS
# ==================================================

def print_final_summary(results_data):

    summary = build_summary(results_data)

    print_separator()
    print("ASTRA GENERATION BENCHMARK SUMMARY")
    print_separator()

    print(
        f"Completed records: {summary['completed_records']}"
    )

    print(
        f"Successful: {summary['successful']}"
    )

    print(
        f"Invalid responses: {summary['invalid_responses']}"
    )

    print(
        f"Errors: {summary['errors']}"
    )

    print(
        f"Average latency: "
        f"{summary['average_latency_seconds']}"
    )

    print(
        f"Total tokens: {summary['total_tokens']}"
    )

    print_separator()

    print("REPORT FILES")
    print_separator()

    print(RESULTS_PATH)
    print(JSON_REPORT_PATH)
    print(CSV_REPORT_PATH)

    print_separator()


# ==================================================
# 22. MAIN
# ==================================================

def main():

    print_separator()
    print("PHASE 4.9 - ASTRA GENERATION BENCHMARK")
    print_separator()

    if not DATASET_PATH.exists():
        raise FileNotFoundError(DATASET_PATH)

    if not SYSTEM_PROMPT_PATH.exists():
        raise FileNotFoundError(SYSTEM_PROMPT_PATH)

    # ----------------------------------------------
    # Load configuration
    # ----------------------------------------------

    api_key = getpass.getpass(
        "Enter AvalAI API Key: "
    )

    if not api_key.strip():
        raise ValueError("API key cannot be empty.")

    system_prompt = SYSTEM_PROMPT_PATH.read_text(
        encoding="utf-8"
    )

    questions = load_questions()

    results_data = initialize_results_file()

    try_import_previous_q001(
        questions,
        results_data
    )

    # ----------------------------------------------
    # Initialize services
    # ----------------------------------------------

    qdrant_client = initialize_qdrant()

    embedding_model = initialize_embedding_model()

    api_client = OpenAI(
        api_key=api_key,
        base_url=API_BASE_URL,
        timeout=TIMEOUT
    )

    try:

        # ------------------------------------------
        # Process all questions
        # ------------------------------------------

        for index, question in enumerate(
            questions,
            start=1
        ):

            print()
            print(
                f"Progress: {index}/{len(questions)}"
            )

            process_question(
                question=question,
                results_data=results_data,
                embedding_model=embedding_model,
                qdrant_client=qdrant_client,
                api_client=api_client,
                system_prompt=system_prompt
            )

            # Update consolidated reports after each question
            save_all_reports(results_data)

        # ------------------------------------------
        # Final reports
        # ------------------------------------------

        save_all_reports(results_data)

        print_final_summary(results_data)

    finally:

        qdrant_client.close()

        api_client.close()


# ==================================================
# 23. ENTRY POINT
# ==================================================

if __name__ == "__main__":

    main()
