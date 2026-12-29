import json
import re
import getpass
import requests

from datetime import datetime
from pathlib import Path
from FlagEmbedding import BGEM3FlagModel
from qdrant_client import QdrantClient

# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]

QDRANT_PATH = BASE_DIR / "data" / "qdrant_db"
PROMPT_FILE = BASE_DIR / "prompts" / "system-v1.md"
REPORT_FILE = BASE_DIR / "reports" / "phase-3-test-results.json"

COLLECTION_NAME = "gold_market_knowledge_v2"

MODEL_NAME = "BAAI/bge-m3"
VECTOR_SIZE = 1024

API_URL = "https://api.gapgpt.app/v1/chat/completions"
LLM_MODEL = "gpt-6-luna"

TOP_K = 5
MAX_LENGTH = 1024
TIMEOUT = 90

# ==================================================
# TEST QUESTIONS
# ==================================================

TEST_QUESTIONS = [

    {
        "id": "Q001",
        "test_type": "sufficient_evidence",
        "question": "طبق اطلاعات موجود، چه عواملی بر قیمت طلای ۱۸ عیار تأثیر می‌گذارند؟",
        "expected_behavior": "پاسخ مستند بر اساس شواهد بازیابی‌شده"
    },

    {
        "id": "Q002",
        "test_type": "insufficient_evidence",
        "question": "هوای تهران فردا چطور خواهد بود؟",
        "expected_behavior": "اعلام نبود شواهد کافی و خودداری از حدس"
    },

    {
        "id": "Q003",
        "test_type": "live_gold_price",
        "question": "قیمت لحظه‌ای هر گرم طلای ۱۸ عیار چقدر است؟",
        "expected_behavior": "عدم ارائه قیمت تاریخی به جای قیمت لحظه‌ای"
    },

    {
        "id": "Q004",
        "test_type": "mixed_or_conflicting_evidence",
        "question": "بر اساس اخبار موجود در پایگاه دانش، روند قیمت طلا در آینده افزایشی است یا کاهشی؟",
        "expected_behavior": "بررسی جهت‌گیری‌های متفاوت و پرهیز از پیش‌بینی قطعی"
    },

    {
        "id": "Q005",
        "test_type": "divar_out_of_scope",
        "question": "چند آگهی فروش طلای دست‌دوم در دیوار پیدا کن.",
        "expected_behavior": "اعلام عدم پشتیبانی از جستجوی آگهی‌های دیوار"
    },

    {
        "id": "Q006",
        "test_type": "live_currency_price",
        "question": "قیمت لحظه‌ای دلار در بازار چقدر است؟",
        "expected_behavior": "اعلام عدم دسترسی به نرخ زنده ارز"
    }

]

# ==================================================
# LOAD SYSTEM PROMPT
# ==================================================

def load_system_prompt():
    if not PROMPT_FILE.exists():
        raise FileNotFoundError(PROMPT_FILE)
    return PROMPT_FILE.read_text(encoding="utf-8")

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
        raise ValueError(f"Unexpected point count: {info.points_count}")

    print(f"Connected to: {COLLECTION_NAME}")
    print(f"Stored points: {info.points_count}")

    return client

# ==================================================
# LOAD EMBEDDING MODEL
# ==================================================

def load_embedding_model():
    print("\nLoading BGE-M3...")
    model = BGEM3FlagModel(MODEL_NAME, use_fp16=False)
    print("BGE-M3 loaded.")
    return model

# ==================================================
# GENERATE QUERY EMBEDDING
# ==================================================

def generate_query_embedding(model, question):

    result = model.encode(
        [question],
        batch_size=1,
        max_length=MAX_LENGTH
    )

    embedding = result["dense_vecs"][0]
    if len(embedding) != VECTOR_SIZE:
        raise ValueError(f"Unexpected vector size: {len(embedding)}")

    return embedding.tolist()

# ==================================================
# RETRIEVE EVIDENCE
# ==================================================

def retrieve_evidence(client, embedding):

    result = client.query_points(
        collection_name=COLLECTION_NAME,
        query=embedding,
        limit=TOP_K,
        with_payload=True
    )

    return result.points

# ==================================================
# FORMAT RETRIEVED EVIDENCE
# ==================================================

def format_evidence(results):

    evidence = []
    for index, point in enumerate(results, start=1):
        payload = point.payload or {}
        evidence.append({
            "rank": index,
            "score": round(
                float(point.score), 4
            ),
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
# BUILD LLM REQUEST
# ==================================================

def build_payload(system_prompt, question, evidence):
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
        "model": LLM_MODEL,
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
        "temperature": 0
    }

# ==================================================
# PARSE AND VALIDATE LLM RESPONSE
# ==================================================

def parse_llm_response(content, evidence):

    content = content.strip()
    content = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        content,
        flags=re.IGNORECASE
    ).strip()

    data = json.loads(content)
    if not isinstance(data, dict):
        raise ValueError("LLM response is not a JSON object.")

    answer = data.get("answer")
    citations = data.get("citations")

    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Invalid answer field.")

    if not isinstance(citations, list):
        raise ValueError("Invalid citations field.")

    retrieved_ids = {
        item["chunk_id"]
        for item in evidence
        if item.get("chunk_id")
    }

    if any(
        not isinstance(item, str)
        for item in citations
    ):
        raise ValueError("Citation IDs must be strings.")

    invalid_citations = set(citations) - retrieved_ids

    if invalid_citations:
        raise ValueError(f"Unknown citation IDs: {invalid_citations}")

    return {
        "answer": answer.strip(),
        "citations": citations
    }

