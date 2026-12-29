import json
import re
import requests
from pathlib import Path

from datetime import datetime, timezone
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

# ==================================================
# 1. CONFIGURATION
# ==================================================

HOME_URL = "https://www.estjt.ir/"

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data_news"

NEWS_LIMIT = 20

# ==================================================
# 2. FETCH WEBSITE PAGE
# ==================================================

def fetch_page(url):
    headers = {"User-Agent": "Mozilla/5.0"}

    response = requests.get(
        url,
        headers=headers,
        timeout=30
    )

    response.raise_for_status()
    response.encoding = response.apparent_encoding
    return response.text

# ==================================================
# 3. HELPER FUNCTIONS
# ==================================================

def normalize_text(text):
    return re.sub(r"\s+", " ", text).strip()


def is_news_url(url):
    parsed = urlparse(url)
    if parsed.netloc and parsed.netloc != "www.estjt.ir":
        return False

    path = parsed.path

    # Check common news URL patterns.
    if re.search(r"/20\d{2}/\d{1,2}/\d{1,2}/", path):
        return True

    if re.search(r"[?&]p=\d+", url):
        return True

    return False

# ==================================================
# 4. EXTRACT LATEST NEWS LINKS
# ==================================================

def extract_latest_news_links(html):

    soup = BeautifulSoup(html, "html.parser")
    headings = soup.find_all(["h1", "h2", "h3", "h4"])
    latest_heading = None

    # Find the "Latest News" section.
    for heading in headings:
        heading_text = normalize_text(heading.get_text(" ", strip=True))

        if heading_text == "جدیدترین خبرها":
            latest_heading = heading
            break

    if latest_heading is None:
        raise ValueError("Latest news section not found!")

    # Search parent containers for news links.
    container = latest_heading
    selected_links = []

    for _ in range(6):
        container = container.parent
        if container is None:
            break

        links = []
        for anchor in container.find_all("a", href=True):

            title = normalize_text(anchor.get_text(" ", strip=True))
            url = urljoin(HOME_URL, anchor["href"])

            if not title or not is_news_url(url):
                continue

            if url not in [item["url"] for item in links]:
                links.append({"title": title, "url": url})

        if len(links) >= NEWS_LIMIT:
            selected_links = links
            break

        if len(links) > len(selected_links):
            selected_links = links

    # Keep only the latest 20 news links.
    selected_links = selected_links[:NEWS_LIMIT]

    if not selected_links:
        raise ValueError("No news links found!")

    if len(selected_links) < NEWS_LIMIT:
        raise ValueError(
            f"Only {len(selected_links)} news links found. "
            f"Expected {NEWS_LIMIT}."
        )

    return selected_links

# ==================================================
# 5. EXTRACT NEWS DETAILS
# ==================================================

def extract_article(url):

    html = fetch_page(url)
    soup = BeautifulSoup(html, "html.parser")

    # ----------------------------------------------
    # 5.1 Extract news title
    # ----------------------------------------------

    title_element = soup.select_one("h1")
    if title_element is None:
        raise ValueError("Article title not found!")

    title = normalize_text(title_element.get_text(" ", strip=True))

    # ----------------------------------------------
    # 5.2 Extract news code
    # ----------------------------------------------

    page_text = soup.get_text(" ", strip=True)
    code_match = re.search(r"کد\s*خبر\s*[:：]?\s*(\d+)", page_text)

    if code_match is None:
        raise ValueError("News code not found!")

    news_code = code_match.group(1)

    # ----------------------------------------------
    # 5.3 Extract publication date
    # ----------------------------------------------

    date = None
    date_selectors = [
        "time",
        ".post-date",
        ".entry-date",
        ".date",
        ".post-meta"
    ]

    for selector in date_selectors:
        element = soup.select_one(selector)
        
        if element:
            date = normalize_text(
                element.get("datetime")
                or element.get_text(" ", strip=True)
            )

            if date:
                break

    # ----------------------------------------------
    # 5.4 Extract full news content
    # ----------------------------------------------

    content_element = soup.select_one("div.content.tbox div.text")

    if content_element is None:
        raise ValueError("News content container not found!")

    # Remove unnecessary elements.
    for unwanted in content_element.select("script, style, nav, form, .sharedaddy, .social-share"):
        unwanted.decompose()

    # Extract complete article text.
    content = content_element.get_text("\n", strip=True)

    content = re.sub(
        r"\n{3,}",
        "\n\n",
        content
    ).strip()

    if not content:
        raise ValueError("Article content is empty!")

    # ----------------------------------------------
    # 5.5 Return extracted information
    # ----------------------------------------------

    return {
        "news_code": news_code,
        "title": title,
        "url": url,
        "publication_date": date,
        "content": content
    }

