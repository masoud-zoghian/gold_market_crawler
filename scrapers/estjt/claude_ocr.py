# %%
import os
from getpass import getpass
from openai import OpenAI
import base64
from pathlib import Path

# %%
# Model configuration
MODEL = "claude-haiku-5-5"

# API configuration
GAPGPT_API_KEY = getpass("Enter GapGPT API Key: ")

os.environ["GAPGPT_API_KEY"] = GAPGPT_API_KEY

client = OpenAI(
    api_key=os.environ["GAPGPT_API_KEY"],
    base_url="https://api.gapgpt.ir/v1"
)

print("GapGPT client initialized successfully.")


# %%
# تست واقعی API
# try:
#     response = client.chat.completions.create(
#         model=MODEL,
#         messages=[
#             {
#                 "role": "user",
#                 "content": "سلام. فقط بنویس: اتصال موفق است."
#             }
#         ],
#         max_tokens=50
#     )

#     print("\n========== API TEST ==========\n")
#     print(response.choices[0].message.content)

# except Exception as e:
#     print("\nAPI request failed:")
#     print(e)



# %%
# ارسال تصویر اطلاعیه ۱۲
# Original notice 12 image

IMAGE_PATH = (Path(__file__).resolve().parent / "data" / "raw" / "notices" / "notice_36816.jpg")

def encode_image(image_path):
    with open(image_path, "rb") as image_file:
        return base64.b64encode(
            image_file.read()
        ).decode("utf-8")


def run_vision_test():

    if not IMAGE_PATH.exists():
        raise FileNotFoundError(f"Image not found: {IMAGE_PATH}")

    base64_image = encode_image(IMAGE_PATH)

    prompt = """
    این تصویر یک اطلاعیه رسمی فارسی است.

    لطفاً فقط متن اصلی اطلاعیه را دقیقاً از روی تصویر استخراج کن.

    قوانین:
    1. شماره اطلاعیه را جداگانه بنویس.
    2. متن را از عبارت «قابل توجه کلیه اعضای تابعه اتحادیه» شروع کن.
    3. تا پایان متن اصلی ادامه بده.
    4. سربرگ، آدرس، تلفن، امضا و مهر را حذف کن.
    5. هیچ کلمه‌ای را حدس نزن یا از دانش خودت تکمیل نکن.
    6. اگر کلمه‌ای خوانا نیست، [نامشخص] بنویس.
    7. متن فارسی و ترتیب خطوط را حفظ کن.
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
                                "data:image/jpeg;base64,"
                                + base64_image
                            )
                        }
                    }
                ]
            }
        ],
        max_tokens=2000
    )

    result = response.choices[0].message.content
    
    print("Model:", response.model)
    print("Finish reason:", response.choices[0].finish_reason)
    print("Message:", response.choices[0].message)

    print("\n========== CLAUDE OCR ==========\n")
    print(result)

    output_path = (Path(__file__).resolve().parent / "data" / "processed" / "ocr" / "notice_36816_claude.txt")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(result, encoding="utf-8")

    print("\nSaved:", output_path)


if __name__ == "__main__":
    run_vision_test()

# %%
