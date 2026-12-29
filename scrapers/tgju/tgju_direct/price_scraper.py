import json
import requests
import time

from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

# ==================================================
# 1. CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

DATA_DIR.mkdir(parents=True, exist_ok=True)
API_URL = "https://call1.tgju.org/ajax.json"

MAX_HISTORY = 5
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Referer": "https://www.tgju.org/"
}

# ==================================================
# 2. ASSET DEFINITIONS
# ==================================================

# Gold assets
GOLD_ASSETS = {
    "gold_18k": {
        "name": "طلای 18 عیار",
        "symbols": ["geram18"],
        "unit": "ریال به ازای هر گرم"
    },
    "gold_24k": {
        "name": "طلای 24 عیار",
        "symbols": ["geram24"],
        "unit": "ریال به ازای هر گرم"
    },
    "gold_mithqal": {
        "name": "مثقال طلا",
        "symbols": ["mesghal", "mithqal"],
        "unit": "ریال به ازای هر مثقال"
    },
    "gold_ounce": {
        "name": "انس جهانی طلا",
        "symbols": ["ons"],
        "unit": "دلار به ازای هر انس"
    }
}

# Coin assets
COIN_ASSETS = {
    "emami": {
        "name": "سکه امامی",
        "symbols": ["sekee"],
        "unit": "ریال به ازای هر سکه"
    },
    "azadi": {
        "name": "سکه بهار آزادی",
        "symbols": ["sekeb"],
        "unit": "ریال به ازای هر سکه"
    },
    "half": {
        "name": "نیم سکه",
        "symbols": ["nim"],
        "unit": "ریال به ازای هر سکه"
    },
    "quarter": {
        "name": "ربع سکه",
        "symbols": ["rob"],
        "unit": "ریال به ازای هر سکه"
    },
    "gerami": {
        "name": "سکه گرمی",
        "symbols": ["gerami"],
        "unit": "ریال به ازای هر سکه"
    }
}

# Currency assets
CURRENCY_ASSETS = {
    "usd": {
        "name": "دلار آمریکا",
        "symbols": ["price_dollar_rl"],
        "unit": "ریال"
    },
    "eur": {
        "name": "یورو",
        "symbols": ["price_eur"],
        "unit": "ریال"
    },
    "aed": {
        "name": "درهم امارات",
        "symbols": ["price_aed"],
        "unit": "ریال"
    },
    "gbp": {
        "name": "پوند انگلیس",
        "symbols": ["price_gbp"],
        "unit": "ریال"
    }
}


# Output files
OUTPUT_FILES = {
    "gold": DATA_DIR / "gold_tgju.json",
    "coin": DATA_DIR / "coin_tgju.json",
    "currency": DATA_DIR / "currency_tgju.json"
}

# ==================================================
# 3. HELPER FUNCTIONS
# ==================================================

def get_current_time():
    """Return current UTC time."""
    return datetime.now(timezone.utc).isoformat()


def normalize_price(value):
    """Convert Persian/Arabic numbers into numeric values."""

    translation = str.maketrans(
        "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
        "01234567890123456789"
    )

    value = str(value).translate(translation)
    value = (
        value.replace(",", "")
        .replace("٬", "")
        .replace("،", "")
        .replace("٫", ".")
        .replace(" ", "")
    )

    try:
        number = Decimal(value)

        if not number.is_finite():
            raise ValueError("Invalid price")

        if number == number.to_integral_value():
            return int(number)

        return float(number)

    except (InvalidOperation, ValueError):
        raise ValueError(f"Invalid price received: {value}")

# ==================================================
# 4. FETCH LATEST PRICES FROM TGJU
# ==================================================

def fetch_tgju_data():

    print("\nConnecting to TGJU...")
    params = {"_": int(time.time())}

    response = requests.get(
        API_URL,
        headers=HEADERS,
        params=params,
        timeout=30
    )

    response.raise_for_status()
    data = response.json()

    if "current" not in data:
        raise ValueError("TGJU response does not contain current prices.")

    print("TGJU data received successfully.")

    return data["current"]

# ==================================================
# 5. EXTRACT ASSET PRICES
# ==================================================

