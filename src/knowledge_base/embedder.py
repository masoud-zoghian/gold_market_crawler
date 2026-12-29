import json
import uuid
from pathlib import Path
import numpy as np
from FlagEmbedding import BGEM3FlagModel
from qdrant_client import QdrantClient, models

# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]

INPUT_FILE = BASE_DIR / "data" / "processed" / "knowledge_chunks.jsonl"
QDRANT_PATH = BASE_DIR / "data" / "qdrant_db"
COLLECTION_NAME = "gold_market_knowledge"

MODEL_NAME = "BAAI/bge-m3"
VECTOR_SIZE = 1024
BATCH_SIZE = 8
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
# CREATE STABLE POINT ID
# ==================================================

def create_point_id(chunk_id):
    """
    Convert chunk_id to a stable UUID.
    This prevents duplicate points on repeated runs.
    """
    return str(
        uuid.uuid5(
            uuid.NAMESPACE_URL,
            f"gold_market_knowledge:{chunk_id}"
        )
    )

# ==================================================
# LOAD EMBEDDING MODEL
# ==================================================

def load_model():
    print("\nLoading embedding model...")
    model = BGEM3FlagModel(MODEL_NAME, use_fp16=False)
    print("Embedding model loaded successfully.")
    return model

# ==================================================
# GENERATE EMBEDDINGS
# ==================================================

def generate_embeddings(model, chunks):
    texts = [chunk["content"] for chunk in chunks]
    print("\nGenerating embeddings...")
    result = model.encode(
        texts,
        batch_size=BATCH_SIZE,
        max_length=MAX_LENGTH
    )

    embeddings = result["dense_vecs"]

    print(f"Embeddings generated: {len(embeddings)}")
    print(f"Vector dimensions: {embeddings.shape[1]}")
    return embeddings

# ==================================================
# PREPARE QDRANT POINTS
# ==================================================

def prepare_points(chunks, embeddings):
    points = []

    for chunk, embedding in zip(chunks, embeddings):
        payload = {
            "chunk_id": chunk["chunk_id"],
            "doc_id": chunk["doc_id"],
            "title": chunk.get("title"),
            "content": chunk["content"],
            "source_type": chunk.get("source_type"),
            "source_path": chunk.get("source_path"),
            "source_url": chunk.get("source_url"),
            "chunk_index": chunk.get("chunk_index"),
            "total_chunks": chunk.get("total_chunks"),
            "token_count": chunk.get("token_count"),
            "metadata": chunk.get("metadata", {})
        }

        points.append(
            models.PointStruct(
                id=create_point_id(chunk["chunk_id"]),
                vector=embedding.tolist(),
                payload=payload
            )
        )

    return points

# ==================================================
# CONNECT TO QDRANT
# ==================================================

def connect_qdrant():

    QDRANT_PATH.mkdir(parents=True, exist_ok=True)
    client = QdrantClient(path=str(QDRANT_PATH))

    if not client.collection_exists(COLLECTION_NAME):
        print("\nCreating Qdrant collection...")
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=models.VectorParams(
                size=VECTOR_SIZE,
                distance=models.Distance.COSINE
            )
        )

        print("Collection created successfully.")

    else:
        print("\nExisting Qdrant collection found.")

    return client

# ==================================================
# REMOVE OBSOLETE POINTS
# ==================================================

def remove_obsolete_points(client, current_ids):
    """
    Remove points whose chunk_id no longer exists
    in the current knowledge_chunks.jsonl file.
    """
    existing_ids = []
    offset = None
    while True:
        records, next_offset = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False
        )

        for record in records:
            existing_ids.append(record.id)

        if next_offset is None:
            break

        offset = next_offset

    obsolete_ids = [
        point_id
        for point_id in existing_ids
        if point_id not in current_ids
    ]

    if obsolete_ids:
        client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=models.PointIdsList(
                points=obsolete_ids
            )
        )

        print(f"Obsolete points removed: {len(obsolete_ids)}")

# ==================================================
# SAVE POINTS TO QDRANT
# ==================================================

def save_to_qdrant(client, points):

    print("\nSaving embeddings to Qdrant...")
    current_ids = [point.id for point in points]
    client.upsert(
        collection_name=COLLECTION_NAME,
        points=points,
        wait=True
    )

    remove_obsolete_points(client, current_ids)
    print("Qdrant update completed successfully.")

# ==================================================
# MAIN
# ==================================================

def main():

    if not INPUT_FILE.exists():
        print(f"Input file not found: {INPUT_FILE}")
        return

    chunks = load_chunks()

    if not chunks:
        print("No chunks found.")
        return

    print("=" * 55)
    print("KNOWLEDGE BASE EMBEDDING")
    print("=" * 55)
    print(f"Total chunks loaded: {len(chunks)}")

    # Load model
    model = load_model()

    # Generate vectors
    embeddings = generate_embeddings(model, chunks)

    if embeddings.shape[1] != VECTOR_SIZE:
        raise ValueError(f"Unexpected vector size: {embeddings.shape[1]}")

    # Prepare Qdrant points
    points = prepare_points(chunks, embeddings)

    # Connect to Qdrant
    client = connect_qdrant()

    try:
        # Save vectors
        save_to_qdrant(client, points)

        # Final statistics
        collection_info = client.get_collection(COLLECTION_NAME)

        print("\n" + "=" * 55)
        print("FINAL QDRANT STATISTICS")
        print("=" * 55)
        print(f"Collection: {COLLECTION_NAME}")
        print(f"Expected points: {len(chunks)}")
        print(f"Stored points: {collection_info.points_count}")
        print(f"Vector size: {VECTOR_SIZE}")
        print(f"Database path: {QDRANT_PATH}")

    finally:
        client.close()


if __name__ == "__main__":
    main()
