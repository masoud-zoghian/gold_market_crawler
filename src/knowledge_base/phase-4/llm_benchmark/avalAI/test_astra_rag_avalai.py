
import getpass
import json
import re
import time

from datetime import datetime
from pathlib import Path

from FlagEmbedding import BGEM3FlagModel
from openai import OpenAI
from qdrant_client import QdrantClient


# ==================================================
# PROJECT CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[5]

DATASET_FILE = (
    BASE_DIR
    / "data"
    / "benchmark"
    / "chunking_retrieval_dataset.json"
)

PROMPT_FILE = BASE_DIR / "prompts" / "system-v1.md"

QDRANT_PATH = BASE_DIR / "data" / "qdrant_db"

REPORT_DIR = (
    BASE_DIR
    / "reports"
    / "phase-4"
    / "llm_benchmark"
    / "avalAI"
)

REPORT_FILE = REPORT_DIR / "astra_rag_test_q001.json"


# ==================================================
# MODEL CONFIGURATION
# ==================================================

PROVIDER = "AvalAI"

API_BASE_URL = "https://api.avalai.ir/v1"

MODEL_NAME = "gpt-6.3-astra"

EMBEDDING_MODEL = "BAAI/bge-m3"

COLLECTION_NAME = "gold_market_knowledge_v2"

VECTOR_SIZE = 1024

TOP_K = 5

MAX_LENGTH = 1024

MAX_TOKENS = 2048

TIMEOUT = 180


# ==================================================
# LOAD Q001 AND SYSTEM PROMPT
# ==================================================

def load_inputs():

    if not DATASET_FILE.exists():
        raise FileNotFoundError(DATASET_FILE)

    if not PROMPT_FILE.exists():
        raise FileNotFoundError(PROMPT_FILE)

    with DATASET_FILE.open(
        "r",
        encoding="utf-8"
    ) as file:
        dataset = json.load(file)

    questions = dataset.get("queries", [])

    if len(questions) != 30:
        raise ValueError(
            f"Expected 30 benchmark queries, found {len(questions)}"
        )

    question = next(
        (
            item for item in questions
            if item.get("query_id") == "Q001"
        ),
        None
    )

    if question is None:
        raise ValueError("Q001 not found in benchmark dataset.")

    system_prompt = PROMPT_FILE.read_text(
        encoding="utf-8"
    )

    return question, system_prompt


# ==================================================
# CONNECT TO QDRANT
# ==================================================

def connect_qdrant():

    if not QDRANT_PATH.exists():
        raise FileNotFoundError(QDRANT_PATH)

    client = QdrantClient(
        path=str(QDRANT_PATH)
    )

    if not client.collection_exists(COLLECTION_NAME):
        client.close()
        raise ValueError(
            f"Collection not found: {COLLECTION_NAME}"
        )

    info = client.get_collection(COLLECTION_NAME)

    if info.points_count != 122:
        client.close()
        raise ValueError(
            f"Expected 122 points, found {info.points_count}"
        )

    dimensions = info.config.params.vectors.size

    if dimensions != VECTOR_SIZE:
        client.close()
        raise ValueError(
            f"Expected {VECTOR_SIZE} dimensions, found {dimensions}"
        )

    print(f"Qdrant collection: {COLLECTION_NAME}")
    print(f"Stored points: {info.points_count}")
    print(f"Vector dimensions: {dimensions}")

    return client


# ==================================================
# LOAD BGE-M3
# ==================================================

def load_embedding_model():

    print("\nLoading BGE-M3...")

    model = BGEM3FlagModel(
        EMBEDDING_MODEL,
        use_fp16=False
    )

    print("BGE-M3 loaded.")

    return model


# ==================================================
# RETRIEVE Q001 EVIDENCE
# ==================================================

