import requests
import getpass
import json

# ==================================================
# CONFIGURATION
# ==================================================

API_URL = "https://api.gapgpt.app/v1/chat/completions"
MODEL = "gpt-6-luna"
TIMEOUT = 60

# ==================================================
# API KEY
# ==================================================

api_key = getpass.getpass("Enter GapGPT API Key: ").strip()
if not api_key:
    raise ValueError("API Key cannot be empty.")

# ==================================================
# REQUEST
# ==================================================

payload = {
    "model": MODEL,
    "messages": [
        {
            "role": "system",
            "content": (
                "You are a routing classifier. "
                "Return only valid JSON with one key named route. "
                "Choose exactly one of: "
                "RAG, RATE_API, DETERMINISTIC_CALCULATION, "
                "DIVAR_SEARCH, CLARIFICATION, "
                "OUT_OF_SCOPE, MULTI_ROUTE."
            )
        },
        {
            "role": "user",
            "content": "قیمت لحظه‌ای طلای ۱۸ عیار چقدر است؟"
        }
    ],
    "temperature": 0
}

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}

# ==================================================
# SEND REQUEST
# ==================================================

print("\nSending LLM request to GapGPT...")
try:
    response = requests.post(
        API_URL,
        headers=headers,
        json=payload,
        timeout=TIMEOUT
    )
    print("\nHTTP STATUS:", response.status_code)

    if response.status_code != 200:
        print("API ERROR:")
        print(response.text[:2000])
        raise SystemExit(1)

    data = response.json()
    message = data["choices"][0]["message"]["content"]

    print("\nMODEL:", data.get("model"))
    print("\nRAW ANSWER:")
    print(message)
    print("\nUSAGE:")
    print(json.dumps(data.get("usage", {}), ensure_ascii=False, indent=4))
    print("\nCONNECTION TEST PASSED")

except requests.exceptions.RequestException as error:
    print("REQUEST ERROR:", error)

except (KeyError, IndexError, ValueError) as error:
    print("INVALID RESPONSE:", error)
