import json
import re
from pathlib import Path
import fitz

# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

ESTJT_DIR = PROJECT_ROOT / "scrapers" / "estjt"
DOCUMENTS_DIR = ESTJT_DIR / "data_documents"

METADATA_FILE = DOCUMENTS_DIR / "documents.json"

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"
MARKDOWN_DIR = OUTPUT_DIR / "pdf"
OUTPUT_FILE = OUTPUT_DIR / "pdf_documents.jsonl"

# ==================================================
# 2. PDF DETECTION SETTINGS
# ==================================================

MIN_TEXT_CHARS_PER_PAGE = 50

# ==================================================
# 3. LOAD METADATA
# ==================================================

def load_metadata():
    with open(METADATA_FILE, "r", encoding="utf-8") as file:
        return json.load(file)

# ==================================================
# 4. INSPECT PDF
# ==================================================

def inspect_pdf(pdf_path):
    """
    Inspect PDF using PyMuPDF.
    Routing rules:
    - Tables -> Docling
    - Images -> Docling
    - Scanned / low-text pages -> Docling
    - Plain text PDF -> PyMuPDF
    """

    has_images = False
    has_tables = False
    has_scanned_pages = False
    extracted_text = []

    with fitz.open(pdf_path) as pdf:
        total_pages = len(pdf)

        for page in pdf:
            page_text = page.get_text("text").strip()
            extracted_text.append(page_text)

            # Detect embedded images
            if page.get_images(full=True):
                has_images = True

            # Detect tables
            try:
                tables = page.find_tables()
                if tables.tables:
                    has_tables = True

            except Exception:
                has_tables = True

            # Detect scanned pages
            if len(page_text) < MIN_TEXT_CHARS_PER_PAGE:
                has_scanned_pages = True

    full_text = "\n".join(extracted_text).strip()
    reasons = []

    if has_tables:
        reasons.append("table")

    if has_images:
        reasons.append("image")

    if has_scanned_pages:
        reasons.append("scanned_or_low_text")

    return {
        "use_docling": bool(reasons),
        "reasons": reasons,
        "text": full_text,
        "total_pages": total_pages,
    }

# ==================================================
# 5. EXTRACT WITH PYMuPDF
# ==================================================

def extract_with_pymupdf(pdf_path):

    text_parts = []
    with fitz.open(pdf_path) as pdf:
        for page in pdf:
            page_text = page.get_text("text").strip()

            if page_text:
                text_parts.append(page_text)

    return "\n\n".join(text_parts).strip()

# ==================================================
# 6. CREATE DOCLING CONVERTER
# ==================================================

def create_docling_converter():

    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        PdfPipelineOptions,
        EasyOcrOptions,
        TableStructureOptions,
    )

    from docling.document_converter import (
        DocumentConverter,
        PdfFormatOption,
    )

    pipeline_options = PdfPipelineOptions()

    # Enable OCR
    pipeline_options.do_ocr = True

    # Enable table detection
    pipeline_options.do_table_structure = True

    pipeline_options.table_structure_options = (
        TableStructureOptions()
    )

    # Persian and English OCR
    pipeline_options.ocr_options = EasyOcrOptions(
        lang=["fa", "en"]
    )

    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(
                pipeline_options=pipeline_options
            )
        }
    )

    return converter

# ==================================================
# 7. EXTRACT WITH DOCLING
# ==================================================

def extract_with_docling(pdf_path, docling_cache):
    """
    Extract complex PDFs using Docling.
    The converter is created once and reused.
    """

    if docling_cache["converter"] is None:
        print("Initializing Docling converter...")

        docling_cache["converter"] = (
            create_docling_converter()
        )

    result = docling_cache["converter"].convert(pdf_path)

    if result.document is None:
        raise ValueError("Docling returned no document.")

    # Export as structured Markdown
    markdown_content = (result.document.export_to_markdown())
    return markdown_content.strip()

# ==================================================
# 8. PREPARE MARKDOWN CONTENT
# ==================================================

def prepare_markdown(title, content):
    """
    Prepare a consistent Markdown document.
    Preserve Docling headings, lists and tables.
    Add a title only when it is missing.
    """

    content = content.strip()
    if not content:
        return ""

    # Avoid adding a duplicate title
    if title not in content[:1000]:
        content = f"# {title}\n\n{content}"

    # Normalize excessive blank lines
    content = re.sub(r"\n{3,}", "\n\n", content)
    return content.strip()

# ==================================================
# 9. CREATE MARKDOWN FILENAME
# ==================================================

