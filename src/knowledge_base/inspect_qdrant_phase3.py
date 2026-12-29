import json
from pathlib import Path
from qdrant_client import QdrantClient

# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]
QDRANT_PATH = BASE_DIR / "data" / "qdrant_db"
COLLECTION_NAME = "gold_market_knowledge"
CHUNKS_FILE = BASE_DIR / "data" / "processed" / "chunks.jsonl"

# ==================================================
# LOAD FINAL PHASE 2 CHUNKS
# ==================================================

def load_chunks():
    chunks = []
    with open(CHUNKS_FILE, "r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                chunks.append(json.loads(line))

    return chunks

# ==================================================
# READ QDRANT POINTS (READ-ONLY)
# ==================================================

def load_qdrant_points(client):
    points = []
    offset = None
    while True:
        batch, offset = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False
        )

        points.extend(batch)
        if offset is None:
            break

    return points

# ==================================================
# COMPARE DATA
# ==================================================

def main():
    print("=" * 65)
    print("PHASE 3.1 - QDRANT READ-ONLY INSPECTION")
    print("=" * 65)

    chunks = load_chunks()
    client = QdrantClient(path=str(QDRANT_PATH))

    try:
        info = client.get_collection(COLLECTION_NAME)
        points = load_qdrant_points(client)
        print(f"\nFinal Phase 2 chunks: {len(chunks)}")
        print(f"Qdrant points: {len(points)}")
        print(f"Qdrant reported points: {info.points_count}")

        # ------------------------------------------
        # Compare chunk IDs
        # ------------------------------------------

        chunk_map = {
            item["chunk_id"]: item
            for item in chunks
        }

        qdrant_map = {
            point.payload.get("chunk_id"): point.payload
            for point in points
            if point.payload and point.payload.get("chunk_id")
        }

        file_ids = set(chunk_map)
        qdrant_ids = set(qdrant_map)
        common_ids = file_ids & qdrant_ids

        print("\nID COMPARISON")
        print("-" * 65)
        print(f"IDs in final file: {len(file_ids)}")
        print(f"IDs in Qdrant: {len(qdrant_ids)}")
        print(f"Matching IDs: {len(common_ids)}")
        print(f"Only in final file: {len(file_ids - qdrant_ids)}")
        print(f"Only in Qdrant: {len(qdrant_ids - file_ids)}")

        # ------------------------------------------
        # Compare content for matching IDs
        # ------------------------------------------

        content_matches = 0
        content_differences = 0

        for chunk_id in common_ids:
            file_content = chunk_map[chunk_id].get("content")
            qdrant_content = qdrant_map[chunk_id].get("content")

            if file_content == qdrant_content:
                content_matches += 1
            else:
                content_differences += 1

        print("\nCONTENT COMPARISON")
        print("-" * 65)
        print(f"Exact content matches: {content_matches}")
        print(f"Content differences: {content_differences}")

        # ------------------------------------------
        # Sample payload fields
        # ------------------------------------------

        print("\nSAMPLE QDRANT PAYLOAD")
        print("-" * 65)

        if points:
            payload = points[0].payload or {}

            for key, value in payload.items():
                if key == "content":
                    print(f"{key}: [content length = {len(value or '')}]")
                else:
                    print(f"{key}: {value}")

        print("\nINSPECTION COMPLETED")
        print("No Qdrant data was modified.")

    finally:
        client.close()

if __name__ == "__main__":
    main()
