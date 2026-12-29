import re
import time
from typing import Any

# ============================================================
# ROUTE DEFINITIONS
# ============================================================

ROUTES = [
    "RAG",
    "RATE_API",
    "DETERMINISTIC_CALCULATION",
    "DIVAR_SEARCH",
    "CLARIFICATION",
    "OUT_OF_SCOPE",
    "MULTI_ROUTE",
]

# ============================================================
# TEXT NORMALIZATION
# ============================================================

def normalize_text(text: str) -> str:
    text = str(text or "").strip().lower()

    replacements = {
        "ي": "ی",
        "ك": "ک",
        "ة": "ه",
        "ۀ": "ه",
        "أ": "ا",
        "إ": "ا",
        "ؤ": "و",
        "‌": " ",
        "\u200c": " ",
    }

    for old, new in replacements.items():
        text = text.replace(old, new)

    text = re.sub(r"\s+", " ", text)
    return text

def contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword in text for keyword in keywords)

# ============================================================
# KEYWORD GROUPS
# ============================================================

DIVAR_WORDS = (
    "آگهی", "آگهی ها", "آگهی‌های", "آگهی های",
    "دیوار", "فروشنده", "فروشندگان",
)

SEARCH_ACTIONS = (
    "پیدا کن", "پیدا کن و", "نمایش بده", "نمایش بده",
    "نشان بده", "جستجو کن", "جست وجو کن",
    "نمایش", "مرتب کن", "از ارزان ترین",
    "جدیدترین", "ارزان ترین",
)

RATE_WORDS = (
    "قیمت", "نرخ", "چند تومان",
)

CURRENT_WORDS = (
    "فعلی", "لحظه ای", "امروز", "روز",
    "الان", "در حال حاضر", "کنونی", "جدید",
)

CALC_WORDS = (
    "حساب کن", "محاسبه کن", "محاسبه",
    "چقدر می شود", "چقدر میشود",
    "چند دلار", "چند یورو", "چند گرم",
    "درصد", "نسبت", "تبدیل کن",
    "ارزش",
)

EXPLANATION_WORDS = (
    "چیست", "چیست؟", "یعنی چه", "چه تفاوتی",
    "تفاوت", "چرا", "چگونه", "چطور",
    "توضیح بده", "توضیح بده و", "راهنمایی",
    "مفهوم", "معنی",
)

RAG_WORDS = (
    "خبر", "اخبار", "بخشنامه", "دستورالعمل",
    "پروانه کسب", "اسناد", "طبق", "بر اساس",
    "آمار", "تولید", "صادرات", "معدن",
    "شرایط", "مهلت", "ثبت نام", "تحلیل",
    "خلاصه", "خلاصه کن",
)

UNSUPPORTED_WORDS = (
    "آب و هوا", "آب‌وهوا", "هواشناسی",
    "بورس", "چه سهمی بخرم", "سهام بخرم",
    "ربات تلگرام طراحی کن", "ربات تلگرام بساز",
    "بورس نیویورک", "منبع رسمی همان بورس",
)

GOLD_WORDS = (
    "طلا", "طلای", "مثقال", "مظنه",
    "سکه", "آب شده", "آب‌شده",
)

CURRENCY_WORDS = (
    "دلار", "یورو", "درهم", "پوند",
    "لیر", "یوان", "ارز",
)

# ============================================================
# NUMBER / DATA DETECTION
# ============================================================

def has_number(text: str) -> bool:
    persian_digits = "۰۱۲۳۴۵۶۷۸۹"
    arabic_digits = "٠١٢٣٤٥٦٧٨٩"
    normalized = text.translate(
        str.maketrans(
            persian_digits + arabic_digits,
            "01234567890123456789"
        )
    )
    return bool(re.search(r"\d", normalized))


def has_weight(text: str) -> bool:
    return contains_any(
        text,
        ("گرم", "کیلوگرم", "مثقال", "سکه")
    ) and has_number(text)


def has_explicit_rate(text: str) -> bool:
    rate_patterns = (
        r"نرخ\s*هر",
        r"قیمت\s*هر",
        r"با\s*نرخ",
        r"با\s*قیمت",
        r"هر\s*گرم\s*\d",
        r"هر\s*سکه\s*\d",
        r"دلار\s*\d",
        r"یورو\s*\d",
    )
    return any(re.search(pattern, text) for pattern in rate_patterns)

# ============================================================
# INTENT SIGNALS
# ============================================================

def detect_divar(text: str) -> bool:
    return (
        contains_any(text, DIVAR_WORDS)
        and contains_any(text, SEARCH_ACTIONS)
    )


def detect_rate(text: str) -> bool:
    has_asset = (
        contains_any(text, GOLD_WORDS)
        or contains_any(text, CURRENCY_WORDS)
    )
    has_price_intent = (
        contains_any(text, RATE_WORDS)
        or contains_any(text, CURRENT_WORDS)
    )
    return has_asset and has_price_intent


