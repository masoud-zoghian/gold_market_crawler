import base64
import mimetypes
import re
import requests

from getpass import getpass
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from openai import OpenAI

# ==================================================
# 1. Configuration
# ==================================================

BASE_URL = "https://www.estjt.ir"
ARCHIVE_URL = ("https://www.estjt.ir/category/notices-and-circulars/")

MODEL = "claude-haiku-5-5"
BASE_DIR = Path(__file__).resolve().parent

IMAGE_DIR = BASE_DIR / "data" / "raw" / "notices"
OCR_DIR = BASE_DIR / "data" / "processed" / "ocr"

IMAGE_DIR.mkdir(parents=True, exist_ok=True)
OCR_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "Mozilla/5.0"}

# ==================================================
# 2. Initialize GapGPT
# ==================================================

API_KEY = getpass("Enter GapGPT API Key: ")
client = OpenAI(
    api_key=API_KEY,
    base_url="https://api.gapgpt.ir/v1"
)

# ==================================================
# 3. HTTP Session
# ==================================================

session = requests.Session()
session.headers.update(HEADERS)

# ==================================================
# 4. Get notices from archive
# ==================================================

def get_notices():

    response = session.get(ARCHIVE_URL, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "lxml")

    notices = {}
    for link in soup.find_all("a", href=True):

        title = link.get_text(" ", strip=True)
        href = link["href"]

        if title.startswith("اطلاعیه") and "/202" in href:

            full_url = urljoin(BASE_URL, href)
            notices[full_url] = {
                "title": title,
                "url": full_url
            }

    return list(notices.values())

# ==================================================
# 5. Get notice ID and image URLs
# ==================================================

def get_notice_details(notice_url):

    response = session.get(notice_url, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "lxml")

    # Extract main content
    content = soup.select_one("main#single-page .content.tbox .text")

    if content is None:
        raise ValueError("Notice content not found.")

    # Extract actual post ID
    page_text = soup.get_text(" ", strip=True)

    match = re.search(r"کد\s*خبر\s*[:：]?\s*(\d+)",page_text)

    if not match:
        raise ValueError("Actual notice ID not found.")

    notice_id = match.group(1)

    # Extract all images in their original order
    image_urls = []

    for img in content.find_all("img"):

        src = img.get("src") or img.get("data-src")
        if src:
            image_url = urljoin(BASE_URL, src)

            if image_url not in image_urls:
                image_urls.append(image_url)

    if not image_urls:
        raise ValueError("No notice images found.")

    return notice_id, image_urls

# ==================================================
# 6. Download images
# ==================================================

def download_images(image_urls, notice_id):

    image_paths = []
    multiple_images = len(image_urls) > 1
    for index, image_url in enumerate(image_urls, start=1):

        extension = Path(
            urlparse(image_url).path
        ).suffix.lower()

        if extension not in [".jpg", ".jpeg", ".png", ".webp"]:
            extension = ".jpg"

        if multiple_images:
            filename = f"notice_{notice_id}_{index}{extension}"
        else:
            filename = f"notice_{notice_id}{extension}"

        image_path = IMAGE_DIR / filename
        if image_path.exists() and image_path.stat().st_size > 0:
            print("Image already exists:", filename)

        else:
            response = session.get(image_url, timeout=30)
            response.raise_for_status()
            image_path.write_bytes(response.content)
            print("Image downloaded:", filename)

        image_paths.append(image_path)

    return image_paths

# ==================================================
# 7. Encode image
# ==================================================

def encode_image(image_path):

    with open(image_path, "rb") as image_file:
        return base64.b64encode(
            image_file.read()
        ).decode("utf-8")

# ==================================================
# 8. OCR with Claude Haiku
# ==================================================

