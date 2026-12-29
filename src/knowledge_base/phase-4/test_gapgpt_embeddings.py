import requests
from getpass import getpass

# ==================================================
# CONFIGURATION
# ==================================================

API_URL = "https://api.gapgpt.app/v1/embeddings"
MODEL_NAME = "text-embedding-3-large"
EXPECTED_DIMENSIONS = 1024
TEST_TEXT = "قیمت طلای ۱۸ عیار تحت تأثیر نرخ ارز و قیمت جهانی طلا قرار دارد."

# ==================================================
# API KEY
# ==================================================

api_key = getpass("Enter GapGPT API Key: ").strip()
if not api_key:
    raise ValueError("API key cannot be empty.")

# ==================================================
# REQUEST
# ==================================================

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}

payload = {
    "model": MODEL_NAME,
    "input": TEST_TEXT,
    "dimensions": EXPECTED_DIMENSIONS,
    "encoding_format": "float"
}

print("\nSending embedding request...")

try:
    response = requests.post(
        API_URL,
        headers=headers,
        json=payload,
        timeout=90
    )

    print("\nHTTP Status:", response.status_code)
    if response.status_code != 200:
        print("API request failed.")
        print("Response:", response.text[:1500])
        raise SystemExit(1)

    result = response.json()

    # ==================================================
    # RESPONSE VALIDATION
    # ==================================================

    if not result.get("data"):
        raise ValueError("Embedding data is missing.")

    embedding = result["data"][0].get("embedding")
    if not isinstance(embedding, list):
        raise ValueError("Invalid embedding format.")

    actual_dimensions = len(embedding)
    if actual_dimensions != EXPECTED_DIMENSIONS:
        raise ValueError(
            f"Expected {EXPECTED_DIMENSIONS} dimensions, "
            f"received {actual_dimensions}."
        )

    if not all(
        isinstance(value, (int, float)) and
        not isinstance(value, bool) and
        float("-inf") < float(value) < float("inf")
        for value in embedding
    ):
        raise ValueError("Embedding contains invalid values.")

    usage = result.get("usage", {})

    # ==================================================
    # REPORT
    # ==================================================

    print("\n" + "=" * 55)
    print("GAPGPT EMBEDDING TEST")
    print("=" * 55)
    print("Requested model:", MODEL_NAME)
    print("Returned model:", result.get("model"))
    print("Expected dimensions:", EXPECTED_DIMENSIONS)
    print("Actual dimensions:", actual_dimensions)
    print("Input tokens:", usage.get("prompt_tokens", "N/A"))
    print("Total tokens:", usage.get("total_tokens", "N/A"))
    print("\nTEST RESULT: PASSED")

except requests.RequestException as exc:
    print("\nConnection error:", str(exc))
    raise SystemExit(1)

except (ValueError, KeyError, TypeError) as exc:
    print("\nValidation error:", str(exc))
    raise SystemExit(1)