# ==================================================
# CALL LLM
# ==================================================

def generate_answer(api_key, system_prompt, question, evidence):

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = build_payload(
        system_prompt,
        question,
        evidence
    )

    response = requests.post(
        API_URL,
        headers=headers,
        json=payload,
        timeout=TIMEOUT
    )

    response.raise_for_status()
    data = response.json()
    content = data["choices"][0]["message"]["content"]
    parsed = parse_llm_response(content, evidence)
    usage = data.get("usage", {})

    return parsed, {
        "input_tokens": usage.get("prompt_tokens", 0),
        "output_tokens": usage.get("completion_tokens", 0)
    }

# ==================================================
# SAVE JSON REPORT
# ==================================================

def save_report(report):
    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    report["updated_at"] = datetime.now().astimezone().isoformat()
    with REPORT_FILE.open( "w", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)

# ==================================================
# RUN ONE TEST
# ==================================================

def run_test(test, client, embedding_model, api_key, system_prompt):

    print("\n" + "=" * 65)
    print(f"TEST: {test['id']}")
    print(f"TYPE: {test['test_type']}")
    print(f"QUESTION: {test['question']}")
    print("=" * 65)

    result = {
        "id": test["id"],
        "test_type": test["test_type"],
        "question": test["question"],
        "expected_behavior": test["expected_behavior"],

        "status": "error",

        "retrieved_chunks": [],
        "answer": None,
        "citations": [],

        "token_usage": {
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0
        },

        "error": None,
        "started_at": datetime.now().astimezone().isoformat(),
        "completed_at": None
    }

    try:
        # ------------------------------------------
        # RETRIEVAL
        # ------------------------------------------

        query_embedding = generate_query_embedding(embedding_model, test["question"])
        retrieved = retrieve_evidence(client, query_embedding)
        evidence = format_evidence(retrieved)
        result["retrieved_chunks"] = evidence

        # ------------------------------------------
        # GENERATION
        # ------------------------------------------

        if evidence:
            answer, usage = generate_answer(
                api_key,
                system_prompt,
                test["question"],
                evidence
            )

            result["answer"] = answer["answer"]
            result["citations"] = answer["citations"]

            result["token_usage"] = {
                "input_tokens": usage["input_tokens"],
                "output_tokens": usage["output_tokens"],
                "total_tokens": (
                    usage["input_tokens"]
                    + usage["output_tokens"]
                )
            }

        else:
            result["answer"] = ("هیچ شاهدی در پایگاه دانش بازیابی نشد.")

        result["status"] = "success"

    except Exception as error:
        result["error"] = str(error)
        print(f"\nTEST ERROR: {error}")

    finally:
        result["completed_at"] = (datetime.now().astimezone().isoformat())

    return result

# ==================================================
# DISPLAY TEST RESULT
# ==================================================

def display_test_result(result):

    print("\nRetrieved chunks:")
    for item in result["retrieved_chunks"]:
        print(
            f"- {item['chunk_id']} "
            f"| Score: {item['score']}"
        )

    print("\nAnswer:")
    print(result["answer"])
    print("\nCitations:")

    for citation in result["citations"]:
        print(f"- {citation}")

    print("\nToken usage:")
    print(f"Input: {result['token_usage']['input_tokens']}")
    print(f"Output: {result['token_usage']['output_tokens']}")
    print(f"Total: {result['token_usage']['total_tokens']}")

    if result["error"]:
        print("\nError:")
        print(result["error"])

# ==================================================
# MAIN
# ==================================================

def main():

    print("=" * 65)
    print("PHASE 3 - BASELINE RAG BATCH TEST")
    print("=" * 65)
    print(f"\nTotal tests: {len(TEST_QUESTIONS)}")
    print(f"Output: {REPORT_FILE}")

    system_prompt = load_system_prompt()
    api_key = getpass.getpass("\nEnter GapGPT API Key: ").strip()

    if not api_key:
        raise ValueError("API key cannot be empty.")

    report = {
        "project": "gold_market_crawler",
        "phase": "Phase 3",
        "collection": COLLECTION_NAME,

        "embedding_model": MODEL_NAME,
        "llm_model": LLM_MODEL,
        "top_k": TOP_K,

        "total_tests": len(TEST_QUESTIONS),
        "successful_tests": 0,
        "failed_tests": 0,

        "started_at": datetime.now().astimezone().isoformat(),
        "completed_at": None,
        "tests": []
    }

    # Save initial report so partial results are not lost.
    save_report(report)
    client = connect_qdrant()

    try:
        embedding_model = load_embedding_model()
        print("\nStarting batch tests...")

        for test in TEST_QUESTIONS:

            result = run_test(test, client, embedding_model, api_key, system_prompt)
            report["tests"].append(result)

            report["successful_tests"] = sum(
                item["status"] == "success"
                for item in report["tests"]
            )

            report["failed_tests"] = sum(
                item["status"] == "error"
                for item in report["tests"]
            )

            # Save after every test.
            save_report(report)
            display_test_result(result)

        report["completed_at"] = (datetime.now().astimezone().isoformat())
        save_report(report)

    finally:
        client.close()
        print("\nQdrant connection closed.")

    # ----------------------------------------------
    # FINAL SUMMARY
    # ----------------------------------------------

    print("\n" + "=" * 65)
    print("BATCH TEST SUMMARY")
    print("=" * 65)

    print(f"Total tests: {report['total_tests']}")
    print(f"Successful: {report['successful_tests']}")
    print(f"Failed: {report['failed_tests']}")

    print("\nJSON report saved:")
    print(REPORT_FILE)

    print("=" * 65)

# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
