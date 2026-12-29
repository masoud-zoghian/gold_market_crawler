import json
import sys
from pathlib import Path
from datetime import datetime, timezone

# ============================================================
# PROJECT PATHS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATASET_PATH = PROJECT_ROOT / "data" / "benchmark" / "routing_dataset_v1.json"

OUTPUT_DIR = PROJECT_ROOT / "data" / "benchmark" / "results"
OUTPUT_PATH = OUTPUT_DIR / "rule_based_results_v1.json"

# ============================================================
# IMPORT ROUTER
# ============================================================

sys.path.insert(0, str(PROJECT_ROOT))
from src.routing.rule_based_router import route_query

# ============================================================
# LOAD DATASET
# ============================================================

def load_dataset():
    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        return json.load(file)

# ============================================================
# RUN BENCHMARK
# ============================================================

def run_benchmark():
    dataset = load_dataset()
    results = []

    for index, sample in enumerate(dataset, start=1):
        sample_id = sample["id"]
        query = sample["query"]
        prediction = route_query(query)
        result = {
            "id": sample["id"],
            "query": query,

            # Expected and predicted routes
            "expected_route": sample["expected_route"],
            "predicted_route": prediction["route"],

            # Execution status
            "status": "success",

            # Router metrics
            "confidence": prediction["confidence"],
            "latency_seconds": prediction["latency_seconds"],

            # Rule-based router has no LLM token usage
            "usage": {
                "input_tokens": 0,
                "output_tokens": 0
            },
        }
        results.append(result)
        print(
            f"[{index:03d}/{len(dataset)}] "
            f"{sample_id} -> {prediction['route']}"
        )

    # ========================================================
    # SAVE RESULTS
    # ========================================================

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_data = {
        "router": "RULE_BASED",
        "dataset": DATASET_PATH.name,
        "total_records": len(results),
        "successful_requests": len(results),
        "failed_requests": 0,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "results": results,
    }

    with open(OUTPUT_PATH, "w", encoding="utf-8") as file:
        json.dump(output_data, file, ensure_ascii=False, indent=4,)

    # ========================================================
    # SUMMARY
    # ========================================================

    print("\n" + "=" * 60)
    print("RULE-BASED BENCHMARK COMPLETED")
    print("=" * 60)
    print(f"Total records: {len(results)}")
    print(f"Successful: {len(results)}")
    print("Failed: 0")
    print(f"Output: {OUTPUT_PATH}")

# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    run_benchmark()
