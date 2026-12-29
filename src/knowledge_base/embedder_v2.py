import json
import uuid
from pathlib import Path
from FlagEmbedding import BGEM3FlagModel
from qdrant_client import QdrantClient, models

# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]

INPUT_FILE = BASE_DIR / "data" / "processed" / "chunks.jsonl"
QDRANT_PATH = BASE_DIR / "data" / "qdrant_db"

COLLECTION_NAME = "gold_market_knowledge_v2"
MODEL_NAME = "BAAI/bge-m3"

VECTOR_SIZE = 1024
BATCH_SIZE = 8
UPSERT_BATCH_SIZE = 32
MAX_LENGTH = 1024

# ==================================================
# LOAD CHUNKS
# ==================================================

def load_chunks():
    chunks = []
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                chunks.append(json.loads(line))

    return chunks

# ==================================================
# VALIDATE INPUT
# ==================================================

def validate_chunks(chunks):
    if not chunks:
        raise ValueError("No chunks found.")

    chunk_ids = [chunk.get("chunk_id") for chunk in chunks]

    if any(not chunk_id for chunk_id in chunk_ids):
        raise ValueError("Missing chunk_id.")

    if len(chunk_ids) != len(set(chunk_ids)):
        raise ValueError("Duplicate chunk_id detected.")

    if any(not chunk.get("content") for chunk in chunks):
        raise ValueError("Empty chunk content detected.")

    print(f"Input validation passed: {len(chunks)} chunks")

# ==================================================
# CREATE STABLE POINT ID
# ==================================================

def create_point_id(chunk_id):
    return str(
        uuid.uuid5(
            uuid.NAMESPACE_URL,
            f"{COLLECTION_NAME}:{chunk_id}"
        )
    )

# ==================================================
# LOAD EMBEDDING MODEL
# ==================================================

def load_model():
    print("\nLoading BGE-M3 model...")
    model = BGEM3FlagModel(MODEL_NAME, use_fp16=False)
    print("Embedding model loaded.")
    return model

# ==================================================
# GENERATE EMBEDDINGS
# ==================================================

def generate_embeddings(model, chunks):
    texts = [chunk["content"] for chunk in chunks]
    print("\nGenerating embeddings...")

    result = model.encode(texts, batch_size=BATCH_SIZE, max_length=MAX_LENGTH)
    embeddings = result["dense_vecs"]

    if len(embeddings) != len(chunks):
        raise ValueError("Embedding count mismatch.")

    if embeddings.shape[1] != VECTOR_SIZE:
        raise ValueError(f"Unexpected vector size: {embeddings.shape[1]}")

    print(f"Embeddings generated: {len(embeddings)}")
    print(f"Vector dimensions: {embeddings.shape[1]}")

    return embeddings

# ==================================================
# CREATE NEW COLLECTION
# ==================================================

def create_collection(client):
    if client.collection_exists(COLLECTION_NAME):
        raise RuntimeError(
            f"Collection already exists: {COLLECTION_NAME}. "
            "No changes were made."
        )

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=models.VectorParams(
            size=VECTOR_SIZE,
            distance=models.Distance.COSINE
        )
    )

    print(f"Collection created: {COLLECTION_NAME}")

# ==================================================
# PREPARE AND SAVE POINTS
# ==================================================

def save_points(client, chunks, embeddings):
    total = len(chunks)

    for start in range(0, total, UPSERT_BATCH_SIZE):
        end = min(start + UPSERT_BATCH_SIZE, total)

        points = []
        for chunk, embedding in zip(
            chunks[start:end],
            embeddings[start:end]
        ):
            points.append(
                models.PointStruct(
                    id=create_point_id(chunk["chunk_id"]),
                    vector=embedding.tolist(),
                    payload=chunk
                )
            )

        client.upsert(
            collection_name=COLLECTION_NAME,
            points=points,
            wait=True
        )

        print(f"Saved points: {end}/{total}")

# ==================================================
# MAIN
# ==================================================

def main():
    print("=" * 65)
    print("PHASE 3.2 - BUILD QDRANT V2")
    print("=" * 65)
    if not INPUT_FILE.exists():
        raise FileNotFoundError(INPUT_FILE)

    # ------------------------------------------
    # LOAD AND VALIDATE INPUT
    # ------------------------------------------

    chunks = load_chunks()
    validate_chunks(chunks)

    # ------------------------------------------
    # CONNECT AND CHECK COLLECTION
    # ------------------------------------------

    client = QdrantClient(path=str(QDRANT_PATH))
    try:
        if client.collection_exists(COLLECTION_NAME):
            raise RuntimeError(
                f"Collection already exists: {COLLECTION_NAME}. "
                "No changes were made."
            )

        print("\nCollection name is available.")

        # ------------------------------------------
        # LOAD MODEL AND GENERATE EMBEDDINGS
        # ------------------------------------------

        model = load_model()
        embeddings = generate_embeddings(model, chunks)

        # ------------------------------------------
        # CREATE NEW COLLECTION AND SAVE
        # ------------------------------------------

        create_collection(client)
        save_points(client, chunks, embeddings)

        # ------------------------------------------
        # BUILD SUMMARY
        # ------------------------------------------

        info = client.get_collection(COLLECTION_NAME)

        print("\n" + "=" * 65)
        print("BUILD SUMMARY")
        print("=" * 65)
        print(f"Collection: {COLLECTION_NAME}")
        print(f"Expected points: {len(chunks)}")
        print(f"Stored points: {info.points_count}")
        print(f"Vector size: {VECTOR_SIZE}")
        print("Old collection: untouched")

    finally:
        client.close()

if __name__ == "__main__":
    main()
