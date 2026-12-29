# بررسی کیفیت Chunkها
import json
from pathlib import Path
from collections import defaultdict

# ==================================================
# PATHS
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]
INPUT_FILE = BASE_DIR / "data" / "processed" / "knowledge_chunks.jsonl"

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
# BASIC STATISTICS
# ==================================================

def show_statistics(chunks):
    token_counts = [
        chunk.get("token_count", 0)
        for chunk in chunks
    ]

    source_stats = defaultdict(int)
    for chunk in chunks:
        source_stats[chunk.get("source_type", "unknown")] += 1

    print("\n" + "=" * 55)
    print("CHUNK STATISTICS")
    print("=" * 55)
    print(f"Total chunks: {len(chunks)}")

    if token_counts:
        print(f"Average tokens: {sum(token_counts) / len(token_counts):.2f}")
        print(f"Minimum tokens: {min(token_counts)}")
        print(f"Maximum tokens: {max(token_counts)}")

        over_limit = sum(count > 500 for count in token_counts)
        print(f"Chunks over 500 tokens: {over_limit}")

    print("\nChunks by source type:")
    for source, count in sorted(source_stats.items()):
        print(f"{source}: {count}")

# ==================================================
# SHOW REPRESENTATIVE CHUNKS
# ==================================================

def show_samples(chunks):
    print("\n" + "=" * 55)
    print("REPRESENTATIVE CHUNKS")
    print("=" * 55)

    # انتخاب اولین قطعه از هر منبع
    selected = {}
    for chunk in chunks:
        source = chunk.get("source_type", "unknown")

        if source not in selected:
            selected[source] = chunk

    for index, (source, chunk) in enumerate(selected.items(), start=1):
        print(f"\n--- SAMPLE {index}: {source} ---")
        print(f"Document ID: {chunk.get('doc_id')}")
        print(f"Chunk ID: {chunk.get('chunk_id')}")
        print(f"Title: {chunk.get('title')}")
        print(f"Token count: {chunk.get('token_count')}")
        print("\nFull Content:")
        print(chunk.get("content", ""))

        # نمایش قطعه بعدی از همان سند، در صورت وجود
        next_chunk = next(
            (
                item for item in chunks
                if item.get("doc_id") == chunk.get("doc_id")
                and item.get("chunk_index") == chunk.get("chunk_index", 0) + 1
            ),
            None
        )

        if next_chunk:
            print("\n--- NEXT CHUNK ---")
            print(f"Chunk ID: {next_chunk.get('chunk_id')}")
            print(f"Token count: {next_chunk.get('token_count')}")
            print(next_chunk.get("content", ""))

        print("\n" + "-" * 55)

# ==================================================
# MAIN
# ==================================================

def main():
    if not INPUT_FILE.exists():
        print(f"File not found: {INPUT_FILE}")
        return

    chunks = load_chunks()
    if not chunks:
        print("No chunks found.")
        return

    show_statistics(chunks)
    show_samples(chunks)

if __name__ == "__main__":
    main()
