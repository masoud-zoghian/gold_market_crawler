
import getpass
import requests
import time

# ==================================================
# CONFIGURATION
# ==================================================

API_URL = "https://api.gapgpt.ir/v1/chat/completions"
MODEL = "gpt-6-luna"
MAX_TOKENS = 512

# ==================================================
# API TEST
# ==================================================

api_key = getpass.getpass("Enter API key (api - 4 USDT): ").strip()

print("Key suffix:", api_key[-4:])

payload = {
    "model": MODEL,
    "messages": [
        {
            "role": "user",
            "content": "در یک جمله توضیح بده طلای ۱۸ عیار چیست."
        }
    ],
    "temperature": 0,
    "max_tokens": MAX_TOKENS
}

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}

started = time.perf_counter()

try:
    response = requests.post(
        API_URL,
        headers=headers,
        json=payload,
        timeout=90
    )

    print("\nHTTP Status:", response.status_code)
    print("Latency:", round(time.perf_counter() - started, 3), "seconds")
    print("Response:")

    print(response.text[:3000])

except requests.RequestException as error:
    print("Request Error:", error)
