import json
import requests
from getpass import getpass
from pathlib import Path
from datetime import datetime, timezone

# --------------------------------------------------
# Configuration
# --------------------------------------------------

API_URL = "https://api.arzdigital.com/v1/prices"

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

MAX_HISTORY = 5

# --------------------------------------------------
# Assets
# --------------------------------------------------

ASSETS = {
    "gold": [
        "gold-gerami-18",
        "gold-gerami-24",
        "melted-gold-mithqal",
    ],

    "coin": [
        "emami-gold",
        "azadi-gold-full",
        "azadi-gold-half",
        "azadi-gold-quarter",
        "gerami-gold",
    ],

    "currency": [
        "united-states-dollar",
        "euro",
        "united-arab-emirates-dirham",
        "pound-sterling",
        "turkish-lira",
        "chinese-yuan",
    ],
}

# --------------------------------------------------
# API Request
# --------------------------------------------------

def fetch_prices(api_key):

    slugs = [slug for group in ASSETS.values() for slug in group]

    headers = {"X-API-Key": api_key}
    params = {"slugs": ",".join(slugs)}

    response = requests.get(
        API_URL,
        headers=headers,
        params=params,
        timeout=30
    )

    response.raise_for_status()
    result = response.json()

    if result.get("status") != "success":
        raise ValueError(f"API error: {result}")

    print("\nAPI connection successful!")
    
    print("Credits charged:", response.headers.get("X-Credits-Charged"))

    print("Credits left:", response.headers.get("X-Credits-Remaining"))

    return result.get("data", {})


# --------------------------------------------------
# Load Existing History
# --------------------------------------------------

def load_history(file_path):

    if not file_path.exists():
        return {}

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


# --------------------------------------------------
# Update Asset History
# --------------------------------------------------

def update_history(history, slug, api_data):

    records = history.get(slug, [])

    updated_at = api_data.get("updated_at")

    if not updated_at:
        print(f"WARNING: No updated_at for {slug}")
        return

    # Avoid duplicate records
    if any(record.get("updated_at") == updated_at
           for record in records):

        print(f"Unchanged: {slug}")
        return

    new_record = {
        "symbol": api_data.get("symbol"),
        "name": api_data.get("name"),
        "display_name": api_data.get("display_name"),
        "price": api_data.get("price"),
        "price_irt": api_data.get("price_irt"),
        "change_24h": api_data.get("change_24h"),
        "change_irt_24h": api_data.get("change_irt_24h"),
        "updated_at": updated_at,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }

    records.insert(0, new_record)

    # Keep only the latest five records
    history[slug] = records[:MAX_HISTORY]

    print(f"Updated: {slug}")

# --------------------------------------------------
# Save History
# --------------------------------------------------

def save_history(file_path, history):
    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(
            history, file, ensure_ascii=False, indent=4
        )

# --------------------------------------------------
# Main
# --------------------------------------------------

def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    api_key = getpass("Enter ArzDigital API Key: ")
    print("\nFetching prices...")

    # Fetch all assets in one API request
    api_data = fetch_prices(api_key)
    missing_assets = []

    for group, slugs in ASSETS.items():

        file_path = DATA_DIR / f"{group}.json"
        history = load_history(file_path)

        for slug in slugs:
            if slug not in api_data:
                missing_assets.append(slug)
                print(f"WARNING: Missing asset: {slug}")
                continue

            update_history(
                history,
                slug,
                api_data[slug]
            )

        save_history(file_path, history)

        print(f"\nSaved: {file_path.name}")

    print("\n" + "=" * 40)
    print("PRICE SCRAPING COMPLETED")
    print("=" * 40)

    print("Assets requested:", sum(len(v) for v in ASSETS.values()))
    print("Assets missing:", len(missing_assets))

    if missing_assets:
        print("Missing:", ", ".join(missing_assets))


if __name__ == "__main__":
    main()
