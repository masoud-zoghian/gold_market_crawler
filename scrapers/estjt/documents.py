import json
from pathlib import Path
from datetime import datetime, timezone

# ==================================================
# 1. CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent
DOCUMENTS_DIR = BASE_DIR / "data_documents"
OUTPUT_FILE = DOCUMENTS_DIR / "documents.json"

# ==================================================
# 2. DOCUMENT DEFINITIONS
# ==================================================
DOCUMENTS = [
    {
        "title": "دستورالعمل تمدید پروانه کسب",
        "filename": "دستور العمل تمدید پروانه کسب.pdf"
    },
    {
        "title": "دستورالعمل تشکیل پرونده و مدارک مباشرت",
        "filename": "دستورالعمل تشکیل پرونده و مدارک مباشرت.pdf"
    },
    {
        "title": "فرم گزینش کارت کیفی",
        "filename": "فرم گزینش کارت کیفی.pdf"
    },
    {
        "title": "دستورالعمل تشکیل پرونده کارت کیفی",
        "filename": "دستورالعمل تشکیل پرونده کارت کیفی.pdf"
    }
]

# ==================================================
# 3. CHECK DOCUMENT FILES
# ==================================================

def check_documents():
    """Check local PDF files and prepare document records."""

    print("\n" + "=" * 50)
    print("CHECKING ESTJT DOCUMENTS")
    print("=" * 50)

    documents = []

    for document in DOCUMENTS:
        title = document["title"]
        filename = document["filename"]

        file_path = DOCUMENTS_DIR / filename

        if file_path.exists():

            # Create relative path instead of absolute path
            relative_path = f"data_documents/{filename}"

            documents.append({
                "title": title,
                "filename": filename,
                "file_path": relative_path
            })

            print(f"Found: {filename}")

        else:
            print(f"WARNING: Document not found: {file_path}")

    return documents


# ==================================================
# 4. SAVE DOCUMENT LINKS
# ==================================================

def save_documents(documents):

    output = {
        "source": "https://www.estjt.ir/documents/",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "total_documents": len(documents),
        "documents": documents
    }
    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=4)

# ==================================================
# 5. MAIN FUNCTION
# ==================================================

def main():

    print("\n" + "=" * 50)
    print("CHECKING ESTJT DOCUMENTS")
    print("=" * 50)

    documents = check_documents()

    if len(documents) != len(DOCUMENTS):
        raise ValueError(
            f"Expected {len(DOCUMENTS)} documents, "
            f"but found {len(documents)}."
        )

    save_documents(documents)

    print("\n" + "=" * 50)
    print("DOCUMENTS PROCESSING COMPLETED")
    print("=" * 50)

    print("Documents found:", len(documents))
    print("Output file:", OUTPUT_FILE)

# ==================================================
# 6. SCRIPT ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