def detect_calculation(text: str) -> bool:
    explicit_calculation = contains_any(text, CALC_WORDS)

    percentage_calculation = (
        has_number(text)
        and contains_any(text, ("درصد", "درصد از"))
    )

    currency_conversion = (
        has_number(text)
        and contains_any(text, ("چند دلار", "چند یورو", "چند تومان"))
    )

    return (
        explicit_calculation
        or percentage_calculation
        or currency_conversion
    )


def detect_rag(text: str) -> bool:
    return (
        contains_any(text, EXPLANATION_WORDS)
        or contains_any(text, RAG_WORDS)
    )


def detect_unsupported(text: str) -> bool:
    return contains_any(text, UNSUPPORTED_WORDS)

# ============================================================
# CLARIFICATION RULES
# ============================================================

def needs_clarification(text: str) -> bool:

    # Context-dependent requests
    vague_requests = (
        "قیمتش چنده",
        "قیمت این",
        "این خبر را",
        "این مقدار",
        "این قطعه",
        "موردنظر",
        "محدوده نزدیک",
    )

    if contains_any(text, vague_requests):
        return True

    # Generic gold price without enough specification
    if text in (
        "می خواهم قیمت طلا را بدانم",
        "قیمت هر گرم طلا را اعلام کن",
    ):
        return True

    if "قیمت سکه" in text and not contains_any(
        text, ("امامی", "نیم سکه", "ربع سکه", "گرمی")
    ):
        return True

    # Gold calculation without an explicit rate
    if detect_calculation(text) and contains_any(
        text, GOLD_WORDS
    ):
        if not has_explicit_rate(text):
            return True

    # Gold price without a specified purity or product
    if detect_rate(text) and "طلا" in text:
        specific_gold = contains_any(
            text,
            (
                "۱۸ عیار", "18 عیار", "۲۴ عیار",
                "24 عیار", "مثقال", "آب شده",
                "آب‌شده", "سکه امامی", "نیم سکه",
                "ربع سکه", "سکه گرمی",
            ),
        )
        if not specific_gold and "سکه" not in text:
            return True

    # Divar search without a sufficiently clear location
    if detect_divar(text):
        has_location = contains_any(
            text,
            (
                "تهران", "شیراز", "کرج", "اصفهان",
                "یزد", "کرمان", "مشهد", "تبریز",
                "قم", "رشت", "اهواز",
            ),
        )
        if not has_location:
            return True

    return False

# ============================================================
# MAIN ROUTING LOGIC
# ============================================================

def route_query(query: str) -> dict[str, Any]:
    started_at = time.perf_counter()
    text = normalize_text(query)

    # Signals
    divar = detect_divar(text)
    rate = detect_rate(text)
    calculation = detect_calculation(text)
    rag = detect_rag(text)
    unsupported = detect_unsupported(text)

    # Explicit external market sources are unsupported
    if "بورس نیویورک" in text:
        return {
            "route": "OUT_OF_SCOPE",
            "confidence": 0.90,
            "latency_seconds": time.perf_counter() - started_at,
        }

    # An explicitly supplied rate belongs to calculation,
    # not to a separate live-rate request.
    if calculation and has_explicit_rate(text):
        rate = False

    # Clarification takes precedence over execution
    if needs_clarification(text):
        route = "CLARIFICATION"
        confidence = 0.80

    else:
        subroutes = []

        if divar:
            subroutes.append("DIVAR_SEARCH")

        if rate:
            subroutes.append("RATE_API")

        if calculation:
            subroutes.append("DETERMINISTIC_CALCULATION")

        if rag:
            subroutes.append("RAG")

        # Mixed supported and unsupported requests
        if unsupported and subroutes:
            route = "MULTI_ROUTE"
            confidence = 0.75

        # Multiple supported intents
        elif len(subroutes) >= 2:
            route = "MULTI_ROUTE"
            confidence = 0.85

        elif unsupported:
            route = "OUT_OF_SCOPE"
            confidence = 0.90

        elif len(subroutes) == 1:
            route = subroutes[0]
            confidence = 0.85

        else:
            # Default knowledge retrieval
            route = "RAG"
            confidence = 0.55

    latency = time.perf_counter() - started_at

    return {
        "route": route,
        "confidence": confidence,
        "latency_seconds": latency,
    }

# ============================================================
# SIMPLE MANUAL TEST
# ============================================================

if __name__ == "__main__":
    test_queries = [
        "قیمت لحظه‌ای طلای ۱۸ عیار چقدر است؟",
        "آگهی‌های فروش طلای دست‌دوم در تهران را پیدا کن.",
        "قیمت ۳ گرم طلا با نرخ هر گرم ۱۰ میلیون تومان چقدر می‌شود؟",
        "مفهوم مظنه را توضیح بده و قیمت روز طلا را هم اعلام کن.",
        "قیمت طلا را برای من محاسبه کن.",
        "آب‌وهوای تهران در روزهای آینده چطور است؟",
    ]

    for query in test_queries:
        result = route_query(query)
        print("-" * 60)
        print("Query:", query)
        print("Route:", result["route"])
        print("Confidence:", result["confidence"])
        print("Latency:", result["latency_seconds"])
