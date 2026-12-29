import requests
import getpass
import json

# ==================================================
# CONFIGURATION
# ==================================================

API_URL = "https://api.gapgpt.app/v1/systemone"
MODEL = "typesafe/jev-1.14"
TIMEOUT = 60

# ==================================================
# API KEY
# ==================================================

api_key = getpass.getpass("Enter GapGPT API Key: ").strip()
if not api_key:
    raise ValueError("API Key cannot be empty.")

# ==================================================
# TEST REQUEST
# ==================================================

payload = {
    "state": {
        "user_query": "قیمت لحظه‌ای طلای ۱۸ عیار چقدر است؟"
    },
    "model": MODEL,
    "questions": {
        "route": {
            "type": "choice",
            "instructions": (
                "Classify the user's query into exactly one "
                "of the supported routing categories."
            ),
            "criteria": {
                "RAG": "The user asks for information from the knowledge base.",
                "RATE_API": "The user asks for current live market prices or rates.",
                "DETERMINISTIC_CALCULATION": "The user asks for a mathematical calculation.",
                "DIVAR_SEARCH": "The user explicitly asks to search Divar advertisements.",
                "CLARIFICATION": "Essential information is missing and must be requested.",
                "OUT_OF_SCOPE": "The request is outside the system's supported capabilities.",
                "MULTI_ROUTE": "The request requires multiple supported routes."
            }
        }
    }
}

# ==================================================
# SEND REQUEST
# ==================================================

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}

print("\nSending request to GapGPT...")

try:
    response = requests.post(
        API_URL,
        headers=headers,
        json=payload,
        timeout=TIMEOUT
    )

    print("\nHTTP STATUS:", response.status_code)

    if response.status_code != 200:
        print("\nAPI ERROR:")
        print(response.text[:2000])
        raise SystemExit(1)

    result = response.json()

    # ==================================================
    # DISPLAY RESULT
    # ==================================================

    print("\n" + "=" * 55)
    print("JEV API TEST RESULT")
    print("=" * 55)
    print("Model:", result.get("model"))

    answer = result.get("answers", {}).get("route", {})

    print("Answer type:", answer.get("type"))
    print("Selected route:", answer.get("choice"))
    print("Confidence:", answer.get("confidence"))

    if "probabilities" in answer:
        print("\nProbabilities:")
        for route, probability in answer["probabilities"].items():
            print(f"{route}: {probability}")

    print("\nUsage:")
    print(json.dumps(result.get("usage", {}), indent=4, ensure_ascii=False))

    print("\n" + "=" * 55)
    print("CONNECTION TEST PASSED")
    print("=" * 55)

except requests.exceptions.Timeout:
    print("ERROR: Request timed out.")

except requests.exceptions.ConnectionError:
    print("ERROR: Could not connect to GapGPT.")

except requests.exceptions.RequestException as error:
    print("REQUEST ERROR:", error)

except ValueError as error:
    print("INVALID RESPONSE:", error)