# ==================================================
# 6. SAVE INDIVIDUAL NEWS JSON FILES
# ==================================================

def save_news(news_items):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    index_items = []

    for news in news_items:
        news_code = news["news_code"]

        # Each news article gets its own JSON file.
        output_file = DATA_DIR / f"news_{news_code}.json"

        output = {
            **news,
            "scraped_at": datetime.now(timezone.utc).isoformat()
        }

        with open(output_file, "w", encoding="utf-8") as file:
            json.dump(output, file, ensure_ascii=False, indent=4)

        print("Saved:", output_file.name)

        # Add a short summary to the index.
        index_items.append({
            "news_code": news["news_code"],
            "title": news["title"],
            "url": news["url"],
            "publication_date": news["publication_date"],
            "file": output_file.name
        })

    # ----------------------------------------------
    # 6.1 Save news index
    # ----------------------------------------------

    index_output = {
        "source": HOME_URL,
        "scraped_at": datetime.now(timezone.utc).isoformat(),
        "total_news": len(index_items),
        "news": index_items
    }

    index_file = DATA_DIR / "news_index.json"

    with open( index_file, "w", encoding="utf-8") as file:
        json.dump(index_output, file, ensure_ascii=False, indent=4)

    print("\nSaved index:", index_file)

# ==================================================
# 7. MAIN FUNCTION
# ==================================================

def main():

    # ----------------------------------------------
    # Step 1: Fetch homepage
    # ----------------------------------------------

    print("\n" + "=" * 50)
    print("STEP 1: FETCHING ESTJT HOMEPAGE")
    print("=" * 50)

    html = fetch_page(HOME_URL)

    # ----------------------------------------------
    # Step 2: Find latest 20 news links
    # ----------------------------------------------

    print("\n" + "=" * 50)
    print("STEP 2: EXTRACTING LATEST NEWS LINKS")
    print("=" * 50)

    news_links = extract_latest_news_links(html)

    print("News links found:", len(news_links))

    # ----------------------------------------------
    # Step 3: Extract each news article
    # ----------------------------------------------

    print("\n" + "=" * 50)
    print("STEP 3: EXTRACTING NEWS DETAILS")
    print("=" * 50)

    news_items = []
    for index, item in enumerate(news_links, start=1):
        print(f"\nNews {index}/{len(news_links)}")

        try:
            news = extract_article(item["url"])
            news_items.append(news)

            print("Title:", news["title"])
            print("News code:", news["news_code"])

        except Exception as error:
            print("FAILED:", item["title"])
            print("Error:", error)

    # ----------------------------------------------
    # Step 4: Save extracted news
    # ----------------------------------------------

    print("\n" + "=" * 50)
    print("STEP 4: SAVING NEWS DATA")
    print("=" * 50)

    if not news_items:
        raise ValueError("No news could be extracted!")

    save_news(news_items)

    # ----------------------------------------------
    # Final Report
    # ----------------------------------------------

    print("\n" + "=" * 50)
    print("ESTJT NEWS SCRAPING REPORT")
    print("=" * 50)

    print("News links found:", len(news_links))
    print("Successfully extracted:", len(news_items))
    print("Failed:", len(news_links) - len(news_items))
    print("Output directory:", DATA_DIR)

    print("\nNEWS SCRAPING COMPLETED!")

# ==================================================
# 8. SCRIPT ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
