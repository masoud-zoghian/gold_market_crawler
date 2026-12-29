import sys
from pathlib import Path
from FlagEmbedding import BGEM3FlagModel
from qdrant_client import QdrantClient

# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]
QDRANT_PATH = BASE_DIR / "data" / "qdrant_db"
COLLECTION_NAME = "gold_market_knowledge"
MODEL_NAME = "BAAI/bge-m3"
VECTOR_SIZE = 1024
TOP_K = 5
MAX_LENGTH = 1024

# ==================================================
# LOAD MODEL
# ==================================================

def load_model():
    print("\nLoading BGE-M3 model...")
    model = BGEM3FlagModel(MODEL_NAME, use_fp16=False)
    print("Model loaded successfully.")
    return model

# ==================================================
# CONNECT TO QDRANT
# ==================================================

def connect_qdrant():

    if not QDRANT_PATH.exists():
        raise FileNotFoundError(f"Qdrant database not found: {QDRANT_PATH}")

    client = QdrantClient(path=str(QDRANT_PATH))

    if not client.collection_exists(COLLECTION_NAME):
        client.close()
        raise ValueError(f"Collection not found: {COLLECTION_NAME}")

    return client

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
# SEARCH QDRANT
# ==================================================

def search_qdrant(client, embedding):
    results = client.query_points(
        collection_name=COLLECTION_NAME,
        query=embedding,
        limit=TOP_K,
        with_payload=True
    )

    return results.points

# ==================================================
# DISPLAY RESULTS
# ==================================================

def display_results(question, results):

    print("\n" + "=" * 65)
    print("SEARCH RESULTS")
    print("=" * 65)
    print(f"\nQuestion: {question}")
    print(f"Results found: {len(results)}")

    if not results:
        print("\nNo results found.")
        return

    for index, result in enumerate(results, start=1):
        payload = result.payload or {}

        print("\n" + "-" * 65)
        print(f"RESULT {index}")
        print(f"Score: {result.score:.4f}")
        print(f"Title: {payload.get('title')}")
        print(f"Document ID: {payload.get('doc_id')}")
        print(f"Chunk ID: {payload.get('chunk_id')}")
        print(f"Source type: {payload.get('source_type')}")
        print("\nContent:")
        print(payload.get("content", ""))

    print("\n" + "=" * 65)

# ==================================================
# MAIN
# ==================================================

def main():
    print("=" * 65)
    print("SEMANTIC SEARCH TEST")
    print("=" * 65)

    # Load model once
    model = load_model()

    # Connect to Qdrant
    client = connect_qdrant()

    try:
        collection_info = client.get_collection(COLLECTION_NAME)
        print(f"\nStored points: {collection_info.points_count}")
        print("\nEnter a Persian question.")
        print("Type 'exit' to stop.")

        while True:
            question = input("\nQuestion: ").strip()
            if question.lower() in ["exit", "quit"]:
                break

            if not question:
                continue

            # Generate query vector
            embedding = generate_query_embedding(model, question)

            # Search
            results = search_qdrant(client, embedding)

            # Display
            display_results(question, results)

    finally:
        client.close()
        print("\nQdrant connection closed.")

if __name__ == "__main__":
    main()
