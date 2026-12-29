import re
import json
from pathlib import Path
from paddleocr import PaddleOCR
import cv2


# 1. Project paths
# --------------------------------------------------

ESTJT_DIR = Path(__file__).resolve().parent
IMAGE_PATH = (ESTJT_DIR / "data" / "raw" / "notices" / "notice_36816.jpg")

OUTPUT_DIR = ESTJT_DIR / "data" / "processed" / "ocr"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_TXT = OUTPUT_DIR / "notice_36816.txt"
OUTPUT_JSON = OUTPUT_DIR / "notice_36816.json"

MAIN_TEXT_IMAGE = OUTPUT_DIR / "notice_36816_main.png"


# 2. Initialize OCR
# --------------------------------------------------

ocr = PaddleOCR(
    lang="fa",
    enable_mkldnn=False,
    ocr_version="PP-OCRv5",
    use_doc_orientation_classify=False,
    use_doc_unwarping=False,
    use_textline_orientation=False
)

# 3. Text normalization
# --------------------------------------------------

def normalize_text(text):
    """Normalize Persian and Arabic characters."""

    text = str(text)

    # Arabic characters to Persian
    text = text.replace("ي", "ی")
    text = text.replace("ك", "ک")

    # Remove Arabic diacritics
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)

    # Normalize whitespace
    text = re.sub(r"\s+", " ", text).strip()

    return text


def normalize_digits(text):
    """Convert Persian and Arabic digits to English digits."""

    translation = str.maketrans(
        "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
        "01234567890123456789"
    )
    return text.translate(translation)

# 4. Extract OCR lines
# --------------------------------------------------

def crop_main_text(image_path):
    """Crop the main notice text, excluding header and signature."""

    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError(f"Could not load image: {image_path}")

    height, width = image.shape[:2]

    # Coordinates based on the current notice image
    x1, y1 = 35, 255
    x2, y2 = 680, 625

    cropped = image[y1:y2, x1:x2]

    # Enlarge the cropped image 2 times
    enlarged = cv2.resize(
        cropped,
        None,
        fx=2,
        fy=2,
        interpolation=cv2.INTER_CUBIC
    )
    
    cv2.imwrite(str(MAIN_TEXT_IMAGE), enlarged)

    print("Cropped image saved:", MAIN_TEXT_IMAGE)
    print("Original dimensions:", width, height)
    print("Cropped dimensions:", cropped.shape[1], cropped.shape[0])

    return MAIN_TEXT_IMAGE


def read_image_text(image_path):
    """Run PaddleOCR and return recognized text lines."""

    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    results = ocr.predict(str(image_path))
    lines = []
    for result in results:
        data = result.json["res"]

        texts = data.get("rec_texts", [])
        scores = data.get("rec_scores", [])

        for text, score in zip(texts, scores):
            text = normalize_text(text)

            if text:
                lines.append({
                    "text": text,
                    "confidence": float(score)
                })

    return lines

# 5. Extract notice number
# --------------------------------------------------

def extract_notice_number(lines):
    """Find notice number, including cases where it is on the next line."""

    for i, line in enumerate(lines):
        text = normalize_text(line["text"])
        text = normalize_digits(text)

        if "اطلاعیه" in text and "شماره" in text:
            match = re.search(r"شماره\D*([0-9]+)", text)

            if match:
                return match.group(1)

            # Check the next line if the number is separated
            if i + 1 < len(lines):
                next_text = normalize_digits(lines[i + 1]["text"])
                match = re.search(r"\d+", next_text)

                if match:
                    return match.group(0)

    return None


# 6. Find main text boundaries
# --------------------------------------------------

def is_start_of_main_text(text):
    """Detect the beginning of the main notice text."""

    text = normalize_text(text)

    # Main anchor: قابل توجه کلیه اعضای تابعه اتحادیه
    return (
        "قابل توجه" in text
        and ("اعضا" in text or "اتحادیه" in text)
    )


def is_signature(text):
    """Detect the signature section."""

    text = normalize_text(text)

    signature_patterns = [
        "رئیس اتحادیه",
        "رییس اتحادیه",
        "رئس اتحادیه",
        "نادر بذرافشان",
        "نادر بذر افشان"
    ]

    return any(pattern in text for pattern in signature_patterns)

# 7. Extract main notice text
# --------------------------------------------------

def extract_main_text(lines):
    """Extract text from the main heading to the signature."""

    start_index = None
    end_index = None

    # Find beginning of main text
    for i, line in enumerate(lines):
        if is_start_of_main_text(line["text"]):
            start_index = i
            break

    if start_index is None:
        raise ValueError("Could not find the beginning of the main notice text.")

    # Find signature
    for i in range(start_index + 1, len(lines)):
        if is_signature(lines[i]["text"]):
            end_index = i
            break

    # If signature was not detected, keep the remaining lines.
    # This case should be checked manually.
    if end_index is None:
        print("WARNING: Signature was not detected. The extracted text may include footer information.")
        
        end_index = len(lines)

    main_lines = lines[start_index:end_index]

    return "\n".join(line["text"] for line in main_lines)

# 8. Main pipeline
# --------------------------------------------------

def main():

    print("Running OCR...")

    # Crop the main text area
    cropped_path = crop_main_text(IMAGE_PATH)

    # Run OCR only on the cropped image
    print("Running OCR on main text...")
    lines = read_image_text(cropped_path)

    # Notice number is temporarily provided from page metadata
    notice_number = "12"

    # Extract the main paragraph
    main_text = extract_main_text(lines)

    # Prepare output
    output = {
        "notice_number": notice_number,
        "main_text": main_text
    }

    # Save JSON
    OUTPUT_JSON.write_text(
        json.dumps(output, ensure_ascii=False, indent=4), encoding="utf-8"
    )

    # Save TXT
    txt_content = (
        f"شماره اطلاعیه: {notice_number or 'نامشخص'}\n\n"
        f"{main_text}"
    )

    OUTPUT_TXT.write_text(
        txt_content,
        encoding="utf-8"
    )

    # Print result
    print("\n" + "=" * 50)
    print(f"Notice number: {notice_number or 'Not detected'}")
    print("=" * 50)

    print("\nMain notice text:\n")
    print(main_text)

    print("\n" + "=" * 50)
    print("Extraction completed.")
    print(f"TXT:  {OUTPUT_TXT}")
    print(f"JSON: {OUTPUT_JSON}")


if __name__ == "__main__":
    main()
