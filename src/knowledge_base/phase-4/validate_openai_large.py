import json
import uuid
from pathlib import Path
from qdrant_client import QdrantClient

# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[3]
INPUT_FILE = BASE_DIR / "data" / "processed" / "chunks.jsonl"

QDRANT_PATH = BASE_DIR / "data" / "qdrant_db"
COLLECTION_NAME = "gold_market_knowledge_phase4_openai_large"

VECTOR_SIZE = 1024
NAMESPACE = uuid.NAMESPACE_URL

# ==================================================
# LOAD SOURCE CHUNKS
# ==================================================

def load_chunks():

    chunks = {}
    with INPUT_FILE.open("r", encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue

            chunk = json.loads(line)
            chunk_id = chunk["chunk_id"]
            if chunk_id in chunks:
                raise ValueError(f"Duplicate chunk ID: {chunk_id}")

            chunks[chunk_id] = chunk

    return chunks

# ==================================================
# CONNECT TO QDRANT
# ==================================================

def main():

    print("=" * 65)
    print("PHASE 4.3 - INDEPENDENT COLLECTION VALIDATION")
    print("=" * 65)
    source_chunks = load_chunks()
    print("Source chunks:", len(source_chunks))

    client = QdrantClient(path=str(QDRANT_PATH))
    if not client.collection_exists(COLLECTION_NAME):
        raise RuntimeError("Target collection does not exist.")

    info = client.get_collection(COLLECTION_NAME)

    # ==================================================
    # COLLECTION CONFIGURATION
    # ==================================================

    actual_dimensions = info.config.params.vectors.size
    actual_distance = info.config.params.vectors.distance

    # ==================================================
    # READ ALL POINTS
    # ==================================================

    qdrant_chunks = {}
    invalid_payloads = []
    invalid_vectors = []
    offset = None

    while True:
        points, next_offset = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=100,
            offset=offset,
            with_payload=True,
            with_vectors=True
        )

        for point in points:
            payload = point.payload or {}
            chunk_id = payload.get("chunk_id")
            if not chunk_id:
                invalid_payloads.append(str(point.id))
                continue

            if chunk_id in qdrant_chunks:
                raise ValueError(f"Duplicate Qdrant chunk ID: {chunk_id}")

            qdrant_chunks[chunk_id] = payload
            if len(point.vector) != VECTOR_SIZE:
                invalid_vectors.append(chunk_id)

            expected_point_id = str(
                uuid.uuid5(
                    NAMESPACE,
                    f"{COLLECTION_NAME}:{chunk_id}"
                )
            )

            if str(point.id) != expected_point_id:
                invalid_payloads.append(chunk_id)

        if next_offset is None:
            break

        offset = next_offset

    # ==================================================
    # ID COMPARISON
    # ==================================================

    source_ids = set(source_chunks)
    qdrant_ids = set(qdrant_chunks)

    matching_ids = source_ids & qdrant_ids
    missing_ids = source_ids - qdrant_ids
    extra_ids = qdrant_ids - source_ids

    # ==================================================
    # CONTENT COMPARISON
    # ==================================================

    exact_matches = 0
    content_mismatches = []
    for chunk_id in matching_ids:

        source_content = source_chunks[chunk_id].get("content")
        qdrant_content = qdrant_chunks[chunk_id].get("content")

        if source_content == qdrant_content:
            exact_matches += 1
        else:
            content_mismatches.append(chunk_id)

    # ==================================================
    # REPORT
    # ==================================================

    actual_count = client.count(
        collection_name=COLLECTION_NAME,
        exact=True
    ).count

    print("\nCOLLECTION")
    print("-" * 65)
    print("Collection:", COLLECTION_NAME)
    print("Expected dimensions:", VECTOR_SIZE)
    print("Actual dimensions:", actual_dimensions)
    print("Distance:", actual_distance)
    print("Qdrant points:", actual_count)

    print("\nID COMPARISON")
    print("-" * 65)
    print("Source IDs:", len(source_ids))
    print("Qdrant IDs:", len(qdrant_ids))
    print("Matching IDs:", len(matching_ids))
    print("Missing IDs:", len(missing_ids))
    print("Extra IDs:", len(extra_ids))

    print("\nCONTENT COMPARISON")
    print("-" * 65)
    print("Exact content matches:", exact_matches)
    print("Content mismatches:", len(content_mismatches))

    print("\nINTEGRITY CHECK")
    print("-" * 65)
    print("Invalid payloads / point IDs:", len(invalid_payloads))
    print("Invalid vector dimensions:", len(invalid_vectors))

    # ==================================================
    # FINAL VALIDATION
    # ==================================================

    passed = all([
        len(source_ids) == 122,
        actual_count == 122,
        actual_dimensions == VECTOR_SIZE,
        str(actual_distance).lower().endswith("cosine"),
        len(matching_ids) == 122,
        len(missing_ids) == 0,
        len(extra_ids) == 0,
        exact_matches == 122,
        len(content_mismatches) == 0,
        len(invalid_payloads) == 0,
        len(invalid_vectors) == 0
    ])

    print("\n" + "=" * 65)

    if passed:
        print("VALIDATION PASSED")
    else:
        print("VALIDATION FAILED")

        if missing_ids:
            print("Missing IDs sample:", list(missing_ids)[:5])

        if extra_ids:
            print("Extra IDs sample:", list(extra_ids)[:5])

        if content_mismatches:
            print("Content mismatch sample:", content_mismatches[:5])

        if invalid_payloads:
            print("Invalid payload sample:", invalid_payloads[:5])

        if invalid_vectors:
            print("Invalid vector sample:", invalid_vectors[:5])

    print("=" * 65)
    client.close()
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
