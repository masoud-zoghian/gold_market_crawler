import requests
from getpass import getpass

API_URL = "https://api.arzdigital.com/v1/prices"
API_KEY = getpass("Enter ArzDigital API Key: ")

headers = {"X-API-Key": API_KEY}

slugs = [
    # Gold
    "gold-gerami-18",
    "gold-gerami-24",
    "melted-gold-mithqal",

    # Coins
    "emami-gold",
    "azadi-gold-full",
    "azadi-gold-half",
    "azadi-gold-quarter",
    "gerami-gold",

    # Currencies
    "united-states-dollar",
    "euro",
    "united-arab-emirates-dirham",
    "pound-sterling",
    "turkish-lira",
    "chinese-yuan",
]

params = {"slugs": ",".join(slugs)}

try:
    response = requests.get(
        API_URL,
        headers=headers,
        params=params,
        timeout=20
    )

    print("Credits charged:", response.headers.get("X-Credits-Charged"))
    print("Credits left:", response.headers.get("X-Credits-Remaining"))
    
    result = response.json()

    print("\nAPI Status:", result.get("status"))

    for slug, item in result.get("data", {}).items():
        print(f"\n{slug}")
        print("Name:", item.get("display_name"))
        print("Price (IRT):", item.get("price_irt"))
        print("Change 24h:", item.get("change_irt_24h"))
        print("Updated at:", item.get("updated_at"))

except requests.exceptions.RequestException as e:
    print("\nAPI Request Failed:")
    print(e)
