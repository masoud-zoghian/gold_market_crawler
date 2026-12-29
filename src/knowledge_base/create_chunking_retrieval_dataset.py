import json
from pathlib import Path
from collections import Counter

# ==================================================
# PATHS
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]
EXPERIMENT_DIR = BASE_DIR / "data" / "processed" / "chunking_experiments"
OUTPUT_DIR = BASE_DIR / "data" / "benchmark"

FIXED_FILE = EXPERIMENT_DIR / "chunks_fixed_size.jsonl"
SEMANTIC_FILE = EXPERIMENT_DIR / "chunks_semantic.jsonl"
OUTPUT_FILE = OUTPUT_DIR / "chunking_retrieval_dataset.json"

# ==================================================
# EVALUATION QUERIES
# ==================================================

QUERIES = [

    # ----------------------------------------------
    # GOLD FAQ: 8 queries
    # ----------------------------------------------

    {
        "query_id": "Q001",
        "query": "قیمت یک گرم طلای ۱۸ عیار چگونه از مظنه بازار محاسبه می‌شود؟",
        "category": "gold_faq",
        "relevant_doc_ids": ["tgju_gold_faq_1"]
    },
    {
        "query_id": "Q002",
        "query": "طلای آب‌شده چیست و چرا در بازار طلا معامله می‌شود؟",
        "category": "gold_faq",
        "relevant_doc_ids": ["tgju_gold_faq_2"]
    },
    {
        "query_id": "Q003",
        "query": "برای تبدیل قیمت مثقال طلا به گرم چه مفهومی از مثقال باید بدانیم؟",
        "category": "gold_faq",
        "relevant_doc_ids": ["tgju_gold_faq_3"]
    },
    {
        "query_id": "Q004",
        "query": "قیمت هر گرم طلای ۱۸ عیار در بازار ایران چگونه به دست می‌آید؟",
        "category": "gold_faq",
        "relevant_doc_ids": ["tgju_gold_faq_6"]
    },
    {
        "query_id": "Q005",
        "query": "اجرت ساخت در خرید مصنوعات طلا به چه معناست؟",
        "category": "gold_faq",
        "relevant_doc_ids": ["tgju_gold_faq_19"]
    },
    {
        "query_id": "Q006",
        "query": "چه عواملی باعث بالا و پایین رفتن قیمت طلا می‌شوند؟",
        "category": "gold_faq",
        "relevant_doc_ids": ["tgju_gold_faq_18"]
    },
    {
        "query_id": "Q007",
        "query": "انس جهانی طلا چه واحدی است و چه کاربردی دارد؟",
        "category": "gold_faq",
        "relevant_doc_ids": ["tgju_gold_faq_16"]
    },
    {
        "query_id": "Q008",
        "query": "ری‌گیری طلا و مفهوم انگ روی طلای آب‌شده چیست؟",
        "category": "gold_faq",
        "relevant_doc_ids": ["tgju_gold_faq_26"]
    },

    # ----------------------------------------------
    # CURRENCY FAQ: 7 queries
    # ----------------------------------------------

    {
        "query_id": "Q009",
        "query": "نرخ ارز نیمایی چیست و از طریق چه سامانه‌ای عرضه می‌شود؟",
        "category": "currency_faq",
        "relevant_doc_ids": ["tgju_currency_faq_3"]
    },
    {
        "query_id": "Q010",
        "query": "تفاوت نرخ ارز آزاد با نرخ ارز دولتی در چیست؟",
        "category": "currency_faq",
        "relevant_doc_ids": ["tgju_currency_faq_15"]
    },
    {
        "query_id": "Q011",
        "query": "منظور از معامله فردایی ارز چیست؟",
        "category": "currency_faq",
        "relevant_doc_ids": ["tgju_currency_faq_5"]
    },
    {
        "query_id": "Q012",
        "query": "نرخ حواله ارزی به چه معناست و چگونه از طریق صرافی‌ها ارسال می‌شود؟",
        "category": "currency_faq",
        "relevant_doc_ids": ["tgju_currency_faq_4"]
    },
    {
        "query_id": "Q013",
        "query": "قیمت دلار در هرات چه ارتباطی با بازار ارز ایران دارد؟",
        "category": "currency_faq",
        "relevant_doc_ids": ["tgju_currency_faq_14"]
    },
    {
        "query_id": "Q014",
        "query": "سامانه سنا چگونه نرخ ارز را محاسبه و اعلام می‌کند؟",
        "category": "currency_faq",
        "relevant_doc_ids": ["tgju_currency_faq_11"]
    },
    {
        "query_id": "Q015",
        "query": "برای شناسایی اسکناس دلار جعلی به چه نکاتی باید توجه کرد؟",
        "category": "currency_faq",
        "relevant_doc_ids": ["tgju_currency_faq_9"]
    },

    # ----------------------------------------------
    # ESTJT NOTICES: 7 queries
    # ----------------------------------------------

    {
        "query_id": "Q016",
        "query": "در فاکتور رسمی خرید و فروش طلا چه اطلاعاتی باید درج شود؟",
        "category": "notice",
        "relevant_doc_ids": ["estjt_notice_11803"]
    },
    {
        "query_id": "Q017",
        "query": "آیا فروش مصنوعات طلای خارجی توسط واحدهای صنفی مجاز است؟",
        "category": "notice",
        "relevant_doc_ids": ["estjt_notice_11806"]
    },
    {
        "query_id": "Q018",
        "query": "فعالیت واحد صنفی طلا در رسته‌ای غیر از رسته درج‌شده در پروانه چه حکمی دارد؟",
        "category": "notice",
        "relevant_doc_ids": ["estjt_notice_18376"]
    },
    {
        "query_id": "Q019",
        "query": "وزن فلزات غیر از طلا در قفل و سایر اجزای مصنوعات چگونه باید در فاکتور مشخص شود؟",
        "category": "notice",
        "relevant_doc_ids": ["estjt_notice_21747"]
    },
    {
        "query_id": "Q020",
        "query": "برای شفافیت معاملات طلا، سوابق تراکنش‌ها و زنجیره معاملات چگونه باید نگهداری شوند؟",
        "category": "notice",
        "relevant_doc_ids": ["estjt_notice_23386"]
    },
    {
        "query_id": "Q021",
        "query": "نگهداری و فروش شمش خارجی طلا با وزن کمتر از یک کیلوگرم چه محدودیتی دارد؟",
        "category": "notice",
        "relevant_doc_ids": ["estjt_notice_28178"]
    },
    {
        "query_id": "Q022",
        "query": "آیا واحد صنفی بدون مجوز صرافی بانک مرکزی می‌تواند ارز خرید و فروش کند؟",
        "category": "notice",
        "relevant_doc_ids": ["estjt_notice_36816"]
    },

    # ----------------------------------------------
    # ESTJT NEWS: 8 queries
    # ----------------------------------------------

    {
        "query_id": "Q023",
        "query": "شرایط خرید روزانه سکه از طریق پیام‌رسان بله و سقف خرید هر فرد چیست؟",
        "category": "news",
        "relevant_doc_ids": ["news_36804"]
    },
    {
        "query_id": "Q024",
        "query": "انتشار آمار ضعیف‌تر از انتظار اشتغال آمریکا چه اثری بر جذابیت طلا داشت؟",
        "category": "news",
        "relevant_doc_ids": ["news_36807"]
    },
    {
        "query_id": "Q025",
        "query": "حباب سکه در بازار داخلی طی هفته گذشته چه تغییری داشته است؟",
        "category": "news",
        "relevant_doc_ids": ["news_36811"]
    },
    {
        "query_id": "Q026",
        "query": "چه گروه‌هایی مجاز به شرکت در حراج شمش طلای مرکز مبادله ایران بودند و حداکثر چند شمش می‌توانستند خریداری کنند؟",
        "category": "news",
        "relevant_doc_ids": ["news_36909"]
    },
    {
        "query_id": "Q027",
        "query": "چرا افزایش ذخایر طلای چین در بازار جهانی اهمیت دارد؟",
        "category": "news",
        "relevant_doc_ids": ["news_36952"]
    },
    {
        "query_id": "Q028",
        "query": "افزایش نرخ بهره آمریکا چه فشاری بر قیمت جهانی طلا وارد می‌کند؟",
        "category": "news",
        "relevant_doc_ids": ["news_36955"]
    },
    {
        "query_id": "Q029",
        "query": "در گزارش مربوط به عقب‌نشینی همزمان بازار ارز و سکه چه روندی بررسی شده است؟",
        "category": "news",
        "relevant_doc_ids": ["news_36957"]
    },
    {
        "query_id": "Q030",
        "query": "رکود صنعت طلا و جواهر و احتیاط خریداران داخلی چه ارتباطی با نوسان طلای جهانی دارد؟",
        "category": "news",
        "relevant_doc_ids": ["news_36959"]
    }
]


