import json
import time
import getpass
from pathlib import Path
from datetime import datetime, timezone
import requests

# ==================================================
# PATHS AND CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATASET_PATH = PROJECT_ROOT / "data" / "benchmark" / "routing_dataset_v1.json"

OUTPUT_DIR = PROJECT_ROOT / "data" / "benchmark" / "results"
OUTPUT_PATH = OUTPUT_DIR / "jev_results_v1.json"

API_URL = "https://api.gapgpt.app/v1/systemone"
MODEL = "typesafe/jev-1.14"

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
# ROUTING INSTRUCTIONS
# ==================================================

ROUTE_CRITERIA = {
    "RAG": "The user asks for information from the knowledge base.",
    "RATE_API": "The user asks for current live market prices or rates.",
    "DETERMINISTIC_CALCULATION": "The user asks for a mathematical calculation.",
    "DIVAR_SEARCH": "The user explicitly asks to search Divar advertisements.",
    "CLARIFICATION": "Essential information is missing and must be requested.",
    "OUT_OF_SCOPE": "The request is outside the system's supported capabilities.",
    "MULTI_ROUTE": "The request requires multiple supported routes.",
}


def build_payload(query):
    return {
        "state": {
            "user_query": query
        },
        "model": MODEL,
        "questions": {
            "route": {
                "type": "choice",
                "instructions": (
                    "Classify the user's query into exactly one "
                    "of the supported routing categories. "
                    "Choose MULTI_ROUTE only when multiple supported "
                    "routes are genuinely required. "
                    "Do not answer the user's question."
                ),
                "criteria": ROUTE_CRITERIA
            }
        }
    }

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
    print("JEV ROUTING BENCHMARK")
    print("=" * 55)

    # ----------------------------------------------
    # Load dataset
    # ----------------------------------------------

    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"Dataset not found: {DATASET_PATH}")

    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    if not isinstance(dataset, list) or len(dataset) != 100:
        raise ValueError("Expected exactly 100 dataset records.")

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
        "model": MODEL,
        "provider": "GapGPT",
        "api_url": API_URL,
        "dataset": DATASET_PATH.name,
        "total_records": len(dataset),
        "started_at": datetime.now(timezone.utc).isoformat(),
        "completed_at": None
    }

    results = []

    # ----------------------------------------------
    # Send requests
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

            result["latency_seconds"] = round(time.perf_counter() - start_time, 3)

            result["http_status"] = response.status_code

            if response.status_code != 200:
                result["error"] = response.text[:1000]
                print(f"HTTP ERROR: {response.status_code}")

            else:
                data = response.json()

                answer = (
                    data.get("answers", {})
                    .get("route", {})
                )

                predicted_route = answer.get("choice")

                result["predicted_route"] = predicted_route
                result["confidence"] = answer.get("confidence")
                
                result["probabilities"] = (answer.get("probabilities", {}))
                result["usage"] = data.get("usage", {})

                if predicted_route not in ALLOWED_ROUTES:
                    result["error"] = (f"Invalid or missing route: {predicted_route}")
                    print("INVALID ROUTE")

                else:
                    result["status"] = "success"
                    print(
                        f"Expected: {item['expected_route']} | "
                        f"Predicted: {predicted_route} | "
                        f"Confidence: {result['confidence']}"
                    )

        except requests.exceptions.RequestException as error:
            result["latency_seconds"] = round(time.perf_counter() - start_time, 3)
            result["error"] = str(error)
            print(f"REQUEST ERROR: {error}")

        except (ValueError, AttributeError, TypeError) as error:
            result["error"] = f"Invalid API response: {error}"
            print(f"RESPONSE ERROR: {error}")

        results.append(result)

        # Save after every record to preserve progress.
        save_results(results, metadata)

        if index < len(dataset):
            time.sleep(DELAY_SECONDS)

    # ----------------------------------------------
    # Final report
    # ----------------------------------------------

    metadata["completed_at"] = datetime.now(timezone.utc).isoformat()
    save_results(results, metadata)

    successful = sum(r["status"] == "success" for r in results)
    failed = len(results) - successful

    correct = sum(
        r["status"] == "success"
        and r["predicted_route"] == r["expected_route"]
        for r in results
    )

    print("\n" + "=" * 55)
    print("BENCHMARK FINISHED")
    print("=" * 55)

    print(f"Total records: {len(results)}")
    print(f"Successful responses: {successful}")
    print(f"Failed responses: {failed}")
    print(f"Correct predictions: {correct}")

    if successful:
        print(
            "Accuracy on successful responses: "
            f"{correct / successful:.2%}"
        )

    print(f"\nOutput saved to:\n{OUTPUT_PATH}")

# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
