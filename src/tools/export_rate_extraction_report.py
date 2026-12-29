import csv
from pathlib import Path
from datetime import datetime, timezone
from rate_extractor import get_all_latest_rates

# ==================================================
# 1. CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = PROJECT_ROOT / "reports"
REPORT_FILE = REPORTS_DIR / "phase-0-rate-extraction.csv"

# ==================================================
# 2. GENERATE REPORT
# ==================================================

def generate_report():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    rates = get_all_latest_rates()
    extraction_time = datetime.now(timezone.utc).isoformat()

    columns = [
        "extraction_time",
        "source",
        "category",
        "slug",
        "name",
        "price_toman",
        "unit",
        "updated_at",
        "fetched_at",
        "status",
    ]

    with open(REPORT_FILE, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()

        for rate in rates:
            writer.writerow({
                "extraction_time": extraction_time,
                "source": rate["source"],
                "category": rate["category"],
                "slug": rate["slug"],
                "name": rate["name"],
                "price_toman": rate["price_toman"],
                "unit": rate["unit"],
                "updated_at": rate["updated_at"],
                "fetched_at": rate["fetched_at"],
                "status": "success",
            })

    print("=" * 50)
    print("RATE EXTRACTION REPORT GENERATED")
    print("=" * 50)
    print("Total records:", len(rates))
    print("Report:", REPORT_FILE)

# ==================================================
# 3. SCRIPT ENTRY POINT
# ==================================================

if __name__ == "__main__":
    generate_report()