def extract_assets(current_data, asset_definitions):

    extracted = {}
    for asset_id, config in asset_definitions.items():
        symbol = None

        # Find the available TGJU symbol
        for candidate in config["symbols"]:
            if candidate in current_data:
                symbol = candidate
                break

        if symbol is None:
            raise ValueError(
                f"TGJU symbol not found for: {config['name']}. "
                f"Checked: {config['symbols']}"
            )

        item = current_data[symbol]

        if not isinstance(item, dict) or "p" not in item:
            raise ValueError(f"Invalid price data for {config['name']}")

        price = normalize_price(item["p"])
        extracted[asset_id] = {
            "name": config["name"],
            "symbol": symbol,
            "unit": config["unit"],
            "price": price,
            "source_updated_at": item.get("ts")
            or item.get("t_en")
            or item.get("t")
        }

    return extracted

# ==================================================
# 6. LOAD EXISTING JSON DATA
# ==================================================

def load_existing_data(file_path):
    if not file_path.exists():
        return {}

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    return data.get("assets", {})

# ==================================================
# 7. UPDATE PRICE HISTORY
# ==================================================

def update_asset_history(asset_id, new_data, old_assets):
    now = get_current_time()
    old_asset = old_assets.get(asset_id)

    new_latest = {
        "price": new_data["price"],
        "fetched_at": now,
        "source_updated_at": new_data["source_updated_at"]
    }

    history = []

    # Preserve previous records
    if old_asset:
        history = old_asset.get("history", [])
        old_latest = old_asset.get("latest")

        if old_latest:

            # Add previous latest only when price changes
            if old_latest["price"] != new_data["price"]:
                history.insert(0, old_latest)

            else:
                # Keep the original fetched time if price is unchanged
                new_latest["fetched_at"] = old_latest.get(
                    "fetched_at", now
                )

        history = history[:MAX_HISTORY]

    return {
        "name": new_data["name"],
        "symbol": new_data["symbol"],
        "unit": new_data["unit"],
        "latest": new_latest,
        "history": history
    }

# ==================================================
# 8. SAVE JSON FILE
# ==================================================

def save_json(file_path, source_url, extracted_assets):
    old_assets = load_existing_data(file_path)
    updated_assets = {}

    for asset_id, new_data in extracted_assets.items():
        updated_assets[asset_id] = update_asset_history(
            asset_id,
            new_data,
            old_assets
        )

    output = {
        "source": source_url,
        "updated_at": get_current_time(),
        "total_assets": len(updated_assets),
        "assets": updated_assets
    }

    # Write to a temporary file first
    temp_file = file_path.with_suffix(".tmp")

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=4)
    temp_file.replace(file_path)

    print(f"Saved: {file_path.name}")

# ==================================================
# 9. MAIN SCRAPER
# ==================================================

def main():

    print("\n" + "=" * 55)
    print("TGJU DIRECT PRICE SCRAPER")
    print("=" * 55)

    # Fetch all prices in one request
    current_data = fetch_tgju_data()

    # Extract all requested assets before saving
    gold_data = extract_assets(
        current_data,
        GOLD_ASSETS
    )

    coin_data = extract_assets(
        current_data,
        COIN_ASSETS
    )

    currency_data = extract_assets(
        current_data,
        CURRENCY_ASSETS
    )

    # Save gold prices
    save_json(
        OUTPUT_FILES["gold"],
        "https://www.tgju.org/gold-chart",
        gold_data
    )

    # Save coin prices
    save_json(
        OUTPUT_FILES["coin"],
        "https://www.tgju.org/coin",
        coin_data
    )

    # Save currency prices
    save_json(
        OUTPUT_FILES["currency"],
        "https://www.tgju.org/currency",
        currency_data
    )

    print("\n" + "=" * 55)
    print("TGJU PRICE SCRAPING COMPLETED SUCCESSFULLY")
    print("=" * 55)

    print("Gold assets:", len(gold_data))
    print("Coin assets:", len(coin_data))
    print("Currency assets:", len(currency_data))

# ==================================================
# 10. SCRIPT ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
