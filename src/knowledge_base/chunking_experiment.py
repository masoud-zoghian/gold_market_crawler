import json
import re
from pathlib import Path
from transformers import AutoTokenizer

# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = PROJECT_ROOT / "data" / "processed" / "knowledge_documents.jsonl"

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "chunking_experiments"
MODEL_NAME = "BAAI/bge-m3"

# ==================================================
# 2. EXPERIMENT CONFIGURATION
# ==================================================

TARGET_TOKENS = 500
MAX_TOKENS = 500
OVERLAP_TOKENS = 80
EXPECTED_DOCUMENTS = 74

# ==================================================
# 3. TOKENIZER
# ==================================================

def load_tokenizer():
    print("Loading tokenizer:", MODEL_NAME)
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    print("Tokenizer loaded.")
    return tokenizer

def tokenize(text, tokenizer):
    return tokenizer.encode(text, add_special_tokens=False)

def decode(tokens, tokenizer):
    return tokenizer.decode(tokens, skip_special_tokens=True).strip()

# ==================================================
# 4. LOAD AND VALIDATE DOCUMENTS
# ==================================================

def load_documents():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(INPUT_FILE)

    documents = []
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                document = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON at line {line_number}: {error}")

            required_fields = [
                "doc_id",
                "title",
                "content",
                "source_type",
                "source_path"
            ]

            for field in required_fields:
                if field not in document:
                    raise ValueError(
                        f"Missing field '{field}' "
                        f"in line {line_number}"
                    )

            if not document["content"].strip():
                raise ValueError(f"Empty content: {document['doc_id']}")

            documents.append(document)

    doc_ids = [doc["doc_id"] for doc in documents]
    if len(doc_ids) != len(set(doc_ids)):
        raise ValueError("Duplicate document IDs detected.")

    if len(documents) != EXPECTED_DOCUMENTS:
        raise ValueError(
            f"Expected {EXPECTED_DOCUMENTS} documents, "
            f"but found {len(documents)}."
        )

    print("Documents loaded:", len(documents))
    return documents

# ==================================================
# 5. CONTENT TYPE DETECTION
# ==================================================

def detect_content_type(text, source_type):
    lines = text.splitlines()

    # ==================================================
    # 1. TABLE DETECTION
    # ==================================================

    if any(line.strip().startswith("|") for line in lines):
        return "table"

    # ==================================================
    # 2. LIST DETECTION
    # ==================================================

    if any(
        re.match(r"^\s*[-*+]\s+", line)
        or re.match(r"^\s*\d+[.)]\s+", line)
        for line in lines
    ):
        return "list"

    # ==================================================
    # 3. SOURCE-BASED CONTENT TYPE
    # ==================================================

    if source_type == "estjt_news":
        return "news"

    if source_type == "estjt_ocr_notice":
        return "notice"

    if source_type in ("tgju_gold_faq", "tgju_currency_faq"):
        return "faq"

    # ==================================================
    # 4. UNKNOWN CONTENT
    # ==================================================

    return "unknown"

# ==================================================
# 6. CREATE STANDARD CHUNK RECORD
# ==================================================

