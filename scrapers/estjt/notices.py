# %%
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from pathlib import Path


# %%
BASE_URL = "https://www.estjt.ir"

# آدرس آرشیو اطلاعیه‌ها
ARCHIVE_URL = (
    "https://www.estjt.ir/category/notices-and-circulars/"
)

# دریافت صفحه
response = requests.get(
    ARCHIVE_URL,
    headers={"User-Agent": "Mozilla/5.0"},
    timeout=30
)

# بررسی موفقیت درخواست
response.raise_for_status()

# تبدیل HTML به BeautifulSoup
# (رشته HTML دریافت‌شده
# نام تجزیه‌گر)
soup = BeautifulSoup(response.text, "lxml")     

# استخراج لینک‌های اطلاعیه
notices = []

for link in soup.find_all("a", href=True):

    title = link.get_text(" ", strip=True)
    href = link["href"]

    # شناسایی لینک صفحات اطلاعیه
    # فقط لینک‌هایی که عنوانشان با اطلاعیه شروع می‌شود
    if title.startswith("اطلاعیه") and "/202" in href:

        full_url = urljoin(BASE_URL, href)

        notices.append({
            "title": title,
            "url": full_url
        })

# حذف لینک‌های تکراری
unique_notices = {
    item["url"]: item
    for item in notices
}

# نمایش نتایج
for item in unique_notices.values():
    print(item)

print("\nTotal notices:", len(unique_notices))


# %%
# انتخاب تصویر و بررسی اولین اطلاعیه
first_notice = unique_notices[
    list(unique_notices.keys())[0]
]

notice_response = requests.get(
    first_notice["url"],
    headers={"User-Agent": "Mozilla/5.0"},
    timeout=30
)

notice_response.raise_for_status()
notice_soup = BeautifulSoup(notice_response.text, "lxml")


# %%
# بررسی تگ‌های اصلی صفحه
for tag in notice_soup.find_all(
    ["div", "main", "section", "figure"],
    limit=100
):
    classes = tag.get("class", [])
    tag_id = tag.get("id")

    # فقط تگ‌هایی که کلاس یا id دارند
    if classes or tag_id:
        print(
            "Tag:", tag.name,
            "| Class:", classes,
            "| ID:", tag_id
        )


# ----------------------------
# پیدا کردن تصویر اصلی اطلاعیه
main_image = notice_soup.find(
    "img",
    src=lambda x: x and "Image_04860" in x
)

if main_image is None:
    raise ValueError("Main image not found!")

# بررسی والدهای تصویر
parent = main_image

for level in range(8):
    parent = parent.parent
    if parent is None:
        break

    print(f"\nLevel {level + 1}")
    print("Tag:", parent.name)
    print("Class:", parent.get("class"))
    print("ID:", parent.get("id"))


# %% 
# پیدا کردن محتوای اصلی اطلاعیه
content = notice_soup.select_one(
    "main#single-page .content.tbox .text"
)

if content is None:
    raise ValueError("Main content not found!")

# استخراج تصاویر فقط از محتوای اصلی
images = content.find_all("img")

main_images = []
for img in images:
    src = img.get("src") or img.get("data-src")
    if not src:
        continue

    image_url = urljoin(BASE_URL, src)
    main_images.append(image_url)

print("Images found in main content:")

for url in main_images:
    print(url)

print("Total:", len(main_images))


# %% 
# دانلود و ذخیره تصویر

if len(main_images) != 1:
    raise ValueError(f"Expected 1 image, found {len(main_images)}")

image_url = main_images[0]

IMAGE_DIR = Path("data/raw/notices")
IMAGE_DIR.mkdir(parents=True, exist_ok=True)

image_response = requests.get(
    image_url,
    headers={"User-Agent": "Mozilla/5.0"},
    timeout=30
)

image_response.raise_for_status()
image_path = IMAGE_DIR / "notice_36816.jpg"
image_path.write_bytes(image_response.content)

print("Download successful!")
print("Path:", image_path)
print("Size:", image_path.stat().st_size, "bytes")
