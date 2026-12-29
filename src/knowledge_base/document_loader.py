import json
from pathlib import Path
from datetime import datetime, timezone
import fitz  # PyMuPDF

# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

ESTJT_DIR = PROJECT_ROOT / "scrapers" / "estjt"
TGJU_DIR = PROJECT_ROOT / "scrapers" / "tgju"

NEWS_DIR = ESTJT_DIR / "data_news"
DOCUMENTS_DIR = ESTJT_DIR / "data_documents"
OCR_DIR = ESTJT_DIR / "data" / "processed" / "ocr"

TGJU_DATA_DIR = TGJU_DIR / "data"

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_FILE = OUTPUT_DIR / "knowledge_documents.jsonl"

# ==================================================
# 2. STANDARD DOCUMENT FORMAT
# ==================================================

def create_document(
    doc_id,
    title,
    content,
    source_type,
    source_path,
    source_url=None,
    metadata=None
):
    """Create a standardized knowledge document."""

    return {
        "doc_id": str(doc_id),
        "title": title,
        "content": content.strip(),
        "source_type": source_type,
        "source_path": str(source_path),
        "source_url": source_url,
        "metadata": metadata or {},
    }

# ==================================================
# 3. JSON LOADER
# ==================================================

def load_json(file_path):
    """Read a JSON file."""
    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)

# ==================================================
# 4. LOAD ESTJT NEWS
# ==================================================

def load_news():
    """Load individual ESTJT news JSON files."""
    documents = []
    for file_path in sorted(NEWS_DIR.glob("news_*.json")):

        if file_path.name == "news_index.json":
            continue

        try:
            data = load_json(file_path)
            content = data.get("content", "").strip()

            if not content:
                print(f"WARNING: Empty news content: {file_path.name}")
                continue

            document = create_document(
                doc_id=f"news_{data.get('news_code')}",
                title=data.get("title", "بدون عنوان"),
                content=content,
                source_type="estjt_news",
                source_path=file_path.relative_to(PROJECT_ROOT),
                source_url=data.get("url"),
                metadata={
                    "news_code": data.get("news_code"),
                    "publication_date": data.get("publication_date"),
                    "scraped_at": data.get("scraped_at"),
                }
            )

            documents.append(document)

        except Exception as error:
            print(f"ERROR loading {file_path.name}: {error}")

    print("ESTJT news loaded:", len(documents))
    return documents

# ==================================================
# 5. LOAD ESTJT OCR NOTICES
# ==================================================

def load_ocr_notices():
    """Load original OCR text files only."""
    documents = []

    # Only files such as notice_11803.txt are accepted.
    # Experimental OCR outputs are excluded.
    for file_path in sorted(OCR_DIR.glob("notice_*.txt")):
        if not file_path.stem.startswith("notice_"):
            continue

        # Exclude experimental OCR outputs.
        if "_tesseract" in file_path.stem or "_paddleocr" in file_path.stem:
            continue

        try:
            content = file_path.read_text(encoding="utf-8").strip()

            if not content:
                print(f"WARNING: Empty OCR file: {file_path.name}")
                continue

            notice_number = file_path.stem.replace("notice_", "")

            document = create_document(
                doc_id=f"estjt_notice_{notice_number}",
                title=f"اطلاعیه شماره {notice_number}",
                content=content,
                source_type="estjt_ocr_notice",
                source_path=file_path.relative_to(PROJECT_ROOT),
                metadata={
                    "notice_number": notice_number
                }
            )

            documents.append(document)

        except Exception as error:
            print(f"ERROR reading OCR {file_path.name}: {error}")

    print("ESTJT OCR notices loaded:", len(documents))
    return documents

# ==================================================
# 6. LOAD TGJU FAQ
# ==================================================

def load_tgju_faq(file_name, category):
    """Load TGJU FAQ question-answer records."""

    documents = []
    file_path = TGJU_DATA_DIR / file_name
    data = load_json(file_path)

    for index, item in enumerate(data.get("items", []), start=1):
        question = item.get("question", "").strip()
        answer = item.get("answer", "").strip()

        if not question or not answer:
            print(
                f"WARNING: Incomplete FAQ record "
                f"in {file_name}, item {index}"
            )
            continue

        content = (
            f"سؤال: {question}\n"
            f"پاسخ: {answer}"
        )

        document = create_document(
            doc_id=f"tgju_{category}_faq_{index}",
            title=question,
            content=content,
            source_type=f"tgju_{category}_faq",
            source_path=file_path.relative_to(PROJECT_ROOT),
            source_url=data.get("source"),
            metadata={
                "question": question,
                "category": category,
                "scraped_at": data.get("scraped_at"),
            }
        )

        documents.append(document)

    print(f"TGJU {category} FAQ loaded:", len(documents))
    return documents

# ==================================================
# 7. LOAD ALL KNOWLEDGE SOURCES
# ==================================================

def load_all_documents():
    documents = []
    print("\n" + "=" * 50)
    print("LOADING KNOWLEDGE SOURCES")
    print("=" * 50)

    documents.extend(load_news())
    documents.extend(load_ocr_notices())
    documents.extend(
        load_tgju_faq(
            "gold_faq.json",
            "gold"
        )
    )

    documents.extend(
        load_tgju_faq(
            "currency_faq.json",
            "currency"
        )
    )

    return documents

# ==================================================
# 8. SAVE STANDARDIZED DOCUMENTS
# ==================================================

def save_documents(documents):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        for document in documents:
            file.write(json.dumps(document, ensure_ascii=False) + "\n")

    print("\nSaved:", OUTPUT_FILE)

# ==================================================
# 9. MAIN
# ==================================================

def main():

    documents = load_all_documents()
    save_documents(documents)
    print("\n" + "=" * 50)
    print("DOCUMENT LOADING COMPLETED")
    print("=" * 50)

    print("Total documents:", len(documents))
    summary = {}
    for document in documents:

        source_type = document["source_type"]
        summary[source_type] = (
            summary.get(source_type, 0) + 1
        )

    print("\nSource summary:")

    for source_type, count in summary.items():
        print(f"{source_type}: {count}")


if __name__ == "__main__":
    main()
