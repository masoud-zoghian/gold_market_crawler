import json
import uuid
import time
import requests
from pathlib import Path
from getpass import getpass

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct
)

# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[3]
INPUT_FILE = BASE_DIR / "data" / "processed" / "chunks.jsonl"
QDRANT_PATH = BASE_DIR / "data" / "qdrant_db" 

COLLECTION_NAME = "gold_market_knowledge_phase4_openai_large"
API_URL = "https://api.gapgpt.app/v1/embeddings"

MODEL_NAME = "text-embedding-3-large"
VECTOR_SIZE = 1024
EXPECTED_CHUNKS = 122

API_BATCH_SIZE = 8
UPSERT_BATCH_SIZE = 32
PRICE_PER_MILLION_TOKENS = 0.13
NAMESPACE = uuid.NAMESPACE_URL

# ==================================================
# LOAD CHUNKS
# ==================================================

def load_chunks():
    chunks = []
    with INPUT_FILE.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            chunk = json.loads(line)
            if not chunk.get("chunk_id"):
                raise ValueError(f"Missing chunk_id at line {line_number}")

            if not chunk.get("content"):
                raise ValueError(f"Missing content at line {line_number}")

            chunks.append(chunk)

    if len(chunks) != EXPECTED_CHUNKS:
        raise ValueError(
            f"Expected {EXPECTED_CHUNKS} chunks, "
            f"found {len(chunks)}"
        )

    chunk_ids = [chunk["chunk_id"] for chunk in chunks]
    if len(chunk_ids) != len(set(chunk_ids)):
        raise ValueError("Duplicate chunk IDs detected.")

    return chunks

# ==================================================
# GENERATE EMBEDDINGS
# ==================================================

def generate_embeddings(chunks, api_key):
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    embeddings = {}
    total_tokens = 0
    total_batches = (
        len(chunks) + API_BATCH_SIZE - 1
    ) // API_BATCH_SIZE

    for batch_number, start in enumerate(range(0, len(chunks), API_BATCH_SIZE), start=1):

        batch = chunks[start:start + API_BATCH_SIZE]
        texts = [chunk["content"] for chunk in batch]
        payload = {
            "model": MODEL_NAME,
            "input": texts,
            "dimensions": VECTOR_SIZE,
            "encoding_format": "float"
        }

        response = requests.post(
            API_URL,
            headers=headers,
            json=payload,
            timeout=180
        )

        response.raise_for_status()
        result = response.json()

        if result.get("model") != MODEL_NAME:
            raise ValueError(f"Unexpected model: {result.get('model')}")

        data = sorted(
            result.get("data", []),
            key=lambda item: item["index"])

        if len(data) != len(batch):
            raise ValueError("Returned embedding count does not match batch size.")

        for index, item in enumerate(data):
            vector = item["embedding"]
            if len(vector) != VECTOR_SIZE:
                raise ValueError(f"Invalid dimensions: {len(vector)}")

            if not all(
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and float("-inf") < float(value) < float("inf")
                for value in vector
            ):
                raise ValueError("Invalid embedding values.")

            chunk_id = batch[index]["chunk_id"]
            embeddings[chunk_id] = vector

        usage = result.get("usage", {})
        total_tokens += usage.get("prompt_tokens", 0)

        print(f"Embedding batch: {batch_number}/{total_batches}")
        time.sleep(0.2)

    return embeddings, total_tokens

# ==================================================
# CREATE QDRANT COLLECTION
# ==================================================

def create_collection(client):

    if client.collection_exists(COLLECTION_NAME):
        raise RuntimeError(
            f"Collection already exists: {COLLECTION_NAME}. "
            "No changes were made."
        )

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(
            size=VECTOR_SIZE,
            distance=Distance.COSINE
        )
    )

    print("Collection created:", COLLECTION_NAME)

# ==================================================
# SAVE POINTS
# ==================================================

def save_points(client, chunks, embeddings):

    total = len(chunks)
    for start in range(0, total, UPSERT_BATCH_SIZE):
        batch = chunks[start:start + UPSERT_BATCH_SIZE]
        points = []

        for chunk in batch:
            chunk_id = chunk["chunk_id"]
            point_id = str(
                uuid.uuid5(
                    NAMESPACE,
                    f"{COLLECTION_NAME}:{chunk_id}"
                )
            )

            points.append(
                PointStruct(
                    id=point_id,
                    vector=embeddings[chunk_id],
                    payload=chunk
                )
            )

        client.upsert(
            collection_name=COLLECTION_NAME,
            points=points,
            wait=True
        )

        saved = min(start + len(batch), total)
        print(f"Saved points: {saved}/{total}")

# ==================================================
# VALIDATE COLLECTION
# ==================================================

def validate_collection(client):

    info = client.get_collection(COLLECTION_NAME)
    actual_count = client.count(
        collection_name=COLLECTION_NAME,
        exact=True
    ).count

    if actual_count != EXPECTED_CHUNKS:
        raise ValueError(
            f"Expected {EXPECTED_CHUNKS} points, "
            f"found {actual_count}"
        )

    if info.config.params.vectors.size != VECTOR_SIZE:
        raise ValueError("Vector dimension mismatch.")

    if info.config.params.vectors.distance != Distance.COSINE:
        raise ValueError("Distance metric mismatch.")

    print("\nCOLLECTION VALIDATION PASSED")
    print("Collection:", COLLECTION_NAME)
    print("Points:", actual_count)
    print("Vector size:", info.config.params.vectors.size)
    print("Distance:", info.config.params.vectors.distance)

# ==================================================
# MAIN
# ==================================================

def main():

    print("=" * 60)
    print("PHASE 4.3 - OPENAI EMBEDDING BUILD")
    print("=" * 60)

    # Load and validate source data
    chunks = load_chunks()
    print("Loaded chunks:", len(chunks))

    # Connect to Qdrant
    client = QdrantClient(path=str(QDRANT_PATH))

    # Safety check before API calls
    if client.collection_exists(COLLECTION_NAME):
        raise RuntimeError(
            "Target collection already exists. "
            "Build stopped without modifying it."
        )

    api_key = getpass("Enter GapGPT API Key: ").strip()
    if not api_key:
        raise ValueError("API key cannot be empty.")

    # Generate embeddings
    embeddings, total_tokens = generate_embeddings(chunks, api_key)
    if len(embeddings) != EXPECTED_CHUNKS:
        raise ValueError("Embedding count mismatch.")

    print("\nEmbeddings generated:", len(embeddings))

    # Create independent collection
    create_collection(client)

    # Save points
    save_points(client, chunks, embeddings)

    # Validate final collection
    validate_collection(client)

    # Cost estimate based on observed GapGPT price
    estimated_cost = (total_tokens / 1_000_000) * PRICE_PER_MILLION_TOKENS

    print("\n" + "=" * 60)
    print("BUILD SUMMARY")
    print("=" * 60)
    print("Model:", MODEL_NAME)
    print("Collection:", COLLECTION_NAME)
    print("Expected points:", EXPECTED_CHUNKS)
    print("Generated embeddings:", len(embeddings))
    print("Vector dimensions:", VECTOR_SIZE)
    print("Input tokens:", total_tokens)
    print("Estimated API cost: $", round(estimated_cost, 8))
    print("Old collections: untouched")
    print("\nBUILD COMPLETED SUCCESSFULLY")

    client.close()


if __name__ == "__main__":
    main()
