
import json
import getpass
import requests

# ==================================================
# CONFIGURATION
# ==================================================

API_URL = "https://api.gapgpt.app/v1/chat/completions"
MODEL = "gemini-3.1-pro-preview"

# ==================================================
# REQUEST
# ==================================================

api_key = getpass.getpass("Enter GapGPT API Key: ").strip()

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json",
}

payload = {
    "model": MODEL,
    "messages": [
        {"role": "user", "content": "سلام. در یک جمله طلای ۱۸ عیار را تعریف کن."}
    ],
    "temperature": 0,
    "max_tokens": 100,
}

response = requests.post(
    API_URL,
    headers=headers,
    json=payload,
    timeout=90,
)

# ==================================================
# INSPECT RESPONSE
# ==================================================

print("\nHTTP Status:", response.status_code)

try:
    data = response.json()
    print("\nResponse Structure:")
    print(json.dumps(data, ensure_ascii=False, indent=2))
except ValueError:
    print("\nNon-JSON Response:")
    print(response.text[:5000])
