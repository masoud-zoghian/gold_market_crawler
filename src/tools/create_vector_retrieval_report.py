# VECTOR RETRIEVAL EVALUATION REPORT
import csv
from pathlib import Path

# ============================================================
# PATHS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = PROJECT_ROOT / "reports"
OUTPUT_FILE = REPORT_DIR / "phase-0-vector-retrieval.csv"

# ============================================================
# EVALUATION DATA
# ============================================================

tests = [
    {
        "test_id": 1,
        "question": "شرایط خرید سکه از طریق پیام‌رسان بله چیست؟",
        "expected_source": "estjt_news",
        "top1_document": "news_36804",
        "top1_chunk": "news_36804_chunk_1",
        "top1_score": 0.7538,
        "top5_documents": [
            "news_36804",
            "news_36925",
            "news_36909",
            "news_36902",
            "news_36902"
        ],
        "top5_scores": [0.7538, 0.6155, 0.5899, 0.5733, 0.5648],
        "relevance": "Top-1 کاملاً مرتبط؛ 4 نتیجه دیگر مرتبط یا تا حدی مرتبط",
        "status": "Successful"
    },

    {
        "test_id": 2,
        "question": "هنگام صدور فاکتور خرید و فروش طلا چه اطلاعاتی باید درج شود؟",
        "expected_source": "estjt_ocr_notice",
        "top1_document": "estjt_notice_11803",
        "top1_chunk": "estjt_notice_11803_chunk_1",
        "top1_score": 0.7542,
        "top5_documents": [
            "estjt_notice_11803",
            "estjt_notice_18376",
            "estjt_notice_21747",
            "estjt_notice_23386",
            "estjt_notice_36813"
        ],
        "top5_scores": [0.7542, 0.6636, 0.6255, 0.6130, 0.5912],
        "relevance": "Top-1 کاملاً مرتبط؛ نتایج دیگر مرتبط یا دارای ارتباط موضوعی",
        "status": "Successful"
    },

    {
        "test_id": 3,
        "question": "قیمت هر گرم طلای ۱۸ عیار چگونه از روی مظنه محاسبه می‌شود؟",
        "expected_source": "tgju_gold_faq",
        "top1_document": "tgju_gold_faq_1",
        "top1_chunk": "tgju_gold_faq_1_chunk_1",
        "top1_score": 0.7538,
        "top5_documents": [
            "tgju_gold_faq_1",
            "tgju_gold_faq_6",
            "tgju_gold_faq_15",
            "tgju_gold_faq_3",
            "tgju_gold_faq_7"
        ],
        "top5_scores": [0.7538, 0.7412, 0.7036, 0.6710, 0.6333],
        "relevance": "هر پنج نتیجه مرتبط با محاسبه قیمت طلا، مظنه یا قیمت نهایی طلا",
        "status": "Successful"
    },

    {
        "test_id": 4,
        "question": "نرخ ارز نیما چیست و چه کاربردی دارد؟",
        "expected_source": "tgju_currency_faq",
        "top1_document": "tgju_currency_faq_3",
        "top1_chunk": "tgju_currency_faq_3_chunk_1",
        "top1_score": 0.7479,
        "top5_documents": [
            "tgju_currency_faq_3",
            "tgju_currency_faq_1",
            "tgju_currency_faq_1",
            "tgju_currency_faq_16",
            "tgju_currency_faq_7"
        ],
        "top5_scores": [0.7479, 0.7448, 0.7015, 0.6890, 0.6503],
        "relevance": "هر پنج نتیجه مرتبط با نیما، انواع نرخ ارز یا تفاوت سامانه‌ها",
        "status": "Successful"
    },

    {
        "test_id": 5,
        "question": "چه عواملی بر قیمت طلا و سکه در بازار ایران تأثیر می‌گذارند؟",
        "expected_source": "Mixed: estjt_news + tgju_gold_faq",
        "top1_document": "news_36925",
        "top1_chunk": "news_36925_chunk_3",
        "top1_score": 0.6980,
        "top5_documents": [
            "news_36925",
            "news_36959",
            "tgju_gold_faq_18",
            "news_36959",
            "tgju_gold_faq_18"
        ],
        "top5_scores": [0.6980, 0.6946, 0.6724, 0.6472, 0.6321],
        "relevance": "هر پنج نتیجه مرتبط؛ بازیابی از دو منبع متفاوت",
        "status": "Successful"
    }
    
]

# ============================================================
# CREATE REPORT DIRECTORY
# ============================================================

REPORT_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# CSV COLUMNS
# ============================================================

fieldnames = [
    "test_id",
    "question",
    "expected_source",
    "top1_document",
    "top1_chunk",
    "top1_score",
    "top5_documents",
    "top5_scores",
    "relevance",
    "status"
]

# ============================================================
# WRITE CSV
# ============================================================

with open(OUTPUT_FILE, "w", encoding="utf-8-sig", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=fieldnames)
    writer.writeheader()

    for test in tests:
        row = test.copy()
        row["top5_documents"] = " | ".join(row["top5_documents"])
        row["top5_scores"] = " | ".join(str(score) for score in row["top5_scores"])
        writer.writerow(row)

# ============================================================
# FINAL SUMMARY
# ============================================================

print("=" * 60)
print("VECTOR RETRIEVAL REPORT CREATED")
print("=" * 60)
print(f"Total tests: {len(tests)}")
print(f"Successful tests: {sum(t['status'] == 'Successful' for t in tests)}")
print(f"Failed tests: {sum(t['status'] != 'Successful' for t in tests)}")
print(f"\nOutput file:\n{OUTPUT_FILE}")
print("\nReport creation completed successfully.")