def create_chunk_record(
    document,
    content,
    index,
    total,
    tokenizer,
    method,
    heading_path=None,
    content_type=None
):

    token_count = len(tokenize(content, tokenizer))
    if token_count > MAX_TOKENS:
        raise ValueError(
            f"Chunk exceeds limit: "
            f"{document['doc_id']} / {token_count}"
        )

    heading_path = heading_path or []

    source_metadata = document.get("metadata", {})

    return {
        # ==================================================
        # CORE FIELDS
        # ==================================================
        "schema_version": "1.0",
        "chunk_id": f"{document['doc_id']}_{method}_chunk_{index}",
        "doc_id": document["doc_id"],
        "document_id": document["doc_id"],
        "source_id": document["doc_id"],

        "title": document["title"],
        "content": content,
        "source_type": document["source_type"],
        "source_path": document["source_path"],
        "source_url": document.get("source_url"),
        "source_uri": document.get("source_url"),

        # ==================================================
        # SOURCE METADATA
        # ==================================================
        "source_title": document["title"],
        "publisher": None,
        "retrieved_at": source_metadata.get("retrieved_at"),
        "published_at": source_metadata.get("publication_date"),
        "permission_status": None,
        "language": "fa",
        "version": None,

        # ==================================================
        # CHUNK POSITION
        # ==================================================
        "chunk_index": index,
        "total_chunks": total,
        "section_title": heading_path[-1] if heading_path else None,
        "heading_path": heading_path,
        "section_path": heading_path,

        # ==================================================
        # CHUNK SIZE
        # ==================================================
        "token_count": token_count,
        "chunk_size_chars": len(content),
        "overlap_chars": None,

        # ==================================================
        # CHUNKING CONFIGURATION
        # ==================================================
        "chunking_method": method,
        "chunker": method,
        "chunking_config": {
            "target_tokens": TARGET_TOKENS,
            "max_tokens": MAX_TOKENS,
            "overlap_tokens": OVERLAP_TOKENS
        },

        # ==================================================
        # CONTENT TYPE
        # ==================================================
        "content_type": (
            content_type
            if content_type in ("table", "list", "mixed")
            else detect_content_type(content, document["source_type"])
        ),
        "content_kind": (
            content_type
            if content_type in ("table", "list", "mixed")
            else detect_content_type(content, document["source_type"])
        ),

        # ==================================================
        # SOURCE LOCATION / TABLE / OCR
        # ==================================================
        "page": None,
        "offset": None,
        "table_headers": None,
        "table_rows": None,
        "ocr_method": None,
        "ocr_quality": None,

        # ==================================================
        # ORIGINAL DOCUMENT METADATA
        # ==================================================
        "metadata": source_metadata
    }

# ==================================================
# 7. FIXED-SIZE CHUNKING
# ==================================================

def fixed_size_chunks(document, tokenizer):

    content = document["content"].strip()
    tokens = tokenize(content, tokenizer)
    chunks = []

    if not tokens:
        return chunks

    start = 0
    while start < len(tokens):

        # ==================================================
        # INITIAL CHUNK WINDOW
        # ==================================================
        end = min(start + MAX_TOKENS, len(tokens))

        # ==================================================
        # DECODE AND VALIDATE ACTUAL TOKEN COUNT
        # ==================================================
        while end > start:

            chunk_tokens = tokens[start:end]
            chunk_text = decode(chunk_tokens, tokenizer).strip()
            actual_token_count = len(tokenize(chunk_text, tokenizer))
            if actual_token_count <= MAX_TOKENS:
                break

            # Reduce the chunk until it respects the limit.
            end -= 1

        if end <= start:
            raise ValueError(
                f"Unable to create valid chunk for "
                f"{document['doc_id']}"
            )

        if chunk_text:
            chunks.append(chunk_text)

        # ==================================================
        # STOP AT END OF DOCUMENT
        # ==================================================
        if end >= len(tokens):
            break

        # ==================================================
        # MOVE FORWARD WITH OVERLAP
        # ==================================================
        next_start = end - OVERLAP_TOKENS
        if next_start <= start:
            next_start = start + 1

        start = next_start

    return chunks

# ==================================================
# 8. PARSE STRUCTURAL BLOCKS
# ==================================================

def parse_structural_blocks(content):

    blocks = []
    paragraphs = [
        item.strip()
        for item in re.split(r"\n\s*\n", content)
        if item.strip()
    ]

    heading_path = []
    for paragraph in paragraphs:
        lines = paragraph.splitlines()
        first_line = lines[0].strip()

        # ------------------------------------------
        # Markdown heading
        # ------------------------------------------

        heading_match = re.match(
            r"^(#{1,6})\s+(.+)$",
            first_line
        )

        if heading_match:

            level = len(heading_match.group(1))
            heading = heading_match.group(2).strip()

            heading_path = heading_path[:level - 1]
            heading_path.append(heading)

            continue

        # ------------------------------------------
        # Content classification
        # ------------------------------------------

        if all(
            line.strip().startswith("|")
            for line in lines
            if line.strip()
        ):
            block_type = "table"

        elif any(
            re.match(r"^\s*[-*+]\s+", line)
            or re.match(r"^\s*\d+[.)]\s+", line)
            for line in lines
        ):
            block_type = "list"

        else:
            block_type = "prose"

        blocks.append({
            "text": paragraph,
            "heading_path": list(heading_path),
            "content_type": block_type
        })

    # If there were no Markdown blocks, retain the text.
    if not blocks and content.strip():
        blocks.append({
            "text": content.strip(),
            "heading_path": [],
            "content_type": "prose"
        })

    return blocks

