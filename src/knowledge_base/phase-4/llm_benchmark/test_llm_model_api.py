import json
import time
import getpass
import requests
from pathlib import Path
from datetime import datetime, timezone

# ==================================================
# CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[4]
OUTPUT_DIR = PROJECT_ROOT / "reports" / "phase-4" / "llm_benchmark"
OUTPUT_PATH = OUTPUT_DIR / "model_api_availability_v1.json"

API_URL = "https://api.gapgpt.app/v1/chat/completions"
TIMEOUT = 90

MODELS = [
    "gpt-6.3-astra",
    "claude-sonnet-5-6",
    "gemini-3.1-pro-preview",
]

TEST_PROMPT = "در یک جمله توضیح بده طلای ۱۸ عیار چیست."

# ==================================================
# API TEST
# ==================================================

def test_model(model, headers):
    result = {
        "model": model,
        "status": "failed",
        "http_status": None,
        "latency_seconds": None,
        "input_tokens": None,
        "output_tokens": None,
        "response_preview": None,
        "error": None,
    }

    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": TEST_PROMPT}
        ],
        "temperature": 0,
        "max_tokens": 512,
    }

    start = time.perf_counter()

    try:
        response = requests.post(
            API_URL,
            headers=headers,
            json=payload,
            timeout=TIMEOUT,
        )

        result["latency_seconds"] = round(
            time.perf_counter() - start, 3
        )
        result["http_status"] = response.status_code

        if response.status_code != 200:
            result["error"] = response.text[:1000]
            return result

        data = response.json()
        content = data["choices"][0]["message"]["content"]

        if not isinstance(content, str) or not content.strip():
            result["error"] = "Empty or invalid response content."
            return result

        usage = data.get("usage", {})

        result.update({
            "status": "callable",
            "input_tokens": usage.get("prompt_tokens"),
            "output_tokens": usage.get("completion_tokens"),
            "response_preview": content[:300],
        })

    except requests.exceptions.Timeout:
        result["error"] = "Request timed out."

    except requests.exceptions.RequestException as error:
        result["error"] = str(error)

    except (ValueError, KeyError, IndexError, TypeError) as error:
        result["error"] = f"Invalid API response: {error}"

    return result

# ==================================================
# SAVE RESULTS
# ==================================================

def save_results(results):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output = {
        "provider": "GapGPT",
        "api_url": API_URL,
        "tested_at": datetime.now(timezone.utc).isoformat(),
        "total_models": len(results),
        "callable_models": sum(
            r["status"] == "callable" for r in results
        ),
        "failed_models": sum(
            r["status"] != "callable" for r in results
        ),
        "results": results,
    }

    temp_path = OUTPUT_PATH.with_suffix(".tmp")

    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=4)

    temp_path.replace(OUTPUT_PATH)

# ==================================================
# MAIN
# ==================================================

def main():
    print("=" * 55)
    print("PHASE 4.9.1 - LLM API AVAILABILITY TEST")
    print("=" * 55)

    api_key = getpass.getpass("\nEnter GapGPT API Key: ").strip()

    if not api_key:
        raise ValueError("API Key cannot be empty.")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    results = []

    for index, model in enumerate(MODELS, start=1):
        print(f"\n[{index}/{len(MODELS)}] Testing: {model}")

        result = test_model(model, headers)
        results.append(result)

        if result["status"] == "callable":
            print(
                f"SUCCESS | HTTP {result['http_status']} | "
                f"{result['latency_seconds']} sec"
            )
        else:
            print(
                f"FAILED | HTTP {result['http_status']} | "
                f"{result['error']}"
            )

        save_results(results)

    print("\n" + "=" * 55)
    print("TEST SUMMARY")
    print("=" * 55)

    for result in results:
        print(
            f"{result['model']}: {result['status']}"
        )

    print("\nReport saved:")
    print(OUTPUT_PATH)

# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
