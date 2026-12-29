# یک جست‌وجوی ساده بدون فیلتر شهر انجام می‌دهیم تا مطمئن شویم فراخوانی ابزار و دریافت پاسخ درست کار می‌کند.
# : تست جست‌وجوی واقعی آگهی

import asyncio
import json
import re
from pathlib import Path

from datetime import datetime
from zoneinfo import ZoneInfo
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

# ==================================================
# CONFIGURATION
# ==================================================

DIVAR_MCP_URL = "https://divar-mcp.mmdju2.workers.dev/mcp"
SEARCH_QUERY = "طلا و ارز"
TEHRAN_TIMEZONE = ZoneInfo("Asia/Tehran")

# ==================================================
# OUTPUT PATHS
# ==================================================

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "divar_test"
OUTPUT_FILE = OUTPUT_DIR / "search_ads_gold_currency.json"

# ==================================================
# PERSIAN NUMBER FORMATTING
# ==================================================

def to_persian_digits(value):
    translation = str.maketrans(
        "0123456789",
        "۰۱۲۳۴۵۶۷۸۹"
    )
    return str(value).translate(translation)


def format_price(price):
    if price is None:
        return "قیمت درج نشده"

    formatted = f"{int(price):,}".replace(",", "٬")
    return f"{to_persian_digits(formatted)} تومان"

# ==================================================
# PARSE PUBLICATION TIME
# ==================================================

def parse_time_since_posted(raw_time):
    if not raw_time:
        return None

    # Convert Persian and Arabic digits to English
    digit_map = str.maketrans(
        "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
        "01234567890123456789"
    )

    normalized = str(raw_time).translate(digit_map)

    # Supported relative time units
    units = {
        "دقیقه": "minute",
        "ساعت": "hour",
        "روز": "day",
        "هفته": "week",
        "ماه": "month",
        "سال": "year"
    }

    for persian_unit, english_unit in units.items():
        pattern = rf"(\d+)\s*{persian_unit}\s*پیش"
        match = re.search(pattern, normalized)
        if match:
            return {
                "value": int(match.group(1)),
                "unit": english_unit,
                "raw": raw_time
            }

    # Do not interpret district names as publication time
    if "امروز" in normalized:
        return {
            "value": 0,
            "unit": "today",
            "raw": raw_time
        }

    if "دیروز" in normalized:
        return {
            "value": 1,
            "unit": "day",
            "raw": raw_time
        }

    return None

# ==================================================
# NORMALIZE AD DATA
# ==================================================

def normalize_ad(ad):
    price = ad.get("price_toman")
    raw_time = ad.get("time_ago")
    return {
        "token": ad.get("token"),
        "title": ad.get("title"),
        "price_toman": price,
        "price_display": format_price(price),

        "city": ad.get("city"),
        "district": ad.get("district"),
        "time_since_posted": parse_time_since_posted(raw_time),
        "image_count": ad.get("image_count"),

        "thumbnail": ad.get("thumbnail"),
        "has_video": ad.get("has_video"),
        "has_chat": ad.get("has_chat"),
        "url": ad.get("url")
    }


# ==================================================
# SAVE JSON REPORT
# ==================================================

def save_json_report(data):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)

    print("\nJSON report saved successfully.")
    print(f"File: {OUTPUT_FILE}")

# ==================================================
# EXTRACT MCP RESPONSE
# ==================================================

def extract_response(result):
    structured_content = getattr(result, "structuredContent", None)

    if structured_content:
        return structured_content

    text_parts = [
        item.text
        for item in result.content
        if hasattr(item, "text")
    ]

    if not text_parts:
        raise ValueError("No response data received.")

    return json.loads("\n".join(text_parts))

# ==================================================
# TEST SEARCH_ADS
# ==================================================

async def test_search_ads():
    print("=" * 60)
    print("DIVAR MCP - SEARCH ADS TEST")
    print("=" * 60)

    try:
        async with streamable_http_client(DIVAR_MCP_URL) as (
            read_stream,
            write_stream,
            get_session_id
        ):

            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

                print("\nConnection established.")
                print(f"Search query: {SEARCH_QUERY}")

                # CALL SEARCH_ADS 

                result = await session.call_tool(
                    "search_ads",
                    {
                        "query": SEARCH_QUERY
                    }
                )

                if result.isError:
                    raise RuntimeError("Divar search_ads returned an error.")

                # EXTRACT RESPONSE 
                response_data = extract_response(result)
                if not isinstance(response_data, dict):
                    raise ValueError("Unexpected response structure.")

                raw_ads = response_data.get("items", [])

                # NORMALIZE ADS 
                normalized_ads = [normalize_ad(ad) for ad in raw_ads]

                # ==== BUILD FINAL JSON ====
                report = {
                    "metadata": {
                        "source": "Divar",
                        "tool": "search_ads",
                        "query": SEARCH_QUERY,

                        "city": (
                            normalized_ads[0].get("city")
                            if normalized_ads
                            else None
                        ),

                        "retrieved_at": datetime.now(TEHRAN_TIMEZONE).isoformat(),
                        "total_results": len(normalized_ads),
                        "page": response_data.get("page"),
                        "has_next_page": response_data.get("has_next_page")
                    },

                    "ads": normalized_ads
                }

                # SAVE JSON 
                save_json_report(report)

                # PRINT SUMMARY
                print("\nSEARCH SUMMARY")
                print("-" * 60)
                print(f"Ads retrieved: {len(normalized_ads)}")

                prices_available = sum(
                    1 for ad in normalized_ads
                    if ad["price_toman"] is not None
                )

                print(f"Ads with price: {prices_available}")
                times_available = sum(
                    1 for ad in normalized_ads
                    if ad["time_since_posted"] is not None
                )

                print(f"Ads with recognizable time: {times_available}")
                print("\nTEST COMPLETED SUCCESSFULLY.")

    except Exception as error:
        print("\nTEST FAILED:")
        print(type(error).__name__, error)

# ==================================================
#  MAIN
# ==================================================

if __name__ == "__main__":
    asyncio.run(test_search_ads())