# ==================================================
# 9. SPLIT OVERSIZED STRUCTURAL BLOCK
# ==================================================

def split_oversized_block(block, tokenizer):
    tokens = tokenize(block["text"], tokenizer)
    pieces = []
    if not tokens:
        return pieces

    start = 0

    # ==================================================
    # SPLIT OVERSIZED BLOCKS
    # ==================================================

    while start < len(tokens):
        end = min(start + MAX_TOKENS, len(tokens))

        # ----------------------------------------------
        # ENSURE ACTUAL TOKEN LIMIT AFTER DECODE
        # ----------------------------------------------

        while end > start:
            part = tokens[start:end]
            text = decode(part, tokenizer).strip()
            actual_count = len(tokenize(text, tokenizer))
            if actual_count <= MAX_TOKENS:
                break

            end -= 1

        if end <= start:
            raise ValueError(
                f"Unable to split oversized block: "
                f"{actual_count}"
            )

        if text:
            pieces.append({
                "text": text,
                "heading_path": list(block["heading_path"]),
                "content_type": block["content_type"]
            })

        # ----------------------------------------------
        # STOP AT END OF ORIGINAL BLOCK
        # ----------------------------------------------

        if end >= len(tokens):
            break

        # ----------------------------------------------
        # CONTINUE WITH OVERLAP
        # ----------------------------------------------
        
        next_start = end - OVERLAP_TOKENS
        if next_start <= start:
            next_start = start + 1

        start = next_start

    return pieces

# ==================================================
# 10. SEMANTIC / STRUCTURE-AWARE CHUNKING
# ==================================================

def semantic_chunks(document, tokenizer):
    blocks = parse_structural_blocks(document["content"])
    chunks = []
    current_text = []
    current_heading = []
    current_type = None

    # ==================================================
    # CURRENT CHUNK CONTENT
    # ==================================================

    def current_content():
        return "\n\n".join(current_text).strip()

    def count_tokens(text):
        return len(tokenize(text, tokenizer))

    # ==================================================
    # FLUSH CURRENT CHUNK
    # ==================================================

    def flush_chunk():
        nonlocal current_text
        nonlocal current_heading
        nonlocal current_type

        text = current_content()

        if text:
            actual_tokens = count_tokens(text)

            if actual_tokens > MAX_TOKENS:
                raise ValueError(
                    f"Semantic chunk exceeds limit: "
                    f"{document['doc_id']} / {actual_tokens}"
                )

            chunks.append({
                "text": text,
                "heading_path": list(current_heading),
                "content_type": current_type or "prose"
            })

        current_text = []
        current_heading = []
        current_type = None

    # ==================================================
    # PROCESS STRUCTURAL BLOCKS
    # ==================================================

    for block in blocks:
        block_text = block["text"].strip()
        if not block_text:
            continue

        block_tokens = count_tokens(block_text)

        # ----------------------------------------------
        # OVERSIZED BLOCK: FALLBACK SPLITTING
        # ----------------------------------------------

        if block_tokens > MAX_TOKENS:
            flush_chunk()
            pieces = split_oversized_block(block, tokenizer)

            for piece in pieces:
                piece_tokens = count_tokens(piece["text"])
                if piece_tokens > MAX_TOKENS:
                    raise ValueError(
                        f"Oversized fallback chunk: "
                        f"{document['doc_id']} / {piece_tokens}"
                    )

                chunks.append(piece)

            continue

        # ----------------------------------------------
        # CHECK WHETHER THE BLOCK FITS
        # ----------------------------------------------

        proposed = current_content()
        if proposed:
            proposed += "\n\n"

        proposed += block_text
        proposed_tokens = count_tokens(proposed)

        if proposed_tokens <= TARGET_TOKENS:
            current_text.append(block_text)
            current_heading = block["heading_path"]

            if current_type is None:
                current_type = block["content_type"]

            elif current_type != block["content_type"]:
                current_type = "mixed"

            continue

        # ----------------------------------------------
        # SAVE PREVIOUS CHUNK
        # ----------------------------------------------

        previous_text = current_content()
        overlap_text = ""

        if previous_text:
            previous_tokens = tokenize(previous_text, tokenizer)
            overlap_tokens = previous_tokens[-OVERLAP_TOKENS:]
            overlap_text = decode(overlap_tokens, tokenizer).strip()

        flush_chunk()

        # ----------------------------------------------
        # START NEW CHUNK
        # ----------------------------------------------

        current_heading = block["heading_path"]
        current_type = block["content_type"]

        if overlap_text:
            overlap_count = count_tokens(overlap_text)
            candidate = overlap_text + "\n\n" + block_text
            candidate_count = count_tokens(candidate)

            if (
                overlap_count > 0
                and candidate_count <= MAX_TOKENS
            ):
                current_text.append(overlap_text)

        # Always preserve the complete structural block.
        current_text.append(block_text)

        # ----------------------------------------------
        # FINAL SAFETY CHECK
        # ----------------------------------------------

        if count_tokens(current_content()) > MAX_TOKENS:

            # Remove overlap if it caused the overflow.
            current_text = [block_text]

            if count_tokens(current_content()) > MAX_TOKENS:
                raise ValueError(
                    f"Semantic block exceeds limit: "
                    f"{document['doc_id']}"
                )

    # ==================================================
    # SAVE FINAL CHUNK
    # ==================================================

    flush_chunk()
    return chunks

