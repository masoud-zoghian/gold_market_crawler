import json
import requests
from pathlib import Path
from datetime import datetime, timezone
from bs4 import BeautifulSoup

# --------------------------------------------------
# Configuration
# --------------------------------------------------

URL = "https://www.tgju.org/currency"

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

OUTPUT_FILE = DATA_DIR / "currency_faq.json"

# --------------------------------------------------
# Fetch HTML
# --------------------------------------------------
def fetch_page():
    headers = {"User-Agent": "Mozilla/5.0"}
    response = requests.get(
        URL,
        headers=headers,
        timeout=30
    )

    response.raise_for_status()
    return response.text

# --------------------------------------------------
# Extract FAQ
# --------------------------------------------------

def extract_faq(html):

    soup = BeautifulSoup(html, "html.parser")
    faq_container = soup.select_one(".market-medium-faq")

    if faq_container is None:
        raise ValueError("FAQ container not found!")

    cards = faq_container.select(".card")
    faq_items = []

    for card in cards:
        question_element = card.select_one(".title-faq")
        answer_element = card.select_one(".answer-faq")

        if question_element is None or answer_element is None:
            print("WARNING: Incomplete FAQ card skipped.")
            continue

        question = question_element.get_text(" ", strip=True)
        answer = answer_element.get_text(" ", strip=True)

        if not question or not answer:
            print("WARNING: Empty question or answer skipped.")
            continue

        faq_items.append({
            "question": question,
            "answer": answer
        })

    return faq_items

# --------------------------------------------------
# Save JSON
# --------------------------------------------------

def save_faq(faq_items):
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    output = {
        "source": URL,
        "scraped_at": datetime.now(timezone.utc).isoformat(),
        "total_questions": len(faq_items),
        "items": faq_items
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=4)

# --------------------------------------------------
# Main
# --------------------------------------------------

def main():
    print("Fetching TGJU Currency FAQ...")
    html = fetch_page()

    print("Extracting questions and answers...")
    faq_items = extract_faq(html)

    if not faq_items:
        raise ValueError("No FAQ items extracted!")

    save_faq(faq_items)

    print("\n" + "=" * 40)
    print("CURRENCY FAQ SCRAPING COMPLETED")
    print("=" * 40)

    print("Questions extracted:", len(faq_items))
    print("Output file:", OUTPUT_FILE)

    print("\nFirst question:")
    print(faq_items[0]["question"])

    print("\nFirst answer:")
    print(faq_items[0]["answer"])


if __name__ == "__main__":
    main()
