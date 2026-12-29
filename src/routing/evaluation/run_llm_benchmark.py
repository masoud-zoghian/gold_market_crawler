import json
import time
import getpass
import re
from pathlib import Path
from datetime import datetime, timezone
import requests

# ==================================================
# CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATASET_PATH = PROJECT_ROOT / "data" / "benchmark" / "routing_dataset_v1.json"

OUTPUT_DIR = PROJECT_ROOT / "data" / "benchmark" / "results"
OUTPUT_PATH = OUTPUT_DIR / "llm_results_v1.json"

API_URL = "https://api.gapgpt.app/v1/chat/completions"
MODEL = "gpt-6-luna"

TIMEOUT = 60
DELAY_SECONDS = 1

ALLOWED_ROUTES = {
    "RAG",
    "RATE_API",
    "DETERMINISTIC_CALCULATION",
    "DIVAR_SEARCH",
    "CLARIFICATION",
    "OUT_OF_SCOPE",
    "MULTI_ROUTE",
}

# ==================================================
# ROUTER INSTRUCTIONS
# ==================================================

SYSTEM_PROMPT = """
You are a routing classifier for a gold market assistant.

Your task is to classify the user's query into exactly one
of the following seven routes:

RAG:
The user asks for information from the knowledge base.

RATE_API:
The user asks for current live market prices or rates.

DETERMINISTIC_CALCULATION:
The user requests a mathematical calculation.

DIVAR_SEARCH:
The user explicitly asks to search Divar advertisements.

CLARIFICATION:
Essential information is missing and must be requested
before the request can be executed.

OUT_OF_SCOPE:
The request is outside the system's supported capabilities.

MULTI_ROUTE:
The request genuinely requires multiple supported routes.

Important rules:
- Do not answer the user's question.
- Do not invent missing information.
- Choose CLARIFICATION when essential information is missing.
- Choose MULTI_ROUTE only when multiple supported routes
  are genuinely required.
- Return only a valid JSON object.
- Do not include Markdown or explanations.

Required JSON format:
{
  "route": "ONE_ALLOWED_ROUTE",
  "confidence": 0.0
}

Confidence must be a number between 0 and 1.
"""

# ==================================================
# PAYLOAD
# ==================================================

def build_payload(query):
    return {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": query
            }
        ],
        "temperature": 0
    }

# ==================================================
# RESPONSE PARSER
# ==================================================

def parse_response(content):
    content = content.strip()

    # Remove optional Markdown code fences.
    content = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        content,
        flags=re.IGNORECASE
    ).strip()

    data = json.loads(content)
    if not isinstance(data, dict):
        raise ValueError("Response is not a JSON object.")

    route = data.get("route")
    confidence = data.get("confidence")

    if route not in ALLOWED_ROUTES:
        raise ValueError(f"Invalid route: {route}")

    if (
        not isinstance(confidence, (int, float))
        or isinstance(confidence, bool)
        or not 0 <= confidence <= 1
    ):
        raise ValueError("Invalid confidence value.")

    return route, float(confidence)

# ==================================================
# SAVE RESULTS
# ==================================================

def save_results(results, metadata):

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output = {
        "metadata": metadata,
        "results": results
    }

    temp_path = OUTPUT_PATH.with_suffix(".tmp")
    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=4)

    temp_path.replace(OUTPUT_PATH)

# ==================================================
# MAIN BENCHMARK
# ==================================================

def main():
    print("=" * 55)
    print("GPT-6-LUNA ROUTING BENCHMARK")
    print("=" * 55)

    # ----------------------------------------------
    # Load dataset
    # ----------------------------------------------

    if not DATASET_PATH.exists():
        raise FileNotFoundError(DATASET_PATH)

    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    if not isinstance(dataset, list) or len(dataset) != 100:
        raise ValueError("Expected exactly 100 records.")

    print(f"\nDataset records: {len(dataset)}")

    # ----------------------------------------------
    # API key
    # ----------------------------------------------

    api_key = getpass.getpass("\nEnter GapGPT API Key: ").strip()
    if not api_key:
        raise ValueError("API Key cannot be empty.")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    # ----------------------------------------------
    # Metadata
    # ----------------------------------------------

    metadata = {
        "provider": "GapGPT",
        "model": MODEL,
        "api_url": API_URL,
        "dataset": DATASET_PATH.name,
        "total_records": len(dataset),
        "started_at": datetime.now(timezone.utc).isoformat(),
        "completed_at": None
    }
    results = []

    # ----------------------------------------------
    # Process records
    # ----------------------------------------------

    for index, item in enumerate(dataset, start=1):

        record_id = item["id"]
        query = item["query"]

        print(
            f"\n[{index}/{len(dataset)}] "
            f"{record_id}: {query[:65]}"
        )

        result = {
            "id": record_id,
            "query": query,
            "expected_route": item["expected_route"],
            "predicted_route": None,
            "confidence": None,
            "probabilities": {},
            "latency_seconds": None,
            "usage": {},
            "http_status": None,
            "status": "error",
            "error": None
        }

        start_time = time.perf_counter()
        try:
            response = requests.post(
                API_URL,
                headers=headers,
                json=build_payload(query),
                timeout=TIMEOUT
            )

            result["latency_seconds"] = round(time.perf_counter() - start_time, 4)
            result["http_status"] = response.status_code

            if response.status_code != 200:
                result["error"] = response.text[:1000]
                print(f"HTTP ERROR: {response.status_code}")

            else:
                data = response.json()
                content = (data["choices"][0]["message"]["content"])
                route, confidence = parse_response(content)

                result["predicted_route"] = route
                result["confidence"] = confidence

                # Normalize token fields to the same
                # schema used by the Jev evaluator.
                usage = data.get("usage", {})
                result["usage"] = {
                    "input_tokens": usage.get("prompt_tokens", 0),
                    "output_tokens": usage.get("completion_tokens", 0)
                }

                result["status"] = "success"

                print(
                    f"Expected: {item['expected_route']} | "
                    f"Predicted: {route} | "
                    f"Confidence: {confidence}"
                )

        except requests.exceptions.RequestException as error:
            result["latency_seconds"] = round(time.perf_counter() - start_time, 4)
            result["error"] = str(error)
            print(f"REQUEST ERROR: {error}")

        except (ValueError, KeyError, IndexError, TypeError) as error:
            result["latency_seconds"] = round(time.perf_counter() - start_time, 4)
            result["error"] = str(error)
            print(f"RESPONSE ERROR: {error}")

        results.append(result)

        # Save progress after every request.
        save_results(results, metadata)
        if index < len(dataset):
            time.sleep(DELAY_SECONDS)

    # ----------------------------------------------
    # Final report
    # ----------------------------------------------

    metadata["completed_at"] = datetime.now(timezone.utc).isoformat()
    save_results(results, metadata)
    successful = sum(item["status"] == "success" for item in results)

    failed = len(results) - successful
    correct = sum(
        item["status"] == "success"
        and item["predicted_route"] == item["expected_route"]
        for item in results
    )

    print("\n" + "=" * 55)
    print("BENCHMARK FINISHED")
    print("=" * 55)
    print("Total records:", len(results))
    print("Successful:", successful)
    print("Failed:", failed)
    print("Correct:", correct)

    if successful:
        print(
            "Accuracy on successful responses:",
            f"{correct / successful:.2%}"
        )

    print("\nOutput:")
    print(OUTPUT_PATH)

# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