# ==================================================
# 11. BUILD CHUNK RECORDS
# ==================================================

def build_records(documents, tokenizer, method):

    all_records = []
    for document in documents:
        if method == "fixed_size":
            raw_chunks = fixed_size_chunks(document, tokenizer)

            structured_chunks = [
                {
                    "text": text,
                    "heading_path": [],
                    "content_type": detect_content_type(text, document["source_type"])
                }
                for text in raw_chunks
            ]

        elif method == "semantic":
            structured_chunks = semantic_chunks(document, tokenizer)

        else:
            raise ValueError(f"Unknown method: {method}")

        total = len(structured_chunks)
        for index, item in enumerate(structured_chunks, start=1):
            record = create_chunk_record(
                document=document,
                content=item["text"],
                index=index,
                total=total,
                tokenizer=tokenizer,
                method=method,
                heading_path=item["heading_path"],
                content_type=item["content_type"]
            )

            all_records.append(record)

    return all_records

# ==================================================
# 12. SAVE JSONL
# ==================================================

def save_jsonl(records, output_file):

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps( record, ensure_ascii=False) + "\n")
    print("Saved:", output_file)

# ==================================================
# 13. BASIC VALIDATION
# ==================================================

def validate_records(records, method):
    errors = []
    chunk_ids = [
        item["chunk_id"]
        for item in records
    ]

    if len(chunk_ids) != len(set(chunk_ids)):
        errors.append("Duplicate chunk IDs.")

    for item in records:

        if item["chunking_method"] != method:
            errors.append(f"Wrong method: {item['chunk_id']}")

        if not 1 <= item["token_count"] <= MAX_TOKENS:
            errors.append(f"Invalid token count: {item['chunk_id']}")

        if not item["content"].strip():
            errors.append(f"Empty content: {item['chunk_id']}")

    if errors:
        raise ValueError("\n".join(errors[:20]))

    print(
        f"{method}: validation PASSED "
        f"({len(records)} chunks)"
    )

# ==================================================
# 14. MAIN
# ==================================================

def main():
    print("=" * 55)
    print("CHUNKING EXPERIMENT")
    print("=" * 55)

    documents = load_documents()
    tokenizer = load_tokenizer()

    # ----------------------------------------------
    # Fixed-size experiment
    # ----------------------------------------------

    print("\nRunning Fixed-size chunking...")
    fixed_records = build_records(documents, tokenizer, "fixed_size")

    validate_records(fixed_records, "fixed_size")
    save_jsonl(fixed_records, OUTPUT_DIR / "chunks_fixed_size.jsonl")

    # ----------------------------------------------
    # Semantic experiment
    # ----------------------------------------------

    print("\nRunning Semantic chunking...")
    semantic_records = build_records(documents, tokenizer, "semantic")

    validate_records(semantic_records, "semantic")
    save_jsonl(semantic_records, OUTPUT_DIR / "chunks_semantic.jsonl")

    # ----------------------------------------------
    # Final summary
    # ----------------------------------------------

    print("\n" + "=" * 55)
    print("EXPERIMENT COMPLETED")
    print("=" * 55)
    print("Documents:", len(documents))
    print("Fixed-size chunks:", len(fixed_records))
    print("Semantic chunks:", len(semantic_records))
    print("\nOriginal project files were not modified.")

if __name__ == "__main__":
    main()
