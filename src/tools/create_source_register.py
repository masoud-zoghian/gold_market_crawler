# CREATE SOURCE REGISTER
import csv
from pathlib import Path

# ==================================================
# PATHS
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOCS_DIR = PROJECT_ROOT / "docs"
OUTPUT_FILE = DOCS_DIR / "source_register.csv"

# ==================================================
# SOURCE DATA
# ==================================================

sources = [
    {
        "source_id": "arzdigital_prices",
        "source_name": "ArzDigital API",
        "source_url": "https://api.arzdigital.com/v1/prices",
        "data_type": "Live gold, coin and currency prices",
        "collection_method": "REST API",
        "update_frequency": "On scraper execution; 15-minute scheduling planned",
        "storage_path": "scrapers/tgju/data/coin.json , scrapers/tgju/data/gold.json , scrapers/tgju/data/currency.json",
        "validation_status": "Validated",
        "kb_included": "No",
        "notes": "Production source for live prices. Latest price plus 5 historical records."
    },

    {
        "source_id": "tgju_gold_faq",
        "source_name": "TGJU Gold FAQ",
        "source_url": "https://www.tgju.org/gold-chart",
        "data_type": "Gold market FAQ",
        "collection_method": "HTML scraping",
        "update_frequency": "On scraper execution",
        "storage_path": "scrapers/tgju/data/gold_faq.json",
        "validation_status": "Validated",
        "kb_included": "Yes",
        "notes": "26 questions and answers were extracted and checked."
    },

    {
        "source_id": "tgju_currency_faq",
        "source_name": "TGJU Currency FAQ",
        "source_url": "https://www.tgju.org/currency",
        "data_type": "Currency market FAQ",
        "collection_method": "HTML scraping",
        "update_frequency": "On scraper execution",
        "storage_path": "scrapers/tgju/data/currency_faq.json",
        "validation_status": "Validated",
        "kb_included": "Yes",
        "notes": "18 questions and answers are included in the knowledge base."
    },

    {
        "source_id": "estjt_news",
        "source_name": "ESTJT News",
        "source_url": "https://www.estjt.ir/",
        "data_type": "Union news",
        "collection_method": "HTML scraping",
        "update_frequency": "On scraper execution",
        "storage_path": "scrapers/estjt/data_news/",
        "validation_status": "Validated",
        "kb_included": "Yes",
        "notes": "Latest 20 news entries, including news codes."
    },

    {
        "source_id": "estjt_ocr_notices",
        "source_name": "ESTJT Notices",
        "source_url": "https://www.estjt.ir/",
        "data_type": "Image-based announcements and notices",
        "collection_method": "Image download and vision OCR",
        "update_frequency": "Previously collected notices",
        "storage_path": "scrapers/estjt/data/raw/notices/ ; scrapers/estjt/data/processed/ocr",
        "validation_status": "Validated",
        "kb_included": "Yes",
        "notes": "OCR text is used as a knowledge source. Experimental OCR outputs are excluded."
    },

    {
        "source_id": "estjt_documents",
        "source_name": "ESTJT Documents",
        "source_url": "https://www.estjt.ir/documents/",
        "data_type": "PDF documents",
        "collection_method": "PDF download",
        "update_frequency": "On scraper execution",
        "storage_path": "scrapers/estjt/data_documents/",
        "validation_status": "Validated",
        "kb_included": "No",
        "notes": "Four PDF files are stored for future frontend access. They are not included in the knowledge base."
    }
]

# ==================================================
# CREATE CSV
# ==================================================

DOCS_DIR.mkdir(parents=True, exist_ok=True)
fieldnames = [
    "source_id",
    "source_name",
    "source_url",
    "data_type",
    "collection_method",
    "update_frequency",
    "storage_path",
    "validation_status",
    "kb_included",
    "notes"
]

with open(OUTPUT_FILE, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(sources)

# ==================================================
# SUMMARY
# ==================================================

print("=" * 50)
print("SOURCE REGISTER CREATED SUCCESSFULLY")
print("=" * 50)
print(f"Total sources: {len(sources)}")
print(f"Output file: {OUTPUT_FILE}")
print("=" * 50)
