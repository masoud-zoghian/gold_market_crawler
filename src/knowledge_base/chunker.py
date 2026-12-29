import json
from pathlib import Path
from transformers import AutoTokenizer

# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = PROJECT_ROOT / "data" / "processed" / "knowledge_documents.jsonl"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_FILE = OUTPUT_DIR / "knowledge_chunks.jsonl"

# ==================================================
# 2. CHUNKING SETTINGS
# ==================================================

MODEL_NAME = "BAAI/bge-m3"
CHUNK_SIZE = 500
CHUNK_OVERLAP = 80

# ==================================================
# 3. LOAD TOKENIZER
# ==================================================

def load_tokenizer():

    print("\nLoading tokenizer:", MODEL_NAME)
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    print("Tokenizer loaded successfully.")
    return tokenizer

# ==================================================
# 4. LOAD DOCUMENTS
# ==================================================

def load_documents():

    documents = []
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue

            documents.append(json.loads(line))

    print("Documents loaded:", len(documents))
    return documents

# ==================================================
# 5. TOKENIZE TEXT
# ==================================================

def tokenize_text(text, tokenizer):
    return tokenizer.encode(text, add_special_tokens=False)

def decode_tokens(tokens, tokenizer):
    return tokenizer.decode(tokens,skip_special_tokens=True).strip()

# ==================================================
# 6. SPLIT LONG PARAGRAPH
# ==================================================

def split_long_paragraph(paragraph, tokenizer):

    tokens = tokenize_text(paragraph, tokenizer)
    chunks = []
    start = 0
    step = CHUNK_SIZE - CHUNK_OVERLAP

    while start < len(tokens):

        end = min(
            start + CHUNK_SIZE,
            len(tokens)
        )

        chunk_tokens = tokens[start:end]
        chunk_text = decode_tokens(chunk_tokens, tokenizer)

        if chunk_text:
            chunks.append(chunk_text)

        if end == len(tokens):
            break

        start += step

    return chunks

# ==================================================
# 7. SPLIT DOCUMENT INTO CHUNKS
# ==================================================

def split_document(content, tokenizer):

    paragraphs = [
        paragraph.strip()
        for paragraph in content.split("\n\n")
        if paragraph.strip()
    ]

    chunks = []
    current_paragraphs = []
    current_tokens = 0

    for paragraph in paragraphs:
        paragraph_tokens = tokenize_text(paragraph, tokenizer)
        paragraph_size = len(paragraph_tokens)

        # ------------------------------------------
        # Handle oversized paragraphs
        # ------------------------------------------

        if paragraph_size > CHUNK_SIZE:
            if current_paragraphs:
                chunks.append("\n\n".join(current_paragraphs))
                current_paragraphs = []
                current_tokens = 0

            chunks.extend(
                split_long_paragraph(
                    paragraph,
                    tokenizer
                )
            )

            continue

        # ------------------------------------------
        # Add paragraph to current chunk
        # ------------------------------------------

        if current_tokens + paragraph_size <= CHUNK_SIZE:
            current_paragraphs.append(paragraph)
            current_tokens += paragraph_size

        else:
            if current_paragraphs:
                chunks.append("\n\n".join(current_paragraphs))

            # Start next chunk with paragraph overlap
            overlap_tokens = []
            if current_paragraphs:
                previous_text = "\n\n".join(current_paragraphs)
                previous_tokens = tokenize_text(previous_text, tokenizer)
                overlap_tokens = previous_tokens[-CHUNK_OVERLAP:]

            overlap_text = decode_tokens(overlap_tokens, tokenizer)
            current_paragraphs = []

            if overlap_text:
                current_paragraphs.append(overlap_text)

            current_paragraphs.append(paragraph)
            current_tokens = len(overlap_tokens) + paragraph_size

    # ----------------------------------------------
    # Save remaining paragraphs
    # ----------------------------------------------

    if current_paragraphs:
        chunks.append("\n\n".join(current_paragraphs))

    return chunks

# ==================================================
# 8. CREATE CHUNK RECORDS
# ==================================================

def create_chunks(documents, tokenizer):

    all_chunks = []
    print("\n" + "=" * 50)
    print("CHUNKING DOCUMENTS")
    print("=" * 50)

    for document in documents:
        content = document.get("content", "").strip()
        if not content:
            continue

        document_chunks = split_document(content, tokenizer)
        total_chunks = len(document_chunks)

        print(
            document["doc_id"],
            "->",
            total_chunks,
            "chunks"
        )

        for index, chunk_text in enumerate(document_chunks, start=1):
            token_count = len(tokenize_text(chunk_text, tokenizer))

            chunk = {

                "chunk_id": (
                    f"{document['doc_id']}_chunk_{index}"
                ),

                "doc_id": document["doc_id"],
                "title": document.get("title"),
                "content": chunk_text,
                "source_type": document.get("source_type"),
                "source_path": document.get("source_path"),
                "source_url": document.get("source_url"),
                "chunk_index": index,
                "total_chunks": total_chunks,
                "token_count": token_count,
                "metadata": document.get("metadata", {}),

            }

            all_chunks.append(chunk)

    return all_chunks

# ==================================================
# 9. SAVE CHUNKS
# ==================================================

def save_chunks(chunks):

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        for chunk in chunks:
            file.write(json.dumps(chunk,ensure_ascii=False) + "\n")

    print("\nChunks saved:", OUTPUT_FILE)

# ==================================================
# 10. MAIN
# ==================================================

def main():

    print("\n" + "=" * 50)
    print("KNOWLEDGE BASE CHUNKER")
    print("=" * 50)

    tokenizer = load_tokenizer()
    documents = load_documents()
    chunks = create_chunks(documents, tokenizer)

    save_chunks(chunks)
    print("\n" + "=" * 50)
    print("CHUNKING COMPLETED")
    print("=" * 50)
    print("Total documents:", len(documents))
    print("Total chunks:", len(chunks))

    if chunks:
        average_tokens = sum(
            chunk["token_count"]
            for chunk in chunks
        ) / len(chunks)

        print("Average tokens per chunk:",round(average_tokens, 2))

if __name__ == "__main__":
    main()