# ==================================================
# LOAD AVAILABLE DOCUMENT IDS
# ==================================================

def load_doc_ids(file_path):
    if not file_path.exists():
        raise FileNotFoundError(file_path)

    doc_ids = set()
    with file_path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            record = json.loads(line)
            doc_id = record.get("doc_id")
            if not doc_id:
                raise ValueError(
                    f"Missing doc_id at line {line_number}: "
                    f"{file_path.name}"
                )

            doc_ids.add(doc_id)

    return doc_ids

# ==================================================
# VALIDATE DATASET
# ==================================================

def validate_dataset(fixed_ids, semantic_ids):
    errors = []
    if fixed_ids != semantic_ids:
        errors.append("Document sets differ between chunking methods.")

    query_ids = [item["query_id"] for item in QUERIES]
    if len(query_ids) != len(set(query_ids)):
        errors.append("Duplicate query_id found.")

    for item in QUERIES:
        if not item["relevant_doc_ids"]:
            errors.append(f"No relevance judgment: {item['query_id']}")

        for doc_id in item["relevant_doc_ids"]:
            if doc_id not in fixed_ids:
                errors.append(f"Unknown fixed-size doc_id: {doc_id}")

            if doc_id not in semantic_ids:
                errors.append(f"Unknown semantic doc_id: {doc_id}")

    if errors:
        raise ValueError("\n".join(errors))

# ==================================================
# MAIN
# ==================================================

def main():
    print("=" * 55)
    print("CHUNKING RETRIEVAL DATASET")
    print("=" * 55)

    fixed_ids = load_doc_ids(FIXED_FILE)
    semantic_ids = load_doc_ids(SEMANTIC_FILE)

    print(f"Fixed-size documents: {len(fixed_ids)}")
    print(f"Semantic documents: {len(semantic_ids)}")

    validate_dataset(fixed_ids, semantic_ids)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    dataset = {
        "dataset_version": "1.0",
        "retrieval_unit": "doc_id",
        "query_count": len(QUERIES),
        "source_document_count": len(fixed_ids),
        "queries": QUERIES
    }

    with OUTPUT_FILE.open("w", encoding="utf-8") as file:
        json.dump(dataset, file, ensure_ascii=False, indent=2)

    distribution = Counter(item["category"] for item in QUERIES)
    print("\nCATEGORY DISTRIBUTION")
    print("-" * 40)

    for category, count in sorted(distribution.items()):
        print(f"{category:<20} {count}")

    print("\nVALIDATION PASSED")
    print(f"Queries: {len(QUERIES)}")
    print(f"Output: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
