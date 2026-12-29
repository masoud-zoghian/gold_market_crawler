# %%
import requests
from bs4 import BeautifulSoup

# %% بررسی ساختار HTML

URL = "https://www.tgju.org/gold-chart"
headers = {"User-Agent": "Mozilla/5.0"}

response = requests.get(
    URL,
    headers=headers,
    timeout=30
)

response.raise_for_status()
soup = BeautifulSoup(response.text, "html.parser")

heading = soup.find(
    string=lambda text: text and "درباره قیمت طلا" in text
)

if heading is None:
    print("FAQ heading not found in HTML!")

else:
    print("FAQ heading found!")
    print("\nInspecting parent elements:\n")

    element = heading.parent

    for level in range(1, 6):
        if element is None:
            break

        print(f"\n--- Parent level {level} ---")
        print("Tag:", element.name)
        print("Class:", element.get("class"))
        print("ID:", element.get("id"))

        element = element.parent

# %% بررسی ساختار سؤال‌ها و پاسخ‌ها

URL = "https://www.tgju.org/gold-chart"
headers = {"User-Agent": "Mozilla/5.0"}

response = requests.get(
    URL,
    headers=headers,
    timeout=30
)

response.raise_for_status()
soup = BeautifulSoup(response.text, "html.parser")
faq_container = soup.select_one(".market-medium-faq")

if faq_container is None:
    print("FAQ container not found!")

else:
    print("FAQ container found!")
    print("\nDirect children:\n")
    for child in faq_container.find_all(recursive=False):
        if not child.name:
            continue

        print("=" * 50)
        print("Tag:", child.name)
        print("Class:", child.get("class"))
        print("ID:", child.get("id"))
        print("Text:", child.get_text(" ", strip=True)[:300])

    print("\n\nAll elements with classes:\n")

    for element in faq_container.find_all(True):

        if element.get("class"):
            print(
                element.name,
                element.get("class"),
                "=>",
                element.get_text(" ", strip=True)[:150]
            )