def create_markdown_filename(pdf_path):
    filename = pdf_path.stem

    # Replace spaces with underscores
    filename = filename.replace(" ", "_")

    # Remove characters unsuitable for filenames
    filename = re.sub(r'[<>:"/\\|?*]', "", filename)
    return f"{filename}.md"

# ==================================================
# 10. PROCESS ONE PDF
# ==================================================

def process_pdf(item, docling_cache):
    """
    Process one PDF and return standardized document.
    """

    pdf_path = ESTJT_DIR / item["file_path"]
    if not pdf_path.exists():
        print("WARNING: PDF not found:", pdf_path)
        return None

    print("\nProcessing:", pdf_path.name)
    inspection = inspect_pdf(pdf_path)

    # ----------------------------------------------
    # Select extraction method
    # ----------------------------------------------

    if inspection["use_docling"]:
        method = "Docling"
        print("Method: Docling")
        print(
            "Reasons:",
            ", ".join(inspection["reasons"])
        )

        extracted_content = extract_with_docling(
            pdf_path,
            docling_cache
        )

    else:
        method = "PyMuPDF"
        print("Method: PyMuPDF")
        extracted_content = extract_with_pymupdf(pdf_path)

    if not extracted_content.strip():
        print("WARNING: No content extracted:", pdf_path.name)
        return None

    # ----------------------------------------------
    # Prepare Markdown
    # ----------------------------------------------

    title = item.get("title", pdf_path.stem)
    markdown_content = prepare_markdown(title, extracted_content)

    if not markdown_content:
        return None

    markdown_filename = create_markdown_filename(pdf_path)
    markdown_path = MARKDOWN_DIR / markdown_filename

    # ----------------------------------------------
    # Standard output format
    # ----------------------------------------------

    document = {
        "doc_id": f"estjt_pdf_{pdf_path.stem}",
        "title": title,

        # Exactly the same content as the Markdown file
        "content": markdown_content,
        "source_type": "estjt_document",

        "source_path": str(pdf_path.relative_to(PROJECT_ROOT)),

        "source_url": None,
        "metadata": {

            "filename": item["filename"],
            "extraction_method": method,
            "detection_reasons": inspection["reasons"],
            "total_pages": inspection["total_pages"],
            "markdown_path": str(markdown_path.relative_to(PROJECT_ROOT)),

        }
    }

    print("Extraction completed:", pdf_path.name)

    return {
        "document": document,
        "markdown_path": markdown_path,
        "markdown_content": markdown_content,
    }

# ==================================================
# 11. LOAD ALL PDF DOCUMENTS
# ==================================================

def load_all_pdfs():

    metadata = load_metadata()
    documents = []
    docling_cache = {"converter": None}

    print("\n" + "=" * 50)
    print("PDF DOCUMENT LOADER")
    print("=" * 50)

    for item in metadata.get("documents", []):

        try:
            result = process_pdf(item, docling_cache)

            if result:
                documents.append(result)

        except Exception as error:
            print(
                "ERROR processing",
                item.get("filename"),
                ":",
                error
            )

    return documents

# ==================================================
# 12. SAVE MARKDOWN FILES
# ==================================================

def save_markdown_files(results):

    MARKDOWN_DIR.mkdir(parents=True, exist_ok=True)
    print("\n" + "=" * 50)
    print("SAVING MARKDOWN FILES")
    print("=" * 50)

    for result in results:
        markdown_path = result["markdown_path"]
        markdown_content = result["markdown_content"]

        with open(markdown_path, "w", encoding="utf-8") as file:
            file.write(markdown_content)

        print("Saved:", markdown_path.name)

# ==================================================
# 13. SAVE JSONL
# ==================================================

def save_documents(results):

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        for result in results:

            document = result["document"]
            file.write(json.dumps(document, ensure_ascii=False) + "\n")

    print("\nSaved JSONL:", OUTPUT_FILE)

# ==================================================
# 14. MAIN
# ==================================================

def main():

    results = load_all_pdfs()

    # Save individual Markdown files
    save_markdown_files(results)

    # Save standardized JSONL
    save_documents(results)
    print("\n" + "=" * 50)
    print("PDF LOADING COMPLETED")
    print("=" * 50)

    print("Total PDF documents:", len(results))
    print("\nExtraction methods:")

    for result in results:
        document = result["document"]

        print(
            document["title"],
            "->",
            document["metadata"]["extraction_method"]
        )

    print("\nMarkdown directory:", MARKDOWN_DIR)
    print("JSONL file:", OUTPUT_FILE)

if __name__ == "__main__":
    main()
