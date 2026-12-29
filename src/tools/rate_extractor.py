import json
from pathlib import Path

# ==================================================
# 1. CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "scrapers" / "tgju" / "data"
SOURCE_NAME = "ArzDigital"

# ==================================================
# 2. ASSET DEFINITIONS
# ==================================================

ASSETS = {
    "gold": {
        "file": "gold.json",
        "assets": {
            "gold-gerami-18": "gold-gerami-18",
            "gold-gerami-24": "gold-gerami-24",
            "melted-gold-mithqal": "melted-gold-mithqal",
        }
    },

    "coin": {
        "file": "coin.json",
        "assets": {
            "emami-gold": "emami-gold",
            "azadi-gold-full": "azadi-gold-full",
            "azadi-gold-half": "azadi-gold-half",
            "azadi-gold-quarter": "azadi-gold-quarter",
            "gerami-gold": "gerami-gold",
        }
    },

    "currency": {
        "file": "currency.json",
        "assets": {
            "united-states-dollar": "united-states-dollar",
            "euro": "euro",
            "united-arab-emirates-dirham": "united-arab-emirates-dirham",
            "pound-sterling": "pound-sterling",
            "turkish-lira": "turkish-lira",
            "chinese-yuan": "chinese-yuan",
        }
    }
}

# ==================================================
# 3. LOAD JSON DATA
# ==================================================

def load_json(file_path):
    """Load existing JSON data."""

    if not file_path.exists():
        raise FileNotFoundError(f"Price file not found: {file_path}")

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)

# ==================================================
# 4. FIND ASSET GROUP
# ==================================================

def find_asset_group(slug):
    """Find the category and file of an asset."""

    for group, config in ASSETS.items():

        if slug in config["assets"]:
            return group, config

    raise ValueError(f"Unknown asset: {slug}")

# ==================================================
# 5. EXTRACT LATEST RATE
# ==================================================

def get_rate(slug):
    """
    Extract the latest price of one asset.
    The first record is considered the latest record
    because price_scraper.py inserts new records
    at the beginning of the history list.
    """

    group, config = find_asset_group(slug)
    file_path = DATA_DIR / config["file"]
    data = load_json(file_path)
    records = data.get(slug)

    if not records:
        raise ValueError(f"No price history found for: {slug}")

    latest = records[0]

    if latest.get("price_irt") is None:
        raise ValueError(f"Missing price_irt for: {slug}")

    return {
        "slug": slug,
        "name": config["assets"][slug],
        "symbol": latest.get("symbol"),
        "name": latest.get("name"),
        "category": group,
        "price": latest.get("price"),
        "price_toman": latest.get("price_irt"),
        "unit": "Toman",
        "change_24h": latest.get("change_24h"),
        "change_irt_24h": latest.get("change_irt_24h"),
        "source": SOURCE_NAME,
        "updated_at": latest.get("updated_at"),
        "fetched_at": latest.get("fetched_at"),
    }

# ==================================================
# 6. EXTRACT ALL LATEST RATES
# ==================================================

def get_all_latest_rates(group=None):
    """
    Extract latest prices.
    Optional group:
        gold
        coin
        currency
    """

    if group is not None and group not in ASSETS:
        raise ValueError(f"Unknown group: {group}")

    results = []
    selected_groups = (
        [group] if group else ASSETS.keys()
    )

    for current_group in selected_groups:
        config = ASSETS[current_group]

        for slug in config["assets"]:
            rate = get_rate(slug)
            results.append(rate)

    return results

# ==================================================
# 7. SCRIPT ENTRY POINT
# ==================================================

def main():

    print("\n" + "=" * 50)
    print("ARZDIGITAL RATE EXTRACTOR")
    print("=" * 50)

    rates = get_all_latest_rates()

    for rate in rates:
        print("\n" + "-" * 40)
        print("Name:", rate["name"])
        print("Price:", rate["price"])
        print("Price IRT:", rate["price_toman"])
        print("Unit:", rate["unit"])
        print("Source:", rate["source"])
        print("Updated at:", rate["updated_at"])

    print("\n" + "=" * 50)
    print("RATE EXTRACTION COMPLETED")
    print("=" * 50)
    print("Total assets:", len(rates))


if __name__ == "__main__":
    main()