def retrieve_evidence(
    client,
    embedding_model,
    question
):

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

    for rank, point in enumerate(
        result.points,
        start=1
    ):

        payload = point.payload or {}

        evidence.append({
            "rank": rank,
            "score": round(
                float(point.score),
                6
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

    if len(evidence) != TOP_K:
        raise ValueError(
            f"Expected {TOP_K} evidence chunks, "
            f"retrieved {len(evidence)}"
        )

    return evidence


# ==================================================
# BUILD LLM REQUEST
# ==================================================

def build_messages(
    system_prompt,
    question,
    evidence
):

    evidence_text = json.dumps(
        evidence,
        ensure_ascii=False,
        indent=2
    )

    user_message = f"""
            سؤال کاربر:
            {question}

            شواهد بازیابی‌شده از پایگاه دانش:
            {evidence_text}

            فقط بر اساس شواهد بالا پاسخ بده.
            خروجی را دقیقاً مطابق JSON تعریف‌شده در System Prompt برگردان.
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
# PARSE AND VALIDATE RESPONSE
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

    if any(
        not isinstance(item, str)
        for item in citations
    ):
        raise ValueError("Citation IDs must be strings.")

    retrieved_ids = {
        item["chunk_id"]
        for item in evidence
        if item.get("chunk_id")
    }

    invalid_citations = (
        set(citations) - retrieved_ids
    )

    return {
        "answer": answer.strip(),
        "citations": citations,
        "citation_ids_valid": len(invalid_citations) == 0,
        "invalid_citations": list(invalid_citations)
    }


# ==================================================
# SAVE REPORT
# ==================================================

def save_report(report):

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    report["updated_at"] = (
        datetime.now().astimezone().isoformat()
    )

    with REPORT_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            ensure_ascii=False,
            indent=2
        )


# ==================================================
# MAIN
# ==================================================

def main():

    print("=" * 65)
    print("PHASE 4.9 - ASTRA RAG TEST | AVALAI")
    print("=" * 65)

    if REPORT_FILE.exists():
        raise FileExistsError(
            f"Report already exists: {REPORT_FILE}\n"
            "Existing report was preserved. "
            "Rename it before running a new test."
        )

    # --------------------------------------------------
    # API KEY
    # --------------------------------------------------

    api_key = getpass.getpass(
        "Enter AvalAI API Key: "
    )

    client = OpenAI(
        api_key=api_key,
        base_url=API_BASE_URL,
        timeout=TIMEOUT
    )

    qdrant = None

    report = {
        "phase": "4.9",
        "test": "Astra RAG Q001",
        "provider": PROVIDER,
        "model": MODEL_NAME,
        "embedding_model": EMBEDDING_MODEL,
        "collection": COLLECTION_NAME,
        "top_k": TOP_K,
        "status": "running",
        "question": None,
        "retrieval": None,
        "generation": None,
        "created_at": datetime.now().astimezone().isoformat()
    }

    try:

        # --------------------------------------------------
        # LOAD INPUTS
        # --------------------------------------------------

        question_item, system_prompt = load_inputs()

        query_id = question_item["query_id"]
        question = question_item["query"]

        report["question"] = {
            "query_id": query_id,
            "query": question,
            "category": question_item.get("category")
        }

        print(f"\nQuestion: {query_id}")
        print(question)

        # --------------------------------------------------
        # CONNECT TO QDRANT
        # --------------------------------------------------

        qdrant = connect_qdrant()

        # --------------------------------------------------
        # LOAD BGE-M3
        # --------------------------------------------------

        embedding_model = load_embedding_model()

        # --------------------------------------------------
        # RETRIEVE EVIDENCE
        # --------------------------------------------------

        print("\nRetrieving evidence...")

        retrieval_start = time.perf_counter()

        evidence = retrieve_evidence(
            qdrant,
            embedding_model,
            question
        )

        retrieval_latency = (
            time.perf_counter() - retrieval_start
        )

        report["retrieval"] = {
            "status": "success",
            "latency_seconds": round(
                retrieval_latency,
                4
            ),
            "evidence_count": len(evidence),
            "evidence": evidence
        }

        print(f"Retrieved chunks: {len(evidence)}")

        for item in evidence:
            print(
                f"Rank {item['rank']} | "
                f"Score: {item['score']} | "
                f"Chunk: {item['chunk_id']}"
            )

        # --------------------------------------------------
        # SAVE RETRIEVAL BEFORE API REQUEST
        # --------------------------------------------------

        report["status"] = "retrieval_completed"
        save_report(report)

        # --------------------------------------------------
        # BUILD REQUEST
        # --------------------------------------------------

        messages = build_messages(
            system_prompt,
            question,
            evidence
        )

        # --------------------------------------------------
        # CALL ASTRA THROUGH AVALAI
        # --------------------------------------------------

        print("\nSending Q001 to AvalAI Astra...")

        generation_start = time.perf_counter()

        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            temperature=0,
            max_tokens=MAX_TOKENS
        )

        generation_latency = (
            time.perf_counter() - generation_start
        )

        choice = response.choices[0]

        content = (
            choice.message.content or ""
        )

        usage = response.usage

        generation = {
            "status": "success",
            "returned_model": response.model,
            "latency_seconds": round(
                generation_latency,
                4
            ),
            "finish_reason": choice.finish_reason,
            "input_tokens": (
                usage.prompt_tokens if usage else 0
            ),
            "output_tokens": (
                usage.completion_tokens if usage else 0
            ),
            "total_tokens": (
                usage.total_tokens if usage else 0
            ),
            "raw_response": content,
            "answer": None,
            "citations": [],
            "citation_ids_valid": None,
            "invalid_citations": [],
            "error": None
        }

        # --------------------------------------------------
        # VALIDATE RESPONSE
        # --------------------------------------------------

        try:

            parsed = parse_response(
                content,
                evidence
            )

            generation.update(parsed)

        except Exception as error:

            generation["status"] = "invalid_response"
            generation["error"] = str(error)

        report["generation"] = generation

        report["status"] = generation["status"]

        # --------------------------------------------------
        # SAVE FINAL REPORT
        # --------------------------------------------------

        save_report(report)

        # --------------------------------------------------
        # PRINT RESULTS
        # --------------------------------------------------

        print("\n" + "=" * 65)
        print("ASTRA RAG TEST RESULT")
        print("=" * 65)

        print("Status:", generation["status"])
        print("Model:", generation["returned_model"])
        print("Latency:", generation["latency_seconds"])

        print("Input tokens:", generation["input_tokens"])
        print("Output tokens:", generation["output_tokens"])
        print("Total tokens:", generation["total_tokens"])

        print("Finish reason:", generation["finish_reason"])

        if generation["answer"]:
            print("\nAnswer:")
            print(generation["answer"])

            print("\nCitations:")
            print(generation["citations"])

            print(
                "Citation IDs valid:",
                generation["citation_ids_valid"]
            )

        if generation["error"]:
            print("\nValidation error:")
            print(generation["error"])

        print("\nReport saved:")
        print(REPORT_FILE)

    except Exception as error:

        report["status"] = "error"
        report["error"] = str(error)

        save_report(report)

        print("\nTEST FAILED")
        print(str(error))

        print("\nReport saved:")
        print(REPORT_FILE)

    finally:

        if qdrant is not None:
            qdrant.close()

        client.close()


# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
