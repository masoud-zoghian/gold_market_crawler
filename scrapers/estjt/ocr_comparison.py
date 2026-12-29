from pathlib import Path
import pytesseract
from PIL import Image

# مسیر پوشه اصلی ESTJT
ESTJT_DIR = Path(__file__).resolve().parent

# مسیر موتور Tesseract
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

# مسیر تصویر برش‌خورده اطلاعیه 12
IMAGE_PATH = (ESTJT_DIR / "data" / "processed" / "ocr" / "notice_36816_main.png")

def run_tesseract():

    # بررسی وجود تصویر
    if not IMAGE_PATH.exists():
        raise FileNotFoundError(f"Image not found: {IMAGE_PATH}")

    # باز کردن تصویر
    image = Image.open(IMAGE_PATH)

    # استخراج متن فارسی
    text = pytesseract.image_to_string(
        image,
        lang="fas",
        config="--psm 4"
    )

    print("\n========== TESSERACT OCR ==========\n")
    print(text)

    # ذخیره خروجی OCR
    output_path = ( ESTJT_DIR / "data" / "processed" / "ocr" / "notice_36816_tesseract.txt")
    output_path.write_text(text, encoding="utf-8")

    print("\nOutput saved to:", output_path)


if __name__ == "__main__":
    run_tesseract()
