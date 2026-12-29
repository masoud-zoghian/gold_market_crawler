# تشخیص دقیق محل متن خبر

import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

# ==================================================
# 1. CONFIGURATION
# ==================================================

URL = "https://www.estjt.ir/"

# ==================================================
# 2. FETCH HOMEPAGE AND FIND FIRST NEWS
# ==================================================

response = requests.get(
    URL,
    headers={"User-Agent": "Mozilla/5.0"},
    timeout=30
)

response.raise_for_status()
soup = BeautifulSoup(response.text, "html.parser")

heading = soup.find(
    lambda tag:
        tag.name in ["h1", "h2", "h3", "h4"]
        and "جدیدترین خبرها" in tag.get_text()
)

if heading is None:
    raise ValueError("Latest news section not found!")

news_link = heading.find_next("a", href=True)
if news_link is None:
    raise ValueError("News link not found!")

article_url = urljoin(URL, news_link["href"])
print("Article URL:", article_url)

# ==================================================
# 3. FETCH ARTICLE PAGE
# ==================================================

response = requests.get(
    article_url,
    headers={"User-Agent": "Mozilla/5.0"},
    timeout=30
)

response.raise_for_status()
article_soup = BeautifulSoup(response.text, "html.parser")

# ==================================================
# 4. INSPECT ARTICLE CONTAINERS
# ==================================================

print("\n" + "=" * 50)
print("ARTICLE CONTAINER INSPECTION")
print("=" * 50)

title = article_soup.find("h1")

if title is None:
    raise ValueError("H1 not found!")

current = title
for level in range(1, 9):
    current = current.parent
    if current is None:
        break

    text = current.get_text(" ", strip=True)
    paragraphs = current.find_all("p")

    print("\nLEVEL:", level)
    print("TAG:", current.name)
    print("CLASS:", current.get("class"))
    print("ID:", current.get("id"))
    print("PARAGRAPHS:", len(paragraphs))
    print("TEXT LENGTH:", len(text))
    print("TEXT PREVIEW:", text[:500])

# ==================================================
# 5. INSPECT ELEMENTS WITH MANY PARAGRAPHS
# ==================================================

print("\n" + "=" * 50)
print("ELEMENTS WITH PARAGRAPHS")
print("=" * 50)

for element in article_soup.find_all(
    ["div", "article", "section"]
):

    paragraphs = element.find_all("p", recursive=False)
    
    if len(paragraphs) >= 2:
        print("\nTAG:", element.name)
        print("CLASS:", element.get("class"))
        print("ID:", element.get("id"))
        print("DIRECT PARAGRAPHS:", len(paragraphs))
        print("TEXT:", element.get_text(" ", strip=True)[:500])