def run_ocr(image_path, notice_id, page_number, total_pages):

    base64_image = encode_image(image_path)
    image_mime, _ = mimetypes.guess_type(image_path.name)
    if image_mime is None:
        image_mime = "image/jpeg"

    prompt = f"""
    این تصویر صفحه {page_number} از {total_pages} صفحه
    یک اطلاعیه رسمی فارسی است.

    لطفاً فقط متن اصلی قابل مشاهده در این تصویر را
    دقیقاً از روی تصویر استخراج کن.

    قوانین:
    1. هیچ کلمه‌ای را حدس نزن یا از دانش خودت تکمیل نکن.
    2. اگر کلمه‌ای خوانا نیست، [نامشخص] بنویس.
    3. ترتیب خطوط و متن فارسی را حفظ کن.
    4. سربرگ، آدرس، تلفن، امضا و مهر را حذف کن.
    5. فقط متن اصلی اطلاعیه را استخراج کن.
    6. هیچ توضیح یا یادداشت اضافی ننویس.
    7. اگر شماره اطلاعیه در تصویر وجود دارد، آن را هم بنویس.
    """

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": prompt
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": (
                                f"data:{image_mime};base64,"
                                + base64_image
                            )
                        }
                    }
                ]
            }
        ],
        max_tokens=5000
    )
    message = response.choices[0].message

    print("\n--- API RESPONSE DEBUG ---")
    print("Model:", response.model)
    print("Finish reason:", response.choices[0].finish_reason)
    print("Message content:", repr(message.content))
    print("Refusal:", getattr(message, "refusal", None))
    print("Usage:", response.usage)
    print("--------------------------\n")

    result = message.content

    if isinstance(result, list):
        result = "\n".join(
            item.text
            for item in result
            if getattr(item, "text", None)
        )

    if not isinstance(result, str) or not result.strip():
        raise ValueError("OCR returned an empty result.")

    return result.strip()

# ==================================================
# 9. Save OCR result
# ==================================================

def save_ocr_result(notice_id, page_results):

    output_path = OCR_DIR / f"notice_{notice_id}.txt"

    # Combine all pages in their original order
    final_text = "\n\n".join(page_results)
    output_path.write_text(
        final_text,
        encoding="utf-8"
    )

    print("OCR saved:", output_path.name)

# ==================================================
# 10. Rename previous TXT files
# ==================================================

def migrate_old_txt_files():

    old_to_new = {
        "notice_36816_claude.txt": "notice_36816.txt",
        "notice_3.txt": "notice_36813.txt",
        "notice_7.txt": "notice_28178.txt",
        "notice_8.txt": "notice_25538.txt",
        "notice_88.txt": "notice_23386.txt",
        "notice_86.txt": "notice_11806.txt",
        "notice_1.txt": "notice_11803.txt",
    }

    print("\nChecking previous OCR files...")

    for old_name, new_name in old_to_new.items():

        old_path = OCR_DIR / old_name
        new_path = OCR_DIR / new_name

        if not old_path.exists():
            continue

        if new_path.exists():
            print("Migration skipped (destination exists):", new_name)
            continue

        # Remove the English note from notice 12, if present
        if old_name == "notice_36816_claude.txt":

            old_text = old_path.read_text(encoding="utf-8")
            old_text = re.split(
                r"\n\s*---\s*\n\s*Note:",
                old_text,
                maxsplit=1
            )[0].strip()

            new_path.write_text(
                old_text,
                encoding="utf-8"
            )

            old_path.unlink()

        else:
            old_path.rename(new_path)

        print(f"Renamed: {old_name} -> {new_name}")

# ==================================================
# 11. Main OCR pipeline
# ==================================================

def main():

    # First, migrate old TXT filenames
    migrate_old_txt_files()
    notices = get_notices()
    print("\nTotal notices found:", len(notices))

    processed = 0
    skipped = 0
    failed = 0

    for index, notice in enumerate(notices, start=1):

        print("\n" + "=" * 55)
        print(f"Notice {index}/{len(notices)}")
        print("Title:", notice["title"])

        try:

            # Get actual post ID and all image URLs
            notice_id, image_urls = get_notice_details(
                notice["url"]
            )

            print("Post ID:", notice_id)
            print("Images found:", len(image_urls))

            output_path = OCR_DIR / f"notice_{notice_id}.txt"

            # Skip existing OCR output
            if output_path.exists() and output_path.stat().st_size > 0:

                print("OCR already exists. Skipping.")
                skipped += 1
                continue

            # Download all images
            image_paths = download_images(image_urls,notice_id)
            page_results = []

            # OCR every image in order
            for page_number, image_path in enumerate(image_paths, start=1):
                print(
                    f"OCR image {page_number}/{len(image_paths)}:"
                    f" {image_path.name}"
                )

                page_text = run_ocr(
                    image_path,
                    notice_id,
                    page_number,
                    len(image_paths)
                )

                page_results.append(page_text)

            # Save combined text
            save_ocr_result(notice_id, page_results)
            processed += 1

        except Exception as error:
            failed += 1
            print("ERROR:", error)

    print("\n" + "=" * 55)
    print("OCR PROCESS COMPLETED")
    print("Processed:", processed)
    print("Skipped:", skipped)
    print("Failed:", failed)
    print("Total:", len(notices))

if __name__ == "__main__":
    main()
