import json
from pathlib import Path
from qdrant_client import QdrantClient

# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]

INPUT_FILE = BASE_DIR / "data" / "processed" / "chunks.jsonl"
QDRANT_PATH = BASE_DIR / "data" / "qdrant_db"

COLLECTION_NAME = "gold_market_knowledge_v2"
VECTOR_SIZE = 1024
BATCH_SIZE = 100

# ==================================================
# LOAD INPUT
# ==================================================

def load_chunks():
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        return [
            json.loads(line)
            for line in file
            if line.strip()
        ]

# ==================================================
# VALIDATE COLLECTION
# ==================================================

def main():
    print("=" * 65)
    print("PHASE 3.2 - QDRANT V2 VALIDATION")
    print("=" * 65)

    chunks = load_chunks()
    expected = {
        chunk["chunk_id"]: chunk
        for chunk in chunks
    }
    client = QdrantClient(path=str(QDRANT_PATH))
    
    try:
        if not client.collection_exists(COLLECTION_NAME):
            raise RuntimeError("Collection does not exist.")

        info = client.get_collection(COLLECTION_NAME)
        actual = {}
        offset = None

        while True:
            points, offset = client.scroll(
                collection_name=COLLECTION_NAME,
                limit=BATCH_SIZE,
                offset=offset,
                with_payload=True,
                with_vectors=True
            )

            for point in points:
                chunk_id = point.payload.get("chunk_id")
                actual[chunk_id] = point

            if offset is None:
                break

        expected_ids = set(expected.keys())
        actual_ids = set(actual.keys())

        matching_ids = expected_ids & actual_ids
        missing_ids = expected_ids - actual_ids
        extra_ids = actual_ids - expected_ids

        exact_content = 0
        for chunk_id in matching_ids:
            if actual[chunk_id].payload == expected[chunk_id]:
                exact_content += 1

        valid_dimensions = sum(
            1
            for point in actual.values()
            if len(point.vector) == VECTOR_SIZE
        )

        print("\n" + "=" * 65)
        print("VALIDATION SUMMARY")
        print("=" * 65)

        print(f"Expected chunks: {len(expected)}")
        print(f"Actual points: {len(actual)}")
        print(f"Qdrant reported points: {info.points_count}")

        print("\nID COMPARISON")
        print("-" * 40)
        print(f"Matching IDs: {len(matching_ids)}")
        print(f"Missing IDs: {len(missing_ids)}")
        print(f"Extra IDs: {len(extra_ids)}")

        print("\nCONTENT COMPARISON")
        print("-" * 40)
        print(f"Exact content matches: {exact_content}")
        print(f"Content mismatches: {len(matching_ids) - exact_content}")

        print("\nVECTOR VALIDATION")
        print("-" * 40)
        print(f"Valid dimensions: {valid_dimensions}")
        print(f"Expected dimensions: {VECTOR_SIZE}")

        passed = (
            len(expected) == len(actual)
            and len(missing_ids) == 0
            and len(extra_ids) == 0
            and exact_content == len(expected)
            and valid_dimensions == len(expected)
            and info.points_count == len(expected)
        )

        print("\n" + "=" * 65)

        if passed:
            print("VALIDATION PASSED")
        else:
            print("VALIDATION FAILED")

            if missing_ids:
                print("Sample missing IDs:", list(missing_ids)[:5])

            if extra_ids:
                print("Sample extra IDs:", list(extra_ids)[:5])

        print("=" * 65)

    finally:
        client.close()

if __name__ == "__main__":
    main()
